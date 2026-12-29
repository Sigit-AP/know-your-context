"""The node/edge budgets must scale with the input, exactly like refs.

The historical constants (65,536 nodes / 131,072 edges) refused the product's
own repository-scale corpora: a 910-file django tree needs 65,576 nodes and was
rejected by 40.  A constant that is smaller than ordinary input is not a guard,
it is a defect — the guard belongs at a ceiling, not at a floor.

Pinned here:

* the derived allowance never drops below the historical constant (no regression),
* it grows with the bytes actually walked,
* it stops at a hard ceiling (a pathological input still fails closed),
* an explicit ``max_nodes`` / ``max_edges`` is honored verbatim,
* the gate compares against the RESOLVED allowance, not the raw budget field.
"""

from __future__ import annotations

import pytest

from _ingest_fakes import ToyExtractor, ToyResolver, write_fixture
from know_your_context.ingest.pipeline import (
    MAX_NODES_CEILING,
    NODES_BYTES_PER_NODE,
    IngestionBudget,
    IngestionBudgetError,
    IngestionPipeline,
    edges_budget_for,
    nodes_budget_for,
)
from know_your_context.store import EventStore


def make_pipeline(store, *, budget=None) -> IngestionPipeline:
    return IngestionPipeline(store, extractor=ToyExtractor(), resolver=ToyResolver(), budget=budget)


class TestDerivation:
    def test_small_input_keeps_the_historical_floor(self):
        assert nodes_budget_for(0) == 65536
        assert nodes_budget_for(1024 * 1024) == 65536

    def test_allowance_grows_with_walked_bytes(self):
        big = nodes_budget_for(10 * 1024 * 1024)
        assert big == (10 * 1024 * 1024) // NODES_BYTES_PER_NODE
        assert big > 65576, "a django-scale tree (65,576 nodes) must be admitted"

    def test_ceiling_still_fails_closed(self):
        assert nodes_budget_for(10**12) == MAX_NODES_CEILING

    def test_edges_run_at_twice_nodes(self):
        assert edges_budget_for(0) == 131072
        assert edges_budget_for(10 * 1024 * 1024) == 2 * nodes_budget_for(10 * 1024 * 1024)


class TestBudgetDataclass:
    def test_zero_means_derive(self):
        assert IngestionBudget().max_nodes == 0
        assert IngestionBudget().max_edges == 0

    def test_explicit_cap_is_preserved(self):
        assert IngestionBudget(max_nodes=7, max_edges=9).max_nodes == 7
        assert IngestionBudget(max_nodes=7, max_edges=9).max_edges == 9

    def test_negative_is_rejected(self):
        with pytest.raises(ValueError):
            IngestionBudget(max_nodes=-1)
        with pytest.raises(ValueError):
            IngestionBudget(max_edges=-1)


class TestResolution:
    def test_resolution_happens_even_when_only_refs_were_explicit(self, tmp_path):
        """The old code only resolved caps inside the ``max_refs == 0`` branch."""
        write_fixture(tmp_path, {"a.py": "def alpha():\n    return 1\n"})
        with EventStore() as store:
            pipe = make_pipeline(store, budget=IngestionBudget(max_refs=10_000_000))
            pipe.ingest_path(tmp_path)
        walked = sum(p.stat().st_size for p in tmp_path.rglob("*.py"))
        assert pipe._resolved_nodes_cap == nodes_budget_for(walked)
        assert pipe._resolved_edges_cap == edges_budget_for(walked)

    def test_gate_uses_the_resolved_allowance(self, tmp_path):
        write_fixture(tmp_path, {"a.py": "def alpha():\n    return 1\n"})
        with EventStore() as store:
            pipe = make_pipeline(store)
            totals = {"nodes": 65_575, "edges": 0, "refs_parked": 0}
            pipe._resolved_nodes_cap = 65_576
            pipe._check_budget(totals, nodes=1, edges=0, refs=0, refs_cap=10**9)
            pipe._resolved_nodes_cap = 65_536
            with pytest.raises(IngestionBudgetError) as excinfo:
                pipe._check_budget(totals, nodes=1, edges=0, refs=0, refs_cap=10**9)
        assert "nodes budget exceeded: 65576 > 65536" in str(excinfo.value)


class TestFailClosed:
    def test_explicit_tight_node_cap_still_refuses(self, tmp_path):
        write_fixture(tmp_path, {"a.py": "def alpha():\n    return 1\ndef beta():\n    return 2\n"})
        with EventStore() as store:
            with pytest.raises(IngestionBudgetError) as excinfo:
                make_pipeline(store, budget=IngestionBudget(max_nodes=1)).ingest_path(tmp_path)
        assert "nodes" in str(excinfo.value)

    def test_explicit_tight_edge_cap_still_refuses(self, tmp_path):
        write_fixture(tmp_path, {"a.py": "".join("def f():\n    return g()\n" for _ in range(50))})
        with EventStore() as store:
            with pytest.raises(IngestionBudgetError) as excinfo:
                make_pipeline(store, budget=IngestionBudget(max_edges=1)).ingest_path(tmp_path)
        assert "edges" in str(excinfo.value)