"""Cycle-4 retrieval levers, pinned independently of the benchmark harness."""

from __future__ import annotations

from decimal import Decimal

from know_your_context.retrieval import RankedHit
from know_your_context.retrieval_levers import (
    replace_with_direct_neighbours,
    rerank_weak_symbol_paths,
)


def _node(node_id: str, path: str, label: str = "helper", *, branch: bool = False) -> dict:
    return {
        "id": node_id,
        "label": label,
        "kind": "branch" if branch else "leaf",
        "provenance": [f"code://{path}" if branch else f"code://{path}#L1"],
    }


def _hit(node_id: str, score: str) -> RankedHit:
    return RankedHit(node_id=node_id, score=Decimal(score))


def test_neighbours_replace_lowest_scoring_files_without_appending() -> None:
    nodes = {
        "source": _node("source", "pkg/source.py", "parse_config"),
        "low": _node("low", "pkg/low.py", "unrelated"),
        "neighbour": _node("neighbour", "pkg/target.py", "target"),
    }
    candidates = {"source", "low"}
    hits = [_hit("source", "4"), _hit("low", "1")]

    changed, ids, audit = replace_with_direct_neighbours(
        ranked_hits=hits,
        candidate_ids=candidates,
        nodes=nodes,
        adjacency={"pkg/source.py": {"pkg/target.py"}},
        baseline_order=["source", "low"],
        limit=8,
    )

    assert ids == {"source", "neighbour"}
    assert {node["provenance"][0] for node in nodes.values()}  # fixture is source-backed
    assert audit.added_paths == ("pkg/target.py",)
    assert audit.removed_paths == ("pkg/low.py",)
    assert len([hit for hit in changed if hit.node_id == "neighbour"]) == 1
    assert next(hit for hit in changed if hit.node_id == "neighbour").score == Decimal("4")


def test_neighbour_expansion_is_capped_at_eight_and_deterministic() -> None:
    nodes = {"source": _node("source", "pkg/source.py", "parse_config")}
    candidates = {"source"}
    for index in range(12):
        path = f"pkg/existing{index:02d}.py"
        node_id = f"existing{index:02d}"
        nodes[node_id] = _node(node_id, path)
        candidates.add(node_id)
    adjacency = {f"pkg/target{index:02d}.py": set() for index in range(10)}
    for index in range(10):
        path = f"pkg/target{index:02d}.py"
        node_id = f"target{index:02d}"
        nodes[node_id] = _node(node_id, path)
        adjacency[path] = set()
    adjacency["pkg/source.py"] = {f"pkg/target{index:02d}.py" for index in range(10)}
    baseline = ["source", *(f"existing{index:02d}" for index in range(12))]
    hits = [_hit("source", "5")]

    first = replace_with_direct_neighbours(
        ranked_hits=hits,
        candidate_ids=set(candidates),
        nodes=nodes,
        adjacency=adjacency,
        baseline_order=baseline,
        limit=8,
    )
    second = replace_with_direct_neighbours(
        ranked_hits=list(reversed(hits)),
        candidate_ids=set(candidates),
        nodes=dict(reversed(list(nodes.items()))),
        adjacency=dict(reversed(list(adjacency.items()))),
        baseline_order=baseline,
        limit=8,
    )

    assert first[2].added_paths == tuple(f"pkg/target{index:02d}.py" for index in range(8))
    assert len(first[2].removed_paths) == 8
    assert first[0] == second[0]
    assert first[1] == second[1]
    assert first[2] == second[2]


def test_neighbour_expansion_does_not_double_count_an_existing_global_hit() -> None:
    nodes = {
        "source": _node("source", "pkg/source.py", "parse_config"),
        "low": _node("low", "pkg/low.py"),
        "neighbour": _node("neighbour", "pkg/target.py", "target"),
    }
    hits = [_hit("source", "4"), _hit("low", "1"), _hit("neighbour", "2")]

    changed, _, _ = replace_with_direct_neighbours(
        ranked_hits=hits,
        candidate_ids={"source", "low"},
        nodes=nodes,
        adjacency={"pkg/source.py": {"pkg/target.py"}},
        baseline_order=["source", "low"],
        limit=8,
    )

    neighbour_hits = [hit for hit in changed if hit.node_id == "neighbour"]
    assert len(neighbour_hits) == 1
    assert neighbour_hits[0].score == Decimal("4")


def test_path_rerank_pins_rank_one_even_when_another_file_has_more_evidence() -> None:
    ranked = ["pkg/current.py", "pkg/config.py"]

    result = rerank_weak_symbol_paths(
        ranked,
        "fix config loading",
        {"pkg/current.py": {"unrelated"}, "pkg/config.py": set()},
    )

    assert result == ranked


def test_path_rerank_boosts_only_weak_symbol_files() -> None:
    ranked = ["pkg/current.py", "pkg/strong.py", "pkg/nested/target.py", "pkg/other.py"]
    symbols = {
        "pkg/current.py": {"current"},
        # Stronger symbol evidence than path evidence: no path boost.
        "pkg/strong.py": {"nested", "loading"},
        # One directory-path hit and no symbol hit: eligible for the path score.
        "pkg/nested/target.py": set(),
        "pkg/other.py": set(),
    }

    result = rerank_weak_symbol_paths(ranked, "fix nested loading", symbols)

    assert result == ["pkg/current.py", "pkg/nested/target.py", "pkg/strong.py", "pkg/other.py"]
    assert set(result) == set(ranked)


def test_explicit_candidate_name_hint_freezes_the_whole_ranking() -> None:
    ranked = ["pkg/current.py", "pkg/config.py"]
    symbols = {"pkg/current.py": set(), "pkg/config.py": set()}

    assert rerank_weak_symbol_paths(ranked, "fix pkg/config.py loading", symbols) == ranked
    nested = ["pkg/current.py", "pkg/other.py", "pkg/nested/target.py"]
    nested_symbols = {path: set() for path in nested}
    assert rerank_weak_symbol_paths(nested, "fix nested loading", nested_symbols) != nested


def test_path_rerank_is_deterministic_for_ties() -> None:
    ranked = ["pkg/current.py", "pkg/nested/a.py", "pkg/nested/b.py"]
    symbols = {path: set() for path in ranked}

    forward = rerank_weak_symbol_paths(ranked, "nested", symbols)
    backward = rerank_weak_symbol_paths(ranked, "nested", dict(reversed(list(symbols.items()))))

    assert forward == backward == ranked
