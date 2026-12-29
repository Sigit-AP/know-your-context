"""Candidate ordering: the unranked tail must be ordered by evidence, not by hash.

Two behaviours are pinned here, both from the RepoBench diagnosis
(``docs/institutional/ordering-fix.md``):

1. Nodes the lexical index did not rank used to tie on a constant and fall to
   ascending ``node_id`` — i.e. to the SHA-256 digest inside the id. That is an
   arbitrary order, and it decided the position of every candidate the index
   missed. The tail now orders by evidence the store holds: the query's imported
   NAMES against ``symbols.name``, the query's imported MODULE paths against
   ``paths.path``, then ``kinds.kind``, then ``symbols.line``.
2. A file's position is its best node's position. Because the ordering is a
   total order with ranked nodes first, the first occurrence of a file in the
   returned list is its best-ranked node — the collapse the benchmark adapter
   performs therefore keeps the best rank, never a sibling's.
"""

from __future__ import annotations

from know_your_context.contracts import QueryRequest
from know_your_context.retrieval import BudgetedTraversal
from know_your_context.service import KnowledgeService, _Snapshot


def _node(
    node_id: str,
    label: str,
    path: str,
    kind: str = "function",
    line: int = 1,
    branch: bool = False,
) -> dict:
    return {
        "id": node_id,
        "label": label,
        "kind": "branch" if branch else "leaf",
        "domain": "P1",
        "context_tags": [kind, "python", "ingest-apply"],
        "provenance": [f"code://{path}#L{line}" if not branch else f"code://{path}"],
        "version": 1,
        "scores": {"confidence": "0", "p": "0", "e": "0", "m": "0", "uncertainty": "1"},
    }


def _snapshot(nodes: list[dict]) -> _Snapshot:
    return _Snapshot(
        manifest={"source_knowledge_high_watermark": 1, "projection_version": "test"},
        nodes={node["id"]: node for node in nodes},
        traversal=BudgetedTraversal(()),
    )


def _order(nodes: list[dict], purpose: str) -> list[str]:
    """Order every node as a candidate, with no traversal seeding in the way."""

    snapshot = _snapshot(nodes)
    request = QueryRequest(purpose=purpose, token_budget=8192, max_nodes=1)
    return KnowledgeService._ordered_candidates(
        snapshot, "P1", {node["id"] for node in nodes}, request
    )


def test_unranked_candidates_are_not_ordered_by_node_id() -> None:
    """The evidence-bearing candidate must lead even when its id sorts last."""

    # `alpha` sorts first by id and is irrelevant; `zeta` sorts last and is the
    # name the query imports. Alphabetical id order gets this backwards.
    nodes = [
        _node("function:0000000000000000", "unrelated_helper", "pkg/helpers.py", line=7),
        _node("function:ffffffffffffffff", "BaseProcessor", "pkg/base_processor.py", line=12),
    ]
    purpose = "from pkg.base_processor import BaseProcessor"
    ordered = _order(nodes, purpose)

    assert ordered[0] == "function:ffffffffffffffff", (
        "the imported name must outrank an unrelated symbol; ascending node_id "
        f"would put the digest-ordered node first, got {ordered}"
    )


def test_imported_module_path_outranks_an_unimported_one() -> None:
    """With no name match, the imported module path still beats the id order.

    Neither node is ranked by the lexical index: ``from_graph_nodes`` indexes the
    node id, the label and the context tags — never ``paths.path`` — so a path
    match can only be expressed by the ordering key, never by a hit. That is why
    this case reaches the tail at all.
    """

    nodes = [
        _node("function:0000000000000000", "helper", "pkg/elsewhere.py", line=2),
        _node("function:ffffffffffffffff", "helper", "pkg/registry.py", line=2),
    ]
    purpose = "from pkg.registry import build_widget"
    ordered = _order(nodes, purpose)

    assert ordered[0] == "function:ffffffffffffffff", ordered


def test_unranked_tail_is_deterministic_and_a_permutation() -> None:
    """Ordering depends on content only — never on insertion order."""

    nodes = [
        _node("function:1111111111111111", "b_second", "pkg/one.py", line=9),
        _node("function:2222222222222222", "a_first", "pkg/two.py", line=3),
        _node("class:3333333333333333", "Widget", "pkg/three.py", line=1, kind="class"),
    ]
    purpose = "from pkg.two import a_first"

    forward = _order(nodes, purpose)
    backward = _order(list(reversed(nodes)), purpose)

    assert forward == backward, "the order must not depend on input order"
    assert sorted(forward) == sorted(node["id"] for node in nodes), "a permutation, never an invention"
    assert forward[0] == "function:2222222222222222", forward


def test_file_keeps_its_best_node_rank() -> None:
    """A file's first occurrence is its best-ranked node, not an unranked sibling.

    This is the property the node->file collapse relies on: the adapter keeps the
    first node it sees for each file, so `symbols.name` ("Imported") must come
    before the same file's unranked bookkeeping node even when the latter's id
    sorts first.
    """

    nodes = [
        _node("variable:0000000000000000", "SIBLING", "pkg/target.py", kind="variable", line=99),
        _node("function:ffffffffffffffff", "Imported", "pkg/target.py", line=4),
    ]
    purpose = "from pkg.target import Imported"
    ordered = _order(nodes, purpose)

    target_positions = [index for index, node_id in enumerate(ordered)]
    assert ordered[0] == "function:ffffffffffffffff", (
        "the file's imported symbol must occupy the file's first position; "
        f"got {target_positions} for {ordered}"
    )
