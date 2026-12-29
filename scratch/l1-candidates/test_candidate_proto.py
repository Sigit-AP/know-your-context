from __future__ import annotations

from decimal import Decimal

import candidate_proto as proto

from know_your_context.retrieval import RankedHit


def hit(node_id: str, score: str) -> RankedHit:
    return RankedHit(node_id=node_id, score=Decimal(score))


def test_direct_neighbour_inherits_best_admitted_source_file_score() -> None:
    assert hasattr(proto, "augment_with_direct_neighbours"), "candidate source is not implemented"
    hits, candidates, added = proto.augment_with_direct_neighbours(
        ranked_hits=[hit("a1", "2"), hit("b1", "4"), hit("a2", "3")],
        candidate_ids={"a1", "a2", "b1"},
        node_file={"a1": "a.py", "a2": "a.py", "b1": "b.py", "gold": "gold.py"},
        representatives={"a.py": "a1", "b.py": "b1", "gold.py": "gold"},
        adjacency={"a.py": {"gold.py"}, "b.py": {"gold.py"}},
    )

    assert candidates == {"a1", "a2", "b1", "gold"}
    assert added == {"gold.py": Decimal("5")}
    assert hits[-1].node_id == "gold"
    assert hits[-1].score == Decimal("5")


def test_existing_candidate_is_not_duplicated() -> None:
    hits, candidates, added = proto.augment_with_direct_neighbours(
        ranked_hits=[hit("a", "2"), hit("gold", "1")],
        candidate_ids={"a", "gold"},
        node_file={"a": "a.py", "gold": "gold.py"},
        representatives={"a.py": "a", "gold.py": "gold"},
        adjacency={"a.py": {"gold.py"}},
    )

    assert len(hits) == 2
    assert candidates == {"a", "gold"}
    assert added == {}


def test_unmatched_files_do_not_generate_neighbours() -> None:
    original = [hit("a", "2")]
    hits, candidates, added = proto.augment_with_direct_neighbours(
        ranked_hits=original,
        candidate_ids=set(),
        node_file={"a": "a.py", "gold": "gold.py"},
        representatives={"a.py": "a", "gold.py": "gold"},
        adjacency={"a.py": {"gold.py"}},
    )

    assert hits == original
    assert candidates == set()
    assert added == {}
