"""SQL-backed codeintel graph tests (SUB-176, failure-learning F-A).

Pins that :class:`SqlCodeGraph` reproduces :func:`build_code_graph` /
:class:`CodeGraph` semantics **byte-for-byte** while reading only the rows a
query touches — the graphify lesson (``load_graph`` re-reads the whole
``graph.json`` per query) applied to our own ``codeintel`` adapter, which did
the same via two unbounded ``fetchall()`` calls.

RED first: the module under test does not exist until the GREEN step.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from know_your_context.analytics.code_intel import (
    AmbiguousSymbolError,
    CodeGraph,
    CodeIntelError,
    UnknownSymbolError,
    callees_of,
    callers_of,
    dependency_path,
    impact_analysis,
    resolve_symbol,
)
from know_your_context.analytics.code_intel_sql import SqlCodeGraph
from know_your_context.cli import main
from know_your_context.domain import canonical_json
from know_your_context.ops.codeintel_cli import (
    codeintel_graph,
    load_code_graph,
    open_sql_code_graph,
)
from know_your_context.store import EventStore

# ------------------------------------------------------------------ RED: v8 schema break
#
# Run6 INVALID: W-A v8 interning replaced symbols.node_id with
# node_pk/kind_id/path_id, but code_intel_sql.py was never updated — all 6 W1
# callers-of queries fail with sqlite3.OperationalError: no such column:
# node_id. This test reproduces the exact failure on a real v8 store before
# any fix is applied.


def test_w1_callers_of_works_on_v8_store(tmp_path: Path) -> None:
    """W1 callers-of must not raise sqlite3.OperationalError on a v8 store.

    The v8 schema interning replaced symbols.node_id (TEXT) with node_pk
    (INTEGER) + kind_id/path_id foreign keys, and graph_edges.source/target
    with source_pk/target_pk. The SQL queries in code_intel_sql.py must JOIN
    through nodes/kinds/paths to resolve the TEXT identifiers.
    """
    path = tmp_path / "v8.sqlite3"
    store = EventStore(path)
    store.upsert_symbol(node_id="n:a", name="alpha", kind="function", path="a.py", line=1, col=0)
    store.upsert_symbol(node_id="n:b", name="beta", kind="function", path="b.py", line=2, col=0)
    store.add_graph_edge("n:a", "n:b", "calls", line=1)
    store.close()

    # Verify the store really is v8 (no node_id column in symbols).
    conn = sqlite3.connect(path)
    try:
        with pytest.raises(sqlite3.OperationalError, match="no such column: node_id"):
            conn.execute("SELECT node_id FROM symbols").fetchone()
    finally:
        conn.close()

    # The SQL graph must open and answer callers-of without raising.
    sql_graph = open_sql_code_graph(EventStore(path))
    assert sql_graph is not None
    try:
        result = callers_of(sql_graph, "beta", max_depth=1, max_results=50)
        assert result["total"] == 1
        assert result["entries"][0]["node_id"] == "n:a"
    finally:
        sql_graph.close()


def _seed_rich_store(path: Path) -> Path:
    """A store with the dirty rows the in-memory builder guards against.

    Contains: a calls chain, a self-loop, a dangling-target edge, an
    empty-kind edge, an edge whose endpoint id is the empty string, a NULL
    line edge plus a same-key row that differs only in ``col`` (one build
    key, two identity rows) and duplicate names. ASCII-only: non-ASCII names
    route to the fallback by design (separate fixture below).
    """
    store = EventStore(path)
    store.upsert_symbol(node_id="n:a", name="alpha", kind="function", path="core/f.py", line=1, col=0)
    store.upsert_symbol(node_id="n:b", name="beta", kind="function", path="core/f.py", line=5, col=0)
    store.upsert_symbol(node_id="n:c", name="gamma", kind="function", path="ui/g.py", line=2, col=0)
    store.upsert_symbol(node_id="n:d", name="delta", kind="function", path="ui/g.py", line=9, col=0)
    store.upsert_symbol(node_id="n:dup1", name="dup", kind="function", path="a/x.py", line=1, col=0)
    store.upsert_symbol(node_id="n:dup2", name="dup", kind="function", path="b/y.py", line=1, col=0)
    store.upsert_symbol(node_id="n:file", name="f.py", kind="file", path="core/f.py", line=1, col=0)
    store.add_graph_edge("n:a", "n:b", "calls", line=3)
    store.add_graph_edge("n:b", "n:c", "calls", line=7)
    store.add_graph_edge("n:c", "n:d", "calls", line=1)
    store.add_graph_edge("n:file", "n:a", "contains", line=1)
    # Dirty rows the builder drops; insert via raw SQL (the public API guards).
    # v8 schema: source/target are INTEGER FKs to nodes.node_pk, kind is
    # INTEGER FK to kinds.kind_id. We must look up the interned ids.
    def _node_pk(node_id: str) -> int:
        row = store.execute_raw("SELECT node_pk FROM nodes WHERE node_id = ?", (node_id,)).fetchone()
        return int(row[0])

    def _kind_id(kind: str) -> int:
        row = store.execute_raw("SELECT kind_id FROM kinds WHERE kind = ?", (kind,)).fetchone()
        return int(row[0])

    a_pk = _node_pk("n:a")
    b_pk = _node_pk("n:b")
    c_pk = _node_pk("n:c")
    calls_kid = _kind_id("calls")
    # The empty-string kind is not interned by the public API; insert it.
    store.execute_raw("INSERT OR IGNORE INTO kinds (kind) VALUES ('')")
    empty_kind_id = _kind_id("")
    # The ghost and empty-string node_ids are not interned by the public API.
    store.execute_raw("INSERT OR IGNORE INTO nodes (node_id) VALUES ('n:ghost')")
    store.execute_raw("INSERT OR IGNORE INTO nodes (node_id) VALUES ('')")
    ghost_pk = _node_pk("n:ghost")
    empty_pk = _node_pk("")

    store.execute_raw(
        "INSERT INTO graph_edges (source_pk, target_pk, kind_id, line) VALUES (?, ?, ?, ?)",
        (a_pk, a_pk, calls_kid, 9),
    )
    store.execute_raw(
        "INSERT INTO graph_edges (source_pk, target_pk, kind_id, line) VALUES (?, ?, ?, ?)",
        (a_pk, ghost_pk, calls_kid, 9),
    )
    store.execute_raw(
        "INSERT INTO graph_edges (source_pk, target_pk, kind_id, line) VALUES (?, ?, ?, ?)",
        (a_pk, b_pk, empty_kind_id, 9),
    )
    store.execute_raw(
        "INSERT INTO graph_edges (source_pk, target_pk, kind_id, line) VALUES (?, ?, ?, ?)",
        (empty_pk, b_pk, calls_kid, 9),
    )
    store.execute_raw(
        "INSERT INTO graph_edges (source_pk, target_pk, kind_id, line) VALUES (?, ?, ?, ?)",
        (b_pk, c_pk, calls_kid, None),
    )
    store.execute_raw(
        "INSERT INTO graph_edges (source_pk, target_pk, kind_id, line, col) VALUES (?, ?, ?, ?, ?)",
        (b_pk, c_pk, calls_kid, None, 5),
    )
    store.close()
    return path


def _graphs(store_path: Path):
    """(in-memory graph, sql graph, stats) sharing one store file."""
    store = EventStore(store_path)
    try:
        memory_graph = load_code_graph(store)
        stats: dict[str, int] = {"node_rows": 0, "edge_rows": 0, "queries": 0}
        sql_graph = open_sql_code_graph(store, stats=stats)
    finally:
        store.close()
    assert sql_graph is not None
    return memory_graph, sql_graph, stats


def _both(fn, memory_graph, sql_graph, *args, **kwargs):
    """Run one op against both backends; return (memory, sql) outcomes.

    An outcome is ("ok", canonical payload) or ("error", type, message), so
    exception parity is compared exactly too.
    """

    def capture(graph):
        try:
            return ("ok", canonical_json(fn(graph, *args, **kwargs)))
        except CodeIntelError as error:
            return ("error", type(error).__name__, str(error))

    return capture(memory_graph), capture(sql_graph)


@pytest.fixture()
def rich_store(tmp_path: Path) -> Path:
    return _seed_rich_store(tmp_path / "rich.sqlite3")


# ------------------------------------------------------------------ counts


def test_counts_match_in_memory_build(rich_store: Path) -> None:
    memory_graph, sql_graph, _ = _graphs(rich_store)
    try:
        assert sql_graph.node_count == len(memory_graph.nodes)
        assert sql_graph.edge_count == len(memory_graph.edges)
        assert sql_graph.dropped_edges == memory_graph.dropped_edges
    finally:
        sql_graph.close()


def test_node_lookup_matches_including_absent(rich_store: Path) -> None:
    memory_graph, sql_graph, _ = _graphs(rich_store)
    try:
        for node_id in ("n:a", "n:dup2", "n:missing", ""):
            assert sql_graph.node(node_id) == memory_graph.node(node_id)
    finally:
        sql_graph.close()


def test_named_lookup_matches_case_insensitive(rich_store: Path) -> None:
    memory_graph, sql_graph, _ = _graphs(rich_store)
    try:
        for name in ("alpha", "ALPHA", "dup", "absent"):
            assert sql_graph.named(name) == memory_graph.named(name)
    finally:
        sql_graph.close()


# ------------------------------------------------------------------ ops parity


@pytest.mark.parametrize("symbol", ["alpha", "beta", "gamma", "delta", "f.py"])
@pytest.mark.parametrize("depth", [1, 2, 8])
@pytest.mark.parametrize("limit", [1, 3, 200])
def test_callers_of_byte_identical(rich_store: Path, symbol: str, depth: int, limit: int) -> None:
    memory_graph, sql_graph, _ = _graphs(rich_store)
    try:
        memory, sql = _both(callers_of, memory_graph, sql_graph, symbol, max_depth=depth, max_results=limit)
        assert sql == memory
    finally:
        sql_graph.close()


@pytest.mark.parametrize("symbol", ["alpha", "beta", "gamma", "delta"])
@pytest.mark.parametrize("depth", [1, 2, 8])
def test_callees_of_byte_identical(rich_store: Path, symbol: str, depth: int) -> None:
    memory_graph, sql_graph, _ = _graphs(rich_store)
    try:
        memory, sql = _both(callees_of, memory_graph, sql_graph, symbol, max_depth=depth, max_results=200)
        assert sql == memory
    finally:
        sql_graph.close()


def test_callers_of_file_filter_byte_identical(rich_store: Path) -> None:
    memory_graph, sql_graph, _ = _graphs(rich_store)
    try:
        for file in (None, "core/f.py", "ui/g.py", "nowhere.py"):
            memory, sql = _both(callers_of, memory_graph, sql_graph, "beta", max_depth=2, max_results=50, file=file)
            assert sql == memory
    finally:
        sql_graph.close()


def test_error_parity_unknown_ambiguous(rich_store: Path) -> None:
    memory_graph, sql_graph, _ = _graphs(rich_store)
    try:
        for symbol in ("nope", "dup", "CAFÉ", "café", "ALPHA"):
            memory, sql = _both(callers_of, memory_graph, sql_graph, symbol)
            assert sql == memory
        # sanity: the fixture really exercises the unknown-symbol error class
        with pytest.raises(UnknownSymbolError):
            callers_of(memory_graph, "nope")
        # SUB-177: traversal ops answer an ambiguous name with the union
        # (measured gap: 14 ``parse_args`` definitions in the L4 stdlib
        # corpus errored AMBIGUOUS_SYMBOL while both competitors answered);
        # the strict single-node contract survives in ``resolve_symbol``.
        union = callers_of(memory_graph, "dup")
        assert union["ambiguous"] is True
        assert {c["node_id"] for c in union["candidates"]} == {"n:dup1", "n:dup2"}
        with pytest.raises(AmbiguousSymbolError):
            resolve_symbol(memory_graph, "dup")
    finally:
        sql_graph.close()


@pytest.mark.parametrize(
    ("source", "target"),
    [("alpha", "delta"), ("delta", "alpha"), ("alpha", "alpha"), ("alpha", "café"), ("nope", "alpha")],
)
def test_dependency_path_byte_identical(rich_store: Path, source: str, target: str) -> None:
    memory_graph, sql_graph, _ = _graphs(rich_store)
    try:
        memory, sql = _both(dependency_path, memory_graph, sql_graph, source, target)
        assert sql == memory
    finally:
        sql_graph.close()


@pytest.mark.parametrize("symbol", ["alpha", "gamma", "café"])
@pytest.mark.parametrize("depth", [1, 8])
def test_impact_analysis_byte_identical(rich_store: Path, symbol: str, depth: int) -> None:
    memory_graph, sql_graph, _ = _graphs(rich_store)
    try:
        memory, sql = _both(impact_analysis, memory_graph, sql_graph, symbol, max_depth=depth)
        assert sql == memory
    finally:
        sql_graph.close()


# ------------------------------------------------------------------ the point


def test_reads_are_bounded_by_answer_not_by_store(rich_store: Path) -> None:
    """The failure being fixed: a depth-1 query must not read the whole graph.

    The in-memory adapter reads every symbol and every edge row, always.
    The SQL graph must return rows proportional to the answer, not to
    ``node_count``/``edge_count``: two aggregate count queries (one row
    each) plus the rows the traversal actually visits.
    """
    memory_graph, sql_graph, stats = _graphs(rich_store)
    try:
        total_nodes = len(memory_graph.nodes)
        total_edges = len(memory_graph.edges) + memory_graph.dropped_edges
        result = callers_of(sql_graph, "gamma", max_depth=1, max_results=200)
        assert result["entry_count"] > 0
        assert stats["queries"] > 0
        # Bounded: node rows = seed candidates + visited entries; edge rows =
        # raw neighbour rows of visited nodes. Both far below full tables even
        # on this tiny fixture; the bound scales with the answer.
        assert stats["node_rows"] <= 2 + result["entry_count"] + result["total"]
        assert stats["edge_rows"] <= total_edges  # never more than raw edge rows
        assert stats["node_rows"] < total_nodes + total_edges
    finally:
        sql_graph.close()


def test_high_fanout_queries_are_batched_not_per_entry(tmp_path: Path) -> None:
    """A hub node with N callers must not cost N point queries (SUB-178).

    Measured at L3 scale (t3_L3b.sqlite, 59 910 symbols): ``callers-of
    fn_0_0 --depth 1`` visits 14 916 callers and issued 14 917 single-row
    ``node()`` lookups — 64% of the op's CPU (0.58 s of 0.90 s), and the
    difference between surviving and collapsing in the 50-agent storm. Node
    payloads for the entry list must be fetched in bounded ``IN (...)``
    chunks, so the query count stays ~constant while the row count scales
    with the answer. Byte-parity with the in-memory build is pinned by the
    existing corpus-parity suite.
    """
    path = tmp_path / "hub.sqlite3"
    store = EventStore(path)
    fan = 1200
    store.upsert_symbol(node_id="n:hub", name="hub", kind="function", path="hub.py", line=1, col=0)
    for i in range(fan):
        store.upsert_symbol(node_id=f"n:c{i}", name=f"caller_{i}", kind="function", path=f"m{i % 40}.py", line=i, col=0)
        store.add_graph_edge(f"n:c{i}", "n:hub", "calls", line=1)
    try:
        memory_graph = load_code_graph(store)
        stats: dict[str, int] = {"node_rows": 0, "edge_rows": 0, "queries": 0}
        sql_graph = open_sql_code_graph(store, stats=stats)
        assert sql_graph is not None
        try:
            expected = callers_of(memory_graph, "hub", max_depth=1, max_results=200)
            result = callers_of(sql_graph, "hub", max_depth=1, max_results=200)
            assert result["total"] == fan == expected["total"]
            assert result["entries"] == expected["entries"], "byte-parity with the in-memory build"
            # Batched: counts (2) + named (1) + non-ASCII scan (1) + neighbour
            # rounds (1 batched) + ceil(fan / chunk) node fetches — never one
            # query per entry. 1200 callers must stay under 20 queries.
            assert stats["queries"] <= 20, (
                f"per-entry point queries are back: {stats['queries']} queries for {fan} callers"
            )
        finally:
            sql_graph.close()
    finally:
        store.close()


def test_snapshot_isolated_within_one_graph_instance(rich_store: Path) -> None:
    """One SqlCodeGraph = one snapshot, even if a writer lands mid-op."""
    store = EventStore(rich_store)
    try:
        sql_graph = open_sql_code_graph(store)
        assert sql_graph is not None
        try:
            before = sql_graph.node_count
            store.upsert_symbol(node_id="n:late", name="late", kind="function", path="z.py", line=1, col=0)
            assert sql_graph.node_count == before  # snapshot pinned at open
            assert sql_graph.node("n:late") is None
        finally:
            sql_graph.close()
    finally:
        store.close()


# ------------------------------------------------------------------ fallback


def test_factory_falls_back_for_memory_store() -> None:
    store = EventStore(":memory:")
    try:
        assert open_sql_code_graph(store) is None
    finally:
        store.close()


def test_factory_falls_back_when_store_has_non_ascii_names(tmp_path: Path) -> None:
    """A non-ASCII NAME in the store must not disable the SQL backend.

    Baseline (stress3 L4, SUB-177): one symbol named ``cassé`` in a 163k-row
    store made ``open_sql_code_graph`` refuse, so *every* ``codeintel
    callers-of`` fell back to the in-memory build — 19.5 s and ~2 GB per
    query, the whole 50-agent storm collapsing. SQLite ``lower()`` folds
    ASCII only while Python folds Unicode (U+212A KELVIN → ``k``), so the
    backend now answers ``named()`` as SQL-ASCII-CI **plus** a Python CI
    pass over the (tiny) non-ASCII name set — same answer, bounded cost.
    """
    path = tmp_path / "unicode.sqlite3"
    store = EventStore(path)
    store.upsert_symbol(node_id="n:cafe", name="café", kind="function", path="b/y.py", line=7, col=0)
    store.upsert_symbol(node_id="n:cafe_up", name="CAFÉ", kind="function", path="b/z.py", line=2, col=0)
    store.upsert_symbol(node_id="n:plain", name="plain", kind="function", path="b/y.py", line=9, col=0)
    store.upsert_symbol(node_id="n:kelvin", name="\u212aelvin", kind="function", path="b/k.py", line=3, col=0)
    store.add_graph_edge("n:plain", "n:cafe", "calls", line=1)
    try:
        sql_graph = open_sql_code_graph(store)
        assert sql_graph is not None, "a non-ASCII name must not disable the SQL backend"
        memory_graph = load_code_graph(store)
        try:
            for name in ("café", "CAFÉ", "cafe", "plain", "kelvin", "KELVIN", "absent"):
                assert sql_graph.named(name) == memory_graph.named(name), name
            assert callers_of(sql_graph, "café") == callers_of(memory_graph, "café")
            assert callers_of(sql_graph, "plain") == callers_of(memory_graph, "plain")
        finally:
            sql_graph.close()
        # A non-ASCII *query* symbol keeps the in-memory path (dispatch guard).
        with codeintel_graph(store, "café") as graph:
            assert type(graph) is CodeGraph
            assert callers_of(graph, "café") == callers_of(memory_graph, "café")
        with codeintel_graph(store, "plain") as graph:
            assert type(graph) is SqlCodeGraph
            assert callers_of(graph, "plain") == callers_of(memory_graph, "plain")
    finally:
        store.close()


def test_cli_callers_of_end_to_end(rich_store: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """CLI dispatch uses the SQL backend and keeps the envelope contract."""
    store = EventStore(rich_store)
    try:
        assert open_sql_code_graph(store) is not None  # fixture qualifies
        memory_graph = load_code_graph(store)
        expected = json.loads(canonical_json(callers_of(memory_graph, "beta", max_depth=1, max_results=50)))
    finally:
        store.close()
    code = main(["--store", str(rich_store), "codeintel", "callers-of", "beta", "--depth", "1", "--limit", "50"])
    captured = capsys.readouterr()
    assert code == 0
    assert json.loads(captured.out) == expected


def test_cli_unknown_action_rejected_by_argparse(rich_store: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Unknown codeintel actions never reach the dispatch (argparse, exit 2)."""
    with pytest.raises(SystemExit) as excinfo:
        main(["--store", str(rich_store), "codeintel", "frobnicate", "x"])
    assert excinfo.value.code == 2


# ------------------------------------------------------- aggregate memo (SUB-188S)
#
# RED/GREEN: these pin the cross-instance memo for node_count/edge_count/
# dropped_edges and the non-ASCII name set. On the L3 store the edge-count
# aggregation is ~500 ms (full edge stream: filter + group + endpoint
# validity); a one-shot CLI query pays it through the payload's
# node_count/edge_count fields. The memo serves later instances of the SAME
# snapshot from process memory — zero SQL — and must never serve a stale
# snapshot: the fingerprint is read inside the instance's own read
# transaction, so a write landing between instances moves it.
from know_your_context.analytics.code_intel_sql import _EDGE_COUNT_SQL  # noqa: E402


def _fresh_graph(store_path: Path):
    store = EventStore(store_path)
    try:
        stats: dict[str, int] = {"node_rows": 0, "edge_rows": 0, "queries": 0}
        graph = open_sql_code_graph(store, stats=stats)
        assert graph is not None
        return graph, stats
    finally:
        store.close()


def _memo_snapshot(store_path: Path):
    """node_count/edge_count/dropped_edges via a memo-warm instance, plus its stats."""
    graph, stats = _fresh_graph(store_path)
    values = (graph.node_count, graph.edge_count, graph.dropped_edges)
    graph.close()
    return values, stats


def test_aggregate_counts_memoized_across_instances(rich_store: Path) -> None:
    """Same store, second instance: counts come from the memo, zero SQL."""
    memory_graph, sql_graph, _ = _graphs(rich_store)
    try:
        expected = (sql_graph.node_count, sql_graph.edge_count, sql_graph.dropped_edges)
        assert expected == (len(memory_graph.nodes), len(memory_graph.edges), memory_graph.dropped_edges)
    finally:
        sql_graph.close()
    (second, _, second_dropped), stats = _memo_snapshot(rich_store)
    assert (second, second_dropped) == (expected[0], expected[2])
    assert stats["queries"] == 0, "memo-warm instance must not run SQL for the aggregates"


def test_memo_invalidated_by_store_writes(rich_store: Path) -> None:
    """A write between instances moves the fingerprint: the next instance recomputes."""
    before, _ = _memo_snapshot(rich_store)
    store = EventStore(rich_store)
    try:
        # A NEW symbol row (count moves) — but a name-content-only update
        # would move only the watch seq; cover both write classes.
        store.upsert_symbol(node_id="n:late", name="late", kind="function", path="z.py", line=1, col=0)
        store.add_graph_edge("n:late", "n:a", "calls", line=1)
        store.upsert_symbol(node_id="n:a", name="alpha-renamed", kind="function", path="core/f.py", line=1, col=0)
        after, stats = _memo_snapshot(rich_store)
    finally:
        store.close()
    assert after != before[:2], "new symbol/edge rows must change node_count/edge_count"
    assert stats["queries"] > 0, "a moved fingerprint must force recomputation"
    # The name-content update is visible through the fresh instance too.
    graph, _ = _fresh_graph(rich_store)
    try:
        assert graph.node("n:a").name == "alpha-renamed"  # type: ignore[union-attr]
    finally:
        graph.close()


def test_memo_does_not_bleed_between_stores(tmp_path: Path) -> None:
    """Two stores with the same file name in different dirs get different counts."""
    first = _seed_rich_store(tmp_path / "a" / "store.sqlite3")
    second = _seed_rich_store(tmp_path / "b" / "store.sqlite3")
    store = EventStore(second)
    try:
        store.upsert_symbol(node_id="n:extra", name="extra", kind="function", path="z.py", line=1, col=0)
    finally:
        store.close()
    (a1, _, _), _ = _memo_snapshot(first)
    (b1, _, _), _ = _memo_snapshot(second)
    assert b1 == a1 + 1


def test_edge_count_plan_probes_symbols_pk(rich_store: Path) -> None:
    """The edge-count statement must seek the symbols PK, never scan symbols.

    Pins the rewrite: endpoint validity is enforced by point probes of the
    ``symbols`` PRIMARY KEY (a covering ``SEARCH ... node_id=?`` per side)
    — a ``SCAN`` of ``symbols`` would make the aggregation scale with the
    symbol table, not the answer.

    Schema v7 (W-A index diet): the edge stream no longer rides the dropped
    5-column ``idx_graph_edges_identity``; SQLite now streams ``graph_edges``
    through ``idx_graph_edges_source_kind`` (same rows, same order-neutral
    DISTINCT semantics). What this test still pins is the part that matters
    for scaling: no ``symbols`` scan.
    """
    store = EventStore(rich_store)
    try:
        graph = open_sql_code_graph(store)
        assert graph is not None
        try:
            conn = graph._conn
            plan = [str(row[3]) for row in conn.execute("EXPLAIN QUERY PLAN " + _EDGE_COUNT_SQL).fetchall()]
        finally:
            graph.close()
    finally:
        store.close()
    assert any("SCAN e USING INDEX idx_graph_edges_source_kind" in line for line in plan), plan
    # v8: endpoint validity is enforced by EXISTS probes of the symbols
    # INTEGER PRIMARY KEY (node_pk), not the old TEXT autoindex.
    assert sum("SEARCH" in line and "EXISTS" in line and "PRIMARY KEY" in line for line in plan) >= 2
    assert not any("SCAN" in line and "symbols" in line for line in plan), plan


# --------------------------------------------------- cross-process cache (SUB-193)
#
# RED/GREEN: the aggregate memo is process-local, so the 50-agent storm paid
# the valid-edge aggregation (full edge stream: filter + group + endpoint
# validity) once PER PROCESS — measured on the L4 store (2 cores, SUB-193):
# ~78 s of an ~82 s instrumented ``callers-of`` sat in the aggregation, and
# the CLI's p50 hit 115 s, right at the 120 s timeout the real storm trips.
# The sidecar file (``<store>.codeintel-cache.json``, atomic replace,
# flock-guarded) publishes the snapshot's pure content functions once; every
# other process reads them with zero SQL, and a stale file is never served
# (the exact fingerprint is part of the key — a moved key forces recompute).
import threading  # noqa: E402

from know_your_context.analytics.code_intel_sql import (  # noqa: E402
    _MEMO_LOCK,
    _STORE_MEMO,
    _sidecar_path,
)


def _clear_process_memo() -> None:
    """Simulate a fresh OS process: drop the in-process aggregate memo."""
    with _MEMO_LOCK:
        _STORE_MEMO.clear()


def test_shared_cache_serves_counts_with_zero_sql(rich_store: Path) -> None:
    """Process A computes the aggregates and publishes the sidecar; a fresh
    process B reads them with zero SQL and identical answers."""
    store = EventStore(rich_store)
    try:
        memory_graph = load_code_graph(store)
        stats_a: dict[str, int] = {"node_rows": 0, "edge_rows": 0, "queries": 0}
        graph_a = open_sql_code_graph(store, stats=stats_a)
        assert graph_a is not None
        try:
            counts_a = (graph_a.node_count, graph_a.edge_count, graph_a.dropped_edges)
            graph_a.named("alpha")  # force the non-ASCII set into the sidecar too
        finally:
            graph_a.close()
    finally:
        store.close()
    assert counts_a == (len(memory_graph.nodes), len(memory_graph.edges), memory_graph.dropped_edges)
    assert _sidecar_path(str(rich_store)).is_file(), "process A must publish the cross-process cache"
    _clear_process_memo()
    graph_b, stats_b = _fresh_graph(rich_store)
    try:
        counts_b = (graph_b.node_count, graph_b.edge_count, graph_b.dropped_edges)
    finally:
        graph_b.close()
    assert counts_b == counts_a
    assert stats_b["queries"] == 0, "sidecar-warm aggregates must not run SQL"


def test_shared_cache_ignored_after_store_write(rich_store: Path) -> None:
    """A store write moves the fingerprint: the stale sidecar is never served."""
    before, _ = _memo_snapshot(rich_store)  # publishes sidecar for the old snapshot
    store = EventStore(rich_store)
    try:
        store.upsert_symbol(node_id="n:late", name="late", kind="function", path="z.py", line=1, col=0)
        store.add_graph_edge("n:late", "n:a", "calls", line=1)
    finally:
        store.close()
    _clear_process_memo()
    after, stats = _memo_snapshot(rich_store)
    assert after != before[:2], "new rows must change node_count/edge_count"
    assert stats["queries"] > 0, "a moved fingerprint must force recomputation, not a stale sidecar"
    healed = json.loads(_sidecar_path(str(rich_store)).read_text(encoding="utf-8"))
    assert healed["node_count"] == after[0], "the sidecar must self-heal to the new snapshot"


def test_shared_cache_callers_of_byte_identical(rich_store: Path) -> None:
    """A sidecar-warm process answers callers-of byte-identically to the
    compute path and to the in-memory build."""
    store = EventStore(rich_store)
    try:
        memory_graph = load_code_graph(store)
        expected = callers_of(memory_graph, "gamma", max_depth=2, max_results=200)
        graph_a = open_sql_code_graph(store)
        assert graph_a is not None
        try:
            cold = callers_of(graph_a, "gamma", max_depth=2, max_results=200)
        finally:
            graph_a.close()
    finally:
        store.close()
    assert cold == expected  # the compute path stays byte-identical
    _clear_process_memo()
    graph_b, _ = _fresh_graph(rich_store)
    try:
        warm = callers_of(graph_b, "gamma", max_depth=2, max_results=200)
    finally:
        graph_b.close()
    assert warm == cold == expected, "the sidecar-warm path must be byte-identical too"


def test_shared_cache_concurrent_writers(rich_store: Path) -> None:
    """N simultaneous readers with one cold cache: every answer is identical
    and the published sidecar serves a fresh process with zero SQL."""
    store = EventStore(rich_store)
    try:
        memory_graph = load_code_graph(store)
    finally:
        store.close()
    expected = json.loads(canonical_json(callers_of(memory_graph, "beta", max_depth=2, max_results=50)))
    _clear_process_memo()
    results: list[str] = []
    lock = threading.Lock()

    def worker() -> None:
        store = EventStore(rich_store)
        try:
            graph = open_sql_code_graph(store)
            assert graph is not None
            try:
                payload = callers_of(graph, "beta", max_depth=2, max_results=50)
            finally:
                graph.close()
        finally:
            store.close()
        with lock:
            results.append(json.loads(canonical_json(payload)))

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(results) == 8
    assert all(result == expected for result in results), "every concurrent reader must answer identically"
    _clear_process_memo()
    graph, stats = _fresh_graph(rich_store)
    try:
        counts = (graph.node_count, graph.edge_count, graph.dropped_edges)
    finally:
        graph.close()
    assert counts == (len(memory_graph.nodes), len(memory_graph.edges), memory_graph.dropped_edges)
    assert stats["queries"] == 0, "the published sidecar must survive the concurrent storm"


def test_shared_cache_fail_open_when_write_blocked(
    rich_store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An unwritable sidecar must never break the answer: fall back to the
    per-process compute path (today's cost)."""
    import know_your_context.analytics.code_intel_sql as cis

    def _boom(*args: object, **kwargs: object) -> None:
        raise OSError("read-only filesystem")

    monkeypatch.setattr(cis, "_sidecar_write", _boom)
    store = EventStore(rich_store)
    try:
        memory_graph = load_code_graph(store)
        stats: dict[str, int] = {"node_rows": 0, "edge_rows": 0, "queries": 0}
        graph = open_sql_code_graph(store, stats=stats)
        assert graph is not None
        try:
            assert graph.edge_count == len(memory_graph.edges)
            assert stats["queries"] > 0, "fail-open must compute in-process"
        finally:
            graph.close()
    finally:
        store.close()


def test_shared_cache_fail_open_when_lock_unavailable(
    rich_store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No flock (or lock wait expiry) must not break the answer either."""
    import know_your_context.analytics.code_intel_sql as cis

    monkeypatch.setattr(cis, "_acquire_shared_cache_lock", lambda db_path: None)
    store = EventStore(rich_store)
    try:
        memory_graph = load_code_graph(store)
        graph = open_sql_code_graph(store)
        assert graph is not None
        try:
            assert (graph.node_count, graph.edge_count, graph.dropped_edges) == (
                len(memory_graph.nodes),
                len(memory_graph.edges),
                memory_graph.dropped_edges,
            )
        finally:
            graph.close()
    finally:
        store.close()


def test_shared_cache_ignores_corrupt_file(rich_store: Path) -> None:
    """A corrupt sidecar is ignored (never trusted) and then healed."""
    _sidecar_path(str(rich_store)).write_text("{not json\0", encoding="utf-8")
    store = EventStore(rich_store)
    try:
        memory_graph = load_code_graph(store)
        graph = open_sql_code_graph(store)
        assert graph is not None
        try:
            assert graph.edge_count == len(memory_graph.edges)
        finally:
            graph.close()
    finally:
        store.close()
    healed = json.loads(_sidecar_path(str(rich_store)).read_text(encoding="utf-8"))
    assert healed["edge_count"] == len(memory_graph.edges), "the corrupt file must be healed"


# ---------------------------------------------------------------- SUB-218: w1 RSS
# The w1 ``callers-of`` process pays the codeintel SQL path a measured
# ~13 MB over the query-verb floor (SUB-215), of which the fingerprint's
# full ``graph_edges`` COUNT scan, an unbounded read-only pager, and the
# hub row stream's duplicate materialisation are the in-scope levers
# (SUB-218). These pins lock the memory contract; the RSS deltas themselves
# are measured on the L3 store and the 50-agent storm (component table in
# the SUB-218 board row).


def test_readonly_connection_bounded_pager(tmp_path: Path) -> None:
    """The codeintel read-only connection must not map the store and must
    cap its pager cache (SUB-218): every w1 process would otherwise carry a
    db-sized mmap plus a 2 MiB cache into its peak RSS, and the 50-process
    storm multiplies that.
    """
    from know_your_context.analytics.code_intel_sql import open_readonly_connection

    path = tmp_path / "bounded.sqlite3"
    store = EventStore(path)
    store.upsert_symbol(node_id="n:a", name="a", kind="function", path="a.py", line=1, col=0)
    store.close()
    conn = open_readonly_connection(str(path))
    assert conn is not None
    try:
        assert conn.execute("PRAGMA mmap_size").fetchone()[0] == 0
        cache_kib = conn.execute("PRAGMA cache_size").fetchone()[0]
        assert cache_kib < 0 and -cache_kib <= 1024, (
            f"read-only pager cache must stay bounded, got cache_size={cache_kib}"
        )
        # The connection still answers queries with the capped cache.
        assert conn.execute(
            "SELECT n.node_id FROM symbols s JOIN nodes n ON s.node_pk = n.node_pk WHERE n.node_id = 'n:a'"
        ).fetchone()[0] == "n:a"
    finally:
        conn.close()


def test_fingerprint_skips_the_full_edge_count_scan() -> None:
    """The snapshot fingerprint must not run ``COUNT(*) FROM graph_edges``
    (SUB-218): on the L3 store that covering-index scan streams the whole
    edge index through the pager of EVERY w1 process. ``MAX(edge_id)`` is
    already an exact content token for the append-only store contract and
    sits in the key, so the scan is pure waste.
    """
    import know_your_context.analytics.code_intel_sql as cis

    assert "COUNT(*) FROM graph_edges" not in cis._FINGERPRINT_SQL
    assert "MAX(edge_id)" in cis._FINGERPRINT_SQL
    assert "COUNT(*) FROM symbols" in cis._FINGERPRINT_SQL  # the node_count answer stays


def test_raw_edges_lazy_but_exact(rich_store: Path) -> None:
    """dropped_edges must stay the exact raw-row count now that the
    fingerprint no longer counts graph_edges (SUB-218): the cold winner
    computes the COUNT once with the other aggregates, the sidecar carries
    it, and a warm process answers with zero SQL — while the op-payload
    path (node_count/edge_count) never runs an extra raw scan.
    """
    store = EventStore(rich_store)
    try:
        memory_graph = load_code_graph(store)
    finally:
        store.close()
    _clear_process_memo()
    graph, _stats = _fresh_graph(rich_store)
    try:
        # node_count/edge_count first (the op-payload path): the only
        # aggregate scans are the shared ones (edge-count + raw-count +
        # non-ASCII), once per snapshot — never per instance.
        _ = (graph.node_count, graph.edge_count)
        raw_warm = graph.dropped_edges
    finally:
        graph.close()
    assert raw_warm == memory_graph.dropped_edges, "lazy raw count must stay byte-exact"
    # The memo now carries it: a fresh instance answers dropped_edges with
    # zero SQL (the sidecar published by the first instance).
    _clear_process_memo()
    graph_b, stats_b = _fresh_graph(rich_store)
    try:
        assert (graph_b.node_count, graph_b.edge_count, graph_b.dropped_edges) == (
            len(memory_graph.nodes),
            len(memory_graph.edges),
            memory_graph.dropped_edges,
        )
    finally:
        graph_b.close()
    assert stats_b["queries"] == 0, "sidecar-published raw_edges must not run SQL"


def test_hub_rows_streamed_single_pass(tmp_path: Path) -> None:
    """neighbours_many must stream the hub rows straight into the grouped
    result — the materialised rows list and the grouped tuples were two live
    copies of the same ~14 916-row hub (SUB-218), which is the biggest
    Python-side duplicate on the w1 path. Reads and answers stay identical.
    """
    path = tmp_path / "hub2.sqlite3"
    store = EventStore(path)
    fan = 500
    store.upsert_symbol(node_id="n:hub", name="hubx", kind="function", path="hub.py", line=1, col=0)
    for i in range(fan):
        store.upsert_symbol(node_id=f"n:c{i}", name=f"c{i}", kind="function", path=f"m{i % 20}.py", line=i, col=0)
        store.add_graph_edge(f"n:c{i}", "n:hub", "calls", line=1)
    store.add_graph_edge("n:hub", "n:hub", "calls", line=1)  # self-loop: deduped by DISTINCT
    try:
        memory_graph = load_code_graph(store)
        stats: dict[str, int] = {"node_rows": 0, "edge_rows": 0, "queries": 0}
        sql_graph = open_sql_code_graph(store, stats=stats)
        assert sql_graph is not None
        try:
            expected = callers_of(memory_graph, "hubx", max_depth=1, max_results=200)
            result = callers_of(sql_graph, "hubx", max_depth=1, max_results=200)
            assert result == expected, "byte-parity with the in-memory build"
            assert result["total"] == fan
            # Same counts as before the stream — resolve node-id (1) + named (1)
            # + cold aggregates: edge-count + nonascii + raw-count (3) +
            # neighbours (1) + nodes (1): nothing extra on the hot path.
            assert stats["queries"] == 7
            assert stats["edge_rows"] == fan
            # 1 named + 1 edge-count + 1 raw-count rows, then the IN-chunk.
            assert stats["node_rows"] == fan + 3
        finally:
            sql_graph.close()
    finally:
        store.close()
