"""Known-answer tests for the institutional IR metrics.

Every expected value here was derived by hand from the formula in
``bench/institutional/metrics.py`` (arithmetic shown in the test docstrings),
never by running the implementation and pasting its output. Where a value
depends on a logarithm the test spells the expression out with ``math.log2`` so
the arithmetic stays visible.
"""

from __future__ import annotations

import math

import pytest
from bench.institutional.metrics import (
    hit_rate_at_k,
    map_at_k,
    mrr_at_k,
    ndcg_at_k,
    precision_at_k,
    rank_by_score,
    recall_at_k,
)

RANKING = ["a", "b", "c", "d", "e"]
BINARY_GOLD = {"b", "d"}


# ------------------------------------------------------------------ binary core
def test_binary_metrics_known_answer() -> None:
    """ranking a b c d e, gold {b, d}.

    P@3 = 1/3, P@5 = 2/5, R@3 = 1/2, R@5 = 1,
    MRR = 1/2 (b at rank 2), hit@3 = 1,
    AP@5 = (1/2) * (1/2 + 2/4) = 0.5.
    """
    assert precision_at_k(RANKING, BINARY_GOLD, 3) == pytest.approx(1 / 3)
    assert precision_at_k(RANKING, BINARY_GOLD, 5) == pytest.approx(0.4)
    assert recall_at_k(RANKING, BINARY_GOLD, 3) == pytest.approx(0.5)
    assert recall_at_k(RANKING, BINARY_GOLD, 5) == pytest.approx(1.0)
    assert mrr_at_k(RANKING, BINARY_GOLD, 5) == pytest.approx(0.5)
    assert hit_rate_at_k(RANKING, BINARY_GOLD, 3) == pytest.approx(1.0)
    assert map_at_k(RANKING, BINARY_GOLD, 5) == pytest.approx(0.5)


def test_ndcg_binary_known_answer() -> None:
    """DCG = 1/log2(3) + 1/log2(5); IDCG = 1/log2(2) + 1/log2(3)."""
    dcg = 1 / math.log2(3) + 1 / math.log2(5)
    idcg = 1 / math.log2(2) + 1 / math.log2(3)
    assert ndcg_at_k(RANKING, BINARY_GOLD, 5) == pytest.approx(dcg / idcg)
    assert ndcg_at_k(RANKING, BINARY_GOLD, 5) == pytest.approx(0.6509209298071326)


def test_ndcg_graded_known_answer() -> None:
    """gold {a:3, b:2, c:1}, ranking b a x c.

    gain(g) = 2**g - 1, discount(r) = 1/log2(r+1):
    DCG  = 3/1 + 7/log2(3) + 0/log2(4) + 1/log2(5)
    IDCG = 7/1 + 3/log2(3) + 1/log2(4)   (ideal order a, b, c)
    """
    gold = {"a": 3.0, "b": 2.0, "c": 1.0}
    dcg = 3 / 1 + 7 / math.log2(3) + 1 / math.log2(5)
    idcg = 7 / 1 + 3 / math.log2(3) + 1 / math.log2(4)
    assert ndcg_at_k(["b", "a", "x", "c"], gold, 4) == pytest.approx(dcg / idcg)
    assert ndcg_at_k(["b", "a", "x", "c"], gold, 4) == pytest.approx(0.8354477690556398)


def test_ndcg_graded_prefers_the_better_ordering() -> None:
    """Under grades {a:3, b:2, c:1}, moving the grade-3 document up must raise nDCG.

    a b c -> DCG = 7/1 + 3/log2(3) + 1/log2(4) = IDCG, so 1.0
    c b a -> DCG = 1/1 + 3/log2(3) + 7/log2(4) = 1 + 1.8928 + 3.5 = 6.3928
    """
    gold = {"a": 3.0, "b": 2.0, "c": 1.0}
    assert ndcg_at_k(["a", "b", "c"], gold, 3) == pytest.approx(1.0)
    assert ndcg_at_k(["c", "b", "a"], gold, 3) == pytest.approx(6.392789260714373 / 9.392789260714373)
    assert ndcg_at_k(["a", "b", "c"], gold, 3) > ndcg_at_k(["c", "b", "a"], gold, 3)


def test_perfect_ranking_scores_one_everywhere() -> None:
    ranking = ["a", "c", "b", "d"]
    gold = {"a", "c"}
    assert recall_at_k(ranking, gold, 4) == 1.0
    assert ndcg_at_k(ranking, gold, 4) == pytest.approx(1.0)
    assert precision_at_k(ranking, gold, 2) == 1.0
    assert hit_rate_at_k(ranking, gold, 1) == 1.0
    assert mrr_at_k(ranking, gold, 4) == 1.0


def test_reversed_ranking_nothing_in_top_k() -> None:
    ranking = ["x", "y", "b", "d"]
    assert precision_at_k(ranking, BINARY_GOLD, 2) == 0.0
    assert recall_at_k(ranking, BINARY_GOLD, 2) == 0.0
    assert mrr_at_k(ranking, BINARY_GOLD, 2) == 0.0
    assert hit_rate_at_k(ranking, BINARY_GOLD, 2) == 0.0
    assert map_at_k(ranking, BINARY_GOLD, 2) == 0.0
    assert ndcg_at_k(ranking, BINARY_GOLD, 2) == 0.0


# ------------------------------------------------------------- degenerate cases
def test_empty_ranking_scores_zero() -> None:
    """No results retrieved: every metric is 0.0, none raises, none returns None."""
    empty: list[str] = []
    assert recall_at_k(empty, BINARY_GOLD, 5) == 0.0
    assert precision_at_k(empty, BINARY_GOLD, 5) == 0.0
    assert mrr_at_k(empty, BINARY_GOLD, 5) == 0.0
    assert ndcg_at_k(empty, BINARY_GOLD, 5) == 0.0
    assert map_at_k(empty, BINARY_GOLD, 5) == 0.0
    assert hit_rate_at_k(empty, BINARY_GOLD, 5) == 0.0


def test_k_larger_than_ranking_length() -> None:
    """Two documents returned where k=10: precision divides by k, recall does not.

    gold {a, b}, both retrieved: P@10 = 2/10 = 0.2 (trec_eval convention: an
    unfilled list is penalised). R@10 = 2/2 = 1.0 because both were retrieved,
    and AP@10 = (1/1 + 2/2) / 2 = 1.0.
    """
    ranking = ["a", "b"]
    gold = {"a", "b"}
    assert precision_at_k(ranking, gold, 10) == pytest.approx(0.2)
    assert recall_at_k(ranking, gold, 10) == 1.0
    assert ndcg_at_k(ranking, gold, 10) == pytest.approx(1.0)
    assert map_at_k(ranking, gold, 10) == pytest.approx(1.0)


def test_precision_denominator_is_k_not_returned_length() -> None:
    """One relevant document returned where ten were asked for: 1/10, not 1.0."""
    assert precision_at_k(["a"], {"a"}, 10) == pytest.approx(0.1)
    assert precision_at_k(["a"], {"a"}, 1) == 1.0


def test_duplicate_ids_collapsed_keeping_first() -> None:
    """['a', 'a', 'b'] is scored as ['a', 'b'] — a duplicate is not a second slot.

    P@2 = 1/2 (gold {b}: b occupies the effective rank 2) and R@1 = 0.
    Without collapsing, P@2 would be 0/2 and R@2 would be 0.
    """
    ranking = ["a", "a", "b"]
    gold = {"b"}
    assert precision_at_k(ranking, gold, 2) == pytest.approx(0.5)
    assert recall_at_k(ranking, gold, 2) == 1.0
    assert mrr_at_k(ranking, gold, 2) == pytest.approx(0.5)
    assert recall_at_k(ranking, gold, 1) == 0.0


def test_duplicate_ids_do_not_double_count_a_gold_hit() -> None:
    """A repeated relevant id cannot earn recall twice."""
    assert recall_at_k(["a", "a", "a"], {"a", "b"}, 3) == pytest.approx(0.5)
    assert precision_at_k(["a", "a", "a"], {"a", "b"}, 3) == pytest.approx(1 / 3)


def test_missing_gold_ids_are_misses() -> None:
    """Gold {a, z}; z never appears, so recall is capped at 1/2."""
    ranking = ["a", "b", "c"]
    assert recall_at_k(ranking, {"a", "z"}, 3) == pytest.approx(0.5)
    assert map_at_k(ranking, {"a", "z"}, 3) == pytest.approx(0.5)
    assert ndcg_at_k(ranking, {"a", "z"}, 3) == pytest.approx(1 / (1 + 1 / math.log2(3)))


def test_empty_gold_raises_for_gold_normalised_metrics() -> None:
    """0/0 is undefined: recall, MRR, MAP and nDCG refuse rather than invent 0."""
    with pytest.raises(ValueError, match="no relevant|empty"):
        recall_at_k(RANKING, set(), 3)
    with pytest.raises(ValueError, match="no relevant|empty"):
        mrr_at_k(RANKING, set(), 3)
    with pytest.raises(ValueError, match="no relevant|empty"):
        map_at_k(RANKING, set(), 3)
    with pytest.raises(ValueError, match="no relevant|empty"):
        ndcg_at_k(RANKING, set(), 3)


def test_empty_gold_is_defined_for_k_normalised_metrics() -> None:
    """Nothing was retrieved relevantly, so precision and hit rate are truly 0."""
    assert precision_at_k(RANKING, set(), 3) == 0.0
    assert hit_rate_at_k(RANKING, set(), 3) == 0.0


def test_all_zero_grades_ndcg_is_zero() -> None:
    """IDCG == 0 when every grade is 0; the ratio is defined as 0.0, not a crash."""
    assert ndcg_at_k(["a", "b"], {"a": 0.0, "b": 0.0}, 2) == 0.0


def test_negative_grade_rejected() -> None:
    with pytest.raises(ValueError, match="relevance"):
        ndcg_at_k(RANKING, {"a": -1.0}, 3)


def test_non_finite_grade_rejected() -> None:
    with pytest.raises(ValueError, match="relevance"):
        ndcg_at_k(RANKING, {"a": math.inf}, 3)


def test_k_validation() -> None:
    with pytest.raises(ValueError, match="k must be >= 1"):
        precision_at_k(RANKING, BINARY_GOLD, 0)
    with pytest.raises(ValueError, match="k must be >= 1"):
        recall_at_k(RANKING, BINARY_GOLD, -3)
    with pytest.raises(TypeError, match="k must be an int"):
        precision_at_k(RANKING, BINARY_GOLD, 2.5)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="k must be an int"):
        precision_at_k(RANKING, BINARY_GOLD, True)  # bool is not a cut-off


# ------------------------------------------------------------------------ ties
def test_tie_order_is_respected_not_repaired() -> None:
    """Two orderings of the same tied pair give different MRR: the order is the input."""
    gold = {"a"}
    assert mrr_at_k(["a", "z"], gold, 1) == 1.0
    assert mrr_at_k(["z", "a"], gold, 1) == 0.0


def test_rank_by_score_breaks_ties_by_id_ascending() -> None:
    assert rank_by_score(["b", "a"], [0.5, 0.5]) == ("a", "b")
    assert rank_by_score(["c", "b", "a"], [1.0, 0.5, 0.5]) == ("c", "a", "b")
    assert rank_by_score(["a", "b"], [0.1, 0.9]) == ("b", "a")


def test_rank_by_score_is_deterministic_under_permuted_input() -> None:
    """The same multiset of (id, score) pairs always yields the same ranking."""
    forward = rank_by_score(["a", "b", "c", "d"], [0.4, 0.9, 0.4, 0.0])
    backward = rank_by_score(["d", "c", "b", "a"], [0.0, 0.4, 0.9, 0.4])
    assert forward == backward == ("b", "a", "c", "d")


def test_rank_by_score_validation() -> None:
    with pytest.raises(ValueError, match="equal length"):
        rank_by_score(["a"], [0.1, 0.2])
    with pytest.raises(ValueError, match="finite"):
        rank_by_score(["a"], [math.nan])


# ------------------------------------------------------------------ invariants
def test_scores_are_bounded() -> None:
    gold = {"a", "c"}
    for k in (1, 2, 3, 5):
        assert 0.0 <= precision_at_k(RANKING, gold, k) <= 1.0
        assert 0.0 <= recall_at_k(RANKING, gold, k) <= 1.0
        assert 0.0 <= ndcg_at_k(RANKING, gold, k) <= 1.0
        assert 0.0 <= map_at_k(RANKING, gold, k) <= 1.0
        assert 0.0 <= mrr_at_k(RANKING, gold, k) <= 1.0


def test_map_at_k_truncation_lowers_score() -> None:
    """Normalised by |gold| = 2, so a cut-off below the last gold hit lowers the score.

    k=1: 'a' -> 0.  k=4: b@2 contributes 1/2, d@4 contributes 2/4 -> (1/2 + 1/2)/2 = 0.5.
    ['b', 'x', 'd'] at k=3: 1/1 + 2/3 = 1.6667, / 2 = 0.8333.
    """
    assert map_at_k(RANKING, BINARY_GOLD, 1) == 0.0
    assert map_at_k(RANKING, BINARY_GOLD, 4) == pytest.approx(0.5)
    assert map_at_k(RANKING, BINARY_GOLD, 5) == pytest.approx(0.5)
    assert map_at_k(["b", "x", "d"], BINARY_GOLD, 2) == pytest.approx(0.5)
    assert map_at_k(["b", "x", "d"], BINARY_GOLD, 3) == pytest.approx(5 / 6)
