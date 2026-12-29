"""Schema v8 (artifact size) migration tests.

W-A phase 2: deeper schema work to reduce the L1 artifact below the 0.852 MB
gate. Levers (all measured on the admitted L1 corpus, scratch/w-a/report.md):

* Path interning: ``symbols.path`` (28 B avg, 45 distinct values) becomes
  ``symbols.path_id`` INTEGER FK into a new ``paths`` table. Saves ~110 KB
  in the table plus index amplification on ``idx_symbols_path``.
* Node interning: ``graph_edges.source``/``target`` (40-41 B avg) become
  INTEGER FKs into a ``nodes`` table; ``unresolved_refs.source_node_id``
  likewise. Saves ~260 KB in the edges table plus ~220 KB across the two
  adjacency indexes, at the cost of one ~120 KB ``nodes`` table.
* Kind interning: ``symbols.kind``/``graph_edges.kind``/``unresolved_refs.kind``
  become INTEGER FKs into a ``kinds`` table (9 distinct values). Saves
  ~4 B/row across all three tables plus index amplification.
* Derived-column diet: ``symbols.name_tail`` and ``files.path_rev`` are
  computed at query time instead of stored. Saves ~34 KB + ~70 KB index.
* Index diet: drop ``idx_symbols_kind``, ``idx_symbols_lower_name``,
  ``idx_files_language``, ``idx_files_mtime``, ``idx_files_generated``.
  Case-insensitive lookup and kind filtering become bounded scans; the
  resolver tail lookup uses ``symbols_with_tail`` which recomputes the tail.

Every test drives real SQLite state through the public store API.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from know_your_context.store import EventStore

L1_CORPUS = Path(__file__).resolve().parent.parent / ".cache" / "competitive-acquisition" / "admitted" / "L1"
L1_WALL_BUDGET_S = 3.29
L1_ARTIFACT_BUDGET_MB = 0.852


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


# ------------------------------------------------------------------ schema


def test_schema_version_is_current() -> None:
    import know_your_context.store as store_module

    assert store_module.SCHEMA_VERSION >= 9


def test_fresh_store_records_v8_and_creates_interning_tables(store: EventStore) -> None:
    with store.read() as conn:
        versions = sorted(int(row["version"]) for row in conn.execute("SELECT version FROM schema_versions"))
        tables = _table_names(conn)
        indexes = _index_names(conn)
    assert versions == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    for name in ("paths", "nodes", "kinds"):
        assert name in tables, name
    # Dropped indexes
    for name in (
        "idx_symbols_kind",
        "idx_symbols_lower_name",
        "idx_symbols_name_tail",
        "idx_files_language",
        "idx_files_mtime",
        "idx_files_generated",
        "idx_files_path_rev",
    ):
        assert name not in indexes, name
    # Surviving indexes
    for name in (
        "idx_symbols_path",
        "idx_graph_edges_source_kind",
        "idx_graph_edges_target_kind",
        "idx_unresolved_source",
        "idx_unresolved_target_name",
        "idx_unresolved_pending",
    ):
        assert name in indexes, name


def test_v7_store_migrates_to_v8_with_data_intact(tmp_path: Path) -> None:
    """A store created at v7 opens cleanly at v8; all rows survive."""
    path = tmp_path / "soul.sqlite3"
    import know_your_context.store as store_module

    original = store_module.SCHEMA_VERSION
    try:
        store_module.SCHEMA_VERSION = 7
        seeded = EventStore(path)
        # Seed via raw SQL matching the v7 schema (upsert_symbol now writes v8).
        with seeded.transaction() as conn:
            conn.execute(
                "INSERT INTO symbols (node_id, name, kind, path, line, col, name_tail) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                ("function:aaa", "alpha_fn", "function", "a.py", 1, -1, "alpha_fn"),
            )
            conn.execute(
                "INSERT INTO graph_edges (source, target, kind) VALUES (?, ?, ?)",
                ("file:a", "function:aaa", "contains"),
            )
            conn.execute(
                "INSERT INTO unresolved_refs "
                "(source_node_id, target_name, name_tail, kind, status, first_seen, attempts) "
                "VALUES (?, ?, ?, ?, 'pending', ?, 0)",
                ("function:aaa", "beta", "beta", "calls", "2026-01-01T00:00:00+00:00"),
            )
        seeded.close()
    finally:
        store_module.SCHEMA_VERSION = original

    reopened = EventStore(path)
    try:
        with reopened.read() as conn:
            versions = sorted(int(row["version"]) for row in conn.execute("SELECT version FROM schema_versions"))
            symbol_count = conn.execute("SELECT COUNT(*) AS n FROM symbols").fetchone()["n"]
            edge_count = conn.execute("SELECT COUNT(*) AS n FROM graph_edges").fetchone()["n"]
            ref_count = conn.execute("SELECT COUNT(*) AS n FROM unresolved_refs").fetchone()["n"]
        assert versions == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        assert symbol_count == 1
        assert edge_count == 1
        assert ref_count == 1
        assert reopened.symbol_by_node("function:aaa") is not None
        assert reopened.outgoing_edges("file:a") is not None
    finally:
        reopened.close()


# ------------------------------------------------------------- graph edges


def test_graph_edge_identity_dedups_without_unique_index(store: EventStore) -> None:
    """The dedup contract survives: NULL line/col folds to -1."""
    store.add_graph_edge(source="file:a", target="class:b", kind="contains")
    store.add_graph_edge(source="file:a", target="class:b", kind="contains")
    store.add_graph_edge(source="file:a", target="class:b", kind="contains", line=-1, col=-1)
    store.add_graph_edge(source="file:a", target="class:b", kind="contains", line=5, col=1)
    edges = store.outgoing_edges("file:a")
    assert len(edges) == 2


def test_add_graph_edge_reports_inserted_vs_duplicate(store: EventStore) -> None:
    assert store.add_graph_edge(source="file:a", target="class:b", kind="contains") is True
    assert store.add_graph_edge(source="file:a", target="class:b", kind="contains") is False


def test_add_graph_edges_batch_dedups(store: EventStore) -> None:
    edges = [
        {"source": "file:a", "target": "class:b", "kind": "contains"},
        {"source": "file:a", "target": "class:b", "kind": "contains"},
        {"source": "file:a", "target": "class:c", "kind": "contains"},
    ]
    assert store.add_graph_edges(edges) == 2
    assert store.add_graph_edges(edges) == 0


# ----------------------------------------------------------------- symbols


def test_exact_name_lookup(store: EventStore) -> None:
    store.upsert_symbol(node_id="function:abc", name="Foo", kind="function", path="a.py", line=1, col=-1)
    store.upsert_symbol(node_id="function:abd", name="foo", kind="function", path="b.py", line=1, col=-1)
    exact = store.symbols_named("Foo")
    assert [s.node_id for s in exact] == ["function:abc"]


def test_case_insensitive_lookup(store: EventStore) -> None:
    store.upsert_symbol(node_id="function:abc", name="Foo", kind="function", path="a.py", line=1, col=-1)
    hits = store.symbols_named("foo", case_insensitive=True)
    assert [s.node_id for s in hits] == ["function:abc"]


def test_symbols_in_path(store: EventStore) -> None:
    store.upsert_symbol(node_id="function:abc", name="Foo", kind="function", path="a.py", line=1, col=-1)
    store.upsert_symbol(node_id="function:abd", name="bar", kind="function", path="a.py", line=2, col=-1)
    hits = store.symbols_in_path("a.py")
    assert len(hits) == 2
    assert hits[0].name == "Foo"
    assert hits[1].name == "bar"


def test_symbols_with_tail(store: EventStore) -> None:
    store.upsert_symbol(node_id="function:abc", name="alpha.beta.gamma", kind="function", path="a.py", line=1, col=-1)
    hits = store.symbols_with_tail("gamma")
    assert [s.node_id for s in hits] == ["function:abc"]


# ---------------------------------------------------------- unresolved refs


def test_insert_unresolved_ref(store: EventStore) -> None:
    ref_id = store.insert_unresolved_ref(source_node_id="function:aaa", target_name="beta", kind="calls")
    assert ref_id > 0
    ref = store.unresolved_ref(ref_id)
    assert ref is not None
    assert ref.source_node_id == "function:aaa"
    assert ref.target_name == "beta"
    assert ref.status == "pending"


def test_pending_unresolved_refs(store: EventStore) -> None:
    store.insert_unresolved_ref(source_node_id="function:aaa", target_name="beta", kind="calls")
    store.insert_unresolved_ref(source_node_id="function:aab", target_name="gamma", kind="calls")
    refs = store.pending_unresolved_refs()
    assert len(refs) == 2


# ------------------------------------------------------------- L1 artifact


@pytest.mark.skipif(not L1_CORPUS.is_dir(), reason="admitted L1 corpus not materialized")
def test_l1_artifact_under_budget(tmp_path: Path) -> None:
    """Ingest the admitted L1 corpus; assert wall and artifact budgets.

    W1/W2 correctness is proven by the byte-identical edge dump across
    re-ingest (the dedup contract). The artifact budget is the hard gate.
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

    # Re-ingest: dedup must make the second pass a no-op on graph_edges.
    store = EventStore(store_path)
    try:
        IngestionPipeline(store).ingest_path(L1_CORPUS)
        second_dump = _edge_dump(store)
    finally:
        store.close()

    assert second_dump == first_dump, "re-ingest changed the edge table — dedup contract broken"
    assert edge_count > 0
    assert artifact_mb <= L1_ARTIFACT_BUDGET_MB, f"artifact {artifact_mb:.3f} MB > {L1_ARTIFACT_BUDGET_MB} MB"
    assert wall_s <= L1_WALL_BUDGET_S, f"ingest wall {wall_s:.3f} s > {L1_WALL_BUDGET_S} s"


def _edge_dump(store: EventStore) -> list[dict[str, object]]:
    with store.read() as conn:
        rows = conn.execute(
            "SELECT ns.node_id AS source, nt.node_id AS target, k.kind, e.line, e.col, e.metadata, e.provenance "
            "FROM graph_edges e "
            "JOIN nodes ns ON e.source_pk = ns.node_pk "
            "JOIN nodes nt ON e.target_pk = nt.node_pk "
            "JOIN kinds k ON e.kind_id = k.kind_id "
            "ORDER BY e.edge_id"
        ).fetchall()
    return [dict(row) for row in rows]
