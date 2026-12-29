"""Schema v9 (W-C): the ``unresolved_refs`` diet, pinned as behaviour.

Two levers, each one an observable contract:

1. ``first_seen`` is an INTEGER reference into ``first_seen(seen)`` instead of a
   stored TEXT column — and every read returns the *identical* string.
2. ``name_tail`` is not stored at all: it is derived from ``(kind, target_name)``
   on read, so the tail lookups (``failed_unresolved_refs(name_tail=...)``, the
   resolver's tail tier, the debt ledger) return the same rows as before,
   including the document refs whose tail is NOT the last dot segment.

The third lever — a from-scratch build that is reproducible and compact — is
pinned at the bottom: the artifact must come out the same size, with the same
page inventory, for the same corpus under any ``PYTHONHASHSEED``.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from know_your_context.ops.schema_migrations import recorded_schema_version, rollback_to
from know_your_context.store import (
    UNRESOLVED_NAME_TAIL_SQL,
    EventStore,
    unresolved_name_tail,
)

SEEN = "2026-01-01T00:00:00+00:00"
INGEST_SEEN = "ingest:7468395acec99b9e"


@pytest.fixture
def store(tmp_path: Path) -> EventStore:
    instance = EventStore(tmp_path / "v9.sqlite3")
    yield instance
    instance.close()


def _columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [str(row["name"]) for row in conn.execute(f"PRAGMA table_info({table})")]  # noqa: S608 -- test helper


def _tables(conn: sqlite3.Connection) -> set[str]:
    return {str(row["name"]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


# ------------------------------------------------------------------ lever 1


def test_unresolved_refs_has_no_text_first_seen(store: EventStore) -> None:
    """Lever 1: the TEXT column is gone, replaced by the interned reference."""
    with store.read() as conn:
        columns = _columns(conn, "unresolved_refs")
        assert "first_seen" not in columns
        assert "first_seen_id" in columns
        assert "first_seen" in _tables(conn)


def test_first_seen_round_trips_as_the_identical_string(store: EventStore) -> None:
    """The interning is invisible to callers: same string, byte for byte."""
    iso_id = store.insert_unresolved_ref(
        source_node_id="function:a", target_name="pkg.CalculateTotal", kind="calls", first_seen=SEEN
    )
    ingest_id = store.insert_unresolved_ref(
        source_node_id="function:b", target_name="pkg.Other", kind="calls", first_seen=INGEST_SEEN
    )
    first = store.unresolved_ref(iso_id)
    second = store.unresolved_ref(ingest_id)
    assert first is not None and first.first_seen == SEEN
    assert second is not None and second.first_seen == INGEST_SEEN
    assert [ref.first_seen for ref in store.pending_unresolved_refs()] == [SEEN, INGEST_SEEN]
    failed_id = store.record_resolution_attempt(iso_id, outcome="failed", reason="no_resolution").ref_id
    assert [ref.first_seen for ref in store.failed_unresolved_refs()] == [SEEN]
    assert store.retry_failed_ref(failed_id).first_seen == SEEN


def test_one_row_per_distinct_first_seen_marker(store: EventStore) -> None:
    """1,121 rows / 17 markers on L1: the interning table is keyed by value."""
    for index in range(5):
        store.insert_unresolved_ref(
            source_node_id=f"function:s{index}", target_name=f"pkg.n{index}", kind="calls", first_seen=SEEN
        )
    with store.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM first_seen").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(DISTINCT first_seen_id) FROM unresolved_refs").fetchone()[0] == 1


# ------------------------------------------------------------------ lever 2


def test_unresolved_refs_has_no_stored_name_tail(store: EventStore) -> None:
    """Lever 2: the derived column is gone from the table."""
    with store.read() as conn:
        assert "name_tail" not in _columns(conn, "unresolved_refs")


#: ``(target_name, kind, expected tail)`` — the expected values are the ones the
#: v8 column actually held on the admitted L1 corpus (1,121 rows), sampled: the
#: 22 rows where the code rule does NOT apply are all ``references``.
TAIL_CASES: tuple[tuple[str, str, str], ...] = (
    # code extractor rule: after the last '.', then the last '::'
    ("headroom.cache.compression_store", "imports", "compression_store"),
    ("concurrent.futures", "imports", "futures"),
    (".scenarios.tool_outputs", "imports", "tool_outputs"),
    ("crate::foo::bar", "imports", "bar"),
    ("CalculateTotal", "calls", "CalculateTotal"),
    # document rule: the basename, including the slash-free shapes
    ("scripts/build-bundle.sh", "references", "build-bundle.sh"),
    ("scripts/npm-shim.js", "references", "npm-shim.js"),
    (".github/workflows/release.yml", "references", "release.yml"),
    ("../CONTRIBUTING.md", "references", "CONTRIBUTING.md"),
    ("./install-block.md", "references", "install-block.md"),
    ("docs/content/docs/opencode-deepseek.mdx", "references", "opencode-deepseek.mdx"),
    # slash-free document refs: the whole name, never the dot segment
    ("CONTRIBUTING.md", "references", "CONTRIBUTING.md"),
    ("install.sh", "references", "install.sh"),
    ("...", "references", "..."),
)


@pytest.mark.parametrize(("target_name", "kind", "expected"), TAIL_CASES)
def test_tail_is_derived_like_the_v8_column(
    store: EventStore, target_name: str, kind: str, expected: str
) -> None:
    """The SQL read path and the Python reference agree with the stored value."""
    ref_id = store.insert_unresolved_ref(
        source_node_id="function:a", target_name=target_name, kind=kind, first_seen=SEEN
    )
    ref = store.unresolved_ref(ref_id)
    assert ref is not None
    assert ref.name_tail == expected
    assert unresolved_name_tail(target_name, kind) == expected
    with store.read() as conn:
        row = conn.execute(
            f"SELECT {UNRESOLVED_NAME_TAIL_SQL} AS tail FROM unresolved_refs r "  # noqa: S608 -- module-owned expression
            "JOIN kinds k ON r.kind_id = k.kind_id WHERE r.ref_id = ?",
            (ref_id,),
        ).fetchone()
    assert str(row["tail"]) == expected


def test_reference_tail_lookup_uses_the_basename_not_the_dot_segment(store: EventStore) -> None:
    """The rows where ``name_tail != target_name`` (28 on L1) still resolve.

    ``../CONTRIBUTING.md`` carries the tail ``CONTRIBUTING.md``, so the tail
    lookup must find it — and the dot rule's ``md`` must find nothing.
    """
    slash_id = store.insert_unresolved_ref(
        source_node_id="function:a", target_name="../CONTRIBUTING.md", kind="references", first_seen=SEEN
    )
    code_id = store.insert_unresolved_ref(
        source_node_id="function:b", target_name="pkg.mod.md", kind="calls", first_seen=SEEN
    )
    store.record_resolution_attempt(slash_id, outcome="failed", reason="no_resolution")
    store.record_resolution_attempt(code_id, outcome="failed", reason="no_resolution")

    document_hits = store.failed_unresolved_refs(name_tail="CONTRIBUTING.md")
    assert [ref.ref_id for ref in document_hits] == [slash_id]
    assert document_hits[0].name_tail == "CONTRIBUTING.md"
    assert document_hits[0].target_name == "../CONTRIBUTING.md"

    # The same tail on an identifier ref keeps the code rule.
    assert [ref.ref_id for ref in store.failed_unresolved_refs(name_tail="md")] == [code_id]
    assert store.failed_unresolved_refs(name_tail="../CONTRIBUTING.md") == []


def test_failed_refs_are_ordered_by_the_derived_tail(store: EventStore) -> None:
    """``ORDER BY name_tail`` still orders by the tail, not by ref_id."""
    for target in ("zulu.beta", "pkg.alpha"):
        ref_id = store.insert_unresolved_ref(
            source_node_id="function:a", target_name=target, kind="calls", first_seen=SEEN
        )
        store.record_resolution_attempt(ref_id, outcome="failed", reason="no_resolution")
    assert [ref.name_tail for ref in store.failed_unresolved_refs()] == ["alpha", "beta"]


# ------------------------------------------------------- migration round trip


def _seed(store: EventStore) -> None:
    store.upsert_file(
        path="a.py",
        sha256=hashlib.sha256(b"a.py").hexdigest(),
        size=10,
        mtime=1,
        language="python",
        generated_hint=False,
        extraction_version=1,
    )
    store.upsert_symbol(node_id="function:aaa", name="alpha_fn", kind="function", path="a.py", line=1)
    for target, kind in (("pkg.mod.CalculateTotal", "calls"), ("../CONTRIBUTING.md", "references")):
        ref_id = store.insert_unresolved_ref(
            source_node_id="function:aaa", target_name=target, kind=kind, first_seen=INGEST_SEEN
        )
        store.record_resolution_attempt(ref_id, outcome="failed", reason="no_resolution")


def _snapshot(path: Path) -> list[tuple[int, str, str, str, str]]:
    """``(ref_id, target, kind, status, first_seen)`` read straight from the file."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT r.ref_id, r.target_name, k.kind, r.status, fs.seen AS first_seen "
            "FROM unresolved_refs r JOIN kinds k ON r.kind_id = k.kind_id "
            "JOIN first_seen fs ON fs.first_seen_id = r.first_seen_id ORDER BY r.ref_id"
        ).fetchall()
    finally:
        conn.close()
    return [
        (
            int(row["ref_id"]),
            str(row["target_name"]),
            str(row["kind"]),
            str(row["status"]),
            str(row["first_seen"]),
        )
        for row in rows
    ]


def _snapshot_v8(path: Path) -> list[tuple[int, str, str, str, str]]:
    """The same snapshot from a rolled-back, text-shaped (v8) store."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT r.ref_id, r.target_name, k.kind, r.status, r.first_seen "
            "FROM unresolved_refs r JOIN kinds k ON r.kind_id = k.kind_id ORDER BY r.ref_id"
        ).fetchall()
    finally:
        conn.close()
    return [
        (
            int(row["ref_id"]),
            str(row["target_name"]),
            str(row["kind"]),
            str(row["status"]),
            str(row["first_seen"]),
        )
        for row in rows
    ]


def test_reopening_a_v8_store_applies_v9_and_keeps_the_values(tmp_path: Path) -> None:
    """Forward v8 -> v9 on a populated store: every read value is unchanged."""
    path = tmp_path / "forward.sqlite3"
    store = EventStore(path)
    try:
        _seed(store)
    finally:
        store.close()
    rollback_to(path, 8)
    before = _snapshot_v8(path)

    reopened = EventStore(path)  # applies v9, then v10 on open
    try:
        assert recorded_schema_version(path) >= 9
        with reopened.read() as conn:
            assert "name_tail" not in _columns(conn, "unresolved_refs")
            assert "first_seen_id" in _columns(conn, "unresolved_refs")
        rows = reopened.failed_unresolved_refs()
    finally:
        reopened.close()
    assert sorted(
        (ref.ref_id, ref.target_name, ref.kind, ref.status, ref.first_seen) for ref in rows
    ) == before
    assert [ref.name_tail for ref in rows] == ["CONTRIBUTING.md", "CalculateTotal"]


# ------------------------------------------- lever 3: reproducible, compact build

#: A tiny corpus that exercises every interning table (paths/nodes/kinds), the
#: symbols batch, edges, and unresolved refs — enough that a hash-seed-ordered
#: insert changes the ``node_pk``/``path_id``/``kind_id`` assignment.
_CORPUS: dict[str, str] = {
    "pkg/__init__.py": "",
    "pkg/core.py": (
        "import pkg.util\n"
        "from pkg.util import helper, unused_helper\n"
        "\n"
        "class Engine:\n"
        "    def run(self):\n"
        "        return helper()\n"
        "\n"
        "def drive():\n"
        "    return Engine().run()\n"
    ),
    "pkg/util.py": "def helper():\n    return 1\n\n\ndef unused_helper():\n    return 2\n",
    "pkg/other.py": "from pkg.core import Engine\n\n\ndef build():\n    return Engine()\n",
    "pkg/data.json": '{"a": 1}\n',
    "docs/README.md": "# Title\n\nSee [core](../pkg/core.py) and [missing](./nowhere.md).\n",
}

_KNOWLEDGE_TABLES = (
    "paths",
    "nodes",
    "kinds",
    "first_seen",
    "files",
    "symbols",
    "graph_edges",
    "unresolved_refs",
)


def _write_corpus(root: Path) -> Path:
    input_dir = root / "input"
    for rel, text in sorted(_CORPUS.items()):
        target = input_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        # files.mtime is part of the artifact: pin it so "same corpus in" is
        # literally true (the bench copies its corpus with copytree, which
        # preserves mtimes).
        os.utime(target, (1_700_000_000, 1_700_000_000))
    return input_dir


def _build_with_seed(root: Path, seed: str) -> Path:
    """Run the bench's own build cell (the CLI verb) under *seed*."""
    _write_corpus(root)
    db = root / "kyc.sqlite3"
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = seed
    # Import the package under test, not whatever is installed in site-packages.
    package_root = str(Path(__file__).resolve().parents[1] / "src")
    env["PYTHONPATH"] = package_root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    completed = subprocess.run(  # noqa: S603 -- fixed argv, no shell
        [
            sys.executable,
            "-m",
            "know_your_context",
            "--store",
            str(db),
            "ingest-directory",
            "input",
            "--max-files",
            "1024",
        ],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert completed.returncode == 0, completed.stderr[-2000:]
    return db


def _page_inventory(db: Path) -> dict[str, int]:
    """``{object: bytes}`` from dbstat — the artifact's physical layout."""
    conn = sqlite3.connect(db)
    try:
        return {
            str(name): int(total)
            for name, total in conn.execute("SELECT name, SUM(pgsize) FROM dbstat GROUP BY name")
        }
    finally:
        conn.close()


def _knowledge_digest(db: Path) -> str:
    """Ordered digest of every knowledge row, primary keys included.

    ``ORDER BY rowid`` (for the INTEGER PRIMARY KEY tables, the interning id)
    means a different ``node_pk``/``path_id`` assignment for the same corpus
    changes this digest even when the row *multiset* would not.
    """
    conn = sqlite3.connect(db)
    try:
        digest = hashlib.sha256()
        for table in _KNOWLEDGE_TABLES:
            for row in conn.execute(f"SELECT * FROM {table} ORDER BY rowid"):  # noqa: S608 -- fixed table list
                digest.update(repr(tuple(row)).encode())
                digest.update(b"\x1e")
        return digest.hexdigest()
    finally:
        conn.close()


def _freelist(db: Path) -> int:
    conn = sqlite3.connect(db)
    try:
        return int(conn.execute("PRAGMA freelist_count").fetchone()[0])
    finally:
        conn.close()


def _pages(db: Path) -> int:
    conn = sqlite3.connect(db)
    try:
        return int(conn.execute("PRAGMA page_count").fetchone()[0])
    finally:
        conn.close()


def test_fresh_build_is_reproducible_across_hash_seeds(tmp_path: Path) -> None:
    """Same corpus in, same artifact out — independent of ``PYTHONHASHSEED``.

    The interned ids are assigned in sorted order, so the b-tree page layout no
    longer depends on the set-iteration order of the batch's node/path/kind
    names. Before that, two builds of the same corpus differed by ±2 pages
    (8 KB) because ``graph_edges`` and its two indexes each moved a page.
    """
    first = _build_with_seed(tmp_path / "seed0", "0")
    second = _build_with_seed(tmp_path / "seed1", "1")
    third = _build_with_seed(tmp_path / "seed2", "424242")

    sizes = {first.stat().st_size, second.stat().st_size, third.stat().st_size}
    assert len(sizes) == 1, f"artifact size is seed-dependent: {sorted(sizes)}"
    assert len({_pages(first), _pages(second), _pages(third)}) == 1
    assert _page_inventory(first) == _page_inventory(second) == _page_inventory(third)
    assert _knowledge_digest(first) == _knowledge_digest(second) == _knowledge_digest(third)


def test_fresh_build_does_not_ship_the_build_freelist(tmp_path: Path) -> None:
    """Lever 3: close() compacts a from-scratch build, so no residue is stored."""
    db = _build_with_seed(tmp_path / "build", "0")
    assert _freelist(db) == 0


def test_close_compacts_a_fresh_build(tmp_path: Path) -> None:
    """The compaction is a close-time property of a store that built the schema."""
    path = tmp_path / "fresh.sqlite3"
    store = EventStore(path)
    with store.transaction() as conn:
        conn.execute("CREATE TABLE scratch_residue (payload TEXT)")
        conn.executemany(
            "INSERT INTO scratch_residue (payload) VALUES (?)",
            [("pad" * 60,) for _ in range(400)],
        )
        conn.execute("DROP TABLE scratch_residue")
    assert _freelist(path) > 0, "the fixture failed to create freelist pages"
    store.close()
    assert _freelist(path) == 0


def test_reopened_store_is_not_recompacted(tmp_path: Path) -> None:
    """Only a from-scratch build compacts: open data, add a freelist, close, keep it."""
    path = tmp_path / "existing.sqlite3"
    EventStore(path).close()
    reopened = EventStore(path)
    try:
        with reopened.transaction() as conn:
            conn.execute("CREATE TABLE scratch_residue (payload TEXT)")
            conn.executemany(
                "INSERT INTO scratch_residue (payload) VALUES (?)",
                [("pad" * 60,) for _ in range(400)],
            )
            conn.execute("DROP TABLE scratch_residue")
        assert _freelist(path) > 0
    finally:
        reopened.close()
    # Not a build: the operator's own fragmentation is theirs to vacuum.
    assert _freelist(path) > 0
