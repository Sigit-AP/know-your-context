"""Immutable SQLite event store, revision history and watermarks.

Task 2 of ``docs/superpowers/plans/2026-10-24-superpower-knowledge-soul.md``;
spec section 7 and ADR 0002.

The store is the single source of truth. It is deliberately small and
unforgiving:

* Every write runs inside one ``BEGIN IMMEDIATE`` transaction, so a single
  writer is serialized while WAL lets many readers proceed concurrently.
* ``event_log`` is append-only and carries a SHA-256 chain over every event
  (``prev_event_hash`` -> ``event_hash``); ``verify_chain`` re-derives it.
* Domain mutations deduplicate on ``idempotency_key`` and honour
  ``expected_version`` optimistic concurrency.
* ``event_seq`` is global and monotonic; ``knowledge_seq`` is assigned only to
  knowledge-affecting events, so audit-only records never move the knowledge
  watermark.

No provider or model configuration is stored anywhere in this module or its
schema.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
import time
import weakref
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from know_your_context.domain import (
    Event,
    EventKind,
    Evidence,
    LifecycleStatus,
    Node,
    Relation,
    RelationKind,
    canonical_json,
    storage_payload,
)
from know_your_context.events import ChainReport, DomainReceipt, Invocation, WriteReceipt

if TYPE_CHECKING:
    from know_your_context.audit import AuditLog

__all__ = [
    "AuditOutcomeMismatch",
    "EventRow",
    "EventStore",
    "FileRow",
    "GraphEdgeRow",
    "IdempotencyConflict",
    "InvalidRelation",
    "MigrationError",
    "PublishCapacityExceeded",
    "SchemaStateError",
    "SchemaVersionTooNew",
    "StoreError",
    "SymbolRow",
    "UnresolvedRefError",
    "UnresolvedRefRow",
    "VersionConflict",
    "UNRESOLVED_NAME_TAIL_SQL",
    "UNRESOLVED_REF_SELECT",
    "symbol_name_tail",
    "unresolved_name_tail",
]

DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"

# Highest schema version this build supports. The file-based SQL migrations in
# ``migrations/`` cover v1/v2 (ledger: ``schema_migration``); v3 onward are
# applied transactionally from Python and recorded in ``schema_versions``
# (codegraph pattern, RESEARCH-STORAGE.md §1.4) so a failed migration rolls
# back atomically instead of leaving half-created objects behind.
SCHEMA_VERSION = 10

# Only these kinds create a new node revision and bump the node version.
_VERSION_BUMPING_KINDS: frozenset[EventKind] = frozenset({EventKind.NODE_UPSERT, EventKind.NODE_RETIRE})
_NODE_REQUIRED_KINDS: frozenset[EventKind] = frozenset({EventKind.EVIDENCE_APPEND, EventKind.RELATION_ADD})


class StoreError(RuntimeError):
    """Base class for store contract violations."""


class VersionConflict(StoreError):
    """The caller's expected node version does not match the stored version."""


class InvalidRelation(StoreError):
    """A relation references a node that does not exist."""


class AuditOutcomeMismatch(StoreError):
    """The final audit receipt does not record the outcome the caller requested."""


class IdempotencyConflict(StoreError):
    """An idempotency key was reused for a semantically different request.

    Replaying the first write's receipt here would silently drop the new
    write (audit wave-1 finding F3), so the reuse fails loud instead.
    """


class PublishCapacityExceeded(StoreError):
    """The write would push the published graph past its fail-closed byte cap.

    Final flow audit F-3: the store accepted unbounded ``log_event`` growth
    while every published artifact is capped, so enough writes wedged the
    read model permanently. The write side now fails closed *before* the
    store crosses the publish ceiling; the message carries the estimate, the
    cap and the headroom so the refusal is self-explanatory.
    """


class MigrationError(StoreError):
    """A versioned schema migration failed; the transaction was rolled back."""


class SchemaVersionTooNew(MigrationError):
    """The database records a schema version newer than this build supports.

    Fail-closed (codegraph rule): never open a store whose schema we do not
    fully understand — a downgrade attempt would silently corrupt semantics.
    """


class SchemaStateError(MigrationError):
    """The schema ledger and the actual objects disagree; refuse to guess."""


class UnresolvedRefError(StoreError):
    """An unresolved-ref lifecycle transition was requested illegally."""


class StorageTuningError(StoreError):
    """An invalid storage-tuning specification (typed, fail-closed)."""


def _chunked(items: Sequence[int], size: int) -> Iterator[list[int]]:
    """Fixed-size slices for ``IN (...)`` statements (SQLite's parameter cap)."""
    for start in range(0, len(items), size):
        yield list(items[start : start + size])


@dataclass(frozen=True)
class StorageTuning:
    """Hardware-aware pragma recipe for one store connection (W15).

    ``StorageTuning.legacy()`` is the historical recipe exactly: no mmap, the
    engine page size, ``synchronous = FULL``. Any other instance is built by
    probing (see ``hardware.probe``/``hardware.tuning``) or passed explicitly;
    pragmas change access mechanics, never results. ``page_size`` only takes
    effect on a freshly created database — SQLite keeps an existing file's
    page size, which is the honest, safe behavior.
    """

    mmap_bytes: int = 0
    page_size: int | None = None
    synchronous_normal: bool = False
    source: str = "legacy"
    notes: tuple[str, ...] = ()
    cache_kib: int = 0

    def __post_init__(self) -> None:
        if self.mmap_bytes < 0:
            raise StorageTuningError(f"mmap_bytes must be >= 0, got {self.mmap_bytes}")
        if self.cache_kib < 0:
            raise StorageTuningError(f"cache_kib must be >= 0, got {self.cache_kib}")
        if self.page_size is not None:
            allowed_page_sizes = {512 << shift for shift in range(8)}
            if self.page_size not in allowed_page_sizes:
                raise StorageTuningError(
                    f"page_size must be None or a power of two in 512..65536, got {self.page_size}"
                )

    @classmethod
    def legacy(cls) -> StorageTuning:
        """The historical recipe: no mmap, engine page size, FULL sync."""
        return cls(0, None, False, "legacy", ("historical pragma recipe",))


def _resolve_storage_tuning(db_path: str) -> StorageTuning:
    """Resolve the pragma recipe from the single hardware plan (fail-open).

    Imported lazily so ``store`` stays importable without the hardware layer
    and the connection recipe stays owned here. Any failure degrades to the
    legacy recipe with an honest note rather than refusing to open.
    """
    if db_path == ":memory:":
        return StorageTuning.legacy()
    try:
        from know_your_context.hardware.profile import hardware_plan
        from know_your_context.hardware.tuning import FULL_HW_TUNING_ENV, plan_for_ingest_rss
        from know_your_context.ops.switches import load_switches
    except ImportError as exc:  # pragma: no cover - defensive; package layout is fixed
        return StorageTuning(0, None, False, "legacy", (f"hardware layer unavailable: {exc}",))

    plan = hardware_plan(db_path).storage
    hw_tuning_disabled = load_switches().hw_tuning_disabled()
    source = "legacy" if hw_tuning_disabled else "probe"
    # SUB-209: INGEST_DISABLE_HW_TUNING must reach the pragmas, not just the
    # pipeline fan-out (ingest/pipeline.py reads it for workers=1). When the
    # operator opts into ingest mode, cap the two db-size-proportional
    # pragmas (mmap, page cache) that cost ~db-sized RSS on scan-heavy
    # writes; an explicit storage_tuning pin always wins (set in the
    # constructor, never patched here).
    # Default: cap the DB-size-proportional pragmas. The store's own
    # connection is the write path (ingest commits through it) and every
    # scanned page of a db-sized mmap counts against RSS (measured +59 MiB
    # for one COUNT(*) on the 313 MB L4 store). An operator who pins a
    # storage knob explicitly still wins — an explicit cap request is intent,
    # not a default — and KNOW_YOUR_CONTEXT_FULL_HW_TUNING=1 restores the
    # whole probe recipe.
    pinned_storage = any(
        os.environ.get(name)
        for name in (
            "KNOW_YOUR_CONTEXT_STORAGE_MMAP_ENABLED",
            "KNOW_YOUR_CONTEXT_STORAGE_MMAP_MAX_BYTES",
            "KNOW_YOUR_CONTEXT_STORAGE_AGGRESSIVE_CACHE",
            "KNOW_YOUR_CONTEXT_STORAGE_CACHE_MAX_KIB",
        )
    )
    if os.environ.get(FULL_HW_TUNING_ENV) != "1" and not pinned_storage:
        plan = plan_for_ingest_rss(plan)
    return StorageTuning(plan.mmap_bytes, plan.page_size, plan.synchronous_normal, source, plan.notes, plan.cache_kib)


# Same-process registry of open file-backed stores (final flow audit F-1):
# backup/restore must know when a destination path is a *live* store so the
# replace can be coordinated with the handle (close → swap → reopen) instead
# of leaving a WAL chimera under it. Values are weak: a garbage-collected
# store simply disappears from the registry.
_LIVE_STORES_LOCK = threading.Lock()
_LIVE_STORES: weakref.WeakValueDictionary[str, EventStore] = weakref.WeakValueDictionary()

# Publish-size estimator overheads (F-3). ``payload_json`` of the latest live
# revision is the canonical (escaped) byte length of the stored node — the
# published graph entry carries a subset of those fields plus the adapter
# additions and JSON key structure, so a fixed per-node/per-edge overhead
# keeps the estimate conservative (calibrated against the frozen corpus:
# estimate ≈ 1.6× the real ``graph.json``).
PUBLISH_ESTIMATE_NODE_OVERHEAD_BYTES = 512
PUBLISH_ESTIMATE_EDGE_OVERHEAD_BYTES = 160
PUBLISH_ESTIMATE_FIXED_BYTES = 1024
# F-3: fraction of the projection's per-artifact publish cap at which the
# write-side guard refuses further growth (headroom absorbs the estimator's
# over-count and the other artifacts sharing the cap).
PUBLISH_CAPACITY_RATIO = 0.95


@dataclass(frozen=True)
class EventRow:
    """The store-assigned identity of one appended event."""

    event_seq: int
    event_id: str
    knowledge_seq: int | None
    node_version: int | None
    prev_event_hash: str | None
    event_hash: str


# ------------------------------------------------------------------ schema v3
# Universal Knowledge Graph storage (W1, MASTER-PLAN.md; DDL patterns adopted
# from codegraph per RESEARCH-STORAGE.md §1.2/§1.3). One statement per entry:
# the runner executes them individually inside one transaction — never via
# ``executescript``, which would COMMIT early and break rollback-safety.
_SCHEMA_V3_DESCRIPTION = "universal knowledge graph: files, symbols, graph_edges, unresolved_refs"
_SCHEMA_V3_TABLES = ("files", "symbols", "graph_edges", "unresolved_refs")
_SCHEMA_V3_STATEMENTS: tuple[str, ...] = (
    # Source-file tracking for incremental ingestion. Identity is the path;
    # ``sha256`` confirms what the (size, mtime) pre-filter suspects changed.
    "CREATE TABLE files ("
    "    path TEXT PRIMARY KEY,"
    "    sha256 TEXT NOT NULL,"
    "    size INTEGER NOT NULL CHECK (size >= 0),"
    "    mtime INTEGER NOT NULL,"
    "    language TEXT NOT NULL DEFAULT 'unknown',"
    "    generated_hint INTEGER NOT NULL DEFAULT 0 CHECK (generated_hint IN (0, 1)),"
    "    extraction_version INTEGER NOT NULL"
    ")",
    "CREATE INDEX idx_files_language ON files (language)",
    "CREATE INDEX idx_files_mtime ON files (mtime)",
    # PARTIAL: generated files are the minority (codegraph idx_files_generated).
    "CREATE INDEX idx_files_generated ON files (path) WHERE generated_hint = 1",
    # Symbol lookup surface; identity is the stable node id
    # ``kind:sha256(path:kind:name:line)[:col]`` minted by the extractor.
    "CREATE TABLE symbols ("
    "    node_id TEXT PRIMARY KEY,"
    "    name TEXT NOT NULL,"
    "    kind TEXT NOT NULL,"
    "    path TEXT NOT NULL,"
    "    line INTEGER NOT NULL,"
    "    col INTEGER NOT NULL DEFAULT -1"
    ")",
    "CREATE INDEX idx_symbols_name ON symbols (name)",
    # Expression index: case-insensitive lookup without a table scan. Queries
    # must use ``lower(name) = lower(?)`` exactly or SQLite will not seek it.
    "CREATE INDEX idx_symbols_lower_name ON symbols (lower(name))",
    "CREATE INDEX idx_symbols_path ON symbols (path, line, col)",
    "CREATE INDEX idx_symbols_kind ON symbols (kind)",
    # Universal graph edges (contains/calls/imports/bridges/...). Hierarchy is
    # edges rooted at file nodes; depth is computed at traversal, never stored.
    "CREATE TABLE graph_edges ("
    "    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,"
    "    source TEXT NOT NULL,"
    "    target TEXT NOT NULL,"
    "    kind TEXT NOT NULL,"
    "    line INTEGER,"
    "    col INTEGER,"
    "    metadata TEXT,"
    "    provenance TEXT"
    ")",
    # Left-prefix of the composite covers bare source/target adjacency scans;
    # separate single-column indexes are deliberately omitted (codegraph v4).
    "CREATE INDEX idx_graph_edges_source_kind ON graph_edges (source, kind)",
    "CREATE INDEX idx_graph_edges_target_kind ON graph_edges (target, kind)",
    # Unique edge identity: IFNULL folds NULL line/col to -1 because SQLite
    # treats every NULL as distinct (codegraph idx_edges_identity, #1034).
    "CREATE UNIQUE INDEX idx_graph_edges_identity"
    "    ON graph_edges (source, target, kind, IFNULL(line, -1), IFNULL(col, -1))",
    # Two-phase resolution: extractors park cross-file references here;
    # a separate resolve pass turns them into edges. ``name_tail`` (the last
    # dot segment by default) is the retry lookup key when new files appear.
    "CREATE TABLE unresolved_refs ("
    "    ref_id INTEGER PRIMARY KEY AUTOINCREMENT,"
    "    source_node_id TEXT NOT NULL,"
    "    target_name TEXT NOT NULL,"
    "    name_tail TEXT NOT NULL DEFAULT '',"
    "    kind TEXT NOT NULL,"
    "    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'resolved', 'failed')),"
    "    first_seen TEXT NOT NULL,"
    "    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0)"
    ")",
    "CREATE INDEX idx_unresolved_source ON unresolved_refs (source_node_id)",
    "CREATE INDEX idx_unresolved_target_name ON unresolved_refs (target_name)",
    # PARTIAL: pending is the hot retry queue; resolved rows never re-query.
    "CREATE INDEX idx_unresolved_pending ON unresolved_refs (first_seen, ref_id) WHERE status = 'pending'",
    # PARTIAL: failed refs are retried by tail when a candidate file lands.
    "CREATE INDEX idx_unresolved_failed_tail ON unresolved_refs (name_tail) WHERE status = 'failed'",
)

# Schema v4 (audit-final-v020 F4): persist the resolver's deterministic
# failure reason on each unresolved_refs row, so post-hoc audit can answer
# *why* a reference failed from the database alone. Purely additive: one
# nullable column (NULL = no failure recorded yet / resolved clean).
_SCHEMA_V4_DESCRIPTION = "unresolved_refs.failure_reason: persisted resolver failure reasons (audit F4)"
_SCHEMA_V4_STATEMENTS: tuple[str, ...] = ("ALTER TABLE unresolved_refs ADD COLUMN failure_reason TEXT",)

# Schema v5 (W17 SUB-138): node leases for multi-agent write coordination.
# One additive table; transitions are recorded in the hash-chained event_log
# (kind="lease") by know_your_context.leases.LeaseRegistry.
_SCHEMA_V5_DESCRIPTION = "node leases: multi-agent write coordination table (W17)"
_SCHEMA_V5_TABLES = ("node_leases",)
_SCHEMA_V5_STATEMENTS: tuple[str, ...] = (
    "CREATE TABLE node_leases ("
    "    node_id TEXT PRIMARY KEY,"
    "    actor TEXT NOT NULL,"
    "    acquired_at TEXT NOT NULL,"
    "    expires_at TEXT NOT NULL"
    ")",
    "CREATE INDEX node_leases_expiry ON node_leases (expires_at)",
)

# Schema v6 (TASK2 WS-B SUB-160): retrieval-scale indexes, purely additive.
# * ``symbols.name_tail`` — materialized resolver tail key: the segment after
#   the last ``.`` and then the last ``::`` (byte-equivalent to
#   ``ingest.extractor._name_tail``; equivalence pinned by tests). The SQL
#   expression uses the rtrim-charset trick for "after last '.'" and a
#   char(31) sentinel (with a right-shift fix for odd colon runs) for "after
#   last '::'" — verified equal to the Python reference on adversarial names.
# * ``files.path_rev`` — the path reversed, so the resolver's module-file
#   suffix match becomes an index-seekable GLOB prefix on ``lower(path_rev)``
#   (SQLite lower() folds ASCII only — exactly LIKE's case semantics).
# * ``symbols_watch`` — one-row change counter driven by triggers on
#   ``symbols`` so EVERY write path (helpers, pipeline batch SQL, future
#   code) moves the FTS freshness token; enables O(1) event-driven freshness.
# * ``idx_invocation_journal_effective_key`` — the conflict-lookup index (S3).
def _tail_after_sql(column: str, separator: str) -> str:
    """The segment after the last *separator*: a plain rtrim-charset expression.

    ``rtrim(c, replace(c, sep, ''))`` strips every trailing character that can
    follow a separator, so its length is the offset of the last separator; the
    expression is pure SQLite (no user input, no collation dependence).
    """
    return f"substr({column}, length(rtrim({column}, replace({column}, '{separator}', ''))) + 1)"


def _symbol_tail_sql(column: str) -> str:
    """The symbol tail: after the last ``.``, then the last ``::``."""
    dot = _tail_after_sql(column, ".")
    sentinel = f"replace(replace({dot}, '::', char(31)), char(31) || ':', char(31))"
    return f"substr({sentinel}, length(rtrim({sentinel}, replace({sentinel}, char(31), ''))) + 1)"


# Schema v9 read path: ``unresolved_refs`` stores neither its provenance text
# (interned into ``first_seen``) nor its retry tail (derived), so every read
# reconstructs both here and callers keep seeing exactly the v8 values.
#
# The tail has two producers: the code extractor (``_name_tail``: after the
# last ``.``, then the last ``::``) and the document extractor (basename after
# the last ``/``), which is precisely what ``kind = 'references'`` marks. Rows
# written through neither (the cascade's resurrect path) fall to the code rule.
# ``_symbol_tail_sql`` collapses ``::`` onto ``char(31)`` internally, so a
# target_name that literally contains U+001F cannot be derived exactly —
# unreachable from real source text and pinned by the store's property test.
UNRESOLVED_NAME_TAIL_SQL = (
    "CASE WHEN k.kind = 'references' THEN "
    f"{_tail_after_sql('r.target_name', '/')} "
    f"ELSE {_symbol_tail_sql('r.target_name')} END"
)

#: The ``unresolved_refs`` projection every read shares (store, resolver,
#: synthesis, name matcher, webview, debt ledger). Callers append ``WHERE``.
UNRESOLVED_REF_SELECT = (
    "SELECT r.ref_id, n.node_id AS source_node_id, r.target_name, "
    f"{UNRESOLVED_NAME_TAIL_SQL} AS name_tail, "
    "k.kind, r.status, fs.seen AS first_seen, r.attempts, r.failure_reason "
    "FROM unresolved_refs r "
    "JOIN nodes n ON r.source_node_pk = n.node_pk "
    "JOIN kinds k ON r.kind_id = k.kind_id "
    "JOIN first_seen fs ON fs.first_seen_id = r.first_seen_id"
)

_SCHEMA_V6_NAME_TAIL_SENTINEL = (
    f"replace(replace({_tail_after_sql('name', '.')}, '::', char(31)), char(31) || ':', char(31))"
)
_SCHEMA_V6_NAME_TAIL_EXPR = (
    f"substr({_SCHEMA_V6_NAME_TAIL_SENTINEL}, "
    f"length(rtrim({_SCHEMA_V6_NAME_TAIL_SENTINEL}, replace({_SCHEMA_V6_NAME_TAIL_SENTINEL}, char(31), ''))) + 1)"
)
_SCHEMA_V6_PATH_REV_SQL = (
    "UPDATE files SET path_rev = ("
    "WITH RECURSIVE _rev (p, acc, i) AS ("
    "SELECT files.path, '', length(files.path) "
    "UNION ALL SELECT p, acc || substr(p, i, 1), i - 1 FROM _rev WHERE i > 0"
    ") SELECT acc FROM _rev WHERE i = 0)"
)
_SCHEMA_V6_DESCRIPTION = "retrieval scale: name_tail/path_rev columns, symbols_watch triggers, journal key index"
_SCHEMA_V6_TABLES = ("symbols_watch",)
_SCHEMA_V6_STATEMENTS: tuple[str, ...] = (
    "ALTER TABLE symbols ADD COLUMN name_tail TEXT NOT NULL DEFAULT ''",
    f"UPDATE symbols SET name_tail = {_SCHEMA_V6_NAME_TAIL_EXPR}",  # nosec B608 -- module-owned constant expression, no runtime input
    "ALTER TABLE files ADD COLUMN path_rev TEXT NOT NULL DEFAULT ''",
    _SCHEMA_V6_PATH_REV_SQL,
    "CREATE TABLE symbols_watch (    id INTEGER PRIMARY KEY CHECK (id = 1),    seq INTEGER NOT NULL DEFAULT 0)",
    "INSERT INTO symbols_watch (id, seq) VALUES (1, 0)",
    # Backfills run BEFORE the triggers exist so the migration itself does not
    # fire 1.8M counter bumps; after this point every symbols write bumps seq.
    "CREATE TRIGGER symbols_watch_ins AFTER INSERT ON symbols BEGIN "
    "UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END",
    "CREATE TRIGGER symbols_watch_upd AFTER UPDATE ON symbols BEGIN "
    "UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END",
    "CREATE TRIGGER symbols_watch_del AFTER DELETE ON symbols BEGIN "
    "UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END",
    "CREATE INDEX idx_symbols_name_tail ON symbols (name_tail)",
    "CREATE INDEX idx_files_path_rev ON files (lower(path_rev))",
    "CREATE INDEX idx_invocation_journal_effective_key ON invocation_journal (effective_idempotency_key)",
)

# Schema v7 (W-A index diet): drop three indexes whose measured byte cost on
# the admitted L1 corpus (scratch/w-a/report.md) exceeds their query value.
# Behaviour is preserved in the query/write paths, not the storage:
# * ``idx_graph_edges_identity`` (335,872 B on L1) — edge-identity dedup moves
#   to an explicit ``WHERE NOT EXISTS`` probe in ``add_graph_edge[s]`` (served
#   by the surviving ``idx_graph_edges_source_kind``/``_target_kind``), so the
#   5-column unique index is no longer maintained. ``INSERT OR IGNORE`` would
#   silently stop deduping without the constraint, which is why the write path
#   changes in the same migration.
# * ``idx_symbols_name`` (65,536 B) — exact-name lookups are rewritten
#   ``lower(name) = lower(?) AND name = ?`` so they seek the surviving
#   ``idx_symbols_lower_name`` expression index and filter case-variant rows;
#   one name index instead of two overlapping ones.
# * ``idx_unresolved_failed_tail`` (20,480 B) — the failed-ref tail retry is a
#   once-per-pass sweep over a small table; a plain scan suffices.
_SCHEMA_V7_DESCRIPTION = "index diet: drop idx_graph_edges_identity, idx_symbols_name, idx_unresolved_failed_tail (W-A)"
_SCHEMA_V7_DROPPED_INDEXES = ("idx_graph_edges_identity", "idx_symbols_name", "idx_unresolved_failed_tail")
_SCHEMA_V7_STATEMENTS: tuple[str, ...] = tuple(f"DROP INDEX {name}" for name in _SCHEMA_V7_DROPPED_INDEXES)

# Schema v8 (W-A phase 2): artifact-size reduction via deeper schema work.
# Measured on the admitted L1 corpus (scratch/w-a/report.md + run5 ledger):
# the v7 store is 1,941,504 B; the hard gate is 852,000 B (0.852 MB).
#
# Levers, in byte-impact order:
#
# 1. Node interning (graph_edges.source/target → INTEGER FK):
#    source/target are 40-41 B TEXT node_ids; 2,750 edges × ~80 B = ~220 KB
#    in the table, plus ~220 KB across the two adjacency indexes. The
#    interning ``nodes`` table costs ~120 KB (2,652 rows × ~45 B). Net save:
#    ~320 KB.
#
# 2. Path interning (symbols.path → INTEGER FK):
#    path is 28 B avg, 45 distinct values; 2,607 rows × ~28 B = ~73 KB in
#    the table, plus ~65 KB on ``idx_symbols_path``. The ``paths`` table
#    costs ~1.4 KB. Net save: ~137 KB.
#
# 3. Derived-column diet (drop symbols.name_tail, files.path_rev):
#    name_tail is derivable from name at query time; path_rev is derivable
#    from path. Saves ~34 KB table + ~70 KB index + ~5 KB files index.
#    Net save: ~109 KB.
#
# 4. Kind interning (symbols.kind, graph_edges.kind, unresolved_refs.kind
#    → INTEGER FK): 9 distinct kinds; saves ~4 B/row across all three
#    tables plus index amplification. Net save: ~44 KB.
#
# 5. Index diet (drop idx_symbols_kind, idx_symbols_lower_name,
#    idx_files_language, idx_files_mtime, idx_files_generated):
#    case-insensitive lookup and kind filtering become bounded scans;
#    the resolver tail lookup recomputes the tail. Net save: ~188 KB.
#
# 6. unresolved_refs.source_node_id → INTEGER FK: saves ~86 KB table +
#    ~41 KB index. Net save: ~127 KB.
#
# Total predicted reclaim: ~925 KB → ~1,016,504 B. The remaining gap to
# the 852 KB gate is closed by the smaller page footprint of integer-keyed
# indexes (B-tree cell overhead per row drops from ~16 B to ~8 B).
#
# The migration rebuilds the v3 tables into new tables with the interned
# schema, copies data, drops the old tables, and renames. This is the
# standard SQLite ALTER TABLE pattern for changing column types.
_SCHEMA_V8_DESCRIPTION = "artifact size: path/node/kind interning, derived-column diet, index diet (W-A phase 2)"
_SCHEMA_V8_STATEMENTS: tuple[str, ...] = (
    # Interning tables
    "CREATE TABLE paths ("
    "    path_id INTEGER PRIMARY KEY,"
    "    path TEXT NOT NULL UNIQUE"
    ")",
    "CREATE TABLE nodes ("
    "    node_pk INTEGER PRIMARY KEY,"
    "    node_id TEXT NOT NULL"
    ")",
    "CREATE TABLE kinds ("
    "    kind_id INTEGER PRIMARY KEY,"
    "    kind TEXT NOT NULL UNIQUE"
    ")",
    # Populate interning tables from existing data
    "INSERT INTO paths (path) SELECT DISTINCT path FROM symbols ORDER BY path",
    "INSERT INTO nodes (node_id) SELECT DISTINCT node_id FROM symbols ORDER BY node_id",
    # File nodes are edge endpoints but not symbols; add them to nodes
    "INSERT INTO nodes (node_id) SELECT DISTINCT source FROM graph_edges "
    "WHERE source NOT IN (SELECT node_id FROM nodes) ORDER BY source",
    "INSERT INTO nodes (node_id) SELECT DISTINCT target FROM graph_edges "
    "WHERE target NOT IN (SELECT node_id FROM nodes) ORDER BY target",
    "INSERT INTO kinds (kind) SELECT DISTINCT kind FROM symbols ORDER BY kind",
    "INSERT INTO kinds (kind) SELECT DISTINCT kind FROM graph_edges "
    "WHERE kind NOT IN (SELECT kind FROM kinds) ORDER BY kind",
    "INSERT INTO kinds (kind) SELECT DISTINCT kind FROM unresolved_refs "
    "WHERE kind NOT IN (SELECT kind FROM kinds) ORDER BY kind",
    # New symbols table with interned path/kind, no name_tail, INTEGER PK
    "CREATE TABLE symbols_new ("
    "    node_pk INTEGER PRIMARY KEY REFERENCES nodes(node_pk),"
    "    name TEXT NOT NULL,"
    "    kind_id INTEGER NOT NULL REFERENCES kinds(kind_id),"
    "    path_id INTEGER NOT NULL REFERENCES paths(path_id),"
    "    line INTEGER NOT NULL,"
    "    col INTEGER NOT NULL DEFAULT -1"
    ")",
    "INSERT INTO symbols_new (node_pk, name, kind_id, path_id, line, col) "
    "SELECT n.node_pk, s.name, k.kind_id, p.path_id, s.line, s.col "
    "FROM symbols s "
    "JOIN nodes n ON s.node_id = n.node_id "
    "JOIN kinds k ON s.kind = k.kind "
    "JOIN paths p ON s.path = p.path",
    "DROP TABLE symbols",
    "ALTER TABLE symbols_new RENAME TO symbols",
    "CREATE INDEX idx_symbols_path ON symbols (path_id, line, col)",
    # New graph_edges table with interned source/target/kind
    "CREATE TABLE graph_edges_new ("
    "    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,"
    "    source_pk INTEGER NOT NULL REFERENCES nodes(node_pk),"
    "    target_pk INTEGER NOT NULL REFERENCES nodes(node_pk),"
    "    kind_id INTEGER NOT NULL REFERENCES kinds(kind_id),"
    "    line INTEGER,"
    "    col INTEGER,"
    "    metadata TEXT,"
    "    provenance TEXT"
    ")",
    "INSERT INTO graph_edges_new (edge_id, source_pk, target_pk, kind_id, line, col, metadata, provenance) "
    "SELECT e.edge_id, ns.node_pk, nt.node_pk, k.kind_id, e.line, e.col, e.metadata, e.provenance "
    "FROM graph_edges e "
    "JOIN nodes ns ON e.source = ns.node_id "
    "JOIN nodes nt ON e.target = nt.node_id "
    "JOIN kinds k ON e.kind = k.kind",
    "DROP TABLE graph_edges",
    "ALTER TABLE graph_edges_new RENAME TO graph_edges",
    "CREATE INDEX idx_graph_edges_source_kind ON graph_edges (source_pk, kind_id)",
    "CREATE INDEX idx_graph_edges_target_kind ON graph_edges (target_pk, kind_id)",
    # New unresolved_refs table with interned source_node_id/kind
    "CREATE TABLE unresolved_refs_new ("
    "    ref_id INTEGER PRIMARY KEY AUTOINCREMENT,"
    "    source_node_pk INTEGER NOT NULL REFERENCES nodes(node_pk),"
    "    target_name TEXT NOT NULL,"
    "    name_tail TEXT NOT NULL DEFAULT '',"
    "    kind_id INTEGER NOT NULL REFERENCES kinds(kind_id),"
    "    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'resolved', 'failed')),"
    "    first_seen TEXT NOT NULL,"
    "    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),"
    "    failure_reason TEXT"
    ")",
    "INSERT INTO unresolved_refs_new (ref_id, source_node_pk, target_name, name_tail, "
    "kind_id, status, first_seen, attempts, failure_reason) "
    "SELECT r.ref_id, n.node_pk, r.target_name, r.name_tail, k.kind_id, "
    "r.status, r.first_seen, r.attempts, r.failure_reason "
    "FROM unresolved_refs r "
    "JOIN nodes n ON r.source_node_id = n.node_id "
    "JOIN kinds k ON r.kind = k.kind",
    "DROP TABLE unresolved_refs",
    "ALTER TABLE unresolved_refs_new RENAME TO unresolved_refs",
    "CREATE INDEX idx_unresolved_source ON unresolved_refs (source_node_pk)",
    "CREATE INDEX idx_unresolved_target_name ON unresolved_refs (target_name)",
    "CREATE INDEX idx_unresolved_pending ON unresolved_refs (first_seen, ref_id) WHERE status = 'pending'",
    # Drop derived columns and their indexes from files
    "CREATE TABLE files_new ("
    "    path TEXT PRIMARY KEY,"
    "    sha256 TEXT NOT NULL,"
    "    size INTEGER NOT NULL CHECK (size >= 0),"
    "    mtime INTEGER NOT NULL,"
    "    language TEXT NOT NULL DEFAULT 'unknown',"
    "    generated_hint INTEGER NOT NULL DEFAULT 0 CHECK (generated_hint IN (0, 1)),"
    "    extraction_version INTEGER NOT NULL"
    ")",
    "INSERT INTO files_new (path, sha256, size, mtime, language, generated_hint, extraction_version) "
    "SELECT path, sha256, size, mtime, language, generated_hint, extraction_version FROM files",
    "DROP TABLE files",
    "ALTER TABLE files_new RENAME TO files",
    # Drop the v6/v7 indexes that are no longer needed
    "DROP INDEX IF EXISTS idx_symbols_kind",
    "DROP INDEX IF EXISTS idx_symbols_lower_name",
    "DROP INDEX IF EXISTS idx_symbols_name_tail",
    "DROP INDEX IF EXISTS idx_files_language",
    "DROP INDEX IF EXISTS idx_files_mtime",
    "DROP INDEX IF EXISTS idx_files_generated",
    "DROP INDEX IF EXISTS idx_files_path_rev",
    # Recreate the symbols_watch triggers on the new symbols table (the old
    # triggers were dropped together with the old symbols table).
    "CREATE TRIGGER symbols_watch_ins AFTER INSERT ON symbols BEGIN "
    "UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END",
    "CREATE TRIGGER symbols_watch_upd AFTER UPDATE ON symbols BEGIN "
    "UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END",
    "CREATE TRIGGER symbols_watch_del AFTER DELETE ON symbols BEGIN "
    "UPDATE symbols_watch SET seq = seq + 1 WHERE id = 1; END",
)

# Schema v9 (W-C: the unresolved_refs diet). Two levers, measured on the
# admitted L1 corpus with the benchmark's own ingest cell (copy L1 to
# ``input/``, ``ingest-directory input --max-files 1024``, cwd = the rep dir):
# the artifact goes 819,200 B (v8) -> 782,336 B (lever 1) -> 770,048 B
# (levers 1+2), and the ``unresolved_refs`` b-tree itself 98,304 B / 24 pages
# -> 69,632 B / 17 -> 57,344 B / 14. Build-to-build index packing moves the
# artifact total by ±1 page; the table pages are exact.
#
# 1. ``unresolved_refs.first_seen`` TEXT -> ``first_seen_id`` FK: the column is
#    not a timestamp — the pipeline stamps a deterministic provenance marker
#    (``ingest:<sha256[:16]>`` / ``resurrect:<relpath>``) so two ingests of the
#    same bytes print the same store. 1,121 rows carried 17 distinct 23-byte
#    values; interning keeps every byte of the public value (no epoch
#    conversion is possible: it is not a time), and the read path joins the
#    table back so ``UnresolvedRefRow.first_seen`` is still the same ISO string.
# 2. ``unresolved_refs.name_tail`` dropped: redundant with
#    ``(kind, target_name)``. On L1 all 1,121 rows reproduce the stored value
#    from the kind: 1,099 follow the code rule byte-for-byte, and the 22 that
#    do not are exactly the ``references`` (markdown link) rows, whose tail is
#    the basename. Derived at read time by ``UNRESOLVED_NAME_TAIL_SQL`` /
#    :func:`unresolved_name_tail`.
#
# ``idx_unresolved_target_name`` is NOT part of this change: it lives on
# ``target_name``, which stays, and the rebuild recreates it. Removing it is a
# separate lever with its own measurement.
_SCHEMA_V9_DESCRIPTION = (
    "unresolved_refs diet: first_seen interned into first_seen(seen), "
    "drop the derived name_tail column (W-C)"
)
_SCHEMA_V9_TABLES = ("first_seen",)
_SCHEMA_V9_STATEMENTS: tuple[str, ...] = (
    # Lever 1: intern the first_seen provenance marker (lossless: the text is
    # kept once, verbatim).
    "CREATE TABLE first_seen ("
    "    first_seen_id INTEGER PRIMARY KEY,"
    "    seen TEXT NOT NULL UNIQUE"
    ")",
    "INSERT INTO first_seen (seen) SELECT DISTINCT first_seen FROM unresolved_refs ORDER BY first_seen",
    # Levers 1 + 2: rebuild unresolved_refs without the derived tail.
    "CREATE TABLE unresolved_refs_new ("
    "    ref_id INTEGER PRIMARY KEY AUTOINCREMENT,"
    "    source_node_pk INTEGER NOT NULL REFERENCES nodes(node_pk),"
    "    target_name TEXT NOT NULL,"
    "    kind_id INTEGER NOT NULL REFERENCES kinds(kind_id),"
    "    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'resolved', 'failed')),"
    "    first_seen_id INTEGER NOT NULL REFERENCES first_seen(first_seen_id),"
    "    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),"
    "    failure_reason TEXT"
    ")",
    "INSERT INTO unresolved_refs_new (ref_id, source_node_pk, target_name, kind_id, "
    "status, first_seen_id, attempts, failure_reason) "
    "SELECT r.ref_id, r.source_node_pk, r.target_name, r.kind_id, r.status, "
    "fs.first_seen_id, r.attempts, r.failure_reason "
    "FROM unresolved_refs r JOIN first_seen fs ON fs.seen = r.first_seen "
    "ORDER BY r.ref_id",
    "DROP TABLE unresolved_refs",
    "ALTER TABLE unresolved_refs_new RENAME TO unresolved_refs",
    "CREATE INDEX idx_unresolved_source ON unresolved_refs (source_node_pk)",
    "CREATE INDEX idx_unresolved_target_name ON unresolved_refs (target_name)",
    "CREATE INDEX idx_unresolved_pending ON unresolved_refs (first_seen_id, ref_id) WHERE status = 'pending'",
)

_SCHEMA_V10_DESCRIPTION = (
    "nodes.node_id UNIQUE: the intern lookup had no index, so every probe was a "
    "full scan (15.5207 ms -> 0.0172 ms per probe on a 107k-node store, 902x)"
)
_SCHEMA_V10_TABLES: tuple[str, ...] = ()
_SCHEMA_V10_STATEMENTS: tuple[str, ...] = (
    "CREATE UNIQUE INDEX idx_nodes_node_id ON nodes (node_id)",
)

# Adjacency statements are built per (direction, kinds) shape and cached —
# sqlite3 caches the compiled statement per SQL string, so a bounded string
# cache gives prepared-statement behaviour with a fixed memory ceiling
# (codegraph edgeKindStmt cache, capped at 64 shapes).
_ADJACENCY_SQL_CACHE_LIMIT = 64

# verify_chain streams event_log/invocation_journal in fixed-size batches so
# a full chain audit is O(1) in memory regardless of chain length (S2).
_VERIFY_CHAIN_BATCH = 4096

# TASK1-PUSH200 (P2): checkpointed re-audit. A successful full verify pins
# (seq, hash, checked) to a sidecar file; incremental=True re-derives only
# the O(1) checkpoint anchor row plus the tail. Kill switch restores the
# full-walk-every-time behavior (and stops writing checkpoints).
_NO_CHAIN_CHECKPOINT_ENV = "KNOW_YOUR_CONTEXT_NO_CHAIN_CHECKPOINT"
_CHAIN_CHECKPOINT_SUFFIX = ".chain-checkpoint.json"


@dataclass(frozen=True)
class FileRow:
    """One tracked source file (schema v3 ``files``)."""

    path: str
    sha256: str
    size: int
    mtime: int
    language: str
    generated_hint: bool
    extraction_version: int


def symbol_name_tail(name: str) -> str:
    """The resolver tail key for a symbol name (v6 ``symbols.name_tail``).

    Segment after the last ``.`` and then the last ``::`` — byte-equivalent to
    ``ingest.extractor._name_tail`` (equivalence pinned by tests). Kept here so
    the store has no dependency on the ingest package.
    """
    return name.rsplit(".", 1)[-1].rsplit("::", 1)[-1]


def unresolved_name_tail(target_name: str, kind: str) -> str:
    """The retry tail of an unresolved reference (v9 derives it, never stores it).

    Python reference for :data:`UNRESOLVED_NAME_TAIL_SQL` — the one definition
    both the SQL read path and the tests compare against. Document references
    (``kind='references'``) carry a path, so their tail is the basename; every
    other ref carries an identifier, so its tail is ``symbol_name_tail``.
    """
    if kind == "references":
        return target_name.rsplit("/", 1)[-1]
    return symbol_name_tail(target_name)


@dataclass(frozen=True)
class SymbolRow:
    """One named symbol (schema v3 ``symbols``)."""

    node_id: str
    name: str
    kind: str
    path: str
    line: int
    col: int


@dataclass(frozen=True)
class GraphEdgeRow:
    """One universal-graph edge (schema v3 ``graph_edges``)."""

    edge_id: int
    source: str
    target: str
    kind: str
    line: int | None
    col: int | None
    metadata: str | None
    provenance: str | None


@dataclass(frozen=True)
class UnresolvedRefRow:
    """One parked cross-file reference (schema v3 ``unresolved_refs``).

    ``failure_reason`` (schema v4) is the deterministic reason of the last
    failed resolution attempt — ``None`` while never attempted, and cleared
    on resolution.
    """

    ref_id: int
    source_node_id: str
    target_name: str
    name_tail: str
    kind: str
    status: str
    first_seen: str
    attempts: int
    failure_reason: str | None


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _hash_input(
    *,
    event_seq: int,
    event_id: str,
    kind: str,
    event_type: str,
    knowledge_affecting: bool,
    knowledge_seq: int | None,
    node_id: str | None,
    domain: str | None,
    source_version_id: str | None,
    node_version: int | None,
    actor: str,
    occurred_at: str,
    recorded_at: str,
    payload_json: str,
    idempotency_key: str | None,
    prev_event_hash: str | None,
) -> dict[str, Any]:
    return {
        "event_seq": event_seq,
        "event_id": event_id,
        "kind": kind,
        "event_type": event_type,
        "knowledge_affecting": knowledge_affecting,
        "knowledge_seq": knowledge_seq,
        "node_id": node_id,
        "domain": domain,
        "source_version_id": source_version_id,
        "node_version": node_version,
        "actor": actor,
        "occurred_at": occurred_at,
        "recorded_at": recorded_at,
        "payload_json": payload_json,
        "idempotency_key": idempotency_key,
        "prev_event_hash": prev_event_hash,
    }


def _digest(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


# Per-attempt identity and environmental context drift between attempts of one
# logical request: a genuine retry rebuilds the Event (fresh ``event_id`` /
# ``occurred_at``), and a re-assertion such as ``SeedImporter.ensure_roots``
# runs under a newer source version (or provenance URI) with fresh record
# timestamps. The request fingerprint below strips exactly these drift fields
# and keeps the request's substance: kind, target node, domain, actor and the
# node/evidence/relation content.
_EVENT_DRIFT_FIELDS = frozenset({"event_id", "occurred_at", "source_version_id"})
_NODE_DRIFT_FIELDS = frozenset({"created_at", "updated_at", "version", "source_version_id", "provenance"})


def _event_request_fingerprint(payload: Mapping[str, Any]) -> str:
    """Retry-stable request fingerprint for idempotency-conflict detection."""
    content = {key: value for key, value in payload.items() if key not in _EVENT_DRIFT_FIELDS}
    node = content.get("node")
    if isinstance(node, Mapping):
        content["node"] = {key: value for key, value in node.items() if key not in _NODE_DRIFT_FIELDS}
    return _digest(storage_payload(content))


class EventStore:
    """SQLite-backed immutable event store."""

    #: Default for subclasses that build their own connection recipe
    #: (``ReadOnlyEventStore``): only a store that created the schema from
    #: scratch compacts on close.
    _fresh_build: bool = False

    def __init__(
        self,
        db_path: str | Path = ":memory:",
        *,
        migrations_dir: str | Path | None = None,
        busy_timeout_ms: int = 15000,
        storage_tuning: StorageTuning | None = None,
    ) -> None:
        self.db_path = str(db_path)
        self._migrations_dir = Path(migrations_dir) if migrations_dir is not None else DEFAULT_MIGRATIONS_DIR
        self._busy_timeout_ms = int(busy_timeout_ms)
        # None = resolve from knobs + hardware probe (fail-open to legacy);
        # an explicit StorageTuning.legacy() pins the historical recipe.
        self._storage_tuning = storage_tuning if storage_tuning is not None else _resolve_storage_tuning(self.db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._adjacency_sql_cache: dict[tuple[str, tuple[str, ...]], str] = {}
        self._savepoint_counter = 0
        # Set when *this* open created the schema from scratch (see migrate);
        # close() then compacts the file, so a brand-new artifact does not
        # ship the build's freelist as permanent size.
        self._fresh_build = False
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
        self._conn.execute("PRAGMA foreign_keys = ON")
        tuning = self._storage_tuning
        if self.db_path != ":memory:":
            # page_size only takes effect on a freshly created database; on an
            # existing file SQLite keeps the recorded size (honest, no rewrite).
            if tuning.page_size is not None:
                self._conn.execute(f"PRAGMA page_size = {tuning.page_size}")
            self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.execute("PRAGMA synchronous = NORMAL" if tuning.synchronous_normal else "PRAGMA synchronous = FULL")
        if tuning.mmap_bytes > 0 and self.db_path != ":memory:":
            self._conn.execute(f"PRAGMA mmap_size = {int(tuning.mmap_bytes)}")
        if tuning.cache_kib > 0:
            # Negative cache_size = KiB units (SQLite contract).
            self._conn.execute(f"PRAGMA cache_size = {-int(tuning.cache_kib)}")
        self.migrate()
        if self.db_path != ":memory:":
            with _LIVE_STORES_LOCK:
                _LIVE_STORES[os.path.realpath(self.db_path)] = self

    @property
    def applied_tuning(self) -> StorageTuning:
        """The pragma recipe this connection actually opened with."""
        return self._storage_tuning

    # ------------------------------------------------------------- lifecycle

    @classmethod
    def live_store_at(cls, db_path: str | Path) -> EventStore | None:
        """The open same-process store bound to *db_path*, if any (F-1).

        Restore/backup use this to coordinate with a live handle instead of
        byte-replacing a file out from under it (the WAL chimera). Only
        same-process handles are visible here; a foreign process is detected
        separately through the WAL sidecar locks.
        """
        if str(db_path) == ":memory:":
            return None
        with _LIVE_STORES_LOCK:
            return _LIVE_STORES.get(os.path.realpath(str(db_path)))

    def reopen_in_place(self) -> None:
        """Reopen this store's connection against its db file after a byte-replace.

        The store object is *shared* (service, projector, audit log, engines
        all hold the same instance), so a file swap must never rebind a new
        object — the connection is transplanted in place and every holder
        stays valid (W3-1, F-1). A fresh EventStore performs the real connect
        (pragmas + migrations), so the connection recipe stays owned here.
        The caller must hold ``self._lock``.
        """
        fresh = EventStore(
            self.db_path,
            migrations_dir=self._migrations_dir,
            busy_timeout_ms=self._busy_timeout_ms,
            storage_tuning=self._storage_tuning,
        )
        self._conn = fresh._conn
        if self.db_path != ":memory:":
            with _LIVE_STORES_LOCK:
                _LIVE_STORES[os.path.realpath(self.db_path)] = self

    def close(self) -> None:
        with self._lock:
            # A store this handle created from scratch compacts on the way out
            # (W-C lever 3): the ingest's page splits leave a small freelist
            # and half-full b-tree pages (measured 3 free + 5 fragmentary pages
            # = 32,768 B on the L1 corpus). Both are build residue, so a
            # brand-new artifact is measured on its real content, not on how
            # the writes happened to land.
            if self._fresh_build and self.db_path != ":memory:":
                self._fresh_build = False
                try:
                    if not self._conn.in_transaction:
                        self._conn.execute("VACUUM")
                except sqlite3.Error:
                    # Compaction is an optimisation: a read-only, locked or
                    # already-closed handle must not turn close() into a
                    # failure.
                    pass
            self._conn.close()

    def __enter__(self) -> EventStore:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Serialize one write transaction (``BEGIN IMMEDIATE`` ... ``COMMIT``).

        Reentrant per thread: inside an outer transaction the context becomes
        a ``SAVEPOINT`` scope instead of a nested ``BEGIN`` (which SQLite
        rejects). This is the group-commit seam (W7 superpower server): one
        outer transaction can join several high-level write operations into a
        single fsync while every per-operation in-variant — audit journal,
        failure path, idempotency dedup — keeps its own savepoint rollback
        semantics. The single-writer RLock already serializes the thread
        lattice, so a savepoint never escapes its outer scope.
        """
        with self._lock:
            if self._conn.in_transaction:
                self._savepoint_counter += 1
                name = f"kys_sp_{self._savepoint_counter}"
                self._conn.execute(f"SAVEPOINT {name}")
                try:
                    yield self._conn
                except BaseException:
                    self._conn.execute(f"ROLLBACK TO {name}")
                    self._conn.execute(f"RELEASE {name}")
                    raise
                self._conn.execute(f"RELEASE {name}")
                return
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise
            self._conn.execute("COMMIT")

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            yield self._conn

    def execute_raw(self, sql: str, parameters: Sequence[Any] = ()) -> sqlite3.Cursor:
        """Run a statement inside a write transaction (used by guard tests)."""
        with self.transaction() as conn:
            return conn.execute(sql, parameters)

    # -------------------------------------------------------------- migration

    def migrate(self) -> None:
        with self._lock:
            conn = self._conn
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migration "
                "(version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
            )
            applied = {int(row["version"]) for row in conn.execute("SELECT version FROM schema_migration")}
            for path in sorted(self._migrations_dir.glob("*.sql")):
                version = int(path.name.split("_", 1)[0])
                if version in applied:
                    continue
                conn.executescript(path.read_text(encoding="utf-8"))
                conn.execute(
                    "INSERT OR IGNORE INTO schema_migration (version, name, applied_at) VALUES (?, ?, ?)",
                    (version, path.name, _now_iso()),
                )
            # A from-scratch build replays v3→v8 in one open; every version
            # that rebuilds a table (v8 interns symbols, graph_edges,
            # unresolved_refs and files) drops the previous layout, so the new
            # file opens with ~15% of its pages on the freelist. That is build
            # residue, not fragmentation an operator can act on, and the
            # database is empty here — compact it now, where a VACUUM costs
            # milliseconds, so a brand-new store never advises a vacuum.
            fresh = SCHEMA_VERSION >= 3 and not self._table_exists(conn, "schema_versions")
            self._apply_versioned_migrations(conn)
            self._fresh_build = fresh
            if fresh and self.db_path != ":memory:":
                conn.execute("VACUUM")

    # ------------------------------------------------------ schema versioning
    # v1/v2 live in migrations/*.sql (ledger ``schema_migration``). v3 onward
    # are applied here: one BEGIN IMMEDIATE transaction per version, recorded
    # in ``schema_versions``. Rollback-safe (a failed statement aborts the
    # whole version), idempotent (a recorded version with all its objects is
    # a no-op), and fail-closed (newer-than-supported versions and
    # ledger/object disagreements raise typed errors instead of guessing).

    @staticmethod
    def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
        return (
            conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone()
            is not None
        )

    @staticmethod
    def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
        return any(str(row["name"]) == column for row in conn.execute(f"PRAGMA table_info({table})"))  # noqa: S608

    def _apply_versioned_migrations(self, conn: sqlite3.Connection) -> None:
        recorded = 0
        recorded_versions: set[int] = set()
        if self._table_exists(conn, "schema_versions"):
            rows = conn.execute("SELECT version FROM schema_versions").fetchall()
            recorded_versions = {int(row["version"]) for row in rows}
            recorded = max(recorded_versions) if recorded_versions else 0
        if recorded > SCHEMA_VERSION:
            raise SchemaVersionTooNew(
                f"database schema is v{recorded}, newer than this build supports (v{SCHEMA_VERSION}); refusing to open"
            )
        if recorded < 3:
            if SCHEMA_VERSION < 3:
                # Capped below v3 (tests building genuine pre-v3 fixtures):
                # leave the store exactly as v1/v2, including no
                # schema_versions ledger.
                return
            present = [name for name in _SCHEMA_V3_TABLES if self._table_exists(conn, name)]
            if present:
                raise SchemaStateError(
                    f"v3 tables exist without a schema_versions record: {', '.join(present)}; "
                    "refusing to guess the schema state"
                )
            self._migrate_v3(conn)
            recorded = 3
            recorded_versions.add(3)
        # Ledger/object consistency, fail-closed: every version from 3 to the
        # recorded maximum must have its ledger row AND its objects.
        missing_records = [version for version in range(3, recorded + 1) if version not in recorded_versions]
        if missing_records:
            raise SchemaStateError(
                f"schema_versions is missing the record(s) {missing_records} while v{recorded} is recorded; "
                "refusing to open an inconsistent store"
            )
        missing = [name for name in _SCHEMA_V3_TABLES if not self._table_exists(conn, name)]
        if missing:
            raise SchemaStateError(
                f"schema_versions records v3 but tables are missing: {', '.join(missing)}; "
                "refusing to open an inconsistent store"
            )
        has_failure_reason = self._column_exists(conn, "unresolved_refs", "failure_reason")
        if recorded >= 4 and not has_failure_reason:
            raise SchemaStateError(
                "schema_versions records v4 but unresolved_refs.failure_reason is missing; "
                "refusing to open an inconsistent store"
            )
        if recorded < 4 and has_failure_reason:
            raise SchemaStateError(
                "unresolved_refs.failure_reason exists without a v4 schema_versions record; "
                "refusing to guess the schema state"
            )
        if SCHEMA_VERSION >= 4 and recorded == 3:
            self._migrate_v4(conn)
            recorded = 4
        self._check_v5_objects(conn, recorded)
        self._apply_v5_and_v6(conn, recorded)

    def _apply_v5_and_v6(self, conn: sqlite3.Connection, recorded: int) -> None:
        if SCHEMA_VERSION >= 5 and recorded == 4:
            self._migrate_v5(conn)
            recorded = 5
        self._check_v6_objects(conn, recorded)
        if SCHEMA_VERSION >= 6 and recorded == 5:
            self._migrate_v6(conn)
            recorded = 6
        self._check_v7_objects(conn, recorded)
        if SCHEMA_VERSION >= 7 and recorded == 6:
            self._migrate_v7(conn)
            recorded = 7
        self._check_v8_objects(conn, recorded)
        if SCHEMA_VERSION >= 8 and recorded == 7:
            self._migrate_v8(conn)
            recorded = 8
        self._check_v9_objects(conn, recorded)
        if SCHEMA_VERSION >= 9 and recorded == 8:
            self._migrate_v9(conn)
            recorded = 9
        self._check_v10_objects(conn, recorded)
        if SCHEMA_VERSION >= 10 and recorded == 9:
            self._migrate_v10(conn)

    def _check_v5_objects(self, conn: sqlite3.Connection, recorded: int) -> None:
        """Ledger ↔ object consistency for the v5 node_leases table (fail-closed)."""
        has_node_leases = self._table_exists(conn, "node_leases")
        if recorded >= 5 and not has_node_leases:
            raise SchemaStateError(
                "schema_versions records v5 but the node_leases table is missing; "
                "refusing to open an inconsistent store"
            )
        if 3 <= recorded < 5 and has_node_leases:
            raise SchemaStateError(
                "node_leases exists without a v5 schema_versions record; refusing to guess the schema state"
            )

    def _migrate_v3(self, conn: sqlite3.Connection) -> None:
        try:
            with self.transaction() as tx:
                tx.execute(
                    "CREATE TABLE schema_versions ("
                    "    version INTEGER PRIMARY KEY,"
                    "    applied_at TEXT NOT NULL,"
                    "    description TEXT"
                    ")"
                )
                # Backfill the file-based v1/v2 history into the versioned
                # ledger so schema_versions alone answers "what version am I".
                tx.execute(
                    "INSERT INTO schema_versions (version, applied_at, description) "
                    "SELECT version, applied_at, name FROM schema_migration WHERE version < 3"
                )
                for statement in _SCHEMA_V3_STATEMENTS:
                    tx.execute(statement)
                tx.execute(
                    "INSERT INTO schema_versions (version, applied_at, description) VALUES (3, ?, ?)",
                    (_now_iso(), _SCHEMA_V3_DESCRIPTION),
                )
        except StoreError:
            raise
        except sqlite3.Error as error:
            raise MigrationError(f"schema migration to v3 failed and was rolled back: {error}") from error

    def _migrate_v4(self, conn: sqlite3.Connection) -> None:
        """v3 -> v4 (audit-final-v020 F4): one additive column, one transaction."""
        try:
            with self.transaction() as tx:
                for statement in _SCHEMA_V4_STATEMENTS:
                    tx.execute(statement)
                tx.execute(
                    "INSERT INTO schema_versions (version, applied_at, description) VALUES (4, ?, ?)",
                    (_now_iso(), _SCHEMA_V4_DESCRIPTION),
                )
        except StoreError:
            raise
        except sqlite3.Error as error:
            raise MigrationError(f"schema migration to v4 failed and was rolled back: {error}") from error

    def _migrate_v5(self, conn: sqlite3.Connection) -> None:
        """v4 -> v5 (W17 SUB-138): the additive node_leases table, one transaction."""
        try:
            with self.transaction() as tx:
                for statement in _SCHEMA_V5_STATEMENTS:
                    tx.execute(statement)
                tx.execute(
                    "INSERT INTO schema_versions (version, applied_at, description) VALUES (5, ?, ?)",
                    (_now_iso(), _SCHEMA_V5_DESCRIPTION),
                )
        except StoreError:
            raise
        except sqlite3.Error as error:
            raise MigrationError(f"schema migration to v5 failed and was rolled back: {error}") from error

    def _check_v6_objects(self, conn: sqlite3.Connection, recorded: int) -> None:
        """Ledger ↔ object consistency for the v6 retrieval objects (fail-closed).

        Schema v8 drops ``symbols.name_tail`` (computed at query time), so the
        v6 check only applies to stores that have not yet reached v8.
        """
        has_name_tail = self._column_exists(conn, "symbols", "name_tail")
        has_watch = self._table_exists(conn, "symbols_watch")
        if 6 <= recorded < 8 and not has_name_tail:
            raise SchemaStateError(
                "schema_versions records v6 but symbols.name_tail is missing; refusing to open an inconsistent store"
            )
        if recorded >= 6 and not has_watch:
            raise SchemaStateError(
                "schema_versions records v6 but the symbols_watch table is missing; "
                "refusing to open an inconsistent store"
            )
        if 3 <= recorded < 6 and has_name_tail:
            raise SchemaStateError(
                "symbols.name_tail exists without a v6 schema_versions record; refusing to guess the schema state"
            )
        if 3 <= recorded < 6 and has_watch:
            raise SchemaStateError(
                "symbols_watch exists without a v6 schema_versions record; refusing to guess the schema state"
            )

    def _migrate_v6(self, conn: sqlite3.Connection) -> None:
        """v5 -> v6 (TASK2 WS-B SUB-160): additive retrieval columns/indexes +
        the trigger-driven symbols_watch counter, one transaction."""
        try:
            with self.transaction() as tx:
                for statement in _SCHEMA_V6_STATEMENTS:
                    tx.execute(statement)
                tx.execute(
                    "INSERT INTO schema_versions (version, applied_at, description) VALUES (6, ?, ?)",
                    (_now_iso(), _SCHEMA_V6_DESCRIPTION),
                )
        except StoreError:
            raise
        except sqlite3.Error as error:
            raise MigrationError(f"schema migration to v6 failed and was rolled back: {error}") from error

    @staticmethod
    def _index_exists(conn: sqlite3.Connection, name: str) -> bool:
        return (
            conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = ?", (name,)).fetchone()
            is not None
        )

    def _check_v7_objects(self, conn: sqlite3.Connection, recorded: int) -> None:
        """Ledger ↔ object consistency for the v7 index diet (fail-closed):
        a v7 record means the dieted indexes are gone; a pre-v7 record means
        they are still present."""
        present = [name for name in _SCHEMA_V7_DROPPED_INDEXES if self._index_exists(conn, name)]
        if recorded >= 7 and present:
            raise SchemaStateError(
                f"schema_versions records v7 but dieted indexes still exist: {', '.join(present)}; "
                "refusing to open an inconsistent store"
            )
        if 3 <= recorded < 7 and len(present) != len(_SCHEMA_V7_DROPPED_INDEXES):
            missing = [name for name in _SCHEMA_V7_DROPPED_INDEXES if name not in present]
            raise SchemaStateError(
                f"schema_versions records v{recorded} but pre-v7 indexes are missing: {', '.join(missing)}; "
                "refusing to guess the schema state"
            )

    def _migrate_v7(self, conn: sqlite3.Connection) -> None:
        """v6 -> v7 (W-A index diet): drop three redundant indexes, one transaction."""
        try:
            with self.transaction() as tx:
                for statement in _SCHEMA_V7_STATEMENTS:
                    tx.execute(statement)
                tx.execute(
                    "INSERT INTO schema_versions (version, applied_at, description) VALUES (7, ?, ?)",
                    (_now_iso(), _SCHEMA_V7_DESCRIPTION),
                )
        except StoreError:
            raise
        except sqlite3.Error as error:
            raise MigrationError(f"schema migration to v7 failed and was rolled back: {error}") from error

    def _check_v8_objects(self, conn: sqlite3.Connection, recorded: int) -> None:
        """Ledger ↔ object consistency for the v8 interning tables (fail-closed)."""
        has_paths = self._table_exists(conn, "paths")
        has_nodes = self._table_exists(conn, "nodes")
        has_kinds = self._table_exists(conn, "kinds")
        states = (("paths", has_paths), ("nodes", has_nodes), ("kinds", has_kinds))
        if recorded >= 8 and not (has_paths and has_nodes and has_kinds):
            missing = [name for name, present_state in states if not present_state]
            raise SchemaStateError(
                f"schema_versions records v8 but interning tables are missing: {', '.join(missing)}; "
                "refusing to open an inconsistent store"
            )
        if 3 <= recorded < 8 and (has_paths or has_nodes or has_kinds):
            present = [name for name, present_state in states if present_state]
            raise SchemaStateError(
                f"interning tables exist without a v8 schema_versions record: {', '.join(present)}; "
                "refusing to guess the schema state"
            )

    def _migrate_v8(self, conn: sqlite3.Connection) -> None:
        """v7 -> v8 (W-A phase 2): intern paths/nodes/kinds, drop derived columns,
        rebuild v3 tables with integer FKs, one transaction."""
        try:
            with self.transaction() as tx:
                for statement in _SCHEMA_V8_STATEMENTS:
                    tx.execute(statement)
                tx.execute(
                    "INSERT INTO schema_versions (version, applied_at, description) VALUES (8, ?, ?)",
                    (_now_iso(), _SCHEMA_V8_DESCRIPTION),
                )
        except StoreError:
            raise
        except sqlite3.Error as error:
            raise MigrationError(f"schema migration to v8 failed and was rolled back: {error}") from error

    def _check_v9_objects(self, conn: sqlite3.Connection, recorded: int) -> None:
        """Ledger ↔ object consistency for the v9 unresolved_refs diet (fail-closed).

        At v9+ the interning table exists and ``unresolved_refs`` carries
        ``first_seen_id`` instead of ``first_seen``/``name_tail``; below v9 the
        opposite. A store that disagrees either way is not guessed at.
        """
        has_first_seen = self._table_exists(conn, "first_seen")
        if recorded >= 9:
            if not has_first_seen:
                raise SchemaStateError(
                    "schema_versions records v9 but the first_seen table is missing; "
                    "refusing to open an inconsistent store"
                )
            stale = [
                column
                for column in ("first_seen", "name_tail")
                if self._column_exists(conn, "unresolved_refs", column)
            ]
            if stale:
                raise SchemaStateError(
                    f"schema_versions records v9 but unresolved_refs still has {stale}; "
                    "refusing to open an inconsistent store"
                )
        elif has_first_seen or self._column_exists(conn, "unresolved_refs", "first_seen_id"):
            raise SchemaStateError(
                "first_seen/first_seen_id exists without a v9 schema_versions record; "
                "refusing to guess the schema state"
            )

    def _migrate_v9(self, conn: sqlite3.Connection) -> None:
        """v8 -> v9 (W-C): intern first_seen, drop the derived name_tail, one transaction."""
        try:
            with self.transaction() as tx:
                for statement in _SCHEMA_V9_STATEMENTS:
                    tx.execute(statement)
                tx.execute(
                    "INSERT INTO schema_versions (version, applied_at, description) VALUES (9, ?, ?)",
                    (_now_iso(), _SCHEMA_V9_DESCRIPTION),
                )
        except StoreError:
            raise
        except sqlite3.Error as error:
            raise MigrationError(f"schema migration to v9 failed and was rolled back: {error}") from error

    def _check_v10_objects(self, conn: sqlite3.Connection, recorded: int) -> None:
        """Ledger ↔ object consistency for the v10 nodes index (fail-closed).

        v10 adds nothing but the UNIQUE constraint on ``nodes.node_id``, so the
        observable difference is the index. A store that claims v10 without it —
        or has it below v10 — is not guessed at.
        """
        has_index = bool(
            conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'index' AND tbl_name = 'nodes' "
                "AND name NOT LIKE 'sqlite_autoindex%' "
                "AND sql LIKE '%node_id%'"
            ).fetchone()
        )
        if recorded >= 10 and not has_index:
            raise SchemaStateError(
                "schema_versions records v10 but nodes.node_id has no index; "
                "refusing to open an inconsistent store"
            )
        if recorded < 10 and has_index:
            raise SchemaStateError(
                "nodes.node_id is indexed without a v10 schema_versions record; "
                "refusing to guess the schema state"
            )

    def _migrate_v10(self, conn: sqlite3.Connection) -> None:
        """v9 -> v10: rebuild ``nodes`` with node_id UNIQUE (one transaction)."""
        try:
            with self.transaction() as tx:
                for statement in _SCHEMA_V10_STATEMENTS:
                    tx.execute(statement)
                tx.execute(
                    "INSERT INTO schema_versions (version, applied_at, description) VALUES (10, ?, ?)",
                    (_now_iso(), _SCHEMA_V10_DESCRIPTION),
                )
        except StoreError:
            raise
        except sqlite3.Error as error:
            raise MigrationError(f"schema migration to v10 failed and was rolled back: {error}") from error

    def applied_migrations(self) -> list[int]:
        with self.read() as conn:
            return sorted(int(row["version"]) for row in conn.execute("SELECT version FROM schema_migration"))

    def table_names(self) -> set[str]:
        with self.read() as conn:
            rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
            return {str(row["name"]) for row in rows}

    # ---------------------------------------------------------------- events

    def insert_event(
        self,
        conn: sqlite3.Connection,
        *,
        event_id: str,
        kind: str,
        event_type: str,
        knowledge_affecting: bool,
        actor: str,
        occurred_at: str,
        payload: Mapping[str, Any],
        node_id: str | None = None,
        domain: str | None = None,
        source_version_id: str | None = None,
        node_version: int | None = None,
        idempotency_key: str | None = None,
    ) -> EventRow:
        """Append one event inside an open transaction and return its identity.

        The payload is quantized at this serialization boundary (every Decimal
        score to 12 dp, ``ROUND_HALF_EVEN``) before it is persisted or hashed.
        The chain anchor in ``system_state`` (expected head hash and event
        count) is updated in the same transaction.
        """
        previous = conn.execute(
            "SELECT event_seq, event_hash FROM event_log ORDER BY event_seq DESC LIMIT 1"
        ).fetchone()
        event_seq = int(previous["event_seq"]) + 1 if previous is not None else 1
        prev_event_hash = str(previous["event_hash"]) if previous is not None else None
        knowledge_seq: int | None = None
        if knowledge_affecting:
            current = conn.execute("SELECT MAX(knowledge_seq) AS maximum FROM event_log").fetchone()
            knowledge_seq = int(current["maximum"] or 0) + 1
        payload_json = canonical_json(storage_payload(payload))
        recorded_at = _now_iso()
        event_hash = _digest(
            _hash_input(
                event_seq=event_seq,
                event_id=event_id,
                kind=kind,
                event_type=event_type,
                knowledge_affecting=knowledge_affecting,
                knowledge_seq=knowledge_seq,
                node_id=node_id,
                domain=domain,
                source_version_id=source_version_id,
                node_version=node_version,
                actor=actor,
                occurred_at=occurred_at,
                recorded_at=recorded_at,
                payload_json=payload_json,
                idempotency_key=idempotency_key,
                prev_event_hash=prev_event_hash,
            )
        )
        conn.execute(
            "INSERT INTO event_log (event_seq, event_id, kind, event_type, knowledge_affecting, knowledge_seq, "
            "node_id, domain, source_version_id, node_version, actor, occurred_at, recorded_at, payload_json, "
            "prev_event_hash, event_hash, idempotency_key) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                event_seq,
                event_id,
                kind,
                event_type,
                int(knowledge_affecting),
                knowledge_seq,
                node_id,
                domain,
                source_version_id,
                node_version,
                actor,
                occurred_at,
                recorded_at,
                payload_json,
                prev_event_hash,
                event_hash,
                idempotency_key,
            ),
        )
        count = self._chain_event_count(conn, previous)
        for key, value in (("chain_head_hash", event_hash), ("chain_event_count", str(count))):
            conn.execute(
                "INSERT INTO system_state (key, value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                (key, value, recorded_at),
            )
        return EventRow(
            event_seq=event_seq,
            event_id=event_id,
            knowledge_seq=knowledge_seq,
            node_version=node_version,
            prev_event_hash=prev_event_hash,
            event_hash=event_hash,
        )

    @staticmethod
    def _chain_event_count(conn: sqlite3.Connection, previous: sqlite3.Row | None) -> int:
        """Anchor-incremented event count for the insert path (S1).

        The persisted ``chain_event_count`` anchor plus one, read O(1) from
        ``system_state`` inside the same transaction — replacing the per-insert
        ``COUNT(*)`` scan over ``event_log`` (O(N) per write, O(N^2) over the
        store's lifetime). The scan survives only as the one-time bootstrap
        for pre-anchor legacy stores; the first event needs no scan at all.
        """
        anchor_row = conn.execute("SELECT value FROM system_state WHERE key = 'chain_event_count'").fetchone()
        if anchor_row is not None:
            return int(str(anchor_row["value"])) + 1
        if previous is None:
            return 1
        return int(conn.execute("SELECT COUNT(*) AS total FROM event_log").fetchone()["total"])

    def _row_hash(self, row: sqlite3.Row) -> str:
        return _digest(
            _hash_input(
                event_seq=int(row["event_seq"]),
                event_id=str(row["event_id"]),
                kind=str(row["kind"]),
                event_type=str(row["event_type"]),
                knowledge_affecting=bool(row["knowledge_affecting"]),
                knowledge_seq=row["knowledge_seq"],
                node_id=row["node_id"],
                domain=row["domain"],
                source_version_id=row["source_version_id"],
                node_version=row["node_version"],
                actor=str(row["actor"]),
                occurred_at=str(row["occurred_at"]),
                recorded_at=str(row["recorded_at"]),
                payload_json=str(row["payload_json"]),
                idempotency_key=row["idempotency_key"],
                prev_event_hash=row["prev_event_hash"],
            )
        )

    def verify_chain(self, *, incremental: bool = False, write_checkpoint: bool = True) -> ChainReport:
        """Re-derive the hash chain and report the first broken link.

        Cross-checks the persisted anchor (``chain_head_hash`` /
        ``chain_event_count`` in ``system_state``) so a truncated tail is
        detected, plus every completed journal's ``audit_event_seq``. The log
        is streamed in fixed-size batches (S2): peak memory is O(1) in chain
        length (the old ``fetchall()`` peaked near 1 GiB at 160k events).

        ``incremental=True`` (TASK1-PUSH200 P2) re-verifies only the tail
        beyond the sidecar checkpoint of the last successful full verify; the
        checkpoint row is re-derived (O(1) anchor) so a foreign or stale
        sidecar fails closed into a full verify. Scope disclosure: history at
        or below the checkpoint is attested by that earlier full pass —
        forensic audits must stay with the default full mode.
        """
        checkpoint = self._valid_chain_checkpoint() if incremental else None
        base_seq = int(checkpoint["seq"]) if checkpoint is not None else 0
        base_count = int(checkpoint["checked"]) if checkpoint is not None else 0
        prev_event_hash: str | None = str(checkpoint["hash"]) if checkpoint is not None else None
        with self.read() as conn:
            cursor, anchor, audit_events = self._chain_audit_reads(conn, base_seq)
            head_hash: str | None = prev_event_hash
            checked = 0
            last_seq: int | None = None
            bad_seq: int | None = None
            while not bad_seq:
                rows = cursor.fetchmany(_VERIFY_CHAIN_BATCH)
                if not rows:
                    break
                for row in rows:
                    if row["prev_event_hash"] != prev_event_hash or self._row_hash(row) != row["event_hash"]:
                        bad_seq = int(row["event_seq"])
                        break
                    prev_event_hash = str(row["event_hash"])
                    head_hash = prev_event_hash
                    checked += 1
                    last_seq = int(row["event_seq"])
            if bad_seq is not None:
                return ChainReport(ok=False, checked=checked, first_bad_seq=bad_seq)
            expected_count = anchor.get("chain_event_count")
            if expected_count is not None and int(expected_count) != base_count + checked:
                return ChainReport(ok=False, checked=checked, first_bad_seq=base_count + checked + 1)
            expected_head = anchor.get("chain_head_hash")
            if expected_head is not None and expected_head != head_hash:
                return ChainReport(ok=False, checked=checked, first_bad_seq=last_seq)
            if checked and not anchor:
                # Events exist but the anchor is missing entirely: fail closed.
                return ChainReport(ok=False, checked=checked, first_bad_seq=None)
            journal_failure = self._verify_journal_links(conn, audit_events, checked, min_seq=base_seq)
            if journal_failure is not None:
                return journal_failure
        report = ChainReport(ok=True, checked=checked, first_bad_seq=None)
        if last_seq is not None and write_checkpoint:
            self._write_chain_checkpoint(seq=last_seq, head=str(head_hash), checked=base_count + checked)
        return report

    # ------------------------------------------- chain checkpoint sidecar

    @staticmethod
    def _chain_audit_reads(
        conn: sqlite3.Connection, base_seq: int
    ) -> tuple[sqlite3.Cursor, dict[str, str], dict[int, str]]:
        """The three verify reads: tail rows, the persisted anchor, audit ids."""
        cursor = conn.execute("SELECT * FROM event_log WHERE event_seq > ? ORDER BY event_seq", (base_seq,))
        anchor = {
            str(row["key"]): str(row["value"])
            for row in conn.execute(
                "SELECT key, value FROM system_state WHERE key IN ('chain_head_hash', 'chain_event_count')"
            )
        }
        audit_events = {
            int(row["event_seq"]): str(row["event_id"])
            for row in conn.execute(
                "SELECT event_seq, event_id FROM event_log WHERE kind = 'audit' AND event_seq > ?",
                (base_seq,),
            )
        }
        return cursor, anchor, audit_events

    def _chain_checkpoint_path(self) -> Path:
        return Path(self.db_path + _CHAIN_CHECKPOINT_SUFFIX)

    @staticmethod
    def _chain_checkpoint_disabled() -> bool:
        return os.environ.get(_NO_CHAIN_CHECKPOINT_ENV) == "1"

    def _valid_chain_checkpoint(self) -> dict[str, Any] | None:
        """Load the sidecar and re-derive its anchor row — O(1) tamper check.

        Returns None (caller falls back to a full verify) for a missing,
        corrupt, disabled, or non-matching checkpoint: a checkpoint is only
        ever an acceleration hint, never a substitute for derivation.
        """
        if self._chain_checkpoint_disabled() or self.db_path == ":memory:":
            return None
        try:
            data = json.loads(self._chain_checkpoint_path().read_text())
            seq, head, checked = int(data["seq"]), str(data["hash"]), int(data["checked"])
        except OSError, ValueError, KeyError, TypeError:
            return None
        with self.read() as conn:
            row = conn.execute("SELECT * FROM event_log WHERE event_seq = ?", (seq,)).fetchone()
        if row is None or self._row_hash(row) != head:
            return None
        return {"seq": seq, "hash": head, "checked": checked}

    def _write_chain_checkpoint(self, *, seq: int, head: str, checked: int) -> None:
        """Persist the verified tip atomically (tmp+rename, 0600).

        Best-effort on purpose: an unwritable sidecar must never fail an
        audit that just succeeded. A sidecar already covering this head is
        left untouched so polling verifiers never churn the file.
        """
        if self._chain_checkpoint_disabled() or self.db_path == ":memory:":
            return
        path = self._chain_checkpoint_path()
        try:
            existing = json.loads(path.read_text())
            if int(existing["seq"]) == seq and str(existing["hash"]) == head:
                return
        except OSError, ValueError, KeyError, TypeError:
            pass
        tmp = path.with_name(path.name + ".tmp")
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as handle:
                json.dump(
                    {
                        "seq": seq,
                        "hash": head,
                        "checked": checked,
                        "verified_at": datetime.now(UTC).isoformat(),
                    },
                    handle,
                    sort_keys=True,
                )
            os.replace(tmp, path)
        except OSError:  # sidecar is a hint; the verify result already stands
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass

    @staticmethod
    def _verify_journal_links(
        conn: sqlite3.Connection, audit_events: dict[int, str], checked: int, *, min_seq: int = 0
    ) -> ChainReport | None:
        """Cross-check completed journals against audit events (streamed)."""
        journal_cursor = conn.execute(
            "SELECT audit_event_id, audit_event_seq FROM invocation_journal "
            "WHERE status = 'complete' AND audit_event_seq IS NOT NULL AND audit_event_seq > ?",
            (min_seq,),
        )
        while True:
            journals = journal_cursor.fetchmany(_VERIFY_CHAIN_BATCH)
            if not journals:
                return None
            for journal in journals:
                audit_event_seq = int(journal["audit_event_seq"])
                if audit_events.get(audit_event_seq) != str(journal["audit_event_id"]):
                    return ChainReport(ok=False, checked=checked, first_bad_seq=audit_event_seq)
        return None  # unreachable: the empty batch returns above

    # ------------------------------------------------------- domain mutations

    def _node_version(self, conn: sqlite3.Connection, node_id: str) -> int:
        row = conn.execute("SELECT MAX(version) AS version FROM node_revision WHERE node_id = ?", (node_id,)).fetchone()
        return int(row["version"] or 0)

    def append_domain(
        self,
        event: Event,
        *,
        idempotency_key: str,
        expected_version: int | None = None,
    ) -> DomainReceipt:
        """Append one domain event, deduplicating on *idempotency_key*."""
        with self.transaction() as conn:
            existing = conn.execute(
                "SELECT event_id, event_seq, node_version, knowledge_seq, payload_json FROM event_log "
                "WHERE idempotency_key = ? AND kind = 'domain'",
                (idempotency_key,),
            ).fetchone()
            if existing is not None:
                if self._conflicting_reuse(conn, idempotency_key, event, str(existing["payload_json"])):
                    raise IdempotencyConflict(
                        f"idempotency key {idempotency_key!r} is already bound to a different request "
                        f"(stored event {str(existing['event_id'])!r}); refusing to silently drop this write"
                    )
                return DomainReceipt(
                    domain_event_id=str(existing["event_id"]),
                    event_seq=int(existing["event_seq"]),
                    node_version=int(existing["node_version"] or 0),
                    knowledge_seq=existing["knowledge_seq"],
                    idempotent_replay=True,
                )

            current_version = self._node_version(conn, event.node_id)
            if event.kind in _NODE_REQUIRED_KINDS and current_version == 0:
                raise InvalidRelation(f"{event.kind.value} references unknown node {event.node_id!r}")
            if expected_version is not None and expected_version != current_version:
                raise VersionConflict(
                    f"expected node version {expected_version} but {event.node_id!r} is at {current_version}"
                )
            if event.kind is EventKind.RELATION_ADD:
                relation = event.relation
                if relation is None:  # pragma: no cover - guaranteed by Event validation
                    raise InvalidRelation("relation.add event carried no relation")
                if self._node_version(conn, relation.target_node_id) == 0:
                    raise InvalidRelation(f"relation target {relation.target_node_id!r} does not exist")

            node_version = current_version + 1 if event.kind in _VERSION_BUMPING_KINDS else current_version
            row = self.insert_event(
                conn,
                event_id=event.event_id,
                kind="domain",
                event_type=event.kind.value,
                knowledge_affecting=event.knowledge_affecting,
                actor=event.actor,
                occurred_at=event.occurred_at.isoformat(),
                payload=event.model_dump(mode="python"),
                node_id=event.node_id,
                domain=event.domain.value,
                source_version_id=event.source_version_id,
                node_version=node_version,
                idempotency_key=idempotency_key,
            )
            self._materialize(conn, event, node_version=node_version, event_seq=row.event_seq)
            return DomainReceipt(
                domain_event_id=event.event_id,
                event_seq=row.event_seq,
                node_version=node_version,
                knowledge_seq=row.knowledge_seq,
                idempotent_replay=False,
            )

    @staticmethod
    def _conflicting_reuse(
        conn: sqlite3.Connection, idempotency_key: str, event: Event, stored_payload_json: str
    ) -> bool:
        """Decide whether an idempotency-key hit is a genuine retry or a collision.

        The request fingerprint (``_event_request_fingerprint``) strips
        per-attempt identity and environmental context — source version,
        record timestamps, node version — so a genuine retry and a deliberate
        re-assertion like ``ensure_roots`` under a newer source version replay.
        Identical fingerprints replay.

        Some callers legitimately retry with drifting *substance* — an
        improvement re-apply re-derives the node from its new version. Those
        flows journal every attempt, so a retry is proven when two or more
        audited invocations under this key (the stored write's and the current
        one) carry a single identical ``request_hash``. Anything else — raw
        writes with no journals, or journals that disagree — is a collision
        and must fail loud rather than silently drop the write (finding F3).
        """
        stored = json.loads(stored_payload_json)
        if _event_request_fingerprint(stored) == _event_request_fingerprint(event.model_dump(mode="python")):
            return False
        rows = conn.execute(
            "SELECT request_hash FROM invocation_journal WHERE effective_idempotency_key = ?",
            (idempotency_key,),
        ).fetchall()
        distinct_hashes = {str(row["request_hash"]) for row in rows}
        return len(rows) < 2 or len(distinct_hashes) != 1

    def _materialize(self, conn: sqlite3.Connection, event: Event, *, node_version: int, event_seq: int) -> None:
        if event.kind is EventKind.NODE_UPSERT and event.node is not None:
            self._insert_revision(conn, event.node, node_version=node_version, event_seq=event_seq)
        elif event.kind is EventKind.NODE_RETIRE and event.node is not None:
            retired = event.node.model_copy(
                update={"version": node_version, "lifecycle_status": LifecycleStatus.SUPERSEDED}
            )
            self._insert_revision(conn, retired, node_version=node_version, event_seq=event_seq)
        elif event.kind is EventKind.EVIDENCE_APPEND and event.evidence is not None:
            evidence = event.evidence
            conn.execute(
                "INSERT INTO evidence (evidence_id, node_id, source_version_id, source_uri, observed_at, "
                "event_seq, payload_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    evidence.evidence_id,
                    evidence.node_id,
                    evidence.source_version_id,
                    evidence.source_uri,
                    evidence.observed_at.isoformat(),
                    event_seq,
                    canonical_json(storage_payload(evidence.model_dump(mode="python"))),
                ),
            )
        elif event.kind is EventKind.RELATION_ADD and event.relation is not None:
            relation = event.relation
            conn.execute(
                "INSERT INTO node_relation (event_seq, source_node_id, target_node_id, relation, valid_from, "
                "valid_to) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    event_seq,
                    relation.source_node_id,
                    relation.target_node_id,
                    relation.kind.value,
                    relation.valid_from.isoformat() if relation.valid_from else None,
                    relation.valid_to.isoformat() if relation.valid_to else None,
                ),
            )

    def _insert_revision(self, conn: sqlite3.Connection, node: Node, *, node_version: int, event_seq: int) -> None:
        revision = node.model_copy(update={"version": node_version})
        conn.execute(
            "INSERT INTO node_revision (node_id, version, domain, kind, parent_id, lifecycle_status, "
            "source_version_id, created_at, event_seq, payload_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                revision.node_id,
                node_version,
                revision.domain.value,
                revision.kind.value,
                revision.parent_id,
                revision.lifecycle_status.value,
                revision.source_version_id,
                revision.created_at.isoformat(),
                event_seq,
                canonical_json(storage_payload(revision.model_dump(mode="python"))),
            ),
        )

    # -------------------------------------------------------------- read side

    def replay_domain(self) -> Iterator[Event]:
        """Replay every domain event in global ``event_seq`` order."""
        with self.read() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM event_log WHERE kind = 'domain' ORDER BY event_seq"
            ).fetchall()
        return iter([Event.model_validate(json.loads(str(row["payload_json"]))) for row in rows])

    def current_node(self, node_id: str) -> Node | None:
        with self.read() as conn:
            row = conn.execute(
                "SELECT payload_json FROM node_revision WHERE node_id = ? ORDER BY version DESC LIMIT 1",
                (node_id,),
            ).fetchone()
        if row is None:
            return None
        return Node.model_validate(json.loads(str(row["payload_json"])))

    def node_version(self, node_id: str) -> int:
        with self.read() as conn:
            return self._node_version(conn, node_id)

    def get_evidence(self, evidence_id: str) -> Evidence | None:
        with self.read() as conn:
            row = conn.execute("SELECT payload_json FROM evidence WHERE evidence_id = ?", (evidence_id,)).fetchone()
        if row is None:
            return None
        return Evidence.model_validate(json.loads(str(row["payload_json"])))

    def relations_from(self, node_id: str) -> list[Relation]:
        with self.read() as conn:
            rows = conn.execute(
                "SELECT source_node_id, target_node_id, relation, valid_from, valid_to FROM node_relation "
                "WHERE source_node_id = ? ORDER BY relation_seq",
                (node_id,),
            ).fetchall()
        return [
            Relation(
                kind=RelationKind(str(row["relation"])),
                source_node_id=str(row["source_node_id"]),
                target_node_id=str(row["target_node_id"]),
                valid_from=datetime.fromisoformat(str(row["valid_from"])) if row["valid_from"] else None,
                valid_to=datetime.fromisoformat(str(row["valid_to"])) if row["valid_to"] else None,
            )
            for row in rows
        ]

    def event_high_watermark(self) -> int:
        with self.read() as conn:
            row = conn.execute("SELECT MAX(event_seq) AS maximum FROM event_log").fetchone()
        return int(row["maximum"] or 0)

    def knowledge_high_watermark(self) -> int:
        with self.read() as conn:
            row = conn.execute("SELECT MAX(knowledge_seq) AS maximum FROM event_log").fetchone()
        return int(row["maximum"] or 0)

    def event_sequences(self) -> list[int]:
        with self.read() as conn:
            return [int(row["event_seq"]) for row in conn.execute("SELECT event_seq FROM event_log ORDER BY event_seq")]

    def event_count(self) -> int:
        return self._scalar("SELECT COUNT(*) AS total FROM event_log")

    def domain_event_count(self) -> int:
        return self._scalar("SELECT COUNT(*) AS total FROM event_log WHERE kind = 'domain'")

    def audit_event_count(self) -> int:
        return self._scalar("SELECT COUNT(*) AS total FROM event_log WHERE kind = 'audit'")

    def evidence_count(self) -> int:
        return self._scalar("SELECT COUNT(*) AS total FROM evidence")

    def source_version_count(self) -> int:
        return self._scalar("SELECT COUNT(*) AS total FROM source_version")

    def _scalar(self, sql: str) -> int:
        with self.read() as conn:
            row = conn.execute(sql).fetchone()
        return int(row["total"] or 0)

    # ----------------------------------------------------- publish capacity

    def estimate_publish_bytes(
        self,
        *,
        extra_payload_bytes: int = 0,
        extra_nodes: int = 0,
        extra_edges: int = 0,
    ) -> int:
        """Conservative upper estimate of the next published ``graph.json`` size.

        Final flow audit F-3: the write-side guard and the readiness capacity
        report share this estimate. It is built from the store alone — the
        canonical ``payload_json`` length of every live latest revision plus a
        fixed per-node/per-edge overhead — so it never reads the projection
        and never under-counts the real artifact (calibrated against the
        frozen corpus: estimate ≈ 1.6× the real ``graph.json``, always above
        it). ``extra_*`` price in a prospective write before it commits.
        """
        with self.read() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n, COALESCE(SUM(LENGTH(nr.payload_json)), 0) AS bytes, "
                "COALESCE(MAX(LENGTH(nr.node_id)), 0) AS max_id "
                "FROM node_revision nr "
                "JOIN (SELECT node_id, MAX(version) AS v FROM node_revision GROUP BY node_id) latest "
                "ON latest.node_id = nr.node_id AND latest.v = nr.version "
                "WHERE json_extract(nr.payload_json, '$.lifecycle_status') != 'superseded'"
            ).fetchone()
            relations = conn.execute("SELECT COUNT(*) AS n FROM node_relation").fetchone()
        live_nodes = int(row["n"]) if row is not None else 0
        node_bytes = int(row["bytes"]) if row is not None else 0
        max_id = int(row["max_id"]) if row is not None else 0
        relation_count = int(relations["n"]) if relations is not None else 0
        # Every live node may also carry a parent edge, so the edge estimate
        # counts relations plus live nodes (fail-closed over-count).
        edges = relation_count + live_nodes + extra_edges
        return (
            node_bytes
            + extra_payload_bytes
            + PUBLISH_ESTIMATE_NODE_OVERHEAD_BYTES * (live_nodes + extra_nodes)
            + (2 * max_id + PUBLISH_ESTIMATE_EDGE_OVERHEAD_BYTES) * edges
            + PUBLISH_ESTIMATE_FIXED_BYTES
        )

    # -------------------------------------------------------- invocation state

    def insert_journal(self, conn: sqlite3.Connection, invocation: Invocation) -> None:
        conn.execute(
            "INSERT INTO invocation_journal (invocation_id, audit_event_id, operation, request_hash, actor, "
            "idempotency_key, effective_idempotency_key, started_at, heartbeat_at, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'in_progress')",
            (
                invocation.invocation_id,
                invocation.audit_event_id,
                invocation.operation,
                invocation.request_hash,
                invocation.actor,
                invocation.idempotency_key,
                invocation.idempotency_key or invocation.invocation_id,
                invocation.started_at.isoformat(),
                invocation.started_at.isoformat(),
            ),
        )

    def fetch_journal(self, conn: sqlite3.Connection, invocation_id: str) -> sqlite3.Row | None:
        return conn.execute("SELECT * FROM invocation_journal WHERE invocation_id = ?", (invocation_id,)).fetchone()

    def complete_journal(
        self,
        conn: sqlite3.Connection,
        invocation_id: str,
        *,
        outcome: Mapping[str, Any],
        audit_event_seq: int,
    ) -> None:
        conn.execute(
            "UPDATE invocation_journal SET status = 'complete', completed_at = ?, outcome_json = ?, "
            "audit_event_seq = ? WHERE invocation_id = ? AND status = 'in_progress'",
            (_now_iso(), canonical_json(storage_payload(outcome)), audit_event_seq, invocation_id),
        )

    def refresh_journal_heartbeat(self, invocation_id: str) -> None:
        """Refresh the liveness heartbeat of an in-progress journal (finding I1)."""
        with self.transaction() as conn:
            conn.execute(
                "UPDATE invocation_journal SET heartbeat_at = ? WHERE invocation_id = ? AND status = 'in_progress'",
                (_now_iso(), invocation_id),
            )

    def journal_status(self, invocation_id: str) -> str | None:
        with self.read() as conn:
            row = self.fetch_journal(conn, invocation_id)
        return None if row is None else str(row["status"])

    def journal_outcome_json(self, invocation_id: str) -> str | None:
        with self.read() as conn:
            row = self.fetch_journal(conn, invocation_id)
        if row is None or row["outcome_json"] is None:
            return None
        return str(row["outcome_json"])

    def incomplete_journals(self, stale_after_seconds: float | None = None) -> list[sqlite3.Row]:
        """In-progress journals; with a threshold, only those stale beyond it.

        Staleness is measured from the last heartbeat (falling back to
        ``started_at``), so a live invocation whose writer refreshes its
        heartbeat is never treated as crashed.
        """
        with self.read() as conn:
            rows = list(
                conn.execute("SELECT * FROM invocation_journal WHERE status = 'in_progress' ORDER BY started_at")
            )
        if stale_after_seconds is None:
            return rows
        now = datetime.now(UTC)
        stale: list[sqlite3.Row] = []
        for row in rows:
            last_seen = datetime.fromisoformat(str(row["heartbeat_at"] or row["started_at"]))
            if (now - last_seen).total_seconds() > stale_after_seconds:
                stale.append(row)
        return stale

    def domain_event_by_idempotency(self, idempotency_key: str) -> sqlite3.Row | None:
        with self.read() as conn:
            return conn.execute(
                "SELECT event_id, event_seq, node_version, knowledge_seq FROM event_log "
                "WHERE idempotency_key = ? AND kind = 'domain'",
                (idempotency_key,),
            ).fetchone()

    def fetch_event_chain_state(self, event_id: str) -> dict[str, Any] | None:
        """Read-only per-event chain evidence (additive, W14 I2 provenance).

        Returns the stored hash, the re-derived hash and the actual
        predecessor hash for one event, so the provenance verifier can check
        a single link without replaying the whole chain. ``None`` when the
        event does not exist. Never writes.
        """
        with self.read() as conn:
            row = conn.execute("SELECT * FROM event_log WHERE event_id = ?", (event_id,)).fetchone()
            if row is None:
                return None
            event_seq = int(row["event_seq"])
            predecessor = conn.execute(
                "SELECT event_hash FROM event_log WHERE event_seq = ?", (event_seq - 1,)
            ).fetchone()
        stored_hash = str(row["event_hash"])
        rederived_hash = self._row_hash(row)
        stored_prev = row["prev_event_hash"]
        actual_prev = str(predecessor["event_hash"]) if predecessor is not None else None
        return {
            "event_seq": event_seq,
            "event_id": str(row["event_id"]),
            "kind": str(row["kind"]),
            "event_type": str(row["event_type"]),
            "node_id": row["node_id"],
            "actor": str(row["actor"]),
            "source_version_id": row["source_version_id"],
            "idempotency_key": row["idempotency_key"],
            "payload_json": str(row["payload_json"]),
            "stored_hash": stored_hash,
            "rederived_hash": rederived_hash,
            "hash_ok": stored_hash == rederived_hash,
            "stored_prev": stored_prev,
            "actual_prev": actual_prev,
            "prev_ok": stored_prev == actual_prev,
        }

    # ------------------------------------------------------------- projection

    def heal_lying_projection_watermark(self) -> bool:
        """Reset the activation watermark marker when it lies ahead of the store (F-2).

        The projector's activation CAS (``active_projection_watermark`` in
        ``system_state``) rejects a generation whose knowledge watermark is
        below the active one, so out-of-order publication is impossible. A
        rebuild with a future ``upto_knowledge_seq`` poisons that marker —
        after which *no* honest rebuild can ever activate and the read model
        freezes permanently, even across restarts. The marker can never
        honestly exceed the store's real knowledge watermark, so pulling it
        back to the real watermark is always safe. Returns True when a lie
        was healed.
        """
        with self.transaction() as conn:
            row = conn.execute("SELECT value FROM system_state WHERE key = 'active_projection_watermark'").fetchone()
            if row is None:
                return False
            real_row = conn.execute("SELECT MAX(knowledge_seq) AS maximum FROM event_log").fetchone()
            real = int(real_row["maximum"] or 0) if real_row is not None else 0
            claimed = int(str(row["value"]))
            if claimed <= real:
                return False
            conn.execute(
                "UPDATE system_state SET value = ?, updated_at = ? WHERE key = 'active_projection_watermark'",
                (str(real), _now_iso()),
            )
        return True

    def set_projection_version(self, version: str) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO system_state (key, value, updated_at) VALUES ('active_projection_version', ?, ?) "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                (version, _now_iso()),
            )

    def projection_version(self) -> str | None:
        with self.read() as conn:
            row = conn.execute("SELECT value FROM system_state WHERE key = 'active_projection_version'").fetchone()
        return None if row is None else str(row["value"])

    # ------------------------------------------------------------------ commit

    def commit(
        self,
        event: Event,
        *,
        invocation: Invocation,
        expected_version: int | None = None,
        audit_log: AuditLog | None = None,
        post_write: Callable[[DomainReceipt], Mapping[str, Any] | None] | None = None,
    ) -> WriteReceipt:
        """Journal, append one domain event, then close with exactly one final audit.

        ``WriteReceipt`` returns the original domain fields plus the new
        per-invocation ``audit_event_id``/final audit ``event_seq``, the active
        projection version and the source knowledge high-water mark (spec 7.9).

        The journal heartbeat is refreshed around the domain write so a
        concurrent recovery pass never closes a live invocation (finding I1).
        The final audit receipt is asserted against the requested outcome; on a
        mismatch a typed :class:`AuditOutcomeMismatch` is raised carrying both
        outcomes, chained to the original error (ruling C1).

        ``post_write`` (disk-mode auto-review seam, SUB-151) runs after the
        domain append, inside the audit boundary: its returned mapping is
        merged into the success outcome's ``result_references``; when it
        raises, the invocation closes with exactly one failure audit (a
        raising reviewer rejects the write — never a second audit event).
        """
        from know_your_context.audit import AuditLog, failure_outcome, success_outcome

        started = time.monotonic()
        audit = audit_log if audit_log is not None else AuditLog(self)
        audit.begin(invocation)
        idempotency_key = invocation.idempotency_key or invocation.invocation_id
        extra_references: Mapping[str, Any] | None = None
        try:
            self.refresh_journal_heartbeat(invocation.invocation_id)
            domain = self.append_domain(event, idempotency_key=idempotency_key, expected_version=expected_version)
            self.refresh_journal_heartbeat(invocation.invocation_id)
            if post_write is not None:
                extra_references = post_write(domain)
        except Exception as error:
            # A rejected domain write is still a valid invocation: it receives
            # exactly one final failure audit before the error propagates.
            try:
                failure_receipt = audit.complete(
                    invocation.invocation_id,
                    failure_outcome(invocation, started, error),
                )
            except Exception as audit_error:
                raise StoreError(
                    f"domain write for invocation {invocation.invocation_id!r} failed "
                    f"({type(error).__name__}: {error}) and the failure audit could not be recorded "
                    f"({type(audit_error).__name__}: {audit_error})"
                ) from error
            if failure_receipt.status != "failure":
                raise AuditOutcomeMismatch(
                    f"commit requested audit status 'failure' for invocation {invocation.invocation_id!r} "
                    f"but the final audit records {failure_receipt.status!r}"
                ) from error
            error.audit_event_id = failure_receipt.audit_event_id  # type: ignore[attr-defined]
            raise
        receipt = audit.complete(
            invocation.invocation_id,
            success_outcome(
                invocation,
                started,
                result_references={"operation": invocation.operation, **dict(extra_references or {})},
                linked_domain_event_id=domain.domain_event_id,
            ),
        )
        if receipt.status != "success":
            raise AuditOutcomeMismatch(
                f"commit requested audit status 'success' for invocation {invocation.invocation_id!r} "
                f"but the final audit records {receipt.status!r}"
            ) from StoreError(f"recorded audit outcome: {dict(receipt.outcome)}")
        return WriteReceipt(
            domain_event_id=domain.domain_event_id,
            event_seq=domain.event_seq,
            node_version=domain.node_version,
            knowledge_seq=domain.knowledge_seq,
            idempotent_replay=domain.idempotent_replay,
            audit_event_id=receipt.audit_event_id,
            audit_event_seq=receipt.event_seq,
            projection_version=self.projection_version(),
            source_knowledge_high_watermark=self.knowledge_high_watermark(),
        )

    # --------------------------------------------------------- source registry

    def retained_source_version(self, source_version_id: str) -> dict[str, Any] | None:
        """Return a retained source-version row (superseded/deleted rows included)."""
        with self.read() as conn:
            row = conn.execute(
                "SELECT * FROM source_version WHERE source_version_id = ?", (source_version_id,)
            ).fetchone()
        return None if row is None else dict(row)

    # ------------------------------------------------------------ v3: files

    def upsert_file(
        self,
        *,
        path: str,
        sha256: str,
        size: int,
        mtime: int,
        language: str,
        generated_hint: bool,
        extraction_version: int,
    ) -> None:
        """Record one tracked source file, replacing any earlier observation.

        v8: ``path_rev`` is dropped; the resolver's module-file suffix match
        computes the reversed path at query time.
        """
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO files (path, sha256, size, mtime, language, generated_hint, extraction_version) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (path) DO UPDATE SET "
                "sha256 = excluded.sha256, size = excluded.size, mtime = excluded.mtime, "
                "language = excluded.language, generated_hint = excluded.generated_hint, "
                "extraction_version = excluded.extraction_version",
                (
                    path,
                    sha256,
                    int(size),
                    int(mtime),
                    language,
                    int(generated_hint),
                    int(extraction_version),
                ),
            )

    @staticmethod
    def _file_row(row: sqlite3.Row) -> FileRow:
        return FileRow(
            path=str(row["path"]),
            sha256=str(row["sha256"]),
            size=int(row["size"]),
            mtime=int(row["mtime"]),
            language=str(row["language"]),
            generated_hint=bool(row["generated_hint"]),
            extraction_version=int(row["extraction_version"]),
        )

    def get_file(self, path: str) -> FileRow | None:
        with self.read() as conn:
            row = conn.execute("SELECT * FROM files WHERE path = ?", (path,)).fetchone()
        return None if row is None else self._file_row(row)

    def list_files(self, *, language: str | None = None) -> list[FileRow]:
        with self.read() as conn:
            if language is None:
                rows = conn.execute("SELECT * FROM files ORDER BY path").fetchall()
            else:
                rows = conn.execute("SELECT * FROM files WHERE language = ? ORDER BY path", (language,)).fetchall()
        return [self._file_row(row) for row in rows]

    # ---------------------------------------------------------- v3: symbols

    def _intern_path(self, conn: sqlite3.Connection, path: str) -> int:
        """Return the path_id for *path*, inserting it if absent."""
        row = conn.execute("SELECT path_id FROM paths WHERE path = ?", (path,)).fetchone()
        if row is not None:
            return int(row["path_id"])
        cursor = conn.execute("INSERT INTO paths (path) VALUES (?)", (path,))
        new_id = cursor.lastrowid
        assert new_id is not None  # AUTOINCREMENT table: SQLite always assigns one
        return int(new_id)

    def _intern_node(self, conn: sqlite3.Connection, node_id: str) -> int:
        """Return the node_pk for *node_id*, inserting it if absent."""
        row = conn.execute("SELECT node_pk FROM nodes WHERE node_id = ?", (node_id,)).fetchone()
        if row is not None:
            return int(row["node_pk"])
        cursor = conn.execute("INSERT INTO nodes (node_id) VALUES (?)", (node_id,))
        new_id = cursor.lastrowid
        assert new_id is not None  # AUTOINCREMENT table: SQLite always assigns one
        return int(new_id)

    def _intern_kind(self, conn: sqlite3.Connection, kind: str) -> int:
        """Return the kind_id for *kind*, inserting it if absent."""
        row = conn.execute("SELECT kind_id FROM kinds WHERE kind = ?", (kind,)).fetchone()
        if row is not None:
            return int(row["kind_id"])
        cursor = conn.execute("INSERT INTO kinds (kind) VALUES (?)", (kind,))
        new_id = cursor.lastrowid
        assert new_id is not None  # AUTOINCREMENT table: SQLite always assigns one
        return int(new_id)

    @staticmethod
    def _intern_first_seen(conn: sqlite3.Connection, seen: str) -> int:
        """Return the first_seen_id for the provenance marker *seen* (v9)."""
        row = conn.execute("SELECT first_seen_id FROM first_seen WHERE seen = ?", (seen,)).fetchone()
        if row is not None:
            return int(row["first_seen_id"])
        cursor = conn.execute("INSERT INTO first_seen (seen) VALUES (?)", (seen,))
        new_id = cursor.lastrowid
        assert new_id is not None  # AUTOINCREMENT table: SQLite always assigns one
        return int(new_id)

    def upsert_symbol(self, *, node_id: str, name: str, kind: str, path: str, line: int, col: int = -1) -> None:
        """Record one symbol; v8 interns path/kind, drops the stored name_tail."""
        with self.transaction() as conn:
            node_pk = self._intern_node(conn, node_id)
            path_id = self._intern_path(conn, path)
            kind_id = self._intern_kind(conn, kind)
            conn.execute(
                "INSERT INTO symbols (node_pk, name, kind_id, path_id, line, col) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (node_pk) DO UPDATE SET "
                "name = excluded.name, kind_id = excluded.kind_id, path_id = excluded.path_id, "
                "line = excluded.line, col = excluded.col",
                (node_pk, name, kind_id, path_id, int(line), int(col)),
            )

    def symbols_with_tail(self, name_tail: str) -> list[SymbolRow]:
        """Tail lookup (v8: computed at query time, no stored name_tail)."""
        with self.read() as conn:
            rows = conn.execute(
                "SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col "
                "FROM symbols s "
                "JOIN nodes n ON s.node_pk = n.node_pk "
                "JOIN kinds k ON s.kind_id = k.kind_id "
                "JOIN paths p ON s.path_id = p.path_id "
                "WHERE s.name LIKE '%.' || ? OR s.name LIKE '%::' || ? OR s.name = ? "
                "ORDER BY p.path, s.line, s.col, n.node_id",
                (name_tail, name_tail, name_tail),
            ).fetchall()
        return [self._symbol_row(row) for row in rows]

    def symbols_with_tail_count(self, name_tail: str) -> int:
        """How many symbols end in *name_tail* (v8: computed at query time)."""
        with self.read() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM symbols "
                "WHERE name LIKE '%.' || ? OR name LIKE '%::' || ? OR name = ?",
                (name_tail, name_tail, name_tail),
            ).fetchone()
        return 0 if row is None else int(row["n"])

    def symbols_revision(self) -> int:
        """The trigger-maintained ``symbols`` change counter (v6): O(1) freshness
        token that moves on ANY symbols write, whatever path wrote it."""
        with self.read() as conn:
            row = conn.execute("SELECT seq FROM symbols_watch WHERE id = 1").fetchone()
        return int(row[0]) if row is not None else 0

    @staticmethod
    def _symbol_row(row: sqlite3.Row) -> SymbolRow:
        return SymbolRow(
            node_id=str(row["node_id"]),
            name=str(row["name"]),
            kind=str(row["kind"]),
            path=str(row["path"]),
            line=int(row["line"]),
            col=int(row["col"]),
        )

    def symbol_by_node(self, node_id: str) -> SymbolRow | None:
        with self.read() as conn:
            row = conn.execute(
                "SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col "
                "FROM symbols s "
                "JOIN nodes n ON s.node_pk = n.node_pk "
                "JOIN kinds k ON s.kind_id = k.kind_id "
                "JOIN paths p ON s.path_id = p.path_id "
                "WHERE n.node_id = ?",
                (node_id,),
            ).fetchone()
        return None if row is None else self._symbol_row(row)

    def symbols_named(self, name: str, *, case_insensitive: bool = False) -> list[SymbolRow]:
        """Exact-name lookup; v8: case-insensitive is a bounded scan."""
        with self.read() as conn:
            if case_insensitive:
                rows = conn.execute(
                    "SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col "
                    "FROM symbols s "
                    "JOIN nodes n ON s.node_pk = n.node_pk "
                    "JOIN kinds k ON s.kind_id = k.kind_id "
                    "JOIN paths p ON s.path_id = p.path_id "
                    "WHERE lower(s.name) = lower(?) "
                    "ORDER BY p.path, s.line, s.col, n.node_id",
                    (name,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col "
                    "FROM symbols s "
                    "JOIN nodes n ON s.node_pk = n.node_pk "
                    "JOIN kinds k ON s.kind_id = k.kind_id "
                    "JOIN paths p ON s.path_id = p.path_id "
                    "WHERE s.name = ? "
                    "ORDER BY p.path, s.line, s.col, n.node_id",
                    (name,),
                ).fetchall()
        return [self._symbol_row(row) for row in rows]

    def symbols_named_count(self, name: str, *, case_insensitive: bool = False) -> int:
        """How many symbols carry *name* — index-only, no row materialisation.

        B7 (SUB-173): the resolver only needs "exactly one?" / "how many?" to
        pick a strategy. Fetching every same-named row to answer that turned a
        corpus-linear lookup into a quadratic one (3.06M rows at 1,000 files,
        because every module defines ``__init__``/``add``/``summary``/``json``/
        ``os``). ``COUNT(*)`` seeks the same index and allocates nothing.
        """
        with self.read() as conn:
            if case_insensitive:
                row = conn.execute("SELECT COUNT(*) AS n FROM symbols WHERE lower(name) = lower(?)", (name,)).fetchone()
            else:
                row = conn.execute("SELECT COUNT(*) AS n FROM symbols WHERE name = ?", (name,)).fetchone()
        return 0 if row is None else int(row["n"])

    def symbols_in_path(self, path: str) -> list[SymbolRow]:
        with self.read() as conn:
            rows = conn.execute(
                "SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col "
                "FROM symbols s "
                "JOIN nodes n ON s.node_pk = n.node_pk "
                "JOIN kinds k ON s.kind_id = k.kind_id "
                "JOIN paths p ON s.path_id = p.path_id "
                "WHERE p.path = ? ORDER BY s.line, s.col, n.node_id",
                (path,),
            ).fetchall()
        return [self._symbol_row(row) for row in rows]

    def symbols_containing(self, fragment: str, *, limit: int = 64) -> list[SymbolRow]:
        """Case-insensitive substring lookup over symbol names, deterministically ranked.

        SUB-177: the query code-index fallback needs "symbols whose name
        contains the purpose term" — an index-seeking exact lookup cannot
        answer it, and a leading-wildcard ``LIKE`` never uses one, so this is
        an honest bounded scan: shortest names first (the most specific
        hits), ties broken by name/location so two runs return the same list.
        ``%``/``_`` in the fragment are literal (``ESCAPE``), never pattern
        characters.
        """
        if not fragment:
            return []
        escaped = fragment.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        with self.read() as conn:
            rows = conn.execute(
                "SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col "
                "FROM symbols s "
                "JOIN nodes n ON s.node_pk = n.node_pk "
                "JOIN kinds k ON s.kind_id = k.kind_id "
                "JOIN paths p ON s.path_id = p.path_id "
                "WHERE lower(s.name) LIKE '%' || lower(?) || '%' ESCAPE '\\' "
                "ORDER BY length(s.name), s.name, p.path, s.line, s.col, n.node_id LIMIT ?",
                (escaped, limit),
            ).fetchall()
        return [self._symbol_row(row) for row in rows]

    # ------------------------------------------------------ v3: graph edges

    # Edge-identity dedup (schema v8): the 5-column unique index
    # ``idx_graph_edges_identity`` was dropped in the W-A index diet (335,872 B
    # on the L1 corpus, 14.4% of the store). Dedup is preserved logically by an
    # atomic ``INSERT ... SELECT ... WHERE NOT EXISTS`` — the existence probe
    # seeks ``idx_graph_edges_target_kind`` (target_pk, kind_id) and filters the
    # handful of remaining rows, so no unique index is maintained just to make
    # ``INSERT OR IGNORE`` work. NULL line/col folds to -1 exactly as the old
    # IFNULL identity did.
    _EDGE_INSERT_SQL = (
        "INSERT INTO graph_edges (source_pk, target_pk, kind_id, line, col, metadata, provenance) "
        "SELECT ?, ?, ?, ?, ?, ?, ? "
        "WHERE NOT EXISTS ("
        "    SELECT 1 FROM graph_edges "
        "    WHERE source_pk = ? AND target_pk = ? AND kind_id = ? "
        "    AND IFNULL(line, -1) = IFNULL(?, -1) AND IFNULL(col, -1) = IFNULL(?, -1)"
        ")"
    )

    # W-D batch dedup (L1 run4 regression review, Option A): the per-row probe
    # above costs ~181 us/edge when executed 2,607 times per ingest (+28.9%
    # ingest_wall_s on L1). The batch path instead bulk-loads a TEMP table
    # (no dedup, one executemany), then runs ONE set-based
    # ``INSERT ... SELECT ... WHERE NOT EXISTS`` against ``graph_edges``.
    # ``seq`` preserves caller order so intra-batch duplicates resolve
    # first-wins exactly like the row-by-row loop; the MIN(seq) GROUP BY
    # collapses them on the IFNULL-folded identity before the probe.
    _EDGE_TEMP_TABLE_SQL = (
        "CREATE TEMP TABLE incoming_edges ("
        "seq INTEGER PRIMARY KEY, source_pk INTEGER, target_pk INTEGER, kind_id INTEGER, "
        "line INTEGER, col INTEGER, metadata TEXT, provenance TEXT)"
    )
    _EDGE_TEMP_INSERT_SQL = (
        "INSERT INTO incoming_edges (source_pk, target_pk, kind_id, line, col, metadata, provenance) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)"
    )
    _EDGE_BATCH_DEDUP_SQL = (
        "INSERT INTO graph_edges (source_pk, target_pk, kind_id, line, col, metadata, provenance) "
        "SELECT ie.source_pk, ie.target_pk, ie.kind_id, ie.line, ie.col, ie.metadata, ie.provenance "
        "FROM incoming_edges ie "
        "WHERE ie.seq IN ("
        "    SELECT MIN(seq) FROM incoming_edges "
        "    GROUP BY source_pk, target_pk, kind_id, IFNULL(line, -1), IFNULL(col, -1)"
        ") "
        "AND NOT EXISTS ("
        "    SELECT 1 FROM graph_edges ge "
        "    WHERE ge.source_pk = ie.source_pk AND ge.target_pk = ie.target_pk AND ge.kind_id = ie.kind_id "
        "    AND IFNULL(ge.line, -1) = IFNULL(ie.line, -1) "
        "    AND IFNULL(ge.col, -1) = IFNULL(ie.col, -1)"
        ") "
        "ORDER BY ie.seq"
    )
    _EDGE_TEMP_DROP_SQL = "DROP TABLE incoming_edges"

    @classmethod
    def _edge_insert_params(
        cls,
        source_pk: int,
        target_pk: int,
        kind_id: int,
        line: int | None,
        col: int | None,
        metadata: str | None,
        provenance: str | None,
    ) -> tuple[object, ...]:
        return (
            source_pk,
            target_pk,
            kind_id,
            line,
            col,
            metadata,
            provenance,
            source_pk,
            target_pk,
            kind_id,
            line,
            col,
        )

    @classmethod
    def _insert_edges_batch(cls, conn: sqlite3.Connection, rows: Sequence[tuple[object, ...]]) -> int:
        """Set-based edge dedup: bulk-load TEMP ``incoming_edges``, one
        ``INSERT ... SELECT ... WHERE NOT EXISTS``, drop the temp table.

        ``rows`` carries raw 7-tuples (source_pk, target_pk, kind_id, line, col,
        metadata, provenance) in caller order; the temp table's ``seq``
        AUTOINCREMENT preserves that order for first-wins intra-batch dedup.
        Returns the number of rows actually inserted into ``graph_edges``.
        Must run inside the caller's transaction (TEMP tables are
        connection-local and vanish on rollback with it).
        """
        if not rows:
            return 0
        conn.execute(cls._EDGE_TEMP_TABLE_SQL)
        try:
            conn.executemany(cls._EDGE_TEMP_INSERT_SQL, rows)
            cursor = conn.execute(cls._EDGE_BATCH_DEDUP_SQL)
            return max(cursor.rowcount, 0)
        finally:
            conn.execute(cls._EDGE_TEMP_DROP_SQL)

    def add_graph_edge(
        self,
        source: str,
        target: str,
        kind: str,
        line: int | None = None,
        col: int | None = None,
        metadata: str | None = None,
        provenance: str | None = None,
    ) -> bool:
        """Insert one edge; identity duplicates (source/target/kind with NULL
        line/col folded to -1, the v7 probe replacing ``idx_graph_edges_identity``)
        are ignored.

        Returns True when a row was actually inserted.
        """
        with self.transaction() as conn:
            source_pk = self._intern_node(conn, source)
            target_pk = self._intern_node(conn, target)
            kind_id = self._intern_kind(conn, kind)
            cursor = conn.execute(
                self._EDGE_INSERT_SQL,
                self._edge_insert_params(source_pk, target_pk, kind_id, line, col, metadata, provenance),
            )
        return cursor.rowcount > 0

    def _intern_nodes_bulk(self, conn: sqlite3.Connection, node_ids: Iterable[str]) -> dict[str, int]:
        """Return ``node_id -> node_pk`` for *node_ids*, inserting the missing ones.

        ``_intern_node`` costs one ``SELECT`` per id. The resolve write phase
        calls it twice per edge (source and target), so a 23k-edge batch paid
        ~46k probes — measured as the top self-time (12.9 %) of a django-scale
        ingest profile. This form resolves everything in one probe per chunk.
        Missing ids are inserted **sorted** so pk assignment stays
        ``PYTHONHASHSEED``-independent.
        """
        wanted = sorted({str(n) for n in node_ids})
        if not wanted:
            return {}
        out: dict[str, int] = {}
        chunk = 900
        missing: list[str] = []
        for start in range(0, len(wanted), chunk):
            part = wanted[start : start + chunk]
            marks = ",".join("?" * len(part))
            for pk, nid in conn.execute(
                f"SELECT node_pk, node_id FROM nodes WHERE node_id IN ({marks})",  # nosec B608 -- marks are placeholders
                tuple(part),
            ):
                out[str(nid)] = int(pk)
            missing.extend(nid for nid in part if nid not in out)
        if missing:
            conn.executemany("INSERT INTO nodes (node_id) VALUES (?)", [(nid,) for nid in missing])
            for start in range(0, len(missing), chunk):
                part = missing[start : start + chunk]
                marks = ",".join("?" * len(part))
                for pk, nid in conn.execute(
                    f"SELECT node_pk, node_id FROM nodes WHERE node_id IN ({marks})",  # nosec B608 -- marks are placeholders
                    tuple(part),
                ):
                    out[str(nid)] = int(pk)
        return out

    def add_graph_edges(self, edges: Iterable[Mapping[str, Any]], *, batch_size: int | None = None) -> int:
        """Insert a batch of edges in one transaction; returns the inserted count.

        Each entry carries ``source``, ``target``, ``kind`` and optional
        ``line``/``col``/``metadata``/``provenance``. Iteration order is the
        insertion order, so a deterministic caller gets deterministic rowids.

        ``batch_size`` (SUB-135, additive): when set, rows flush through
        the set-based dedup in chunks of that size (the disk profile's
        group-commit batch) inside the SAME transaction — insertion order
        and the returned count are unchanged.

        W-D: both paths use the temp-table set-based dedup
        (``_insert_edges_batch``) — one ``INSERT ... SELECT ... WHERE NOT
        EXISTS`` per chunk instead of one probe per row.
        """
        if batch_size is not None and (isinstance(batch_size, bool) or batch_size < 1):
            raise StoreError(f"batch_size must be an int >= 1, got {batch_size!r}")
        rows = []
        with self.transaction() as conn:
            edge_list = list(edges)
            # Resolve every endpoint in one pass: the per-edge ``_intern_node``
            # pair cost ~46k probes on a 23k-edge resolve batch (top self-time).
            endpoints = self._intern_nodes_bulk(
                conn, (str(v) for edge in edge_list for v in (edge["source"], edge["target"]))
            )
            kind_ids: dict[str, int] = {}
            for edge in edge_list:
                kind = str(edge["kind"])
                kind_id = kind_ids.get(kind)
                if kind_id is None:
                    kind_id = self._intern_kind(conn, kind)
                    kind_ids[kind] = kind_id
                rows.append((
                    endpoints[str(edge["source"])],
                    endpoints[str(edge["target"])],
                    kind_id,
                    edge.get("line"),
                    edge.get("col"),
                    edge.get("metadata"),
                    edge.get("provenance"),
                ))
            inserted = 0
            if batch_size:
                for start in range(0, len(rows), batch_size):
                    inserted += self._insert_edges_batch(conn, rows[start : start + batch_size])
                return inserted
            inserted = self._insert_edges_batch(conn, rows)
        return inserted

    @staticmethod
    def _graph_edge_row(row: sqlite3.Row) -> GraphEdgeRow:
        return GraphEdgeRow(
            edge_id=int(row["edge_id"]),
            source=str(row["source"]),
            target=str(row["target"]),
            kind=str(row["kind"]),
            line=None if row["line"] is None else int(row["line"]),
            col=None if row["col"] is None else int(row["col"]),
            metadata=None if row["metadata"] is None else str(row["metadata"]),
            provenance=None if row["provenance"] is None else str(row["provenance"]),
        )

    def _adjacency_sql(self, direction: str, kinds: tuple[str, ...] | None) -> str:
        """The prepared-statement SQL for one adjacency shape (cached, bounded).

        Column and ordering mirror codegraph's adjacency pair: outgoing orders
        by ``kind, target``, incoming by ``kind, source``, both then by the
        IFNULL-folded position so NULL and -1 sort identically to the unique
        edge identity.
        """
        key = (direction, kinds or ())
        sql = self._adjacency_sql_cache.get(key)
        if sql is not None:
            return sql
        if direction == "outgoing":
            where_column, order_column = "source_pk", "target_pk"
        else:
            where_column, order_column = "target_pk", "source_pk"
        sql = (
            "SELECT e.edge_id, ns.node_id AS source, nt.node_id AS target, k.kind, "
            "e.line, e.col, e.metadata, e.provenance "
            "FROM graph_edges e "
            "JOIN nodes ns ON e.source_pk = ns.node_pk "
            "JOIN nodes nt ON e.target_pk = nt.node_pk "
            "JOIN kinds k ON e.kind_id = k.kind_id "
            f"WHERE e.{where_column} = (SELECT node_pk FROM nodes WHERE node_id = ?)"  # nosec B608 -- where_column is a fixed internal allowlist value
        )
        if kinds:
            placeholders = ", ".join("?" for _ in kinds)
            sql += f" AND k.kind IN ({placeholders})"
        sql += f" ORDER BY k.kind, {order_column}, IFNULL(e.line, -1), IFNULL(e.col, -1), e.edge_id"
        if len(self._adjacency_sql_cache) >= _ADJACENCY_SQL_CACHE_LIMIT:
            self._adjacency_sql_cache.clear()
        self._adjacency_sql_cache[key] = sql
        return sql

    def _adjacency(self, endpoint: str, direction: str, kinds: tuple[str, ...] | None) -> list[GraphEdgeRow]:
        sql = self._adjacency_sql(direction, kinds)
        parameters: tuple[Any, ...] = (endpoint, *(kinds or ()))
        with self.read() as conn:
            rows = conn.execute(sql, parameters).fetchall()
        return [self._graph_edge_row(row) for row in rows]

    def outgoing_edges(self, source: str, *, kinds: Sequence[str] | None = None) -> list[GraphEdgeRow]:
        """All edges leaving ``source``, deterministic order, optional kind filter."""
        return self._adjacency(source, "outgoing", tuple(kinds) if kinds else None)

    def incoming_edges(self, target: str, *, kinds: Sequence[str] | None = None) -> list[GraphEdgeRow]:
        """All edges arriving at ``target``, deterministic order, optional kind filter."""
        return self._adjacency(target, "incoming", tuple(kinds) if kinds else None)

    def subtree(
        self,
        root: str,
        *,
        max_depth: int,
        kinds: Sequence[str] = ("contains",),
    ) -> list[tuple[str, int]]:
        """BFS over outgoing edges from ``root``, bounded at ``max_depth``.

        Returns ``(node_id, depth)`` pairs in deterministic visit order (level
        by level, adjacency order within a level). Cycles are cut by a visited
        set; depth is computed here — never stored (hierarchy-is-edges rule).
        """
        if max_depth < 0:
            raise ValueError(f"max_depth must be >= 0, got {max_depth}")
        result: list[tuple[str, int]] = [(root, 0)]
        visited = {root}
        frontier = [root]
        depth = 0
        while frontier and depth < max_depth:
            next_frontier: list[str] = []
            for node in frontier:
                for edge in self.outgoing_edges(node, kinds=tuple(kinds)):
                    if edge.target in visited:
                        continue
                    visited.add(edge.target)
                    result.append((edge.target, depth + 1))
                    next_frontier.append(edge.target)
            frontier = next_frontier
            depth += 1
        return result

    # ------------------------------------------------- v3: unresolved refs

    def insert_unresolved_ref(
        self,
        *,
        source_node_id: str,
        target_name: str,
        kind: str,
        first_seen: str | None = None,
    ) -> int:
        """Park one cross-file reference as ``pending``; returns its ref_id.

        Schema v9 stores no tail: the retry key is derived from
        ``(kind, target_name)`` on every read (:func:`unresolved_name_tail`).
        ``first_seen`` is interned into ``first_seen(seen)`` and reads back as
        the identical string.
        """
        try:
            target_name.encode("utf-8")
        except UnicodeEncodeError as error:
            raise UnresolvedRefError(
                f"target_name {target_name!r} is not UTF-8 encodable; refusing to park an unresolvable reference"
            ) from error
        with self.transaction() as conn:
            source_node_pk = self._intern_node(conn, source_node_id)
            kind_id = self._intern_kind(conn, kind)
            first_seen_id = self._intern_first_seen(conn, first_seen or _now_iso())
            cursor = conn.execute(
                "INSERT INTO unresolved_refs (source_node_pk, target_name, kind_id, status, "
                "first_seen_id, attempts) VALUES (?, ?, ?, 'pending', ?, 0)",
                (source_node_pk, target_name, kind_id, first_seen_id),
            )
        ref_id = cursor.lastrowid
        assert ref_id is not None  # AUTOINCREMENT table: SQLite always assigns one
        return int(ref_id)

    @staticmethod
    def _unresolved_ref_row(row: sqlite3.Row) -> UnresolvedRefRow:
        reason = row["failure_reason"]
        return UnresolvedRefRow(
            ref_id=int(row["ref_id"]),
            source_node_id=str(row["source_node_id"]),
            target_name=str(row["target_name"]),
            name_tail=str(row["name_tail"]),
            kind=str(row["kind"]),
            status=str(row["status"]),
            first_seen=str(row["first_seen"]),
            attempts=int(row["attempts"]),
            failure_reason=None if reason is None else str(reason),
        )

    def unresolved_ref(self, ref_id: int) -> UnresolvedRefRow | None:
        with self.read() as conn:
            row = conn.execute(
                f"{UNRESOLVED_REF_SELECT} WHERE r.ref_id = ?",  # nosec B608 -- module-owned projection
                (int(ref_id),),
            ).fetchone()
        return None if row is None else self._unresolved_ref_row(row)

    def pending_unresolved_refs(self, *, limit: int | None = None) -> list[UnresolvedRefRow]:
        """The pending retry queue, oldest first (seeks ``idx_unresolved_pending``)."""
        sql = f"{UNRESOLVED_REF_SELECT} WHERE r.status = 'pending' ORDER BY fs.seen, r.ref_id"
        parameters: tuple[Any, ...] = ()
        if limit is not None:
            sql += " LIMIT ?"
            parameters = (int(limit),)
        with self.read() as conn:
            rows = conn.execute(sql, parameters).fetchall()
        return [self._unresolved_ref_row(row) for row in rows]

    def code_index_size(self) -> tuple[int, int]:
        """``(files, symbols)`` counts of the ingested code index — O(1) reads.

        The projection sizes its publish cap from this (B1, SUB-174): a store
        with no code index answers ``(0, 0)`` and keeps the 64 KiB default,
        while an ingested corpus scales the cap with what it actually has to
        carry. Two ``COUNT(*)`` reads, no row materialisation.
        """
        with self.read() as conn:
            files = conn.execute("SELECT COUNT(*) AS n FROM files").fetchone()
            symbols = conn.execute("SELECT COUNT(*) AS n FROM symbols").fetchone()
        return (
            0 if files is None else int(files["n"]),
            0 if symbols is None else int(symbols["n"]),
        )

    def pending_unresolved_count(self) -> int:
        """Pending queue length without materialising the queue (B7)."""
        with self.read() as conn:
            row = conn.execute("SELECT COUNT(*) AS n FROM unresolved_refs WHERE status = 'pending'").fetchone()
        return 0 if row is None else int(row["n"])

    def failed_unresolved_refs(self, *, name_tail: str | None = None) -> list[UnresolvedRefRow]:
        """Failed refs, optionally narrowed to one tail.

        Schema v8 dropped ``idx_unresolved_failed_tail`` and v9 dropped the
        stored tail: the once-per-pass retry sweep runs as a plain bounded scan
        over the (small) unresolved_refs table, comparing the tail derived at
        query time (``UNRESOLVED_NAME_TAIL_SQL``).
        """
        with self.read() as conn:
            if name_tail is None:
                rows = conn.execute(
                    f"{UNRESOLVED_REF_SELECT} WHERE r.status = 'failed' "  # nosec B608 -- module-owned projection
                    f"ORDER BY {UNRESOLVED_NAME_TAIL_SQL}, r.ref_id"
                ).fetchall()
            else:
                rows = conn.execute(
                    f"{UNRESOLVED_REF_SELECT} WHERE r.status = 'failed' "  # nosec B608 -- module-owned projection
                    f"AND {UNRESOLVED_NAME_TAIL_SQL} = ? ORDER BY r.ref_id",
                    (name_tail,),
                ).fetchall()
        return [self._unresolved_ref_row(row) for row in rows]

    @staticmethod
    def _validate_attempt(ref_id: int, outcome: str, reason: str | None) -> None:
        """The per-attempt vocabulary gate shared by the single and batch writes."""
        if outcome not in ("resolved", "failed"):
            raise UnresolvedRefError(f"resolution outcome must be 'resolved' or 'failed', got {outcome!r}")
        if reason is not None and (not isinstance(reason, str) or not reason):
            raise UnresolvedRefError(f"failure reason must be a non-empty string, got {reason!r}")
        if outcome == "resolved" and reason is not None:
            raise UnresolvedRefError("a resolved ref carries no failure reason")

    def record_resolution_attempt(self, ref_id: int, *, outcome: str, reason: str | None = None) -> UnresolvedRefRow:
        """Record one resolution attempt on a pending ref: ``resolved`` or ``failed``.

        ``reason`` is the deterministic failure vocabulary entry (schema v4,
        audit F4) — required to be a non-empty string when given, only valid
        for a ``failed`` outcome, and persisted on the row so post-hoc audit
        can reconstruct *why* a ref failed. A ``resolved`` outcome clears any
        previously recorded reason (the terminal state is clean).

        Fail-closed: unknown refs, non-pending sources and unknown outcomes
        raise :class:`UnresolvedRefError` — a resolved ref is terminal, a
        failed ref must go through :meth:`retry_failed_ref` first.
        """
        return self.record_resolution_attempts([(int(ref_id), outcome, reason)])[0]

    def record_resolution_attempts(self, attempts: Sequence[tuple[int, str, str | None]]) -> list[UnresolvedRefRow]:
        """Record many resolution attempts in ONE transaction (B7, SUB-173).

        The single-row form paid one ``BEGIN IMMEDIATE``/``COMMIT`` (one fsync)
        per ref: at 1,000 files that was 38,371 commits and 14.6 s of the
        65 s ingest — pure write amplification, since the resolve pass already
        decided every outcome in memory. All-or-nothing: a ref that is unknown
        or no longer pending rolls the whole batch back, exactly like the
        single-row call rolls its own write back. Returned rows are ordered as
        the input was.
        """
        prepared: list[tuple[int, str, str | None]] = []
        for ref_id, outcome, reason in attempts:
            self._validate_attempt(int(ref_id), outcome, reason)
            prepared.append((int(ref_id), outcome, reason))
        if not prepared:
            return []
        ids = [ref_id for ref_id, _, _ in prepared]
        with self.transaction() as conn:
            status_by_id: dict[int, str] = {}
            for chunk in _chunked(ids, 400):
                placeholders = ",".join("?" for _ in chunk)
                for row in conn.execute(
                    f"SELECT ref_id, status FROM unresolved_refs WHERE ref_id IN ({placeholders})", chunk
                ):
                    status_by_id[int(row["ref_id"])] = str(row["status"])
            for ref_id in ids:
                status = status_by_id.get(ref_id)
                if status is None:
                    raise UnresolvedRefError(f"unresolved ref {ref_id} does not exist")
                if status != "pending":
                    raise UnresolvedRefError(
                        f"unresolved ref {ref_id} is {status!r}, not 'pending'; refusing to record an attempt"
                    )
            conn.executemany(
                "UPDATE unresolved_refs SET status = ?, attempts = attempts + 1, failure_reason = ? WHERE ref_id = ?",
                [(outcome, reason, ref_id) for ref_id, outcome, reason in prepared],
            )
            updated: dict[int, UnresolvedRefRow] = {}
            for chunk in _chunked(ids, 400):
                placeholders = ",".join("?" for _ in chunk)
                for row in conn.execute(
                    f"{UNRESOLVED_REF_SELECT} WHERE r.ref_id IN ({placeholders})",  # nosec B608 -- module-owned projection, generated placeholders
                    chunk,
                ):
                    updated[int(row["ref_id"])] = self._unresolved_ref_row(row)
        return [updated[ref_id] for ref_id in ids]

    def retry_failed_ref(self, ref_id: int) -> UnresolvedRefRow:
        """Move a failed ref back to pending so the next resolve pass retries it.

        ``attempts`` is preserved — it counts resolution attempts, not queue
        re-entries.
        """
        return self.retry_failed_refs([ref_id])[0]

    def retry_failed_refs(self, ref_ids: Sequence[int]) -> list[UnresolvedRefRow]:
        """Batch form of :meth:`retry_failed_ref` — ONE transaction, same checks.

        The single-ref form costs one ``BEGIN``/``COMMIT`` per ref. The resolve
        sweep can retry thousands of refs in one run (a 910-file django tree
        parks ~2,600 failed refs), so per-ref commits made the retry step scale
        with the corpus rather than with the work. Ordering is the caller's:
        rows come back in the order the ids were given, and the update is a
        single statement, so the outcome is identical to the loop it replaces.
        """
        ids = [int(ref_id) for ref_id in ref_ids]
        if not ids:
            return []
        out: list[UnresolvedRefRow] = []
        # Chunked so the IN list stays under SQLite's variable limit while the
        # whole sweep still costs O(n / chunk) statements, not O(n).
        chunk = 900
        with self.transaction() as conn:
            for start in range(0, len(ids), chunk):
                part = ids[start : start + chunk]
                marks = ",".join("?" * len(part))
                rows = conn.execute(
                    f"{UNRESOLVED_REF_SELECT} WHERE r.ref_id IN ({marks}) ORDER BY r.ref_id",  # nosec B608 -- marks are generated placeholders
                    tuple(part),
                ).fetchall()
                found = {int(row["ref_id"]): row for row in rows}
                for ref_id in part:
                    row = found.get(ref_id)
                    if row is None:
                        raise UnresolvedRefError(f"unresolved ref {ref_id} does not exist")
                    if str(row["status"]) != "failed":
                        raise UnresolvedRefError(
                            f"unresolved ref {ref_id} is {str(row['status'])!r}, not 'failed'; refusing to retry"
                        )
                conn.execute(
                    f"UPDATE unresolved_refs SET status = 'pending' WHERE ref_id IN ({marks})",  # nosec B608 -- marks are generated placeholders
                    tuple(part),
                )
                # Re-read so the returned rows carry the POST-update status, as the
                # single-ref form did: callers assert on ``status == 'pending'``.
                after = conn.execute(
                    f"{UNRESOLVED_REF_SELECT} WHERE r.ref_id IN ({marks}) ORDER BY r.ref_id",  # nosec B608 -- marks are generated placeholders
                    tuple(part),
                ).fetchall()
                by_id = {int(row["ref_id"]): row for row in after}
                out.extend(self._unresolved_ref_row(by_id[ref_id]) for ref_id in part)
        return out
