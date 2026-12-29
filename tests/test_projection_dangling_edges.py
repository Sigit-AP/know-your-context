"""Regression tests for the dangling-edge ``ProjectionValidationError``.

Measured failure (RepoBench v1.1 institutional run 1, 2 of 500 queries):
``kyc`` raised ``ProjectionValidationError`` with

    extraction schema: Edge 23 target 'variable:1b7d2c75...' does not match
    any node id; the pinned loader lost nodes on the round trip

Mechanism: the projection builds its node list from the Graphify graph but its
link list from the pre-build extraction. Graphify's legacy-id migration
(``build._semantic_id_remap``, #1504) re-keys every non-AST node whose
``<kind>:<digest>`` id begins with a bare legacy file stem — so a node inside
``sub/variable.py`` (bare stem ``variable``) re-keyed ``variable:<digest>`` to
``sub_variable_variable_<digest>`` while the published link kept the old id. The
pinned loader then materialised the edge endpoint as a phantom node and the
read-model validator refused the generation.

Three contracts are pinned here:

1. a file whose stem collides with a node kind still ingests and queries (the
   ids stay canonical, so no edge is left dangling);
2. the publish path never writes a link whose endpoint it did not publish — an
   endpoint lost to a builder-side rewrite is skipped *and counted* in the
   generation artifacts, never swallowed;
3. fail-closed survives: an extraction with a dangling endpoint is refused by
   the build gate, and a store whose event log references a node it never held
   is refused by the replay instead of being published as a filtered graph.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from know_your_context.contracts import QueryRequest
from know_your_context.domain import Event, EventKind, PrimaryDomain, Relation, RelationKind, new_id
from know_your_context.ingest.apply import apply_ingested_corpus
from know_your_context.ingest.pipeline import IngestionBudget, IngestionPipeline
from know_your_context.projection import GraphProjector, ProjectionValidationError
from know_your_context.service import KnowledgeService
from know_your_context.store import EventStore

# A symbol kind that is also this file's bare stem (``sub/variable.py`` ->
# legacy stem ``variable``): the exact shape that re-keyed ``variable:<digest>``
# in the institutional run.
VARIABLE_MODULE = """\
class Variable:
    \"\"\"A variable wrapper.\"\"\"

    kind = "variable"

    def get_value(self):
        return self.kind
"""

CONSUMER_MODULE = """\
from sub.variable import Variable


def read(it: Variable):
    return it.get_value()
"""


def _corpus(root: Path) -> Path:
    (root / "sub").mkdir(parents=True)
    (root / "sub" / "variable.py").write_text(VARIABLE_MODULE, encoding="utf-8")
    (root / "sub" / "consumer.py").write_text(CONSUMER_MODULE, encoding="utf-8")
    return root


def _indexed(tmp_path: Path) -> tuple[EventStore, Path]:
    corpus = _corpus(tmp_path / "corpus")
    store = EventStore(tmp_path / "soul.sqlite3")
    pipeline = IngestionPipeline(
        store,
        budget=IngestionBudget(max_files=1024, max_nodes=100_000, max_edges=100_000, max_refs=100_000),
        actor="test",
    )
    pipeline.ingest_path(corpus, incremental=True, recursive=True, resolve=True)
    return store, corpus


def _published_graph(projector: GraphProjector) -> tuple[dict[str, Any], Path]:
    assert projector.active_manifest() is not None
    generation = projector.active_generation_dir()
    assert generation is not None
    return json.loads((generation / "graph.json").read_text(encoding="utf-8")), generation


def test_a_file_named_like_a_node_kind_ingests_and_queries(tmp_path: Path) -> None:
    """The measured failure, minimised: ``sub/variable.py`` must publish."""
    store, corpus = _indexed(tmp_path)
    output = tmp_path / "out"
    projector = GraphProjector(store, output_root=output)

    receipt = apply_ingested_corpus(store, corpus_root=corpus, projector=projector)
    assert receipt.projection_version, "the apply must publish a generation covering the corpus"

    graph, generation = _published_graph(projector)
    node_ids = {node["id"] for node in graph["nodes"]}
    dangling = [
        link for link in graph["links"] if link["source"] not in node_ids or link["target"] not in node_ids
    ]
    assert dangling == [], f"published links must only name published nodes, got {dangling[:3]}"

    variable_nodes = [
        node
        for node in graph["nodes"]
        if str(node["id"]).startswith("variable:") and node["source_file"] == "sub/variable.py"
    ]
    assert variable_nodes, "the variable symbol must keep its canonical store id, not a re-keyed one"
    stored = {symbol.node_id for symbol in store.symbols_in_path("sub/variable.py")}
    assert variable_nodes[0]["id"] in stored, "the published id must be the store's own node id"

    counts = json.loads((generation / "analysis.json").read_text(encoding="utf-8"))["counts"]
    assert counts["edges_skipped_dangling"] == 0

    service = KnowledgeService(store, GraphProjector(store, output_root=output))
    response = service.query(QueryRequest(purpose="Variable get_value", token_budget=1024))
    assert response.stale is False
    assert response.results, "the query must return a ranking over the ingested corpus"
    store.close()


def test_a_builder_side_rewrite_skips_the_edge_and_counts_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A lost endpoint is a counted skip, not a silent swallow and not a crash."""

    store, corpus = _indexed(tmp_path)
    output = tmp_path / "out"
    projector = GraphProjector(store, output_root=output)
    adapter = projector._adapter  # noqa: SLF001 - the boundary under test
    real_build = adapter.build_graph

    def build_graph_with_one_node_missing(extraction: dict[str, Any]) -> Any:
        graph = real_build(extraction)
        victim = next(node for node in extraction["nodes"] if str(node["id"]).startswith("variable:"))
        graph.remove_node(victim["id"])
        return graph

    monkeypatch.setattr(adapter, "build_graph", build_graph_with_one_node_missing)
    receipt = apply_ingested_corpus(store, corpus_root=corpus, projector=projector)
    assert receipt.projection_version
    generation_dir = projector.active_generation_dir()
    assert generation_dir is not None

    graph = json.loads((generation_dir / "graph.json").read_text(encoding="utf-8"))
    node_ids = {node["id"] for node in graph["nodes"]}
    assert all(link["source"] in node_ids and link["target"] in node_ids for link in graph["links"])
    counts = json.loads((generation_dir / "analysis.json").read_text(encoding="utf-8"))["counts"]
    assert counts["edges_skipped_dangling"] >= 1, "the skipped edge must be counted in the published artifacts"
    report = (generation_dir / "GRAPH_REPORT.md").read_text(encoding="utf-8")
    assert f"edges skipped (endpoint not published): {counts['edges_skipped_dangling']}" in report
    store.close()


def test_the_build_gate_still_refuses_a_dangling_extraction(tmp_path: Path) -> None:
    """Fail closed: a dangling endpoint in the extraction is never published."""
    store, _ = _indexed(tmp_path)
    projector = GraphProjector(store, output_root=tmp_path / "out")
    extraction = {
        "nodes": [
            {
                "id": "module:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                "label": "a.py",
                "file_type": "document",
                "source_file": "a.py",
            }
        ],
        "edges": [
            {
                "source": "module:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                "target": "variable:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
                "relation": "parent_of",
                "confidence": "EXTRACTED",
                "confidence_score": 1.0,
                "source_file": "a.py",
            }
        ],
        "hyperedges": [],
    }
    with pytest.raises(ProjectionValidationError, match="does not match any node id"):
        projector._build_generation(extraction, watermark=1, allow_shrink=True)  # noqa: SLF001 - gate under test
    assert projector.active_manifest() is None
    store.close()


def test_a_store_referencing_a_node_it_never_held_is_refused(tmp_path: Path) -> None:
    """A genuinely corrupt store (forged relation) must not publish a filtered graph."""
    store, _ = _indexed(tmp_path)
    projector = GraphProjector(store, output_root=tmp_path / "out")
    live = "P1"  # a seeded root node: it exists, so only the forged target is unknown
    forged = Event(
        kind=EventKind.RELATION_ADD,
        node_id=live,
        domain=PrimaryDomain.P1,
        relation=Relation(
            kind=RelationKind.DEPENDS_ON,
            source_node_id=live,
            target_node_id="ghost:ffffffffffffffffffffffffffffffff",
        ),
    )
    with store.transaction() as conn:
        store.insert_event(
            conn,
            event_id=new_id(),
            kind="domain",
            event_type=forged.kind.value,
            knowledge_affecting=True,
            actor="test",
            occurred_at=forged.occurred_at.isoformat(),
            payload=forged.model_dump(mode="python"),
            node_id=forged.node_id,
            domain=forged.domain.value,
            node_version=1,
            idempotency_key="forged-relation",
        )

    with pytest.raises(ProjectionValidationError, match="never held"):
        projector.rebuild()
    assert projector.active_manifest() is None
    store.close()
