"""Inferential statistics for paired benchmark cells.

Every function is pure and deterministic. The only randomness in the module is
the bootstrap resampler, which takes its generator from an explicit ``seed`` so
the same input and seed reproduce the same interval byte for byte.

Why the Wilcoxon test is hand-written
-------------------------------------
``scipy`` is **not** a dependency of this repository (see ``pyproject.toml``),
so there is nothing to wrap. :func:`paired_wilcoxon` therefore implements the
sign/rank test directly:

* exact, when there are no zero differences and no tied absolute differences
  and ``n <= 50``: the null distribution of ``W+`` is computed exactly by
  subset-sum dynamic programming over the ranks ``1..n``, and
  ``p = min(1, 2 * P(W+ <= W))``;
* normal approximation with tie correction (and continuity correction)
  otherwise, which is what every statistical package falls back to.

The exact branch is checked against a brute-force enumeration over all ``2**n``
sign assignments, an independent algorithm, and the null distribution itself is
checked against a hand-written table for ``n = 3`` and ``n = 4``.

Fail-closed power
-----------------
:func:`power_note` returns prose that starts with a machine-checkable token:
``REFUSED``, ``UNDERPOWERED`` or ``ADEQUATE``. ``REFUSED`` is not a warning: no
p-value from such a cell can reach the declared alpha, so no claim is permitted
at all. Callers should treat anything but ``ADEQUATE`` as "do not report a
win".
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

__all__ = [
    "Interval",
    "WilcoxonResult",
    "HolmResult",
    "MIN_PAIRS_FOR_SIGNIFICANCE",
    "bootstrap_ci",
    "cohens_d",
    "effect_size_cliffs_delta",
    "holm_bonferroni",
    "min_detectable_effect",
    "paired_wilcoxon",
    "power_note",
]

#: Smallest pair count at which the exact two-sided Wilcoxon test can reach
#: alpha = 0.05 at all (``2 / 2**6 = 0.03125``). Below this, significance is
#: arithmetically impossible, not merely unlikely.
MIN_PAIRS_FOR_SIGNIFICANCE = 6

#: Paired effect size (Cohen's dz) above which a cell is called underpowered.
#: 0.8 is the conventional "large" threshold; a design that can only see large
#: effects cannot support a claim about a small or moderate one.
MDE_UNDERPOWERED_ABOVE = 0.8

_STD_NORMAL = NormalDist()


# ------------------------------------------------------------------- bootstrap
@dataclass(frozen=True)
class Interval:
    """A percentile bootstrap interval and the point estimate it surrounds."""

    low: float
    high: float
    point: float

    @property
    def width(self) -> float:
        return self.high - self.low


def bootstrap_ci(
    values: Sequence[float],
    statistic: Callable[[np.ndarray], float] = np.mean,
    n: int = 10_000,
    alpha: float = 0.05,
    seed: int = 0,
) -> Interval:
    """Percentile bootstrap confidence interval for ``statistic(values)``.

    Resamples ``len(values)`` observations with replacement ``n`` times and
    returns the ``alpha/2`` and ``1 - alpha/2`` quantiles of the resampled
    statistic (linear interpolation).

    ``statistic`` receives a one-dimensional ``float64`` array (so ``numpy``
    reductions such as ``np.mean`` or ``np.median`` work directly).

    ``seed`` fixes the generator: identical input + identical seed gives an
    identical interval. That is reproducibility, not stability — the numbers can
    move between numpy versions, so a reported interval should carry its seed.
    """
    data = np.asarray(values, dtype=np.float64)
    if data.ndim != 1:
        raise ValueError(f"values must be one-dimensional, got shape {data.shape}")
    if data.size < 2:
        raise ValueError(f"bootstrap needs at least 2 observations, got {data.size}")
    if not np.all(np.isfinite(data)):
        raise ValueError("values must be finite")
    if n < 1:
        raise ValueError(f"n (resamples) must be >= 1, got {n}")
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")

    rng = np.random.default_rng(seed)
    m = data.size
    draws = np.empty(n, dtype=np.float64)
    # Chunked so a large n times large m never materialises one huge matrix.
    chunk = max(1, min(n, 1_000_000 // m))
    for start in range(0, n, chunk):
        stop = min(n, start + chunk)
        idx = rng.integers(0, m, size=(stop - start, m))
        for j, row in enumerate(data[idx]):
            draws[start + j] = statistic(row)
    if not np.all(np.isfinite(draws)):
        raise ValueError("statistic produced a non-finite value on a resample")

    low, high = np.quantile(draws, [alpha / 2.0, 1.0 - alpha / 2.0])
    return Interval(low=float(low), high=float(high), point=float(statistic(data)))


# -------------------------------------------------------------------- wilcoxon
@dataclass(frozen=True)
class WilcoxonResult:
    """Result of the paired signed-rank test.

    ``statistic`` is ``min(W+, W-)``. ``method`` is ``"exact"``, ``"normal"``
    or ``"degenerate"`` (all differences zero, ``p = 1.0``).
    """

    statistic: float
    p_value: float
    method: str
    n: int


def signed_rank_null_counts(n: int) -> list[int]:
    """Exact null counts of ``W+`` for ``n`` untied signed ranks.

    ``counts[s]`` is the number of sign assignments over ranks ``1..n`` whose
    positive-rank sum equals ``s``; the list has length ``n(n+1)/2 + 1`` and
    sums to ``2**n``.
    """
    if n < 1:
        raise ValueError(f"n must be >= 1, got {n}")
    total = n * (n + 1) // 2
    counts = [0] * (total + 1)
    counts[0] = 1
    reached = 0
    for rank in range(1, n + 1):
        reached += rank
        for s in range(reached, rank - 1, -1):
            counts[s] += counts[s - rank]
    return counts


def _average_ranks(values: Sequence[float]) -> tuple[list[float], list[int]]:
    """Ranks of ``values`` ascending, ties averaged; returns (ranks, tie sizes)."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    tie_sizes: list[int] = []
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        size = j - i + 1
        average = (i + 1 + j + 1) / 2.0
        for slot in range(i, j + 1):
            ranks[order[slot]] = average
        if size > 1:
            tie_sizes.append(size)
        i = j + 1
    return ranks, tie_sizes


def paired_wilcoxon(a: Sequence[float], b: Sequence[float], alpha: float = 0.05) -> WilcoxonResult:
    """Two-sided Wilcoxon signed-rank test on the paired differences ``a - b``.

    Zero differences are discarded (Wilcoxon's original zero method) before
    ranking. Exact p-value when the non-zero differences have no tied absolute
    values and ``n <= 50``; otherwise the normal approximation with tie and
    continuity correction. ``alpha`` is accepted for interface symmetry and
    recorded by callers, not used to alter the p-value.
    """
    if len(a) != len(b):
        raise ValueError(f"paired samples must have equal length, got {len(a)} and {len(b)}")
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    diffs = [float(x) - float(y) for x, y in zip(a, b, strict=True)]
    if not all(math.isfinite(d) for d in diffs):
        raise ValueError("differences must be finite")

    non_zero = [d for d in diffs if d != 0.0]
    n = len(non_zero)
    if n == 0:
        return WilcoxonResult(statistic=0.0, p_value=1.0, method="degenerate", n=0)

    ranks, tie_sizes = _average_ranks([abs(d) for d in non_zero])
    w_plus = math.fsum(r for r, d in zip(ranks, non_zero, strict=True) if d > 0.0)
    total = n * (n + 1) / 2.0
    w_minus = total - w_plus
    statistic = min(w_plus, w_minus)

    if not tie_sizes and n <= 50:
        counts = signed_rank_null_counts(n)
        tail = sum(counts[: int(statistic) + 1])
        p_value = min(1.0, 2.0 * tail / float(2**n))
        return WilcoxonResult(statistic=statistic, p_value=p_value, method="exact", n=n)

    mu = total / 2.0
    variance = n * (n + 1) * (2 * n + 1) / 24.0 - sum(t**3 - t for t in tie_sizes) / 48.0
    sigma = math.sqrt(variance)
    deviation = abs(w_plus - mu)
    # Continuity correction must not push the deviation below zero.
    z = max(0.0, deviation - 0.5) / sigma
    p_value = min(1.0, 2.0 * _STD_NORMAL.cdf(-z))
    return WilcoxonResult(statistic=statistic, p_value=p_value, method="normal", n=n)


# ---------------------------------------------------------------- effect sizes
def effect_size_cliffs_delta(a: Sequence[float], b: Sequence[float]) -> float:
    """Cliff's delta: dominance of ``a`` over ``b`` in ``[-1, 1]``.

    ``(#a > b - #a < b) / (n_a * n_b)``. ``+1`` means every ``a`` exceeds every
    ``b``, ``0`` means the two samples are stochastically indistinguishable,
    ``-1`` is the reverse. Ties contribute nothing to the numerator.
    """
    if not a or not b:
        raise ValueError("cliff's delta needs two non-empty samples")
    greater = 0
    less = 0
    for x in a:
        fx = float(x)
        for y in b:
            fy = float(y)
            if fx > fy:
                greater += 1
            elif fx < fy:
                less += 1
    return (greater - less) / (len(a) * len(b))


def cohens_d(a: Sequence[float], b: Sequence[float]) -> float:
    """Standardised mean difference ``(mean(a) - mean(b)) / s_pooled``.

    Pooled SD uses the ``n - 1`` denominators. Positive means ``a`` is larger.
    Raises ``ValueError`` when the pooled SD is zero: with no variance the
    standardised effect is undefined, and returning ``inf`` would silently
    poison an average.
    """
    if len(a) < 2 or len(b) < 2:
        raise ValueError("cohen's d needs at least 2 observations per sample")
    mean_a = math.fsum(a) / len(a)
    mean_b = math.fsum(b) / len(b)
    var_a = math.fsum((x - mean_a) ** 2 for x in a) / (len(a) - 1)
    var_b = math.fsum((x - mean_b) ** 2 for x in b) / (len(b) - 1)
    dof = len(a) + len(b) - 2
    pooled = math.sqrt(((len(a) - 1) * var_a + (len(b) - 1) * var_b) / dof)
    if pooled == 0.0:
        raise ValueError("pooled standard deviation is zero; standardised effect is undefined")
    return (mean_a - mean_b) / pooled


# ----------------------------------------------------------------------- power
def min_detectable_effect(n: int, alpha: float = 0.05, power: float = 0.8) -> float:
    """Smallest detectable paired effect size (Cohen's dz) at ``power``.

    Normal-approximation formula ``(z_{1-alpha/2} + z_{power}) / sqrt(n)``, the
    standard planning approximation for a paired test. It is an approximation:
    for small ``n`` the exact test is strictly less powerful, so read the value
    as optimistic and let :func:`power_note` apply the conservative floor.
    """
    if n < 2:
        raise ValueError(f"n must be >= 2, got {n}")
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    if not 0.0 < power < 1.0:
        raise ValueError(f"power must be in (0, 1), got {power}")
    z_alpha = _STD_NORMAL.inv_cdf(1.0 - alpha / 2.0)
    z_power = _STD_NORMAL.inv_cdf(power)
    return (z_alpha + z_power) / math.sqrt(n)


def power_note(n_pairs: int, alpha: float = 0.05, power: float = 0.8) -> str:
    """Plain-language verdict on whether ``n_pairs`` can support a claim.

    Returns prose beginning with ``REFUSED``, ``UNDERPOWERED`` or ``ADEQUATE``.
    ``REFUSED`` is a hard stop: below :data:`MIN_PAIRS_FOR_SIGNIFICANCE` the
    exact test cannot return ``p <= alpha`` for any data, so the cell is
    arithmetically incapable of evidence and nothing may be claimed from it.
    """
    if isinstance(n_pairs, bool) or not isinstance(n_pairs, int):
        raise TypeError(f"n_pairs must be an int, got {type(n_pairs).__name__}")
    if n_pairs < 0:
        raise ValueError(f"n_pairs must be >= 0, got {n_pairs}")
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")

    if n_pairs < MIN_PAIRS_FOR_SIGNIFICANCE:
        floor = min(1.0, 2.0 / 2 ** max(n_pairs, 1))
        return (
            f"REFUSED — {n_pairs} paired samples cannot support any claim: the smallest "
            f"attainable two-sided p-value at n={n_pairs} is {floor:.4f}, above alpha={alpha:g}. "
            f"No effect, however large, is significant here; report the cell as inconclusive."
        )

    mde = min_detectable_effect(n_pairs, alpha=alpha, power=power)
    if mde > MDE_UNDERPOWERED_ABOVE:
        return (
            f"UNDERPOWERED — {n_pairs} paired samples can only detect |d| >= {mde:.2f} at "
            f"{power:.0%} power; a small or moderate effect would be indistinguishable from noise, "
            f"so no claim about one is supported. Report the point estimate with its CI, not a win."
        )
    return (
        f"ADEQUATE — {n_pairs} paired samples support claims about |d| >= {mde:.2f} at "
        f"{power:.0%} power; smaller effects remain untested in this cell "
        f"(absence of evidence is not evidence of absence)."
    )


# ------------------------------------------------- multiple-comparison control
@dataclass(frozen=True)
class HolmResult:
    """Holm-Bonferroni adjustment, in the caller's original order."""

    adjusted: tuple[float, ...]
    rejected: tuple[bool, ...]
    alpha: float


def holm_bonferroni(pvalues: Sequence[float], alpha: float = 0.05) -> HolmResult:
    """Holm-Bonferroni step-down adjustment over a family of p-values.

    With ``m`` tests sorted ascending, the ``i``-th (1-based) adjusted p-value is
    ``max_{j <= i} (m - j + 1) * p_(j)``, capped at 1, which is uniform
    improvement on Bonferroni and controls the family-wise error rate under
    arbitrary dependence — the right trade for "two opponents x many cells"
    because the comparison cells are correlated. Results come back in the input
    order.
    """
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    m = len(pvalues)
    if m == 0:
        return HolmResult(adjusted=(), rejected=(), alpha=alpha)
    for p in pvalues:
        if not 0.0 <= float(p) <= 1.0:
            raise ValueError(f"p-values must be in [0, 1], got {p!r}")

    order = sorted(range(m), key=lambda i: float(pvalues[i]))
    adjusted = [0.0] * m
    running = 0.0
    for step, idx in enumerate(order, start=1):
        candidate = (m - step + 1) * float(pvalues[idx])
        running = max(running, candidate)
        adjusted[idx] = min(1.0, running)
    return HolmResult(
        adjusted=tuple(adjusted),
        rejected=tuple(value <= alpha for value in adjusted),
        alpha=alpha,
    )
