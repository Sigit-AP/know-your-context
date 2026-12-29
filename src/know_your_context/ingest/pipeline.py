"""End-to-end ingestion pipeline (Wave 2, SUB-89).

Walks a directory (or a single file) under an ingestion root in canonical
bytewise order and, per file: detects the language, runs the SUB-87
extractor, and writes the proposal rows through the schema-v3 surfaces of
:mod:`know_your_context.store` (``files`` / ``symbols`` / ``graph_edges`` /
``unresolved_refs``). A resolve pass (SUB-88) then turns pending cross-file
references into edges.

Contract v3 posture (``docs/contracts/ingestion-contract-v3.md``):

* **Proposal-only.** The pipeline writes only the v3 ingestion tables; the
  knowledge domain (``event_log`` domain events, ``node_revision``, the
  projection) is never touched. The returned :class:`IngestionReport` is the
  proposal summary — node/edge/ref counts plus primary-split suggestions
  from :func:`know_your_context.graph_model.propose_primary_splits` — to be
  applied to the main graph exclusively through the operator-gated
  propose/apply path.
* **Exactly one audit event per invocation** (``knowledge.ingest_file`` or
  ``knowledge.ingest_directory``), success and typed failure alike, carrying
  the input sha256, the ``extraction_version`` and the proposal counts —
  never input content.
* **Deterministic**: traversal order is root-relative paths sorted bytewise;
  every iteration inside the pipeline is sorted, so identical input bytes
  under an identical extractor version yield byte-identical v3 rows (the one
  volatile column is ``unresolved_refs.first_seen``, mirroring the contract's
  "modulo the per-invocation audit id" clause).

Sibling dependency protocol (imported lazily, typed fallback):

* ``know_your_context.ingest.extractor`` (SUB-87) exposes
  ``EXTRACTION_VERSION: int`` and
  ``extract_source(path, source, *, language=None, generated_hint=False)``
  returning a result with ``nodes`` (``.node_id``/``.kind``/``.name``/
  ``.start_line``/``.start_col``), ``edges``
  (``.source``/``.target``/``.kind``) and ``unresolved_refs``
  (``.source_node_id``/``.target_name``/``.name_tail``/``.kind`` — the agreed
  raw ref shape). Language detection defers to
  ``know_your_context.ingest.languages.language_for_path`` when importable, with
  a local table (adding the W3 document formats) as fallback. A missing
  module raises :class:`ExtractorUnavailableError`.
* ``know_your_context.resolve.resolver`` (SUB-88) exposes
  ``ReferenceResolver().resolve_pending(store)`` returning a batch report
  with ``resolved``/``failed``/``pending_remaining`` counts. A missing module
  raises :class:`ResolverUnavailableError` from
  :meth:`IngestionPipeline.resolve_pending`; ``ingest_path`` reports it as
  ``resolution_status="unavailable"`` instead of crashing the walk.

Incremental tracking (codegraph rule): a cheap ``(size, mtime)`` pre-filter
skips unchanged files without reading them; a mismatch is confirmed by
sha256 — same hash means only the stat fields are resynced, a real change
means a bounded cascade (the file's nodes, their edges, and refs they
sourced are deleted in one transaction) followed by re-extraction. Edges
from *other* files pointing at deleted nodes are resurrected as ``pending``
unresolved refs (codegraph ``resurrectRefFromDroppedEdge``) so the next
resolve pass can re-bind them.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import threading
import time
from collections.abc import Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from know_your_context.audit import AuditLog, failure_outcome, success_outcome
from know_your_context.autoreview import AutoReviewVerdict, manual_gates_enabled, scan_text
from know_your_context.domain import canonical_json
from know_your_context.events import Invocation
from know_your_context.graph_model import (
    GraphEdge,
    GraphModelError,
    GraphNode,
    SplitThresholds,
    UniversalGraph,
    file_node_id,
    make_node_id,
    propose_primary_splits,
)
from know_your_context.store import UNRESOLVED_REF_SELECT, EventStore

__all__ = [
    "DEFAULT_MAX_FILE_BYTES",
    "DEFAULT_MAX_REFS",
    "EXTRACTION_VERSION_FALLBACK",
    "ExtractorUnavailableError",
    "FileReport",
    "IngestionAutoReviewRejected",
    "IngestionBudget",
    "IngestionBudgetError",
    "IngestionError",
    "IngestionPipeline",
    "IngestionReport",
    "MAX_REFS_CEILING",
    "PathNotFoundError",
    "PathNotReadableError",
    "PathOutsideRootError",
    "ResolverUnavailableError",
    "canonical_ingestion_dump",
    "detect_language",
    "is_generated_hint",
    "refs_budget_for",
]

#: Used in the audit event when the extractor module has not landed yet and a
#: test double drives extraction — the real version is SUB-87's constant.
EXTRACTION_VERSION_FALLBACK = 0

#: SUB-185: the resolve pass runs in bounded batches. A single unbounded call
#: materialises the whole pending queue plus decisions/edge payloads/recorded
#: rows (+119 MiB traced at 60k pending refs) on top of whatever the commit
#: phase left alive; chunking caps the transient at ~batch-size rows while
#: the aggregated report and every store row stay byte-identical (the pass is
#: oldest-first and each chunk commits before the next one is fetched).
RESOLVE_BATCH = 4096

#: Phase-1 languages (master plan W2) plus the W3 document formats; a file
#: with no registered language fails typed ``UNSUPPORTED_MEDIA_TYPE``. When
#: the SUB-87 language registry is importable it wins; this table is the
#: fallback and adds formats the code-only registry does not know.
_LANGUAGE_BY_EXTENSION: dict[str, str] = {
    "bash": "bash",
    "c": "c",
    "cc": "cpp",
    "cjs": "javascript",
    "cpp": "cpp",
    "cs": "csharp",
    "cxx": "cpp",
    "go": "go",
    "h": "c",
    "hpp": "cpp",
    "java": "java",
    "js": "javascript",
    "jsx": "javascript",
    "markdown": "markdown",
    "md": "markdown",
    "mjs": "javascript",
    "pdf": "pdf",
    "php": "php",
    "py": "python",
    "pyi": "python",
    "rb": "ruby",
    "rs": "rust",
    "sh": "bash",
    "ts": "typescript",
    "tsx": "typescript",
    "txt": "text",
}
_LANGUAGE_BY_FILENAME: dict[str, str] = {
    ".bashrc": "bash",
    "dockerfile": "dockerfile",
    "makefile": "makefile",
}

#: Directories that never participate in a walk (codegraph scope-ignore).
SKIP_DIR_NAMES: frozenset[str] = frozenset(
    {
        ".git",
        ".hypothesis",
        ".mypy_cache",
        ".pytest_cache",
        ".venv",
        "__pycache__",
        "build",
        "dist",
        "node_modules",
        "venv",
    }
)

_GENERATED_MARKERS: tuple[bytes, ...] = (b"DO NOT EDIT", b"@generated")
_GENERATED_PATH_PARTS: frozenset[str] = frozenset({"build", "dist", "node_modules"})

DEFAULT_MAX_FILE_BYTES = 4 * 1024 * 1024

#: Edge kinds that resolution creates; only these resurrect as pending refs
#: when their target is deleted (``contains`` is hierarchy, never a ref).
_HIERARCHY_KIND = "contains"

try:  # SUB-87 language registry is canonical when present
    from know_your_context.ingest.languages import language_for_path as _sibling_language_for_path
except ImportError:  # pragma: no cover - exercised only before SUB-87 lands
    _sibling_language_for_path = None

try:  # SUB-90 document extractor (W3); additive routing for non-code formats
    from know_your_context.ingest import documents as _document_extractor

    _DOCUMENT_LANGUAGES: frozenset[str] = frozenset(_document_extractor.DOCUMENT_LANGUAGES)
except ImportError:  # pragma: no cover - exercised only before SUB-90 lands
    _document_extractor = None
    _DOCUMENT_LANGUAGES = frozenset({"markdown", "pdf", "text"})


# --------------------------------------------------------------------- errors


def _intern_path(conn: sqlite3.Connection, path: str) -> int:
    """Return the path_id for *path*, inserting it if absent."""
    row = conn.execute("SELECT path_id FROM paths WHERE path = ?", (path,)).fetchone()
    if row is not None:
        return int(row[0])
    cursor = conn.execute("INSERT INTO paths (path) VALUES (?)", (path,))
    new_id = cursor.lastrowid
    assert new_id is not None  # AUTOINCREMENT table: SQLite always assigns one
    return int(new_id)


def _intern_node(conn: sqlite3.Connection, node_id: str) -> int:
    """Return the node_pk for *node_id*, inserting it if absent."""
    row = conn.execute("SELECT node_pk FROM nodes WHERE node_id = ?", (node_id,)).fetchone()
    if row is not None:
        return int(row[0])
    cursor = conn.execute("INSERT INTO nodes (node_id) VALUES (?)", (node_id,))
    new_id = cursor.lastrowid
    assert new_id is not None  # AUTOINCREMENT table: SQLite always assigns one
    return int(new_id)


def _intern_kind(conn: sqlite3.Connection, kind: str) -> int:
    """Return the kind_id for *kind*, inserting it if absent."""
    row = conn.execute("SELECT kind_id FROM kinds WHERE kind = ?", (kind,)).fetchone()
    if row is not None:
        return int(row[0])
    cursor = conn.execute("INSERT INTO kinds (kind) VALUES (?)", (kind,))
    new_id = cursor.lastrowid
    assert new_id is not None  # AUTOINCREMENT table: SQLite always assigns one
    return int(new_id)


def _intern_first_seen(conn: sqlite3.Connection, seen: str) -> int:
    """Return the first_seen_id for the provenance marker *seen* (schema v9)."""
    row = conn.execute("SELECT first_seen_id FROM first_seen WHERE seen = ?", (seen,)).fetchone()
    if row is not None:
        return int(row[0])
    cursor = conn.execute("INSERT INTO first_seen (seen) VALUES (?)", (seen,))
    new_id = cursor.lastrowid
    assert new_id is not None  # AUTOINCREMENT table: SQLite always assigns one
    return int(new_id)


def _intern_batch(
    conn: sqlite3.Connection,
    *,
    node_ids: set[str],
    kinds: set[str],
    paths: set[str],
    cached: _InternCache | None = None,
) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
    """Intern the distinct values of one file batch.

    ``cached`` carries the maps across batches within one run.  Without it every
    batch re-read the whole ``nodes`` / ``paths`` table to build its map: on a
    3,404-file tree that is O(files × table) — the dominant cost measured by
    ``py-spy`` on a django-scale ingest (``EventStore._intern_node`` 11.7 % self
    time, ``_intern_batch`` 7.4 % across two frames).  With ``cached`` each
    statement runs at most once per run and only genuinely new keys are inserted.
    """
    if cached is None:
        cached = _InternCache()
    return cached.intern(conn, node_ids=node_ids, kinds=kinds, paths=paths)


class _InternCache:
    """Run-scoped ``node_id``/``kind``/``path`` → pk maps.

    Determinism is preserved: missing values are still inserted **sorted**, so
    the pk assignment order does not depend on ``PYTHONHASHSEED`` (see the
    artifact-stability note in ``_intern_batch``'s history).
    """

    def __init__(self) -> None:
        self.nodes: dict[str, int] = {}
        self.kinds: dict[str, int] = {}
        self.paths: dict[str, int] = {}
        self._nodes_loaded = False
        self._kinds_loaded = False
        self._paths_loaded = False

    def intern(
        self,
        conn: sqlite3.Connection,
        *,
        node_ids: set[str],
        kinds: set[str],
        paths: set[str],
    ) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
        if not self._nodes_loaded:
            self.nodes = {row[1]: row[0] for row in conn.execute("SELECT node_pk, node_id FROM nodes")}
            self._nodes_loaded = True
        new_nodes = sorted(nid for nid in node_ids if nid not in self.nodes)
        if new_nodes:
            conn.executemany("INSERT INTO nodes (node_id) VALUES (?)", [(nid,) for nid in new_nodes])
            # Read back only what was just added instead of the whole table.
            marks = ",".join("?" * len(new_nodes))
            for pk, nid in conn.execute(
                f"SELECT node_pk, node_id FROM nodes WHERE node_id IN ({marks})",  # nosec B608 -- marks are generated placeholders
                tuple(new_nodes),
            ):
                self.nodes[nid] = pk

        if not self._kinds_loaded:
            self.kinds = {row[1]: row[0] for row in conn.execute("SELECT kind_id, kind FROM kinds")}
            self._kinds_loaded = True
        new_kinds = sorted(k for k in kinds if k not in self.kinds)
        if new_kinds:
            conn.executemany("INSERT INTO kinds (kind) VALUES (?)", [(k,) for k in new_kinds])
            marks = ",".join("?" * len(new_kinds))
            for kid, k in conn.execute(
                f"SELECT kind_id, kind FROM kinds WHERE kind IN ({marks})",  # nosec B608 -- marks are placeholders
                tuple(new_kinds),
            ):
                self.kinds[k] = kid

        if not self._paths_loaded:
            self.paths = {row[1]: row[0] for row in conn.execute("SELECT path_id, path FROM paths")}
            self._paths_loaded = True
        new_paths = sorted(p for p in paths if p not in self.paths)
        if new_paths:
            conn.executemany("INSERT INTO paths (path) VALUES (?)", [(p,) for p in new_paths])
            marks = ",".join("?" * len(new_paths))
            for pid, p in conn.execute(
                f"SELECT path_id, path FROM paths WHERE path IN ({marks})",  # nosec B608 -- marks are placeholders
                tuple(new_paths),
            ):
                self.paths[p] = pid

        return dict(self.nodes), dict(self.kinds), dict(self.paths)


def _batch_intern_keys(
    relpath: str,
    nodes: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    refs: list[dict[str, Any]],
) -> tuple[set[str], set[str], set[str]]:
    """The distinct ``(node_ids, kinds, paths)`` one file batch must intern."""
    node_ids: set[str] = set()
    kinds: set[str] = set()
    paths: set[str] = {relpath}
    for node in nodes:
        node_ids.add(str(node["node_id"]))
        kinds.add(str(node["kind"]))
    for edge in edges:
        node_ids.add(str(edge["source"]))
        node_ids.add(str(edge["target"]))
        kinds.add(str(edge["kind"]))
    for ref in refs:
        node_ids.add(str(ref["source_node_id"]))
        kinds.add(str(ref["kind"]))
    return node_ids, kinds, paths


def _edge_rows(
    edges: list[dict[str, Any]], node_map: dict[str, int], kind_map: dict[str, int]
) -> list[tuple[int, int, int, Any, Any, Any, str]]:
    """``graph_edges`` tuples with the batch-interned source/target/kind ids."""
    return [
        (
            node_map[str(edge["source"])],
            node_map[str(edge["target"])],
            kind_map[str(edge["kind"])],
            edge["line"],
            edge["col"],
            edge["metadata"],
            "ingestion",
        )
        for edge in edges
    ]


class IngestionError(RuntimeError):
    """Base class for typed ingestion failures; ``code`` is the API shape."""

    code = "INGESTION_ERROR"


class PathNotFoundError(IngestionError):
    """The ingest target does not exist on disk.

    Raised before any read; an operator error (bad path), never corruption —
    the store is left untouched.
    """

    code = "PATH_NOT_FOUND"


class PathNotReadableError(IngestionError):
    """The target exists but cannot be opened (permissions, dangling link).

    Distinct from :class:`PathNotFoundError` so the caller can report "fix
    permissions" instead of "fix path".
    """

    code = "PATH_NOT_READABLE"


class PathOutsideRootError(IngestionError):
    """The target resolves outside the fixed ingestion root.

    Containment check (symlink escape, ``..`` traversal) — fail closed: the
    path is never followed and nothing is read from it.
    """

    code = "PATH_OUTSIDE_ROOT"


class UnsupportedMediaTypeError(IngestionError):
    """The file's extension has no registered extractor.

    Not retriable: adding support is a language-registry change, not a
    retry. The invocation audit event still records the rejection.
    """

    code = "UNSUPPORTED_MEDIA_TYPE"


class FileTooLargeError(IngestionError):
    """The file exceeds the per-file byte cap.

    The cap is a deterministic memory bound, not a quota; the caller must
    split the input or raise the cap deliberately — retrying unchanged
    always fails the same way.
    """

    code = "FILE_TOO_LARGE"


class IngestionBudgetError(IngestionError):
    """An aggregate ingestion budget (files/bytes per run) is exhausted.

    The walk stops at the budget boundary; rows committed before the
    boundary stay committed and the run reports partial progress, so a
    later run resumes the remainder through the incremental pre-filter.
    """

    code = "INGESTION_BUDGET_EXCEEDED"


class ExtractorUnavailableError(NotImplementedError):
    """The SUB-87 extractor module has not landed and none was injected."""

    code = "EXTRACTOR_UNAVAILABLE"


class ResolverUnavailableError(NotImplementedError):
    """The SUB-88 resolver module has not landed and none was injected."""

    code = "RESOLVER_UNAVAILABLE"


class IngestionAutoReviewRejected(IngestionError):
    """Disk-mode: the post-commit auto-review rejected an ingested file.

    The offending file's rows are removed (the bounded cascade) before this
    is raised, so the store holds nothing the reviewer rejected.
    """

    code = "INGEST_AUTO_REVIEW_REJECTED"

    def __init__(
        self,
        message: str,
        *,
        reasons: tuple[str, ...] = (),
        audit_references: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.reasons = tuple(reasons)
        self.audit_references = dict(audit_references or {})


# ------------------------------------------------------------------ languages


def detect_language(relpath: str) -> str | None:
    """Map a root-relative path to its language, deterministically.

    The SUB-87 registry (``language_for_path``) wins when importable;
    otherwise the local table applies — basenames win over extensions
    (``Makefile``), extensions match case-insensitively. Unknown means
    ``None`` — never a guess.
    """
    if not isinstance(relpath, str) or not relpath:
        return None
    if _sibling_language_for_path is not None:
        detected = _sibling_language_for_path(relpath)
        if detected is not None:
            return detected
    basename = relpath.rsplit("/", 1)[-1]
    by_name = _LANGUAGE_BY_FILENAME.get(basename.lower())
    if by_name is not None:
        return by_name
    if "." not in basename:
        return None
    extension = basename.rsplit(".", 1)[-1].lower()
    return _LANGUAGE_BY_EXTENSION.get(extension)


def is_generated_hint(relpath: str, content: bytes) -> bool:
    """Deterministic generated-file heuristic (path parts + head markers)."""
    parts = set(relpath.split("/"))
    if parts & _GENERATED_PATH_PARTS:
        return True
    head = content[:512]
    return any(marker in head for marker in _GENERATED_MARKERS)


# -------------------------------------------------------------------- budget

#: The refs budget floor.  This was the whole of the old ``max_refs`` default:
#: one unresolved ref per file at the maximum walk of 65,536 files.
DEFAULT_MAX_REFS = 65536

#: Walked bytes that buy one unresolved ref.  Measured on the fair-share L2
#: corpus (1,000 files, 10.2 MB): 47,474 refs, i.e. one ref per ~215 B.  64 B
#: leaves 3.4x headroom over that density, so a legitimate corpus is admitted
#: while a pathological one (dense reference spam) is not.
REFS_BYTES_PER_REF = 64

#: Hard ceiling for a derived refs budget.  Above this the allowance stops
#: growing with the input, so no input can buy an unbounded number of rows:
#: the guard is bounded, not removed.  2 Mi refs is the largest value this
#: product has been exercised at (2,000,000 in the L2 ingest B run).
MAX_REFS_CEILING = 2_097_152


def refs_budget_for(total_bytes: int) -> int:
    """Fail-closed refs allowance for a walk of *total_bytes* input bytes.

    Below ~4 MiB the historical 65,536 floor applies unchanged; above it the
    allowance grows at one ref per :data:`REFS_BYTES_PER_REF` bytes and stops at
    :data:`MAX_REFS_CEILING`.  Callers that need an exact cap pass
    ``IngestionBudget(max_refs=N)`` instead.
    """
    return min(MAX_REFS_CEILING, max(DEFAULT_MAX_REFS, total_bytes // REFS_BYTES_PER_REF))


#: Walked bytes that buy one node.  Measured density across the corpora this
#: product has been run on: L1 100 files / 1.3 MB / 2,652 nodes (1 per 493 B),
#: L3 5,000 files / 193 MB / 140,819 nodes (1 per 1,372 B), and a django-scale
#: tree 910 files / 65,576 nodes.  128 B leaves >3x headroom over the densest
#: observed corpus while still failing a pathological input.
NODES_BYTES_PER_NODE = 128

#: Hard ceiling for a derived node budget: the allowance stops growing with the
#: input, so no input can buy an unbounded number of rows.  Bounded, not removed.
MAX_NODES_CEILING = 4_194_304


def nodes_budget_for(total_bytes: int) -> int:
    """Fail-closed node allowance for a walk of *total_bytes* input bytes.

    The historical 65,536 constant was the defect: a 910-file django tree needs
    65,576 nodes and was refused by 40.  Like the refs allowance, this one scales
    with what was actually walked and stops at a ceiling; an explicit
    ``IngestionBudget(max_nodes=N)`` still wins.
    """
    return min(MAX_NODES_CEILING, max(65536, total_bytes // NODES_BYTES_PER_NODE))


def edges_budget_for(total_bytes: int) -> int:
    """Fail-closed edge allowance: edges run ~2x nodes on every corpus measured."""
    return min(2 * MAX_NODES_CEILING, max(131072, 2 * nodes_budget_for(total_bytes)))


@dataclass(frozen=True)
class IngestionBudget:
    """Fail-closed caps for one ingestion invocation.

    ``max_files`` bounds the walk (contract range [1, 65536]); the others
    cap the totals written to the v3 tables — exceeding any of them fails
    the invocation typed with :class:`IngestionBudgetError`.

    ``max_refs`` additionally accepts ``0`` = derive the allowance from the
    bytes actually walked (:func:`refs_budget_for`).  That is the default: a
    fixed refs number for every input was the defect, because the refs a
    corpus parks scale with its size, not with a constant.
    """

    max_files: int = 65536
    max_nodes: int = 0
    max_edges: int = 0
    max_refs: int = 0
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES

    def __post_init__(self) -> None:
        if isinstance(self.max_files, bool) or not isinstance(self.max_files, int) or not 1 <= self.max_files <= 65536:
            raise ValueError(f"max_files must be an int in [1, 65536], got {self.max_files!r}")
        for name in ("max_nodes", "max_edges"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be an int >= 0 (0 = derive from the walk), got {value!r}")
        if isinstance(self.max_file_bytes, bool) or not isinstance(self.max_file_bytes, int) or self.max_file_bytes < 1:
            raise ValueError(f"max_file_bytes must be an int >= 1, got {self.max_file_bytes!r}")
        if isinstance(self.max_refs, bool) or not isinstance(self.max_refs, int) or self.max_refs < 0:
            raise ValueError(f"max_refs must be an int >= 0 (0 = derive from the walk), got {self.max_refs!r}")


# -------------------------------------------------------------------- report


@dataclass(frozen=True)
class FileReport:
    """One walk entry, in traversal order; failure entries carry the code."""

    relpath: str
    status: str  # "proposed" | "skipped" | "failed"
    language: str | None = None
    nodes: int = 0
    edges: int = 0
    refs: int = 0
    sha256: str | None = None
    size: int | None = None
    error_code: str | None = None

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {"relpath": self.relpath, "status": self.status}
        if self.language is not None:
            result["language"] = self.language
        if self.status == "proposed":
            result["nodes"] = self.nodes
            result["edges"] = self.edges
            result["refs"] = self.refs
        if self.sha256 is not None:
            result["sha256"] = self.sha256
        if self.size is not None:
            result["size"] = self.size
        if self.error_code is not None:
            result["error_code"] = self.error_code
        return result


@dataclass(frozen=True)
class IngestionReport:
    """The proposal-only summary of one ingestion invocation."""

    status: str  # "proposal" (typed failures raise instead)
    root: str
    input_path: str
    input_sha256: str
    extraction_version: int
    files: tuple[FileReport, ...]
    stats: Mapping[str, int]
    totals: Mapping[str, int]
    proposal: Mapping[str, int]
    primary_suggestions: tuple[Mapping[str, Any], ...]
    guards_hit: tuple[str, ...] = ()
    # B3 (SUB-173): a capped walk is never silent. ``truncated`` is the
    # explicit signal (the ``guards_hit`` entry alone was buried in a long
    # one-line summary and a 5k-file repo quietly got 1,024 files indexed).
    truncated: bool = False
    files_truncated: int = 0
    max_files: int = 65536
    resolution: Mapping[str, int] | None = None
    resolution_status: str = "skipped"  # "ok" | "skipped" | "unavailable"
    audit_event_id: str | None = None
    duration_ms: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "root": self.root,
            "input": {"path": self.input_path, "sha256": self.input_sha256},
            "extraction_version": self.extraction_version,
            "stats": dict(self.stats),
            "totals": dict(self.totals),
            "proposal": dict(self.proposal),
            "primary_suggestions": [dict(s) for s in self.primary_suggestions],
            "guards_hit": list(self.guards_hit),
            "truncated": self.truncated,
            "files_truncated": self.files_truncated,
            "max_files": self.max_files,
            "resolution": None if self.resolution is None else dict(self.resolution),
            "resolution_status": self.resolution_status,
            "audit_event_id": self.audit_event_id,
            "duration_ms": self.duration_ms,
            "files": [entry.to_dict() for entry in self.files],
        }


# ------------------------------------------------------- hardware integration


#: Serializes extraction calls whose thread-safety we cannot prove (custom
#: injected extractors, the document lane, and the Rust kernel bridge). The
#: default module extractor on the pure-Python walker builds a fresh parser
#: per call and runs unlocked.
_EXTRACT_SERIAL_LOCK = threading.Lock()


def _hardware_ingest_params(store: EventStore) -> tuple[int, int]:
    """``(extraction workers, commit batch)`` from the single HardwarePlan.

    Kill switches: ``KNOW_YOUR_CONTEXT_DISABLE_HW_AUTOSCALER`` → 1 worker
    (sequential, historical); ``KNOW_YOUR_CONTEXT_DISABLE_HW_TUNING`` →
    per-file commits (historical). A failed probe keeps the historical
    ``(1, 1)`` — ingestion never breaks on hardware detection.
    """
    try:
        from know_your_context.hardware.profile import hardware_plan
        from know_your_context.ops.switches import load_switches

        switches = load_switches()
        db_path = str(getattr(store, "db_path", ":memory:"))
        plan = hardware_plan(None if db_path == ":memory:" else db_path)
        workers = 1 if switches.hw_autoscaler_disabled() else max(1, plan.base_workers())
        batch = 1 if switches.hw_tuning_disabled() else max(1, int(plan.storage.profile.group_commit_batch))
        return (workers, batch)
    except Exception:  # noqa: BLE001 - fail-open to the historical recipe
        return (1, 1)


@dataclass(frozen=True)
class _WorkItem:
    """One file that needs content work (extraction); store decisions wait."""

    relpath: str
    real_path: Path
    size: int
    mtime: int
    language: str
    document_language: str | None
    extraction_version: int


@dataclass(frozen=True)
class _Analyzed:
    """Pure outcome of read + hash + extract for one file (no store access).

    The file's bytes are deliberately absent (SUB-186): Phase B needs them only
    for the sha256 and the generated-file head check, both computed while the
    bytes are in hand, so concluded analyses carry no content and a walk holds
    at most the in-flight window of file bytes instead of the whole corpus.
    """

    failure_code: str | None
    sha256: str | None
    extraction: Any | None
    generated_hint: bool = False


@dataclass
class _RunState:
    """Per-invocation accumulator shared by ``_run`` and its phase helpers.

    One bundle instead of a dozen parameters keeps the phase call sites
    short enough to stay on a single formatted line; the fields mirror the
    local variables the monolithic ``_run`` used to declare.
    """

    incremental: bool
    stats: dict[str, int]
    totals: dict[str, int]
    digest: Any
    guards: list[str]
    seen: set[str]
    introduced_tails: set[str]
    proposals_nodes: list[dict[str, Any]]
    proposals_edges: list[dict[str, Any]]
    reports: list[FileReport]
    #: Resolved refs allowance for this walk: the explicit ``max_refs`` or the
    #: allowance derived from the bytes actually selected.
    refs_cap: int = DEFAULT_MAX_REFS
    #: Resolved node/edge allowances, same rule: explicit value or derived from
    #: the walked bytes.  0 never survives resolution.
    nodes_cap: int = 65536
    edges_cap: int = 131072


def _new_run_state(incremental: bool) -> _RunState:
    """Fresh per-invocation state; mirrors the historical ``_run`` locals."""
    return _RunState(
        incremental=incremental,
        stats={"proposed": 0, "failed": 0, "skipped": 0, "deleted": 0, "scanned": 0},
        totals={"nodes": 0, "edges": 0, "refs_parked": 0},
        digest=hashlib.sha256(),
        guards=[],
        seen=set(),
        introduced_tails=set(),
        proposals_nodes=[],
        proposals_edges=[],
        reports=[],
    )


# ------------------------------------------------------- dependency loading


def _default_extractor() -> Any:
    """Import the SUB-87 extractor module; typed fallback when absent."""
    try:
        from know_your_context.ingest import extractor
    except ImportError as error:
        raise ExtractorUnavailableError(
            "know_your_context.ingest.extractor is not available (SUB-87 has not landed); "
            "inject an extractor implementing the documented protocol"
        ) from error
    return extractor


def _default_resolver() -> Any | None:
    """Import the SUB-88 resolver module; ``None`` when it has not landed."""
    try:
        from know_your_context.resolve import resolver
    except ImportError:
        return None
    return resolver


def _normalize_resolution(result: Any) -> dict[str, int]:
    """Normalize a resolver batch report (SUB-88 ``BatchReport`` or mapping)."""
    if isinstance(result, Mapping):
        return {
            "resolved": int(result["resolved"]),
            "failed": int(result["failed"]),
            "pending": int(result.get("pending", result.get("pending_remaining", 0))),
        }
    return {
        "resolved": int(result.resolved),
        "failed": int(result.failed),
        "pending": int(result.pending_remaining),
    }


def _field(item: Any, name: str, default: Any = None) -> Any:
    """Attribute-or-key access so both dataclass and mapping results work."""
    if isinstance(item, Mapping):
        return item.get(name, default)
    return getattr(item, name, default)


def _normalize_nodes(extraction: Any) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    for raw in extraction.nodes:
        nodes.append(
            {
                "node_id": str(_field(raw, "node_id")),
                "kind": str(_field(raw, "kind")),
                "name": str(_field(raw, "name")),
                "line": int(_field(raw, "line", _field(raw, "start_line"))),
                "col": _field(raw, "col", _field(raw, "start_col")),
            }
        )
    return nodes


def _normalize_edges(extraction: Any) -> list[dict[str, Any]]:
    edges: list[dict[str, Any]] = []
    for raw in extraction.edges:
        edges.append(
            {
                "source": str(_field(raw, "source")),
                "target": str(_field(raw, "target")),
                "kind": str(_field(raw, "kind")),
                "line": _field(raw, "line"),
                "col": _field(raw, "col"),
                "metadata": _field(raw, "metadata"),
            }
        )
    return edges


def _normalize_refs(extraction: Any) -> list[dict[str, Any]]:
    refs: list[dict[str, Any]] = []
    for raw in extraction.unresolved_refs:
        target_name = str(_field(raw, "target_name"))
        tail = _field(raw, "name_tail") or target_name.rsplit(".", 1)[-1]
        refs.append(
            {
                "source_node_id": str(_field(raw, "source_node_id")),
                "target_name": target_name,
                "name_tail": str(tail),
                "kind": str(_field(raw, "kind")),
            }
        )
    return refs


# ------------------------------------------------------------------ pipeline


class IngestionPipeline:
    """Directory/file ingestion into the schema-v3 tables, proposal-only."""

    def __init__(
        self,
        store: EventStore,
        *,
        extractor: Any | None = None,
        resolver: Any | None = None,
        budget: IngestionBudget | None = None,
        split_thresholds: SplitThresholds | None = None,
        actor: str = "operator",
        manual_gates: bool | None = None,
    ) -> None:
        self._store = store
        self._extractor = extractor
        self._resolver = resolver
        self._budget = budget if budget is not None else IngestionBudget()
        self._split_thresholds = split_thresholds
        self._actor = actor
        self._audit = AuditLog(store)
        # Disk-mode (docs/recovery/disk-mode-autoreview.md): rows commit
        # immediately and the post-commit auto-review below replaces any
        # human gate. ``manual_gates=True`` restores the legacy behavior.
        self._manual_gates = manual_gates if manual_gates is not None else manual_gates_enabled()
        # Resolved per walk in ``_run`` from the bytes actually selected.  The
        # defaults mirror the historical constants so a caller that never
        # resolves still gets fail-closed behaviour.
        self._resolved_nodes_cap: int = 65536
        self._resolved_edges_cap: int = 131072
        # Per-inventory intern maps; re-created at the start of every ``_run``
        # so a reused pipeline instance never serves stale pks.
        self._intern_cache = _InternCache()

    # ------------------------------------------------------------ public API

    def ingest_path(
        self,
        path: str | Path,
        *,
        incremental: bool = True,
        recursive: bool = True,
        resolve: bool = True,
    ) -> IngestionReport:
        """Ingest one file or directory tree; exactly one audit event."""
        started = time.monotonic()
        raw = str(path)
        invocation = Invocation.create(
            self._operation_name_for(raw),
            request_hash=hashlib.sha256(
                canonical_json(
                    {
                        "path": raw,
                        "incremental": incremental,
                        "recursive": recursive,
                        "max_files": self._budget.max_files,
                    }
                ).encode("utf-8")
            ).hexdigest(),
            actor=self._actor,
        )
        self._audit.begin(invocation)
        auto_review: Mapping[str, Any] | None = None
        try:
            report = self._run(raw, incremental=incremental, recursive=recursive, resolve=resolve, started=started)
            if not self._manual_gates:
                auto_review = self._auto_review(report, operation=invocation.operation)
        except (IngestionError, ExtractorUnavailableError) as error:
            outcome = failure_outcome(invocation, started, error=_typed(error))
            self._audit.complete(invocation.invocation_id, outcome)
            raise
        references = dict(self._audit_references(report))
        if auto_review is not None:
            references["auto_review"] = dict(auto_review)
        outcome = success_outcome(
            invocation,
            started,
            result_references=references,
            projection_outcome="skipped",
        )
        receipt = self._audit.complete(invocation.invocation_id, outcome)
        return replace(report, audit_event_id=receipt.audit_event_id, duration_ms=outcome.duration_ms)

    def resolve_pending(self) -> Mapping[str, int]:
        """Run the SUB-88 resolve pass in bounded batches; typed fallback.

        The resolver's ``limit`` default is ``None`` = the whole pending
        queue, which would materialise decisions + edge payloads + recorded
        rows for every ref at once (SUB-185: +119 MiB traced at 60k refs).
        The pass is oldest-first and commits each chunk before the next fetch,
        so chunked calls aggregate to the exact same report mapping and store
        rows as one unbounded call (pinned by
        ``test_resolve_chunked_output_is_batch_size_independent``).
        """
        resolver = self._resolver if self._resolver is not None else _default_resolver()
        if resolver is None:
            raise ResolverUnavailableError(
                "know_your_context.resolve.resolver is not available (SUB-88 has not landed); "
                "inject a resolver implementing the documented protocol"
            )
        if hasattr(resolver, "ReferenceResolver"):
            resolver = resolver.ReferenceResolver()
        total: dict[str, int] = {"resolved": 0, "failed": 0, "pending": 0}
        while True:
            batch = _normalize_resolution(resolver.resolve_pending(self._store, limit=RESOLVE_BATCH))
            total["resolved"] += batch["resolved"]
            total["failed"] += batch["failed"]
            total["pending"] = batch["pending"]
            if batch["resolved"] + batch["failed"] == 0:
                break
        return total

    # --------------------------------------------------------------- walking

    @staticmethod
    def _operation_name_for(raw: str) -> str:
        # The verb is fixed by the path kind; a missing path is still audited
        # (as a failure) under the directory verb.
        return "knowledge.ingest_file" if Path(raw).is_file() else "knowledge.ingest_directory"

    def _run(self, raw: str, *, incremental: bool, recursive: bool, resolve: bool, started: float) -> IngestionReport:
        root, rel_input, is_dir = self._resolve_root(raw)

        extractor = self._extractor if self._extractor is not None else _default_extractor()
        extraction_version = int(getattr(extractor, "EXTRACTION_VERSION", EXTRACTION_VERSION_FALLBACK))
        entries = self._walk(root, rel_input if not is_dir else None, recursive=recursive)

        state = _new_run_state(incremental)

        # Hardware integration (SUB-135): the canonical walk order holds for
        # every store read, digest token, report entry and write — only the
        # pure content work fans out; kill switches restore history.
        workers, commit_batch = _hardware_ingest_params(self._store)
        # Env override to force minimal hardware tuning (disable large mmap/cache) for RSS reduction
        if os.getenv("INGEST_DISABLE_HW_TUNING") == "1":
            workers, commit_batch = 1, 1
        serial_extraction = self._extraction_needs_serial(extractor)

        selected = entries[: self._budget.max_files]
        files_truncated = len(entries) - len(selected)
        if files_truncated > 0:
            state.guards.append("max_files")
        state.stats["scanned"] = len(selected)

        terminal, work = self._run_phase_a(selected, root, extraction_version=extraction_version, state=state)
        # A fixed cap was the defect: nodes, edges and refs a corpus carries all
        # scale with its size, not with a constant.  Resolve every allowance from
        # the bytes this walk selected (0 = derive); an explicit cap is honored
        # verbatim.  A 910-file django tree needs 65,576 nodes and was refused by
        # 40 under the old constant.
        walked = sum(item.size for item in work.values())
        if self._budget.max_refs == 0:
            state.refs_cap = refs_budget_for(walked)
        else:
            state.refs_cap = self._budget.max_refs
        state.nodes_cap = (
            nodes_budget_for(walked) if self._budget.max_nodes == 0 else self._budget.max_nodes
        )
        state.edges_cap = (
            edges_budget_for(walked) if self._budget.max_edges == 0 else self._budget.max_edges
        )
        self._resolved_nodes_cap = state.nodes_cap
        self._resolved_edges_cap = state.edges_cap
        # Fresh maps per inventory, the same way refs_cap is resolved per walk.
        self._intern_cache = _InternCache()
        analyzed = self._analyze_stream(work, extractor=extractor, workers=workers, serial=serial_extraction)
        self._run_phase_c(selected, terminal, work, analyzed, state=state, commit_batch=commit_batch)
        if is_dir:
            state.stats["deleted"] = self._delete_missing(state.seen, state.digest) if incremental else 0
        if resolve:
            self._retry_failed_refs(state)
        resolution, resolution_status = self._run_resolution(resolve)
        suggestions = self._primary_suggestions(rel_input, state.proposals_nodes, state.proposals_edges)
        return self._assemble_report(
            root=root,
            rel_input=rel_input,
            extraction_version=extraction_version,
            state=state,
            suggestions=suggestions,
            files_truncated=files_truncated,
            resolution=resolution,
            resolution_status=resolution_status,
            started=started,
        )

    def _resolve_root(self, raw: str) -> tuple[Path, str, bool]:
        """Resolve the input path to ``(root, rel_input, is_dir)``.

        Typed failures before any read: a missing path is an operator error
        (``PATH_NOT_FOUND``), an unresolvable/unreadable one is distinct so
        the caller can report "fix permissions" instead of "fix path".
        """
        candidate = Path(raw)
        if not candidate.exists():
            raise PathNotFoundError(f"input path {raw!r} does not exist")
        try:
            resolved_input = candidate.resolve(strict=True)
        except OSError as error:
            raise PathNotReadableError(f"input path {raw!r} cannot be resolved: {error}") from error
        try:
            is_dir = resolved_input.is_dir()
        except OSError as error:
            raise PathNotReadableError(f"input path {raw!r} is not readable: {error}") from error
        if is_dir:
            return resolved_input, ".", is_dir
        return resolved_input.parent, resolved_input.name, is_dir

    def _run_phase_a(
        self,
        selected: list[tuple[Path, str]],
        root: Path,
        *,
        extraction_version: int,
        state: _RunState,
    ) -> tuple[dict[int, tuple[FileReport, bytes]], dict[int, _WorkItem]]:
        """Phase A (canonical, cheap): path gates + tracked fast-path.

        Produces terminal reports (or content work items) in walk order;
        every selected relpath is marked seen here so the delete pass below
        never cascades a live file.
        """
        terminal: dict[int, tuple[FileReport, bytes]] = {}
        work: dict[int, _WorkItem] = {}
        for index, (abs_path, relpath) in enumerate(selected):
            state.seen.add(relpath)
            terminal_out, item = self._preflight(
                root, abs_path, relpath, extraction_version=extraction_version, incremental=state.incremental
            )
            if terminal_out is not None:
                report, token = terminal_out
                state.stats["failed" if report.status == "failed" else "skipped"] += 1
                terminal[index] = (report, token)
            else:
                assert item is not None
                work[index] = item
        return terminal, work

    def _run_phase_c(
        self,
        selected: list[tuple[Path, str]],
        terminal: dict[int, tuple[FileReport, bytes]],
        work: dict[int, _WorkItem],
        analyzed: Iterator[tuple[int, _Analyzed]],
        *,
        state: _RunState,
        commit_batch: int,
    ) -> None:
        """Phase C (canonical): digest tokens, budget gates, queued writes."""
        pending: list[Any] = []

        def _flush() -> None:
            if not pending:
                return
            with self._store.transaction() as conn:
                for write in pending:
                    write(conn)
            pending.clear()

        for index in range(len(selected)):
            if index in terminal:
                report, token = terminal[index]
                state.digest.update(token)
                state.reports.append(report)
                continue
            item = work[index]
            analyzed_index, outcome = next(analyzed)
            assert analyzed_index == index  # the stream follows canonical walk order
            state.reports.append(
                self._commit_analyzed(
                    item,
                    outcome,
                    incremental=state.incremental,
                    stats=state.stats,
                    totals=state.totals,
                    digest=state.digest,
                    introduced_tails=state.introduced_tails,
                    proposals_nodes=state.proposals_nodes,
                    proposals_edges=state.proposals_edges,
                    pending=pending,
                    flush=_flush,
                    flush_when=commit_batch,
                    refs_cap=state.refs_cap,
                )
            )
        _flush()

    def _retry_failed_refs(self, state: _RunState) -> None:
        """Move failed refs back to pending when a matching tail landed.

        A changed/landed file can now bind refs that previously failed
        (codegraph #1240); the resolve pass re-binds them. Deterministic:
        tails sorted, store queries ordered.

        W-A-fix: one ``failed_unresolved_refs()`` scan grouped by
        ``name_tail`` in Python instead of one ``name_tail = ?`` probe per
        introduced name. Schema v7 dropped ``idx_unresolved_failed_tail``, so
        each probe was a full scan of ``unresolved_refs`` — 2,434 scans on the
        L1 corpus, 0.46–0.59 s of the run4 ingest_wall_s regression
        (``scratch/w-a-fix/phase_timings.json``). The batched scan returns
        rows ``ORDER BY name_tail, ref_id``, so grouping preserves the exact
        per-tail ``ref_id`` retry order of the probes.
        """
        if not state.introduced_tails:
            return
        by_tail: dict[str, list[int]] = {}
        for failed_ref in self._store.failed_unresolved_refs():
            by_tail.setdefault(failed_ref.name_tail, []).append(failed_ref.ref_id)
        # One transaction for the whole sweep.  The per-ref ``retry_failed_ref``
        # loop committed once per ref; on a repo-scale tree that is thousands of
        # commits for one logical step and made ingest scale with corpus size.
        batch: list[int] = []
        for tail in sorted(state.introduced_tails):
            batch.extend(by_tail.get(tail, ()))
        if batch:
            self._store.retry_failed_refs(batch)

    def _run_resolution(self, resolve: bool) -> tuple[Mapping[str, int] | None, str]:
        """Run the SUB-88 resolve pass; ``unavailable`` instead of a crash."""
        if not resolve:
            return None, "skipped"
        try:
            return self.resolve_pending(), "ok"
        except ResolverUnavailableError:
            return None, "unavailable"

    def _assemble_report(
        self,
        *,
        root: Path,
        rel_input: str,
        extraction_version: int,
        state: _RunState,
        suggestions: tuple[Mapping[str, Any], ...],
        files_truncated: int,
        resolution: Mapping[str, int] | None,
        resolution_status: str,
        started: float,
    ) -> IngestionReport:
        """Build the proposal summary (exactly one report per invocation)."""
        return IngestionReport(
            status="proposal",
            root=str(root),
            input_path=rel_input,
            input_sha256=state.digest.hexdigest(),
            extraction_version=extraction_version,
            files=tuple(state.reports),
            stats=state.stats,
            totals=state.totals,
            proposal={
                "nodes": state.totals["nodes"],
                "edges": state.totals["edges"],
                "refs_parked": state.totals["refs_parked"],
            },
            primary_suggestions=suggestions,
            guards_hit=tuple(state.guards),
            truncated=files_truncated > 0,
            files_truncated=files_truncated,
            max_files=self._budget.max_files,
            resolution=resolution,
            resolution_status=resolution_status,
            duration_ms=int((time.monotonic() - started) * 1000),
        )

    def _walk(self, root: Path, single: str | None, *, recursive: bool) -> list[tuple[Path, str]]:
        """Canonical-order (absolute path, relpath) pairs, bytewise by relpath.

        The store's own database file (and its WAL/SHM sidecars) is never
        part of the corpus — ingesting the state file into itself would be a
        feedback loop, so it is excluded from the walk outright.
        """
        if self._store.db_path == ":memory:":
            store_paths: set[str] = set()
        else:
            real_db = os.path.realpath(self._store.db_path)
            store_paths = {real_db, real_db + "-wal", real_db + "-shm"}
        if single is not None:
            return [(root / single, single)]
        found: list[tuple[Path, str]] = []
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIR_NAMES)
            if not recursive and Path(dirpath) != root:
                dirnames[:] = []
                continue
            for name in sorted(filenames):
                abs_path = Path(dirpath) / name
                if os.path.realpath(abs_path) in store_paths:
                    continue
                relpath = abs_path.relative_to(root).as_posix()
                found.append((abs_path, relpath))
        found.sort(key=lambda pair: pair[1].encode("utf-8"))
        return found

    # ------------------------------------------------------------- per file

    def _preflight(
        self,
        root: Path,
        abs_path: Path,
        relpath: str,
        *,
        extraction_version: int,
        incremental: bool,
    ) -> tuple[tuple[FileReport, bytes] | None, _WorkItem | None]:
        """Phase A: cheap canonical gates before any content work.

        Returns ``(terminal, None)`` — a finished FileReport plus its digest
        token — or ``(None, work item)`` for a file that needs extraction.
        The tracked fast-path (store read) lives here so unchanged files
        never reach the content phase at all.
        """
        try:
            real = abs_path.resolve(strict=True)
            if not real.is_relative_to(root):
                raise PathOutsideRootError(f"{relpath!r} resolves outside the ingestion root")
        except PathOutsideRootError:
            return (
                FileReport(relpath=relpath, status="failed", error_code="PATH_OUTSIDE_ROOT"),
                f"{relpath}\0ERROR:PATH_OUTSIDE_ROOT\n".encode(),
            ), None
        except OSError:
            return (
                FileReport(relpath=relpath, status="failed", error_code="PATH_NOT_READABLE"),
                f"{relpath}\0ERROR:PATH_NOT_READABLE\n".encode(),
            ), None

        stat = real.stat()
        size = int(stat.st_size)
        mtime = int(stat.st_mtime)
        if size > self._budget.max_file_bytes:
            return (
                FileReport(relpath=relpath, status="failed", size=size, error_code="FILE_TOO_LARGE"),
                f"{relpath}\0ERROR:FILE_TOO_LARGE\n".encode(),
            ), None
        language = detect_language(relpath)
        if language is None:
            return (
                FileReport(relpath=relpath, status="failed", size=size, error_code="UNSUPPORTED_MEDIA_TYPE"),
                f"{relpath}\0ERROR:UNSUPPORTED_MEDIA_TYPE\n".encode(),
            ), None

        # W3 (SUB-90): document formats are bytes-based (a PDF never decodes
        # as UTF-8) and route to the document extractor; they version against
        # DOCUMENT_EXTRACTION_VERSION, not the code extractor's counter.
        document_language = language if language in _DOCUMENT_LANGUAGES else None
        effective_version = extraction_version
        if document_language is not None and _document_extractor is not None:
            effective_version = int(getattr(_document_extractor, "DOCUMENT_EXTRACTION_VERSION", extraction_version))

        tracked = self._store.get_file(relpath) if incremental else None
        if (
            tracked is not None
            and tracked.size == size
            and tracked.mtime == mtime
            and tracked.extraction_version == effective_version
        ):
            return (
                FileReport(relpath=relpath, status="skipped", language=language, sha256=tracked.sha256, size=size),
                f"{relpath}\0{tracked.sha256}\n".encode(),
            ), None
        return None, _WorkItem(relpath, real, size, mtime, language, document_language, effective_version)

    def _extraction_needs_serial(self, extractor: Any) -> bool:
        """Conservative thread-safety: only the default module extractor on the
        pure-Python walker (fresh parser per call) runs unlocked; a custom
        extractor or the Rust kernel bridge serializes through a lock."""
        try:
            from know_your_context.ingest import extractor as default_module

            if extractor is not default_module:
                return True
            from know_your_context.ingest import kernel_bridge

            return bool(kernel_bridge.kernel_available())
        except Exception:  # noqa: BLE001 - unknown means serial (safe)
            return True

    def _analyze_stream(
        self,
        work: dict[int, _WorkItem],
        *,
        extractor: Any,
        workers: int,
        serial: bool,
    ) -> Iterator[tuple[int, _Analyzed]]:
        """Phase B as a bounded stream: ``(index, _Analyzed)`` in canonical order.

        Only one window of ``workers * 4`` files is in flight at a time and each
        outcome is handed to the caller (which commits it) before the next one is
        produced, so content and extraction results are released per file rather
        than accumulating for the whole walk (SUB-186). With ``workers == 1``
        (kill switch, tiny walk, or probe failure) this is the historical inline
        path, evaluated lazily.
        """
        if not work:
            return
        indexes = list(work)  # dicts preserve insertion (canonical walk) order
        if workers <= 1 or len(indexes) <= 1:
            for index in indexes:
                yield index, self._analyze_one(work[index], extractor=extractor, serial=serial)
            return
        window = workers * 4  # bounded in-flight content: 4 files per worker
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="kys-ingest") as pool:
            for start in range(0, len(indexes), window):
                chunk = indexes[start : start + window]
                outcomes = pool.map(lambda i: self._analyze_one(work[i], extractor=extractor, serial=serial), chunk)
                for index, outcome in zip(chunk, outcomes, strict=True):
                    yield index, outcome

    def _analyze_one(self, item: _WorkItem, *, extractor: Any, serial: bool) -> _Analyzed:
        """Pure content work for one file; never touches the store."""
        relpath = item.relpath
        try:
            content = item.real_path.read_bytes()
        except OSError:
            return _Analyzed("PATH_NOT_READABLE", None, None)
        sha256 = hashlib.sha256(content).hexdigest()
        # Head-marker check while the bytes are in hand: the outcome must not
        # carry content past this frame (SUB-186).
        generated = is_generated_hint(relpath, content)

        if item.document_language is not None and _document_extractor is not None:
            # W3 (SUB-90) document lane: raw bytes in, ExtractionResult-shaped
            # result out (file root + document/section/page/paragraph nodes).
            try:
                with _EXTRACT_SERIAL_LOCK:
                    extraction = _document_extractor.extract_document(relpath, content, language=item.document_language)
            except Exception as error:  # noqa: BLE001 - per-file failure never aborts the walk
                code = getattr(error, "code", None)
                return _Analyzed(code if isinstance(code, str) else "EXTRACTION_FAILED", sha256, None, generated)
            return _Analyzed(None, sha256, extraction, generated)

        try:
            source = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            return _Analyzed("DECODE_ERROR", sha256, None, generated)
        del content  # the decoded text is the only remaining view of the bytes
        try:
            if serial:
                with _EXTRACT_SERIAL_LOCK:
                    extraction = extractor.extract_source(relpath, source, language=None, generated_hint=False)
            else:
                extraction = extractor.extract_source(relpath, source, language=None, generated_hint=False)
        except Exception as error:  # noqa: BLE001 - per-file failure never aborts the walk
            code = getattr(error, "code", None)
            return _Analyzed(code if isinstance(code, str) else "EXTRACTION_FAILED", sha256, None, generated)
        return _Analyzed(None, sha256, extraction, generated)

    def _commit_analyzed(
        self,
        item: _WorkItem,
        outcome: _Analyzed,
        *,
        incremental: bool,
        stats: dict[str, int],
        totals: dict[str, int],
        digest: Any,
        introduced_tails: set[str] | None,
        proposals_nodes: list[dict[str, Any]],
        proposals_edges: list[dict[str, Any]],
        pending: list[Any],
        flush: Any,
        flush_when: int,
        refs_cap: int,
    ) -> FileReport:
        """Phase C: digest token, budget gate and queued store write (canonical).

        Writes queue as closures and flush in ``flush_when``-file batches
        (disk profile) inside ONE transaction; ``flush_when == 1`` is the
        historical per-file transaction. A budget stop flushes every
        completed file BEFORE raising, preserving "rows before the boundary
        stay committed" exactly.  ``refs_cap`` is the resolved refs allowance.
        """
        relpath = item.relpath
        if outcome.failure_code == "PATH_NOT_READABLE":
            # The file never yielded content — the historical error token.
            digest.update(f"{relpath}\0ERROR:PATH_NOT_READABLE\n".encode())
            stats["failed"] += 1
            return FileReport(
                relpath=relpath, status="failed", language=item.language, size=item.size, error_code="PATH_NOT_READABLE"
            )
        assert outcome.sha256 is not None  # every other analyzed file was read
        digest.update(f"{relpath}\0{outcome.sha256}\n".encode())
        if outcome.failure_code is not None:
            stats["failed"] += 1
            return FileReport(
                relpath=relpath,
                status="failed",
                language=item.language,
                size=item.size,
                error_code=outcome.failure_code,
            )

        extraction = outcome.extraction
        tracked = self._store.get_file(relpath) if incremental else None
        if (
            tracked is not None
            and tracked.sha256 == outcome.sha256
            and tracked.extraction_version == item.extraction_version
        ):
            # Pre-filter suspect confirmed unchanged: resync the stat fields.
            self._store.upsert_file(
                path=relpath,
                sha256=outcome.sha256,
                size=item.size,
                mtime=item.mtime,
                language=item.language,
                generated_hint=tracked.generated_hint,
                extraction_version=item.extraction_version,
            )
            stats["skipped"] += 1
            return FileReport(
                relpath=relpath, status="skipped", language=item.language, sha256=outcome.sha256, size=item.size
            )

        nodes_all = _normalize_nodes(extraction)
        edges = _normalize_edges(extraction)
        refs = _normalize_refs(extraction)
        # The SUB-87 extractor emits the file node itself; the ToyExtractor
        # protocol does not. Partition so the file node is counted exactly
        # once and never pollutes the symbol lookup surface.
        file_id = file_node_id(relpath)
        nodes = [node for node in nodes_all if node["node_id"] != file_id]
        try:
            self._check_budget(totals, nodes=len(nodes) + 1, edges=len(edges), refs=len(refs), refs_cap=refs_cap)
        except IngestionBudgetError:
            flush()  # every completed file before the boundary stays committed
            raise

        generated = bool(getattr(extraction, "generated_hint", False)) or outcome.generated_hint
        write_language = str(getattr(extraction, "language", item.language))
        write_version = int(getattr(extraction, "extraction_version", item.extraction_version))
        write_sha = outcome.sha256

        def _write(conn: sqlite3.Connection) -> None:
            if tracked is not None:
                self._cascade_file(conn, relpath)
            self._write_batch(
                conn,
                relpath=relpath,
                nodes=nodes,
                edges=edges,
                refs=refs,
                sha256=write_sha,
                size=item.size,
                mtime=item.mtime,
                language=write_language,
                generated=generated,
                extraction_version=write_version,
            )

        pending.append(_write)
        if len(pending) >= flush_when:
            flush()
        stats["proposed"] += 1
        totals["nodes"] += len(nodes) + 1
        totals["edges"] += len(edges)
        totals["refs_parked"] += len(refs)
        if introduced_tails is not None:
            introduced_tails.update(node["name"] for node in nodes)
        self._collect_proposal_nodes(relpath, file_id, nodes, edges, proposals_nodes, proposals_edges)
        return FileReport(
            relpath=relpath,
            status="proposed",
            language=item.language,
            nodes=len(nodes) + 1,
            edges=len(edges),
            refs=len(refs),
            sha256=outcome.sha256,
            size=item.size,
        )

    def _check_budget(
        self, totals: Mapping[str, int], *, nodes: int, edges: int, refs: int, refs_cap: int
    ) -> None:
        candidates = (
            ("nodes", totals["nodes"] + nodes, self._resolved_nodes_cap),
            ("edges", totals["edges"] + edges, self._resolved_edges_cap),
            ("refs", totals["refs_parked"] + refs, refs_cap),
        )
        for name, projected, cap in candidates:
            if projected > cap:
                raise IngestionBudgetError(
                    f"INGESTION_BUDGET_EXCEEDED: {name} budget exceeded: {projected} > {cap} (fail-closed)"
                )

    # --------------------------------------------------------------- storage
    #
    # The batch below mirrors the exact statements of the store v3 helpers
    # (``upsert_file`` / ``upsert_symbol`` / ``add_graph_edges`` /
    # ``insert_unresolved_ref``) inside ONE transaction: each helper opens its
    # own transaction, which cannot nest, and a file batch must be atomic —
    # the ``files`` row is written last as the commit marker so a crash
    # mid-batch is re-ingested on the next run.

    @staticmethod
    def _write_symbol_rows(
        conn: sqlite3.Connection,
        *,
        relpath: str,
        nodes: list[dict[str, Any]],
        node_map: dict[str, int],
        kind_map: dict[str, int],
        path_map: dict[str, int],
    ) -> None:
        """The symbols batch (v8: interns path/kind, no stored name_tail).

        Uses the batch-interned maps from :func:`_intern_batch` — one bulk
        lookup per file instead of one SELECT+INSERT per symbol (measured
        ~2 s of the L1 ingest wall).
        """
        path_id = path_map[relpath]
        for node in nodes:
            kind = str(node["kind"])
            node_pk = node_map[node["node_id"]]
            col = node["col"]
            conn.execute(
                "INSERT INTO symbols (node_pk, name, kind_id, path_id, line, col) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (node_pk) DO UPDATE SET "
                "name = excluded.name, kind_id = excluded.kind_id, path_id = excluded.path_id, "
                "line = excluded.line, col = excluded.col",
                (
                    node_pk,
                    node["name"],
                    kind_map[kind],
                    path_id,
                    node["line"],
                    -1 if col is None else int(col),
                ),
            )

    def _write_batch(
        self,
        conn: sqlite3.Connection,
        *,
        relpath: str,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        refs: list[dict[str, Any]],
        sha256: str,
        size: int,
        mtime: int,
        language: str,
        generated: bool,
        extraction_version: int,
    ) -> None:
        # Batch-intern every distinct node_id/kind/path in this file batch
        # before any row is written: the per-row SELECT-then-INSERT pattern
        # cost ~2 s on the L1 corpus (2 607 symbols + 2 750 edges → ~10 000
        # interning calls); the batch map build is ~270× faster (measured:
        # 2.3 s → 0.008 s).
        node_ids, kinds, paths = _batch_intern_keys(relpath, nodes, edges, refs)
        node_map, kind_map, path_map = _intern_batch(
            conn, node_ids=node_ids, kinds=kinds, paths=paths, cached=self._intern_cache
        )

        self._write_symbol_rows(
            conn,
            relpath=relpath,
            nodes=nodes,
            node_map=node_map,
            kind_map=kind_map,
            path_map=path_map,
        )
        # Schema v8 + W-D: dedup via the store's set-based temp-table probe
        # (the unique ``idx_graph_edges_identity`` was dropped in the index
        # diet; the per-row WHERE NOT EXISTS probe cost +28.9% ingest wall on
        # L1 — one INSERT ... SELECT per batch instead).
        EventStore._insert_edges_batch(conn, _edge_rows(edges, node_map, kind_map))
        # Schema v9: the provenance marker is interned once per batch (every
        # ref of one file shares it) and the retry tail is no longer stored.
        first_seen_id = _intern_first_seen(conn, f"ingest:{sha256[:16]}")
        for ref in refs:
            source_node_pk = node_map[ref["source_node_id"]]
            kind_id = kind_map[ref["kind"]]
            conn.execute(
                "INSERT INTO unresolved_refs (source_node_pk, target_name, kind_id, status, "
                "first_seen_id, attempts) VALUES (?, ?, ?, 'pending', ?, 0)",
                (source_node_pk, ref["target_name"], kind_id, first_seen_id),
            )
        conn.execute(
            "INSERT INTO files (path, sha256, size, mtime, language, generated_hint, extraction_version) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (path) DO UPDATE SET "
            "sha256 = excluded.sha256, size = excluded.size, mtime = excluded.mtime, "
            "language = excluded.language, generated_hint = excluded.generated_hint, "
            "extraction_version = excluded.extraction_version",
            (relpath, sha256, size, mtime, language, int(generated), extraction_version),
        )

    def _cascade_file(self, conn: sqlite3.Connection, relpath: str) -> None:
        """Bounded cascade: a file's nodes, their edges, and their refs.

        Edges from surviving nodes pointing INTO the deleted set resurrect as
        ``pending`` unresolved refs (never ``contains`` — hierarchy is not a
        reference), so the next resolve pass re-binds them.
        """
        file_id = file_node_id(relpath)
        symbol_rows = conn.execute(
            "SELECT n.node_id, s.name FROM symbols s "
            "JOIN nodes n ON s.node_pk = n.node_pk "
            "JOIN paths p ON s.path_id = p.path_id WHERE p.path = ? ORDER BY n.node_id",
            (relpath,),
        ).fetchall()
        old_nodes = [file_id] + [str(row["node_id"]) for row in symbol_rows]
        names = {str(row["node_id"]): str(row["name"]) for row in symbol_rows}
        names[file_id] = relpath
        # Intern all old nodes to get their pks
        old_pks = []
        for nid in old_nodes:
            row = conn.execute("SELECT node_pk FROM nodes WHERE node_id = ?", (nid,)).fetchone()
            if row is not None:
                old_pks.append(int(row["node_pk"]))
        if not old_pks:
            return
        placeholders = ", ".join("?" for _ in old_pks)
        incoming = conn.execute(
            f"SELECT ns.node_id AS source, nt.node_id AS target, k.kind FROM graph_edges e "
            f"JOIN nodes ns ON e.source_pk = ns.node_pk "
            f"JOIN nodes nt ON e.target_pk = nt.node_pk "
            f"JOIN kinds k ON e.kind_id = k.kind_id "
            f"WHERE e.target_pk IN ({placeholders}) "
            "ORDER BY k.kind, ns.node_id, IFNULL(e.line, -1), IFNULL(e.col, -1), e.edge_id",
            tuple(old_pks),
        ).fetchall()
        old_set = set(old_nodes)
        # Schema v9: one interned marker per cascade (shared by every ref it
        # resurrects); the retry tail is derived on read, never stored.
        resurrect_seen_id = _intern_first_seen(conn, f"resurrect:{relpath}")
        for row in incoming:
            source, target, kind = str(row["source"]), str(row["target"]), str(row["kind"])
            if kind == _HIERARCHY_KIND or source in old_set:
                continue
            source_pk = _intern_node(conn, source)
            kind_id = _intern_kind(conn, kind)
            conn.execute(
                "INSERT INTO unresolved_refs (source_node_pk, target_name, kind_id, status, "
                "first_seen_id, attempts) VALUES (?, ?, ?, 'pending', ?, 0)",
                (source_pk, names[target], kind_id, resurrect_seen_id),
            )
        conn.execute(
            f"DELETE FROM graph_edges WHERE source_pk IN ({placeholders}) OR target_pk IN ({placeholders})",  # nosec B608 -- generated placeholders; values bound
            tuple(old_pks) + tuple(old_pks),
        )
        conn.execute(
            f"DELETE FROM unresolved_refs WHERE source_node_pk IN ({placeholders})",  # nosec B608 -- generated placeholders; values bound
            tuple(old_pks),
        )
        conn.execute("DELETE FROM symbols WHERE path_id = (SELECT path_id FROM paths WHERE path = ?)", (relpath,))

    def _delete_missing(self, seen: set[str], digest: Any) -> int:
        """Cascade tracked files that vanished from the walk (incremental)."""
        tracked = {row.path for row in self._store.list_files()}
        deleted = 0
        for relpath in sorted(tracked - seen):
            with self._store.transaction() as conn:
                self._cascade_file(conn, relpath)
                conn.execute("DELETE FROM files WHERE path = ?", (relpath,))
            digest.update(f"{relpath}\0DELETED\n".encode())
            deleted += 1
        return deleted

    # ----------------------------------------------------------- auto-review

    def _auto_review(self, report: IngestionReport, *, operation: str) -> Mapping[str, Any]:
        """Post-commit review of what the run wrote (round-trip + badness).

        Round-trip: every ``proposed`` file must read back with the same
        sha256. Badness: the v3 tables store structure, not raw content, so
        the scan covers exactly what is stored — the path and the symbol
        names (the document lane derives node names from headings). A reject
        removes the offending files' rows (the bounded cascade) before the
        typed error, so the store never holds what the reviewer rejected.
        Returns the verdict references for the invocation's final audit.
        """
        reasons: list[str] = []
        offenders: set[str] = set()
        for entry in report.files:
            if entry.status != "proposed":
                continue
            tracked = self._store.get_file(entry.relpath)
            if tracked is None or tracked.sha256 != entry.sha256:
                reasons.append(f"roundtrip:file-mismatch:{entry.relpath}")
                offenders.add(entry.relpath)
                continue
            file_reasons = set(scan_text(entry.relpath))
            with self._store.read() as conn:
                rows = conn.execute(
                    "SELECT s.name FROM symbols s "
                    "JOIN nodes n ON s.node_pk = n.node_pk "
                    "JOIN paths p ON s.path_id = p.path_id "
                    "WHERE p.path = ? ORDER BY n.node_id",
                    (entry.relpath,),
                ).fetchall()
            for row in rows:
                file_reasons.update(scan_text(str(row["name"])))
            if file_reasons:
                offenders.add(entry.relpath)
                reasons.extend(f"{entry.relpath}:{reason}" for reason in sorted(file_reasons))
        verdict = AutoReviewVerdict(
            operation=operation,
            target=report.input_path,
            verdict="pass" if not reasons else "reject",
            reasons=tuple(sorted(set(reasons))),
            roundtrip_ok=not any(reason.startswith("roundtrip:") for reason in reasons),
        )
        if verdict.verdict == "pass":
            return verdict.as_references()
        for relpath in sorted(offenders):
            self._undo_file(relpath)
        raise IngestionAutoReviewRejected(
            f"auto-review rejected {operation} of {report.input_path!r}: {', '.join(verdict.reasons)}",
            reasons=verdict.reasons,
            audit_references={"auto_review": verdict.as_references()},
        )

    def _undo_file(self, relpath: str) -> None:
        """Remove one file's rows (the bounded cascade plus the commit marker)."""
        with self._store.transaction() as conn:
            self._cascade_file(conn, relpath)
            conn.execute("DELETE FROM files WHERE path = ?", (relpath,))

    # ---------------------------------------------------- proposal summary

    def _collect_proposal_nodes(
        self,
        relpath: str,
        file_id: str,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        out_nodes: list[dict[str, Any]],
        out_edges: list[dict[str, Any]],
    ) -> None:
        try:
            out_nodes.append({"node_id": file_id, "kind": "file", "name": Path(relpath).name, "path": relpath})
        except GraphModelError, ValueError:
            return
        known = {file_id}
        for node in nodes:
            line = int(node["line"])
            raw_col = node["col"]
            col: int | None = None if raw_col is None else int(raw_col)
            # The extractor mints the id; the id carries a :col suffix only
            # when the allocator disambiguated a collision. Reconstruct the
            # matching (line, col) pair so GraphNode's identity check passes.
            try:
                if str(node["node_id"]) == make_node_id(path=relpath, kind=node["kind"], name=node["name"], line=line):
                    col = None
                elif col is not None and str(node["node_id"]) != make_node_id(
                    path=relpath, kind=node["kind"], name=node["name"], line=line, col=col
                ):
                    continue
                graph_node = GraphNode(
                    node_id=str(node["node_id"]),
                    kind=str(node["kind"]),
                    name=str(node["name"]),
                    path=relpath,
                    line=line,
                    col=col,
                )
            except GraphModelError, ValueError, KeyError:
                continue
            out_nodes.append({
                "node_id": graph_node.node_id,
                "kind": graph_node.kind,
                "name": graph_node.name,
                "path": graph_node.path,
                "line": graph_node.line,
                "col": graph_node.col,
            })
            known.add(graph_node.node_id)
        for edge in edges:
            if str(edge["kind"]) != _HIERARCHY_KIND:
                continue
            source, target = str(edge["source"]), str(edge["target"])
            if source not in known or target not in known:
                continue
            try:
                out_edges.append({"source": source, "target": target, "kind": _HIERARCHY_KIND})
            except GraphModelError, ValueError:
                continue

    def _primary_suggestions(
        self,
        rel_input: str,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
    ) -> tuple[Mapping[str, Any], ...]:
        """Primary-split suggestions over the ingested batch (proposal-only)."""
        from know_your_context.domain import PrimaryDomain

        root_id = make_node_id(path=rel_input, kind="primary", name="ingest-root")
        graph = UniversalGraph()
        try:
            graph.add_node(
                GraphNode(
                    node_id=root_id,
                    kind="primary",
                    name="ingest-root",
                    path=rel_input,
                    domain=PrimaryDomain.P1,
                    purpose="ingestion proposal root",
                )
            )
        except GraphModelError, ValueError:
            return ()
        for node in nodes:
            try:
                graph.add_node(GraphNode(**node))
            except GraphModelError:
                continue
        for edge in edges:
            try:
                graph.add_edge(GraphEdge(**edge))
            except GraphModelError:
                continue
        file_ids = sorted(
            n["node_id"]
            for n in nodes
            if n["kind"] == "file" and graph.contains_parent(n["node_id"]) is None
        )
        for fid in file_ids:
            try:
                graph.add_edge(GraphEdge(source=root_id, target=fid, kind="contains"))
            except GraphModelError:
                continue
        try:
            proposals = propose_primary_splits(graph, root_id, self._split_thresholds)
        except GraphModelError:
            return ()
        return tuple(
            {
                "root_id": proposal.root_id,
                "suggested_name": proposal.suggested_name,
                "domain": None if proposal.domain is None else str(proposal.domain),
                "member_count": len(proposal.member_node_ids),
                "reasons": list(proposal.reasons),
                "metrics": [[name, value] for name, value in proposal.metrics],
            }
            for proposal in proposals
        )

    # ------------------------------------------------------------------ audit

    @staticmethod
    def _audit_references(report: IngestionReport) -> Mapping[str, Any]:
        return {
            "input_path": report.input_path,
            "input_sha256": report.input_sha256,
            "extraction_version": report.extraction_version,
            "proposed": report.stats["proposed"],
            "failed": report.stats["failed"],
            "skipped": report.stats["skipped"],
            "deleted": report.stats["deleted"],
            "nodes": report.totals["nodes"],
            "edges": report.totals["edges"],
            "refs_parked": report.totals["refs_parked"],
            "resolution_status": report.resolution_status,
        }


def _typed(error: BaseException) -> BaseException:
    return error


# ------------------------------------------------------------- determinism


def _ingestion_rows(
    conn: sqlite3.Connection,
) -> tuple[list[sqlite3.Row], list[sqlite3.Row], list[sqlite3.Row], list[sqlite3.Row]]:
    """``(files, symbols, graph_edges, unresolved_refs)`` in canonical order.

    One place that knows the v8 join shape back to the public columns;
    :func:`canonical_ingestion_dump` only assembles the document.
    """
    files = conn.execute(
        "SELECT path, sha256, size, mtime, language, generated_hint, extraction_version FROM files ORDER BY path"
    ).fetchall()
    symbols = conn.execute(
        "SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col "
        "FROM symbols s "
        "JOIN nodes n ON s.node_pk = n.node_pk "
        "JOIN kinds k ON s.kind_id = k.kind_id "
        "JOIN paths p ON s.path_id = p.path_id "
        "ORDER BY n.node_id"
    ).fetchall()
    edges = conn.execute(
        "SELECT e.edge_id, ns.node_id AS source, nt.node_id AS target, k.kind, "
        "e.line, e.col, e.metadata, e.provenance "
        "FROM graph_edges e "
        "JOIN nodes ns ON e.source_pk = ns.node_pk "
        "JOIN nodes nt ON e.target_pk = nt.node_pk "
        "JOIN kinds k ON e.kind_id = k.kind_id "
        "ORDER BY e.edge_id"
    ).fetchall()
    refs = conn.execute(
        f"{UNRESOLVED_REF_SELECT} ORDER BY r.ref_id"  # nosec B608 -- module-owned projection
    ).fetchall()
    return files, symbols, edges, refs


def canonical_ingestion_dump(store: EventStore, *, include_ids: bool = True) -> str:
    """A byte-stable dump of the v3 ingestion tables.

    Every persisted column is a pure function of the input bytes and the
    extraction version — including ``unresolved_refs.first_seen``, which the
    pipeline stamps with deterministic provenance markers
    (``ingest:<sha256[:16]>`` / ``resurrect:<relpath>``) rather than a wall
    clock, so two ingestions of identical bytes are byte-identical.

    ``include_ids=False`` drops the AUTOINCREMENT rowids (``edge_id`` /
    ``ref_id``): an incremental run that deletes and re-writes a file
    legitimately re-numbers those rows, so convergence comparisons between
    an incremental history and a fresh ingest use the logical form.
    """
    with store.read() as conn:
        files, symbols, edges, refs = _ingestion_rows(conn)

    def _rows(rows: Any, drop: tuple[str, ...]) -> list[dict[str, Any]]:
        return [{k: v for k, v in dict(row).items() if k not in drop} for row in rows]

    edge_rows = _rows(edges, () if include_ids else ("edge_id",))
    ref_rows = _rows(refs, () if include_ids else ("ref_id",))
    if not include_ids:
        # Logical form: order by content, not insertion history.
        edge_rows.sort(key=lambda r: (r["source"], r["target"], r["kind"], r["line"] or -1, r["col"] or -1))
        ref_rows.sort(key=lambda r: (r["source_node_id"], r["target_name"], r["kind"], r["status"]))
    return canonical_json(
        {
            "files": [dict(row) for row in files],
            "symbols": [dict(row) for row in symbols],
            "graph_edges": edge_rows,
            "unresolved_refs": ref_rows,
        }
    )
