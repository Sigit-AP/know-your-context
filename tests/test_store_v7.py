"""Schema v8 (interning + index diet phase 2) migration tests.

W-A phase 1 (v7, index diet) dropped three indexes whose measured byte cost
on the admitted L1 corpus (``scratch/w-a/report.md``) outweighed their query
value:

* ``idx_graph_edges_identity`` (335,872 B, 14.4% of the store) — the unique
  edge-identity constraint is preserved *logically* by an explicit
  ``WHERE NOT EXISTS`` dedup probe in the write path (served by
  ``idx_graph_edges_source_kind`` / ``idx_graph_edges_target_kind``), so the
  5-column unique index is pure storage overhead.
* ``idx_symbols_name`` (65,536 B) — exact-name lookups are served by the
  surviving name column and filter the handful of case-variant rows; one
  name index instead of two.
* ``idx_unresolved_failed_tail`` (20,480 B) — the failed-ref tail retry is a
  once-per-pass sweep over a small table; a plain scan is sufficient.

W-A phase 2 (v8) then interns paths/nodes/kinds into ``paths``/``nodes``/
``kinds`` lookup tables, rebuilds ``symbols``/``graph_edges``/
``unresolved_refs`` with INTEGER foreign keys, drops the derived columns
(``symbols.name_tail``, ``files.path_rev``), and takes a second index diet:
``idx_symbols_kind``, ``idx_symbols_lower_name``, ``idx_symbols_name_tail``,
``idx_files_language``, ``idx_files_mtime``, ``idx_files_generated`` and
``idx_files_path_rev`` are gone. Public-API lookups (``symbol_by_node``,
``symbols_named``, ``symbols_in_path`` ...) preserve their semantics through
JOINs against the interning tables; case-insensitive lookup is an honest
bounded scan (no expression index).

Every test drives real SQLite state through the public store API.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from know_your_context.store import SCHEMA_VERSION, EventStore

V7_DROPPED_INDEXES = (
    "idx_graph_edges_identity",
    "idx_symbols_name",
    "idx_unresolved_failed_tail",
)

# Second diet, applied by the v8 migration.
V8_DROPPED_INDEXES = (
    "idx_symbols_kind",
    "idx_symbols_lower_name",
    "idx_symbols_name_tail",
    "idx_files_language",
    "idx_files_mtime",
    "idx_files_generated",
    "idx_files_path_rev",
)

DROPPED_INDEXES = V7_DROPPED_INDEXES + V8_DROPPED_INDEXES

V8_INTERNING_TABLES = ("paths", "nodes", "kinds")


@pytest.fixture
def store(tmp_path: Path) -> Iterator[EventStore]:
    store = EventStore(tmp_path / "soul.sqlite3")
    try:
        yield store
    finally:
        store.close()


def _index_names(conn: sqlite3.Connection) -> set[str]:
    return {str(row[0]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}


def _table_names(conn: sqlite3.Connection) -> set[str]:
    return {str(row[0]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def _column_names(conn: sqlite3.Connection, table: str) -> set[str]:
    return {str(row["name"]) for row in conn.execute(f"PRAGMA table_info({table})")}


# ------------------------------------------------------------------ schema


def test_schema_version_is_current() -> None:
    import know_your_context.store as store_module

    assert store_module.SCHEMA_VERSION >= 9


def test_fresh_store_records_v8_and_has_the_v8_object_surface(store: EventStore) -> None:
    with store.read() as conn:
        versions = sorted(int(row["version"]) for row in conn.execute("SELECT version FROM schema_versions"))
        indexes = _index_names(conn)
        tables = _table_names(conn)
        symbol_cols = _column_names(conn, "symbols")
        file_cols = _column_names(conn, "files")
    assert versions == list(range(1, SCHEMA_VERSION + 1))
    for name in DROPPED_INDEXES:
        assert name not in indexes, name
    # Surviving indexes: the diets must not take anything else with them.
    for name in (
        "idx_symbols_path",
        "idx_graph_edges_source_kind",
        "idx_graph_edges_target_kind",
        "idx_unresolved_source",
        "idx_unresolved_target_name",
        "idx_unresolved_pending",
    ):
        assert name in indexes, name
    # v8 interning tables exist.
    for name in V8_INTERNING_TABLES:
        assert name in tables, name
    # Derived-column diet: symbols.name_tail is gone (recomputed at query
    # time); files.path_rev is gone; interned integer keys are in place.
    assert "name_tail" not in symbol_cols
    assert {"node_pk", "name", "kind_id", "path_id", "line", "col"} == symbol_cols
    assert "path_rev" not in file_cols


def test_v6_store_migrates_to_v8_dropping_indexes(tmp_path: Path) -> None:
    """A store created at v6 (indexes present, no interning) opens cleanly at
    v8: the v7 diet and the v8 interning rebuild both apply, in order.

    The v8 write path interning means data must be seeded with raw v6-shaped
    SQL, not the public API (which writes through ``nodes``/``kinds``)."""
    path = tmp_path / "soul.sqlite3"
    import know_your_context.store as store_module

    original = store_module.SCHEMA_VERSION
    monkey_target = 6
    try:
        store_module.SCHEMA_VERSION = monkey_target
        seeded = EventStore(path)
        seeded.close()
        raw = sqlite3.connect(path)
        try:
            raw.execute(
                "INSERT INTO symbols (node_id, name, kind, path, line, col, name_tail) "
                "VALUES ('function:aaa', 'alpha_fn', 'function', 'a.py', 1, -1, 'alpha_fn')"
            )
            raw.execute(
                "INSERT INTO graph_edges (source, target, kind, line, col) "
                "VALUES ('file:a', 'function:aaa', 'contains', NULL, NULL)"
            )
            raw.commit()
            before = _index_names(raw)
            assert "idx_graph_edges_identity" in before
            assert "idx_symbols_name" in before
            assert "idx_unresolved_failed_tail" in before
        finally:
            raw.close()
    finally:
        store_module.SCHEMA_VERSION = original

    reopened = EventStore(path)
    try:
        with reopened.read() as conn:
            versions = sorted(int(row["version"]) for row in conn.execute("SELECT version FROM schema_versions"))
            indexes = _index_names(conn)
            tables = _table_names(conn)
            # Data survives the diet + interning rebuild untouched.
            symbol_count = conn.execute("SELECT COUNT(*) AS n FROM symbols").fetchone()["n"]
            edge_count = conn.execute("SELECT COUNT(*) AS n FROM graph_edges").fetchone()["n"]
        assert versions == list(range(1, SCHEMA_VERSION + 1))
        for name in DROPPED_INDEXES:
            assert name not in indexes, name
        for name in V8_INTERNING_TABLES:
            assert name in tables, name
        assert symbol_count == 1
        assert edge_count == 1
        assert reopened.symbol_by_node("function:aaa") is not None
    finally:
        reopened.close()


# ------------------------------------------------------------- graph edges


def test_graph_edge_identity_dedups_without_unique_index(store: EventStore) -> None:
    """The dedup contract of ``idx_graph_edges_identity`` survives its removal:
    NULL line/col folds to -1, and a genuinely different line/col is a new edge."""
    store.add_graph_edge(source="file:a", target="class:b", kind="contains")
    store.add_graph_edge(source="file:a", target="class:b", kind="contains")
    store.add_graph_edge(source="file:a", target="class:b", kind="contains", line=-1, col=-1)
    store.add_graph_edge(source="file:a", target="class:b", kind="contains", line=5, col=1)
    edges = store.outgoing_edges("file:a")
    assert len(edges) == 2


def test_add_graph_edge_reports_inserted_vs_duplicate(store: EventStore) -> None:
    assert store.add_graph_edge(source="a", target="b", kind="calls") is True
    assert store.add_graph_edge(source="a", target="b", kind="calls") is False
    assert store.add_graph_edge(source="a", target="b", kind="calls", line=3) is True


def test_add_graph_edges_batch_dedups(store: EventStore) -> None:
    edges = [
        {"source": "a", "target": "b", "kind": "calls"},
        {"source": "a", "target": "b", "kind": "calls"},
        {"source": "a", "target": "c", "kind": "calls"},
    ]
    assert store.add_graph_edges(edges) == 2
    # Re-inserting the same batch inserts nothing.
    assert store.add_graph_edges(edges) == 0


def test_add_graph_edges_batch_size_path_dedups(store: EventStore) -> None:
    """The ``batch_size`` executemany path keeps the same dedup contract."""
    edges = [
        {"source": "a", "target": "b", "kind": "calls"},
        {"source": "a", "target": "b", "kind": "calls"},
        {"source": "a", "target": "c", "kind": "calls", "line": None, "col": None},
        {"source": "a", "target": "c", "kind": "calls", "line": -1, "col": -1},
        {"source": "a", "target": "c", "kind": "calls", "line": 7, "col": 2},
    ]
    assert store.add_graph_edges(edges, batch_size=2) == 3
    assert store.add_graph_edges(edges, batch_size=2) == 0


# ------------------------------------------------- W-D: batch dedup timing
#
# The L1 run4 regression review (docs/research/l1-run4-regression-review.md)
# pinned the +28.9% ingest_wall_s regression to the per-edge WHERE NOT EXISTS
# probe (2,607 explicit SELECTs). W-D replaces the row-by-row probe with a
# set-based temp-table dedup: bulk-load ``incoming_edges``, one
# ``INSERT ... SELECT ... WHERE NOT EXISTS`` per batch, drop the temp table.
# These tests pin the recovered budget: L1 ingest wall <= 3.29 s, artifact
# <= 1.852 MB, and the edge table byte-identical across a re-ingest (the
# dedup contract is unchanged). v8: the edge dump resolves the interned
# source/target/kind through the nodes/kinds tables.

L1_CORPUS = Path(__file__).resolve().parent.parent / ".cache" / "competitive-acquisition" / "admitted" / "L1"
L1_WALL_BUDGET_S = 3.29
L1_ARTIFACT_BUDGET_MB = 1.852


def _edge_dump(store: EventStore) -> list[tuple[object, ...]]:
    with store.read() as conn:
        return [
            tuple(row)
            for row in conn.execute(
                "SELECT ns.node_id, nt.node_id, k.kind, IFNULL(e.line, -1), IFNULL(e.col, -1), "
                "e.metadata, e.provenance "
                "FROM graph_edges e "
                "JOIN nodes ns ON e.source_pk = ns.node_pk "
                "JOIN nodes nt ON e.target_pk = nt.node_pk "
                "JOIN kinds k ON e.kind_id = k.kind_id "
                "ORDER BY ns.node_id, nt.node_id, k.kind, IFNULL(e.line, -1), IFNULL(e.col, -1)"
            )
        ]


@pytest.mark.skipif(not L1_CORPUS.is_dir(), reason="admitted L1 corpus not materialized")
def test_l1_ingest_wall_and_dedup_byte_identical(tmp_path: Path) -> None:
    """RED for W-D: per-edge probes push L1 ingest past the 3.29 s gate.

    Ingests the admitted L1 corpus twice into fresh stores; asserts the wall
    budget, the artifact budget, and byte-identical edge tables (W1/W2
    workloads read only ``graph_edges``/``symbols`` — identical edge content
    is the dedup-contract proof).
    """
    import time

    from know_your_context.ingest.pipeline import IngestionPipeline

    store_path = tmp_path / "l1.sqlite3"
    store = EventStore(store_path)
    try:
        started = time.monotonic()
        IngestionPipeline(store).ingest_path(L1_CORPUS)
        wall_s = time.monotonic() - started
        first_dump = _edge_dump(store)
        edge_count = len(first_dump)
    finally:
        store.close()
    artifact_mb = store_path.stat().st_size / (1024 * 1024)

    # Re-ingest the same corpus into the SAME store: dedup must make the
    # second pass a no-op on graph_edges (byte-identical dump).
    store = EventStore(store_path)
    try:
        IngestionPipeline(store).ingest_path(L1_CORPUS)
        second_dump = _edge_dump(store)
    finally:
        store.close()

    assert second_dump == first_dump, "re-ingest changed the edge table — dedup contract broken"
    assert edge_count > 0
    assert artifact_mb <= L1_ARTIFACT_BUDGET_MB, f"artifact {artifact_mb:.3f} MB > {L1_ARTIFACT_BUDGET_MB} MB"
    assert wall_s <= L1_WALL_BUDGET_S, f"ingest wall {wall_s:.3f} s > {L1_WALL_BUDGET_S} s (per-edge probe regression)"


# ----------------------------------------------------------------- symbols


def test_exact_name_lookup_via_joins_without_expression_index(store: EventStore) -> None:
    """v8: ``idx_symbols_lower_name`` and ``idx_symbols_name`` are gone; the
    exact-name lookup is a JOIN over the interned tables with ``s.name = ?``.
    Exact semantics are preserved: case variants are NOT returned."""
    store.upsert_symbol(node_id="function:abc", name="Foo", kind="function", path="a.py", line=1, col=-1)
    store.upsert_symbol(node_id="function:abd", name="foo", kind="function", path="b.py", line=1, col=-1)
    # Exact semantics preserved: case variants are NOT returned.
    exact = store.symbols_named("Foo")
    assert [s.node_id for s in exact] == ["function:abc"]
    with store.read() as conn:
        plan = conn.execute(
            "EXPLAIN QUERY PLAN "
            "SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col "
            "FROM symbols s "
            "JOIN nodes n ON s.node_pk = n.node_pk "
            "JOIN kinds k ON s.kind_id = k.kind_id "
            "JOIN paths p ON s.path_id = p.path_id "
            "WHERE s.name = ?",
            ("Foo",),
        ).fetchall()
    detail = " ".join(str(row["detail"]) for row in plan)
    assert "idx_symbols_lower_name" not in detail, detail
    assert "idx_symbols_name" not in detail, detail
    # The interned JOIN surface resolves node/kind/path by integer rowid;
    # symbols itself is an honest bounded scan (no name index survives v8).
    assert "SCAN s" in detail, detail


def test_exact_name_count_matches_exact_rows(store: EventStore) -> None:
    store.upsert_symbol(node_id="function:abc", name="Foo", kind="function", path="a.py", line=1, col=-1)
    store.upsert_symbol(node_id="function:abd", name="foo", kind="function", path="b.py", line=1, col=-1)
    assert store.symbols_named_count("Foo") == 1
    assert store.symbols_named_count("foo") == 1
    assert store.symbols_named_count("FOO") == 0
    assert store.symbols_named_count("FOO", case_insensitive=True) == 2


def test_case_insensitive_lookup_is_a_bounded_scan(store: EventStore) -> None:
    """v8: case-insensitive lookup is an honest bounded scan (no expression
    index); the result set is unchanged."""
    store.upsert_symbol(node_id="function:abc", name="Foo", kind="function", path="a.py", line=1, col=-1)
    hits = store.symbols_named("foo", case_insensitive=True)
    assert [s.node_id for s in hits] == ["function:abc"]
    with store.read() as conn:
        plan = conn.execute(
            "EXPLAIN QUERY PLAN "
            "SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col "
            "FROM symbols s "
            "JOIN nodes n ON s.node_pk = n.node_pk "
            "JOIN kinds k ON s.kind_id = k.kind_id "
            "JOIN paths p ON s.path_id = p.path_id "
            "WHERE lower(s.name) = lower(?)",
            ("foo",),
        ).fetchall()
    detail = " ".join(str(row["detail"]) for row in plan)
    assert "idx_symbols_lower_name" not in detail, detail


# ---------------------------------------------------------- unresolved refs


def test_failed_unresolved_refs_by_tail_still_correct(store: EventStore) -> None:
    store.upsert_file(
        path="a.py", sha256="aa", size=10, mtime=1, language="python", generated_hint=False, extraction_version=1
    )
    ref_a = store.insert_unresolved_ref(source_node_id="function:aaa", target_name="mod.alpha", kind="calls")
    ref_b = store.insert_unresolved_ref(source_node_id="function:aaa", target_name="mod.beta", kind="calls")
    store.record_resolution_attempt(ref_a, outcome="failed", reason="no_match")
    store.record_resolution_attempt(ref_b, outcome="failed", reason="no_match")

    failed = store.failed_unresolved_refs()
    assert {r.ref_id for r in failed} == {ref_a, ref_b}
    by_tail = store.failed_unresolved_refs(name_tail="alpha")
    assert [r.ref_id for r in by_tail] == [ref_a]
