"""Per-file candidate aggregation (lever H) and the budget-fit cost fix.

Pinned here, one test per claim:

a. Aggregation is order-independent: the emitted list is a function of the
   snapshot's content, never of set/dict iteration order.
b. One node per file is emitted, in the scored head *and* in the unranked tail.
c. The sum is real: a file with two mediocre matches outranks a file with one
   slightly better match — the property the old first-occurrence collapse lost.
d. The ordering is a total order: ties break on the file's earliest hit rank,
   then on the path, so two runs cannot disagree.
e. The budget-fit search is skipped when the untrimmed payload fits, costs
   O(log n) builds when it does not, and returns the same prefix the shipped
   one-at-a-time loop returned. Asserted on the work counter
   (``KnowledgeService.trim_builds``), never on a wall clock.

Binding: ``docs/plans/LEVEL-LOOP-V4.md`` §3/§5,
``docs/institutional/candidate-generation-cycle2.md`` §4,
``docs/frameworks/records/decision-candidate-aggregation.json``.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from know_your_context.contracts import QueryRequest, ResultNode
from know_your_context.domain import (
    Event,
    EventKind,
    Node,
    NodeKind,
    PrimaryDomain,
    Relation,
    RelationKind,
)
from know_your_context.projection import GraphProjector
from know_your_context.retrieval import RankedHit
from know_your_context.service import KnowledgeService
from know_your_context.store import EventStore

# ------------------------------------------------------------------ fixtures


def _node(
    node_id: str,
    label: str,
    path: str,
    *,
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
        "provenance": [f"code://{path}" if branch else f"code://{path}#L{line}"],
        "version": 1,
        "scores": {"confidence": "0", "p": "0", "e": "0", "m": "0", "uncertainty": "1"},
    }


def _hit(node_id: str, score: str) -> RankedHit:
    return RankedHit(node_id=node_id, score=Decimal(score))


def _aggregate(
    nodes: list[dict],
    hits: list[RankedHit],
    *,
    unranked: list[str] | None = None,
    candidate_ids: set[str] | None = None,
) -> list[str]:
    node_map = {node["id"]: node for node in nodes}
    ids = candidate_ids if candidate_ids is not None else {node["id"] for node in nodes}
    return KnowledgeService._aggregate_candidates(hits, ids, node_map, list(unranked or []))


# ------------------------------------------------------- (b) one node per file


def test_one_node_per_file_is_emitted() -> None:
    """Two scored nodes in one file collapse to one; the sibling file survives."""

    nodes = [
        _node("function:aaaa", "load_config", "pkg/config.py", line=10),
        _node("function:bbbb", "parse_config", "pkg/config.py", line=40),
        _node("function:cccc", "unrelated", "pkg/other.py", line=5),
    ]
    hits = [_hit("function:aaaa", "6.0"), _hit("function:bbbb", "5.0"), _hit("function:cccc", "1.0")]

    emitted = _aggregate(nodes, hits)

    assert len(emitted) == 2, f"one node per file, got {emitted}"
    assert emitted[0] == "function:aaaa", "the file's best-scoring node represents it"
    assert emitted[1] == "function:cccc"


def test_one_node_per_file_applies_to_the_unranked_tail_too() -> None:
    """A tail node whose file is already represented must not be re-emitted."""

    nodes = [
        _node("function:aaaa", "load_config", "pkg/config.py", line=10),
        _node("function:bbbb", "helper", "pkg/config.py", line=90),
        _node("function:cccc", "other", "pkg/other.py", line=5),
    ]
    emitted = _aggregate(
        nodes,
        [_hit("function:aaaa", "6.0")],
        unranked=["function:bbbb", "function:cccc"],
    )

    assert emitted == ["function:aaaa", "function:cccc"], emitted


def test_a_branch_node_never_represents_its_file_when_a_symbol_does() -> None:
    """The module branch node can outscore the class, but the answer is a symbol."""

    nodes = [
        _node("module:aaaa", "pkg/widget.py", "pkg/widget.py", branch=True),
        _node("class:bbbb", "Widget", "pkg/widget.py", kind="class", line=12),
    ]
    emitted = _aggregate(nodes, [_hit("module:aaaa", "9.0"), _hit("class:bbbb", "2.0")])

    assert emitted == ["class:bbbb"], emitted


def test_a_node_without_a_source_path_is_never_grouped() -> None:
    """Knowledge nodes (``context://``) keep their own slot: they have no file."""

    knowledge = {
        "id": "n-gates",
        "label": "Run the gates",
        "kind": "leaf",
        "domain": "P1",
        "context_tags": ["gates"],
        "provenance": ["context://corpus/lesson.md"],
        "version": 1,
        "scores": {"confidence": "0", "p": "0", "e": "0", "m": "0", "uncertainty": "1"},
    }
    nodes = [knowledge, _node("function:aaaa", "load_config", "pkg/config.py")]
    emitted = _aggregate(nodes, [_hit("function:aaaa", "2.0"), _hit("n-gates", "1.0")])

    assert emitted == ["function:aaaa", "n-gates"], emitted


# ------------------------------------------------------ (c) the sum is real


def test_two_mediocre_matches_outrank_one_slightly_better_match() -> None:
    """alpha.py scores 3.9 + 3.9 = 7.8; beta.py's single hit scores 7.7."""

    nodes = [
        _node("function:b1", "beta_best", "pkg/beta.py", line=1),
        _node("function:a1", "alpha_one", "pkg/alpha.py", line=1),
        _node("function:a2", "alpha_two", "pkg/alpha.py", line=9),
    ]
    hits = [_hit("function:b1", "7.7"), _hit("function:a1", "3.9"), _hit("function:a2", "3.9")]

    emitted = _aggregate(nodes, hits)

    assert emitted[0] == "function:a1", (
        "alpha.py's summed 7.8 must beat beta.py's single 7.7 once the file is "
        f"scored by the total; got {emitted}"
    )
    assert emitted[1] == "function:b1", emitted


def test_sum_uses_only_admitted_nodes() -> None:
    """An unadmitted hit cannot raise a file's score — the candidate set is fixed."""

    nodes = [
        _node("function:a1", "alpha_one", "pkg/alpha.py", line=1),
        _node("function:a2", "alpha_two", "pkg/alpha.py", line=9),
        _node("function:b1", "beta_best", "pkg/beta.py", line=1),
    ]
    hits = [_hit("function:a1", "1.0"), _hit("function:a2", "100.0"), _hit("function:b1", "5.0")]

    emitted = _aggregate(nodes, hits, candidate_ids={"function:a1", "function:b1"})

    assert emitted == ["function:b1", "function:a1"], (
        f"a2 was never admitted, so alpha.py stays at 1.0; got {emitted}"
    )


# ---------------------------------------------- (a) order independence


def test_aggregation_is_order_independent() -> None:
    """Same content in a different insertion order yields the same list."""

    nodes = [
        _node("function:a1", "alpha_one", "pkg/alpha.py", line=1),
        _node("function:a2", "alpha_two", "pkg/alpha.py", line=9),
        _node("function:b1", "beta_one", "pkg/beta.py", line=3),
        _node("function:c1", "gamma_one", "pkg/gamma.py", line=7),
    ]
    hits = [_hit("function:b1", "4.0"), _hit("function:a1", "3.0"), _hit("function:a2", "3.0")]
    # alpha.py sums to 6.0 and must lead; beta.py's single 4.0 is second.
    tail = ["function:c1"]

    forward = _aggregate(nodes, hits, unranked=tail)
    backward = _aggregate(list(reversed(nodes)), hits, unranked=tail)
    again = _aggregate(nodes, hits, unranked=tail)

    assert forward == backward == again, f"{forward} != {backward} != {again}"
    assert forward == ["function:a1", "function:b1", "function:c1"], forward


# ------------------------------------------------- (d) deterministic tiebreak


def test_tiebreak_is_deterministic_across_runs() -> None:
    """Equal file sums order by the file's earliest hit rank, then by path."""

    nodes = [
        _node("function:zzz", "zulu", "pkg/zulu.py", line=1),
        _node("function:yyy", "yankee", "pkg/yankee.py", line=1),
        _node("function:xxx", "xray", "pkg/xray.py", line=1),
    ]
    # yyy and xxx tie at 5.0; the earlier hit rank decides, so the answer does
    # not depend on id order or on path spelling.
    hits = [_hit("function:yyy", "5.0"), _hit("function:zzz", "1.0"), _hit("function:xxx", "5.0")]

    runs = {tuple(_aggregate(nodes, hits)) for _ in range(5)}
    assert len(runs) == 1, f"non-deterministic ordering: {runs}"
    assert list(runs)[0][:2] == ("function:yyy", "function:xxx"), runs


def test_path_breaks_a_tie_between_equal_rank_and_equal_sum() -> None:
    """Two files whose first hit is the same rank*sizes* tie by path — a total order."""

    nodes = [
        _node("function:bbb", "b_node", "pkg/b.py", line=1),
        _node("function:aaa", "a_node", "pkg/a.py", line=1),
    ]
    hits = [_hit("function:aaa", "2.0"), _hit("function:bbb", "2.0")]

    assert _aggregate(nodes, hits) == ["function:aaa", "function:bbb"]
    assert _aggregate(list(reversed(nodes)), hits) == ["function:aaa", "function:bbb"]


# ------------------------------------------- (e) budget fit skip + O(log n)


def _upsert(store: EventStore, node: Node) -> None:
    store.append_domain(
        Event(
            kind=EventKind.NODE_UPSERT,
            node_id=node.node_id,
            domain=node.domain,
            node=node,
            source_version_id=node.source_version_id,
        ),
        idempotency_key=f"test:upsert:{node.node_id}",
    )


def _relate(store: EventStore, source: str, target: str) -> None:
    store.append_domain(
        Event(
            kind=EventKind.RELATION_ADD,
            node_id=source,
            domain=PrimaryDomain.P1,
            relation=Relation(
                kind=RelationKind.PARENT_OF, source_node_id=source, target_node_id=target
            ),
        ),
        idempotency_key=f"test:rel:{source}:{target}",
    )


def _many_children_service(tmp_path: Path, count: int) -> KnowledgeService:
    store = EventStore(tmp_path / "agg.sqlite3")
    projector = GraphProjector(store, output_root=tmp_path / "out")
    _upsert(
        store,
        Node(
            node_id="KROOT",
            kind=NodeKind.ROOT,
            domain=PrimaryDomain.P1,
            summary="Knowledge Root",
            provenance=("context://roots",),
            source_version_id="sv-test",
        ),
    )
    _upsert(
        store,
        Node(
            node_id="P1",
            parent_id="KROOT",
            kind=NodeKind.PRIMARY,
            domain=PrimaryDomain.P1,
            summary="Primary",
            provenance=("context://roots",),
            source_version_id="sv-test",
        ),
    )
    for index in range(count):
        node_id = f"n-lesson-{index:03d}"
        _upsert(
            store,
            Node(
                node_id=node_id,
                parent_id="P1",
                kind=NodeKind.CHILD,
                domain=PrimaryDomain.P1,
                summary=f"lesson {index:03d} about gates and review discipline",
                provenance=("context://corpus/lesson.md",),
                source_version_id="sv-test",
            ),
        )
        _relate(store, "P1", node_id)
    projector.rebuild()
    return KnowledgeService(store, projector)


def test_trim_search_is_skipped_when_the_payload_fits(tmp_path: Path) -> None:
    """Under budget: exactly one payload build, no trim search at all."""

    service = _many_children_service(tmp_path, 4)
    response = service.query(QueryRequest(purpose="gates", domain="P1", token_budget=8192))

    assert response.truncated is False
    assert response.results, "the fixture must return results, or the test proves nothing"
    assert service.trim_builds == 1, (
        f"a fitting payload must be built once; got {service.trim_builds} builds"
    )


def test_trim_search_costs_logarithmically_in_payload_builds(tmp_path: Path) -> None:
    """Over budget: binary search, bounded well below the linear count."""

    total = 48
    service = _many_children_service(tmp_path, total)
    # Above the mandatory metadata floor (node_versions over 48 nodes ≈336
    # tokens), below the full 48-result payload — the trim must actually run.
    budget = 700
    response = service.query(
        QueryRequest(purpose="gates and review", domain="P1", token_budget=budget, max_nodes=total)
    )

    assert response.estimated_tokens <= budget
    assert response.truncated is True, "the fixture must actually trim, or it proves nothing"
    # The old loop built a payload per dropped result: up to `total` builds.
    # The search may spend 1 (untrimmed) + ceil(log2 total) + the upward check.
    ceiling = 1 + math.ceil(math.log2(total)) + 4
    assert service.trim_builds <= ceiling, (
        f"{service.trim_builds} builds for {total} results exceeds the logarithmic "
        f"ceiling {ceiling}; the linear loop is back"
    )
    assert len(response.results) < total, "the response must be trimmed"


def _result(node_id: str, width: int = 40) -> ResultNode:
    return ResultNode(
        node_id=node_id,
        summary="x" * width,
        domain="P1",
        kind="function",
        version=1,
        confidence="0.500000000000",
        p="0.000000000000",
    )


def _meta() -> dict[str, object]:
    return {
        "audit_event_id": "audit-test",
        "projection_version": "gen-test",
        "required_knowledge_watermark": 0,
        "source_knowledge_high_watermark": 0,
        "stale": False,
        "routing": "direct",
    }


def _build(service: KnowledgeService, ranked: list[ResultNode], count: int, budget: int):
    return service._build_query_response(
        ranked,
        count,
        base=dict(_meta()),
        node_versions={row.node_id: 1 for row in ranked},
        provenance=(),
        required_watermark=0,
        at=datetime(2026, 11, 30, tzinfo=UTC),
        truncated=count < len(ranked),
    )


def test_trim_keeps_the_longest_fitting_prefix(tmp_path: Path) -> None:
    """The search returns exactly what the shipped one-at-a-time loop returned."""

    service = _many_children_service(tmp_path, 1)
    ranked = [_result(f"function:{index:04d}") for index in range(24)]
    budget = 512
    ranked[0].model_copy()

    fitted = service._fit_results_to_budget(
        ranked,
        base=dict(_meta()),
        node_versions={row.node_id: 1 for row in ranked},
        provenance=(),
        required_watermark=0,
        at=datetime(2026, 11, 30, tzinfo=UTC),
        token_budget=budget,
    )

    # Reference: the shipped loop, drop one result per iteration.
    reference = None
    for count in range(len(ranked), -1, -1):
        candidate = _build(service, ranked, count, budget)
        if candidate.estimated_tokens <= budget:
            reference = candidate
            break
    assert reference is not None
    assert len(fitted.results) == len(reference.results), (
        f"search kept {len(fitted.results)} results, the linear loop kept "
        f"{len(reference.results)}"
    )
    assert fitted.estimated_tokens <= budget
    assert fitted.truncated is True