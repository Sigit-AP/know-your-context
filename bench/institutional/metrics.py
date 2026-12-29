"""Information-retrieval metrics with explicit, tested ranking conventions.

Pure functions. No dataset, no product, no I/O, no numpy — a ranking and a gold
set go in, a float in ``[0.0, 1.0]`` comes out. Everything a caller could
disagree about is decided here, once, and pinned by a test:

Ranking contract
----------------
A ranking is a sequence of document ids ordered **best first**. The metrics
consume that order as given:

* **Ties are never broken here.** If a system assigns equal scores to two
  documents, the order it hands over is the order that gets scored. Callers
  that rank by score should use :func:`rank_by_score`, which implements the
  documented tie-break (score descending, then id ascending) so two runs of the
  same system cannot drift apart. A test proves an ambiguous order really does
  change the metric, so nobody can rely on luck.
* **Duplicate ids are collapsed, keeping the first occurrence.** ``["a",
  "a", "b"]`` is scored as ``["a", "b"]``. A duplicate is never a second
  chance at the same gold document, and it never occupies a slot.
* **A ranking shorter than ``k`` is scored against ``k``**, not against its own
  length, for ``precision_at_k`` only. This is the trec_eval / ir_measures
  convention: a system that returns three results where ten were requested has
  failed to fill the list, and the metric says so. ``recall_at_k``,
  ``mrr_at_k``, ``ndcg_at_k``, ``map_at_k`` and ``hit_rate_at_k`` need no such
  decision: a missing result is simply a miss.
* **An empty ranking scores 0.0** on every metric (never ``None``, never a
  raise) provided the gold set is non-empty.
* **Gold ids absent from the ranking are misses.** They are counted in every
  denominator, which is why ``recall_at_k`` can never exceed
  ``len(ranking) / len(gold)``.

Gold contract
-------------
``gold`` is either a collection of relevant ids (binary relevance, gain 1.0) or
a mapping ``id -> relevance`` (graded). Graded relevance must be finite and
``>= 0``; a negative grade raises ``ValueError`` because an exponential-gain
nDCG over a negative grade is meaningless. "Relevant" always means grade
``> 0``.

Empty gold
----------
A gold set with no relevant document makes ``0 / 0``. Metrics normalised by
``|gold|`` — ``recall_at_k``, ``mrr_at_k``, ``map_at_k`` — raise
``ValueError``: the question has no answer, and a silent ``0.0`` would average
a fabricated number into a report. Metrics normalised by ``k`` or by
existence — ``precision_at_k``, ``hit_rate_at_k`` — return ``0.0``, which is the
true answer: nothing relevant was retrieved. ``ndcg_at_k`` raises when ``gold``
is empty and returns ``0.0`` when every grade is zero (ideal DCG is zero).

Metric definitions (all at cut-off ``k``)
-----------------------------------------
``recall_at_k``    ``|relevant ∩ top_k| / |gold|``
``precision_at_k``  ``|relevant ∩ top_k| / k``
``mrr_at_k``       ``1 / rank`` of the first relevant document, else ``0``
``ndcg_at_k``      ``DCG@k / IDCG@k`` with gain ``2**grade - 1`` and discount
                   ``1 / log2(rank + 1)``, ``rank`` 1-based
``map_at_k``       ``(1 / |gold|) * Σ_{i<=k, rel_i} precision_at_i``
``hit_rate_at_k``  ``1.0`` if any relevant document appears in the top ``k``

Gains are exponential rather than linear so a grade-3 document is worth seven
grade-1 documents, which is what graded relevance is for.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Hashable, Mapping, Sequence

__all__ = [
    "Gold",
    "Ranking",
    "hit_rate_at_k",
    "map_at_k",
    "mrr_at_k",
    "ndcg_at_k",
    "precision_at_k",
    "rank_by_score",
    "recall_at_k",
]

type Ranking = Sequence[Hashable]
type Gold = Collection[Hashable] | Mapping[Hashable, float]


# --------------------------------------------------------------------- helpers
def _check_k(k: int, metric: str) -> None:
    if isinstance(k, bool) or not isinstance(k, int):
        raise TypeError(f"{metric}: k must be an int, got {type(k).__name__}")
    if k < 1:
        raise ValueError(f"{metric}: k must be >= 1, got {k}")


def _dedupe(ranking: Ranking) -> tuple[Hashable, ...]:
    """Collapse duplicate ids, keeping the first (best-ranked) occurrence."""
    seen: set[Hashable] = set()
    out: list[Hashable] = []
    for doc in ranking:
        try:
            duplicate = doc in seen
        except TypeError as exc:  # unhashable id
            raise TypeError(f"ranking ids must be hashable, got {type(doc).__name__}") from exc
        if duplicate:
            continue
        seen.add(doc)
        out.append(doc)
    return tuple(out)


def _gains(gold: Gold) -> dict[Hashable, float]:
    """Normalise gold to ``id -> gain``, validating graded values."""
    if isinstance(gold, Mapping):
        out: dict[Hashable, float] = {}
        for doc, relevance in gold.items():
            grade = float(relevance)
            if not math.isfinite(grade) or grade < 0.0:
                raise ValueError(f"relevance must be finite and >= 0, got {relevance!r} for {doc!r}")
            out[doc] = grade
        return out
    try:
        return {doc: 1.0 for doc in gold}
    except TypeError as exc:
        raise TypeError("gold ids must be hashable") from exc


def _relevant(gains: Mapping[Hashable, float]) -> set[Hashable]:
    return {doc for doc, grade in gains.items() if grade > 0.0}


def _require_relevant(gains: Mapping[Hashable, float], metric: str) -> set[Hashable]:
    relevant = _relevant(gains)
    if not relevant:
        raise ValueError(f"{metric} is undefined when gold contains no relevant document (0 / 0)")
    return relevant


def _top_k(ranking: Ranking, k: int) -> tuple[Hashable, ...]:
    return _dedupe(ranking)[:k]


# --------------------------------------------------------------------- metrics
def recall_at_k(ranking: Ranking, gold: Gold, k: int) -> float:
    """Fraction of the gold set retrieved in the top ``k``.

    Denominator is ``|gold|``, so a gold document missing from the ranking
    permanently caps recall. Raises ``ValueError`` on an empty gold set.
    """
    _check_k(k, "recall_at_k")
    relevant = _require_relevant(_gains(gold), "recall_at_k")
    hits = sum(1 for doc in _top_k(ranking, k) if doc in relevant)
    return hits / len(relevant)


def precision_at_k(ranking: Ranking, gold: Gold, k: int) -> float:
    """Fraction of the top ``k`` slots that are relevant.

    Denominator is ``k`` even when the ranking is shorter, so a short return is
    penalised (trec_eval convention). Returns ``0.0`` on an empty gold set.
    """
    _check_k(k, "precision_at_k")
    relevant = _relevant(_gains(gold))
    if not relevant:
        return 0.0
    hits = sum(1 for doc in _top_k(ranking, k) if doc in relevant)
    return hits / k


def mrr_at_k(ranking: Ranking, gold: Gold, k: int) -> float:
    """Reciprocal rank of the first relevant document in the top ``k``, else 0."""
    _check_k(k, "mrr_at_k")
    relevant = _require_relevant(_gains(gold), "mrr_at_k")
    for rank, doc in enumerate(_top_k(ranking, k), start=1):
        if doc in relevant:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(ranking: Ranking, gold: Gold, k: int) -> float:
    """Normalised discounted cumulative gain with exponential gain.

    ``gain(grade) = 2**grade - 1``, ``discount(rank) = 1 / log2(rank + 1)``,
    ``rank`` 1-based. The ideal DCG is the gold gain vector sorted descending and
    cut at ``k``. Returns ``0.0`` when every grade is zero.
    """
    _check_k(k, "ndcg_at_k")
    gains = _gains(gold)
    if not gains:
        raise ValueError("ndcg_at_k is undefined when gold is empty (0 / 0)")
    top = _top_k(ranking, k)
    dcg = math.fsum(_discounted_gain(gains.get(doc, 0.0), rank) for rank, doc in enumerate(top, start=1))
    ideal = sorted(gains.values(), reverse=True)[:k]
    idcg = math.fsum(_discounted_gain(grade, rank) for rank, grade in enumerate(ideal, start=1))
    if idcg == 0.0:
        return 0.0
    return dcg / idcg


def _discounted_gain(grade: float, rank: int) -> float:
    return (2.0**grade - 1.0) / math.log2(rank + 1)


def map_at_k(ranking: Ranking, gold: Gold, k: int) -> float:
    """Average precision at ``k``, normalised by ``|gold|``.

    Each relevant hit at rank ``i <= k`` contributes its precision at ``i``; the
    sum is divided by the *full* gold size, so cutting ``k`` below ``|gold|``
    lowers the score rather than rescaling it away.
    """
    _check_k(k, "map_at_k")
    relevant = _require_relevant(_gains(gold), "map_at_k")
    hits = 0
    total = 0.0
    for rank, doc in enumerate(_top_k(ranking, k), start=1):
        if doc in relevant:
            hits += 1
            total += hits / rank
    return total / len(relevant)


def hit_rate_at_k(ranking: Ranking, gold: Gold, k: int) -> float:
    """``1.0`` if at least one relevant document is in the top ``k``, else ``0.0``."""
    _check_k(k, "hit_rate_at_k")
    relevant = _relevant(_gains(gold))
    if not relevant:
        return 0.0
    return 1.0 if any(doc in relevant for doc in _top_k(ranking, k)) else 0.0


# ------------------------------------------------------------------ tie-breaks
def rank_by_score(ids: Sequence[Hashable], scores: Sequence[float]) -> tuple[Hashable, ...]:
    """Order ids by score descending, breaking ties by id ascending.

    This is the single tie-break rule for the benchmark: it is total, it is
    reproducible across runs and dict orderings, and every system's raw scores
    must pass through here before a metric sees them. Scores must be finite.
    """
    if len(ids) != len(scores):
        raise ValueError(f"ids and scores must have equal length, got {len(ids)} and {len(scores)}")
    pairs: list[tuple[Hashable, float]] = []
    for doc, score in zip(ids, scores, strict=True):
        value = float(score)
        if not math.isfinite(value):
            raise ValueError(f"score for {doc!r} must be finite, got {score!r}")
        pairs.append((doc, value))
    pairs.sort(key=lambda pair: (-pair[1], pair[0]))
    return tuple(doc for doc, _ in pairs)
