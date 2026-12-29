"""Known-answer tests for the institutional statistics module.

Expected values are hand-derived (arithmetic in each docstring) or come from an
independent algorithm — brute-force enumeration for the exact Wilcoxon null
distribution, and a hand-written table for ``n = 3`` and ``n = 4``. Nothing here
was produced by calling the function under test and pasting the result.
"""

from __future__ import annotations

import itertools
import math
from statistics import NormalDist

import pytest
from bench.institutional.stats import (
    MIN_PAIRS_FOR_SIGNIFICANCE,
    bootstrap_ci,
    cohens_d,
    effect_size_cliffs_delta,
    holm_bonferroni,
    min_detectable_effect,
    paired_wilcoxon,
    power_note,
    signed_rank_null_counts,
)

MEAN = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]


# ------------------------------------------------------------------- bootstrap
def test_bootstrap_is_reproducible_under_a_fixed_seed() -> None:
    """Same values + same seed -> bit-identical bounds. This is the DoD contract."""
    first = bootstrap_ci(MEAN, n=2_000, seed=1234)
    second = bootstrap_ci(MEAN, n=2_000, seed=1234)
    assert (first.low, first.high, first.point) == (second.low, second.high, second.point)


def test_bootstrap_different_seeds_are_not_wired_together() -> None:
    """Two different seeds must not be silently collapsed onto one stream."""
    a = bootstrap_ci(MEAN, n=2_000, seed=1)
    b = bootstrap_ci(MEAN, n=2_000, seed=2)
    assert (a.low, a.high) != (b.low, b.high)


def test_bootstrap_interval_widens_as_samples_shrink() -> None:
    """Width ~ 1/sqrt(n): 8 observations must give a much wider CI than 64.

    Mean of U(0,1): sd = 1/sqrt(12) = 0.2887, so the 95% half-width is
    1.96 * 0.2887 / sqrt(n) -> 0.200 (n=8) versus 0.071 (n=64). Averaged over
    five seeds so the comparison is not a single lucky draw.
    """
    small = [((i * 37) % 101) / 101 for i in range(8)]
    large = [((i * 37) % 101) / 101 for i in range(64)]
    width_small = sum(bootstrap_ci(small, n=1_000, seed=s).width for s in range(5)) / 5
    width_large = sum(bootstrap_ci(large, n=1_000, seed=s).width for s in range(5)) / 5
    assert width_small > 2.0 * width_large
    assert 0.0 < width_large < width_small < 1.0


def test_bootstrap_point_estimate_and_bracket() -> None:
    interval = bootstrap_ci(MEAN, n=4_000, seed=7)
    assert interval.point == pytest.approx(0.5)
    assert interval.low < interval.point < interval.high
    assert interval.width == pytest.approx(interval.high - interval.low)


def test_bootstrap_accepts_a_custom_statistic() -> None:
    import numpy as np

    interval = bootstrap_ci([1.0, 2.0, 3.0, 4.0, 100.0], statistic=np.median, n=1_000, seed=3)
    assert interval.point == 3.0
    assert interval.low <= 3.0 <= interval.high


def test_bootstrap_tighter_alpha_gives_wider_interval() -> None:
    ninety = bootstrap_ci(MEAN, n=2_000, alpha=0.10, seed=5)
    ninety_nine = bootstrap_ci(MEAN, n=2_000, alpha=0.01, seed=5)
    assert ninety_nine.width > ninety.width


def test_bootstrap_validation() -> None:
    with pytest.raises(ValueError, match="at least 2"):
        bootstrap_ci([1.0])
    with pytest.raises(ValueError, match="alpha"):
        bootstrap_ci(MEAN, alpha=0.0)
    with pytest.raises(ValueError, match="n \\(resamples\\)"):
        bootstrap_ci(MEAN, n=0)
    with pytest.raises(ValueError, match="finite"):
        bootstrap_ci([1.0, math.nan])


# -------------------------------------------------------------------- wilcoxon
def test_signed_rank_null_counts_matches_hand_table() -> None:
    """Enumerated by hand.

    n=3, subsets of {1,2,3}: {} 0, {1} 1, {2} 2, {3} 3, {1,2} 3, {1,3} 4,
    {2,3} 5, {1,2,3} 6 -> [1,1,1,2,1,1,1], sum 8 = 2**3.
    n=4 adds {4}=4, {1,4}=5, {2,4}=6, {3,4}=7, {1,2,3}=6, {1,2,4}=7,
    {1,3,4}=8, {2,3,4}=9, {1,2,3,4}=10 -> [1,1,1,2,2,2,2,2,1,1,1], sum 16.
    """
    assert signed_rank_null_counts(3) == [1, 1, 1, 2, 1, 1, 1]
    assert signed_rank_null_counts(4) == [1, 1, 1, 2, 2, 2, 2, 2, 1, 1, 1]
    assert sum(signed_rank_null_counts(10)) == 2**10


def test_wilcoxon_all_differences_positive_known_p() -> None:
    """n=5, every difference positive: W+ = 1+2+3+4+5 = 15, W- = 0.

    Null distribution has 2**5 = 32 equally likely sign vectors; only the
    all-negative vector reaches W+ = 0, so p = 2 * (1/32) = 0.0625.
    """
    result = paired_wilcoxon([1.0, 2.0, 3.0, 4.0, 5.0], [0.0] * 5)
    assert result.statistic == 0.0
    assert result.p_value == pytest.approx(0.0625)
    assert result.method == "exact"
    assert result.n == 5


def test_wilcoxon_n6_all_positive_is_significant() -> None:
    """n=6: p = 2 * 1 / 64 = 0.03125, the smallest attainable n=6 p-value."""
    result = paired_wilcoxon([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], [0.0] * 6)
    assert result.p_value == pytest.approx(0.03125)
    assert result.p_value < 0.05


def test_wilcoxon_mixed_signs_known_p() -> None:
    """Signs + - + - + - over ranks 1..6: W+ = 1+3+5 = 9, W- = 2+4+6 = 12.

    P(W+ <= 9) = 27/64 (27 of the 64 sign vectors sum to <= 9), so
    p = min(1, 2 * 27/64) = 54/64 = 0.84375.
    """
    diffs = [1.0, -2.0, 3.0, -4.0, 5.0, -6.0]
    zeros = [0.0] * 6
    result = paired_wilcoxon(diffs, zeros)
    assert result.statistic == 9.0
    assert result.p_value == pytest.approx(0.84375)


def test_wilcoxon_one_negative_rank_known_p() -> None:
    """Signs + + + + - over ranks 1..5: W+ = 10, W- = 5, statistic 5.

    Subsets of {1..5} summing to <= 5: {}, {1}, {2}, {3}, {4}, {5}, {1,2},
    {1,3}, {1,4}, {2,3} = 10 of 32, so p = 2 * 10/32 = 0.625.
    """
    result = paired_wilcoxon([1.0, 2.0, 3.0, 4.0, -5.0], [0.0] * 5)
    assert result.statistic == 5.0
    assert result.p_value == pytest.approx(0.625)


def test_wilcoxon_exact_matches_brute_force_enumeration() -> None:
    """Independent algorithm: enumerate all 2**n sign vectors and count tails."""
    for n in range(1, 9):
        diffs = [float(n - i) for i in range(n)]  # magnitudes n..1, all positive
        signs = [(-1) ** i for i in range(n)]
        signed = [d * s for d, s in zip(diffs, signs, strict=True)]
        ranks = list(range(1, n + 1))  # magnitudes are distinct -> ranks 1..n
        w_plus = sum(r for r, d in zip(ranks, signed, strict=True) if d > 0)
        statistic = min(w_plus, n * (n + 1) // 2 - w_plus)
        tally = 0
        for assignment in itertools.product((0, 1), repeat=n):
            total = sum(r for r, bit in zip(ranks, assignment, strict=True) if bit)
            if total <= statistic:
                tally += 1
        expected = min(1.0, 2 * tally / 2**n)
        result = paired_wilcoxon(signed, [0.0] * n)
        assert result.p_value == pytest.approx(expected), f"n={n}"
        assert result.method == "exact"


def test_wilcoxon_ties_fall_back_to_normal_approximation() -> None:
    """Tied |differences| invalidate the exact table, so the tie-corrected normal is used."""
    result = paired_wilcoxon([1.0, 1.0, 2.0, 2.0, 3.0, 3.0], [0.0] * 6)
    assert result.method == "normal"
    assert 0.0 < result.p_value <= 1.0


def test_wilcoxon_zero_differences_are_discarded() -> None:
    """Adding pairs with zero difference must not change the p-value."""
    base = paired_wilcoxon([3.0, 4.0, 5.0, 6.0, 7.0], [0.0] * 5)
    padded = paired_wilcoxon([3.0, 4.0, 5.0, 6.0, 7.0, 9.0, 9.0], [0.0, 0.0, 0.0, 0.0, 0.0, 9.0, 9.0])
    assert padded.n == 5
    assert padded.p_value == pytest.approx(base.p_value)


def test_wilcoxon_all_zero_differences_is_degenerate() -> None:
    result = paired_wilcoxon([2.0, 3.0], [2.0, 3.0])
    assert result.method == "degenerate"
    assert result.p_value == 1.0
    assert result.n == 0


def test_wilcoxon_validation() -> None:
    with pytest.raises(ValueError, match="equal length"):
        paired_wilcoxon([1.0, 2.0], [1.0])
    with pytest.raises(ValueError, match="alpha"):
        paired_wilcoxon([1.0, 2.0], [0.0, 0.0], alpha=1.5)
    with pytest.raises(ValueError, match="finite"):
        paired_wilcoxon([math.inf], [0.0])


def test_wilcoxon_is_symmetric_in_sign_flip() -> None:
    """Swapping the samples leaves the two-sided p and min(W+, W-) unchanged.

    Diffs a-b: 0.5, -0.5, -0.5, 1.0, -1.0, 1.0 over ranks 2,2,2,5,5,5, so
    W+ = 2+5+5 = 12 and W- = 2+2+5 = 9. Swapping exchanges W+ and W-, so
    min(W+, W-) = 9 either way.
    """
    a = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    b = [0.5, 2.5, 3.5, 3.0, 6.0, 5.0]
    forward = paired_wilcoxon(a, b)
    backward = paired_wilcoxon(b, a)
    assert backward.p_value == pytest.approx(forward.p_value)
    assert forward.statistic == 9.0 == backward.statistic


# ---------------------------------------------------------------- effect sizes
def test_cliffs_delta_known_answer() -> None:
    """a=[1,2,3,4] vs b=[2,3,4,5]: greater 3, less 10, ties 3 of 16 pairs.

    delta = (3 - 10) / 16 = -0.4375.
    """
    assert effect_size_cliffs_delta([1, 2, 3, 4], [2, 3, 4, 5]) == pytest.approx(-0.4375)


def test_cliffs_delta_bounds() -> None:
    assert effect_size_cliffs_delta([10, 20], [1, 2, 3]) == 1.0
    assert effect_size_cliffs_delta([1, 2], [10, 20, 30]) == -1.0
    assert effect_size_cliffs_delta([1, 2, 3], [1, 2, 3]) == 0.0


def test_cliffs_delta_single_pair() -> None:
    """One pair a=5 > b=1: (1 - 0) / 1 = 1.0."""
    assert effect_size_cliffs_delta([5.0], [1.0]) == 1.0


def test_cliffs_delta_validation() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        effect_size_cliffs_delta([], [1.0])


def test_cohens_d_known_answer() -> None:
    """a=[1..5], b=[2..6]: means 3 and 4, both variances 2.5, pooled sd sqrt(2.5).

    d = (3 - 4) / sqrt(2.5) = -0.6324555320336759.
    """
    assert cohens_d([1, 2, 3, 4, 5], [2, 3, 4, 5, 6]) == pytest.approx(-0.6324555320336759)


def test_cohens_d_zero_when_samples_identical() -> None:
    assert cohens_d([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]) == 0.0


def test_cohens_d_sign_tracks_direction() -> None:
    assert cohens_d([10, 11, 12], [1, 2, 3]) > 0
    assert cohens_d([1, 2, 3], [10, 11, 12]) < 0


def test_cohens_d_zero_variance_is_refused() -> None:
    """Constant samples give a 0/0 standardised effect; refuse rather than emit inf."""
    with pytest.raises(ValueError, match="pooled standard deviation is zero"):
        cohens_d([1.0, 1.0, 1.0], [1.0, 1.0, 1.0])
    with pytest.raises(ValueError, match="at least 2"):
        cohens_d([1.0], [1.0, 2.0])


# ----------------------------------------------------------------------- power
def test_min_detectable_effect_known_answer() -> None:
    """(z_0.975 + z_0.80) / sqrt(n) = (1.959964 + 0.841621) / sqrt(n).

    n=25 -> 2.801585 / 5 = 0.5603170; n=100 -> 2.801585 / 10 = 0.2801585.
    """
    assert min_detectable_effect(25) == pytest.approx(0.5603170436225936)
    assert min_detectable_effect(100) == pytest.approx(0.2801585218112968)
    z = NormalDist().inv_cdf(0.975) + NormalDist().inv_cdf(0.8)
    assert min_detectable_effect(36) == pytest.approx(z / 6)


def test_min_detectable_effect_shrinks_with_n_and_grows_with_power() -> None:
    sizes = [4, 8, 16, 32, 64, 128]
    values = [min_detectable_effect(n) for n in sizes]
    assert values == sorted(values, reverse=True)
    assert min_detectable_effect(40, power=0.95) > min_detectable_effect(40, power=0.80)
    assert min_detectable_effect(40, alpha=0.01) > min_detectable_effect(40, alpha=0.05)


def test_min_detectable_effect_validation() -> None:
    with pytest.raises(ValueError, match="n must be >= 2"):
        min_detectable_effect(1)
    with pytest.raises(ValueError, match="alpha"):
        min_detectable_effect(10, alpha=0.0)
    with pytest.raises(ValueError, match="power"):
        min_detectable_effect(10, power=1.0)


def test_power_note_refuses_below_the_threshold() -> None:
    """DoD: below the floor the note must refuse a claim, not warn about one.

    n=5: the most extreme possible data (all differences positive) yields
    p = 2/32 = 0.0625 > 0.05, so no claim is arithmetically available.
    """
    note = power_note(5)
    assert note.startswith("REFUSED")
    assert "cannot support any claim" in note
    assert "0.0625" in note
    assert "significant" in note
    assert "inconclusive" in note

    for n in (0, 1, 2, 3, 4, 5):
        assert power_note(n).startswith("REFUSED"), n


def test_power_note_threshold_matches_the_exact_test() -> None:
    """The refusal boundary is not decorative: n=6 is the first n that can reach 0.05."""
    assert MIN_PAIRS_FOR_SIGNIFICANCE == 6
    extreme = paired_wilcoxon([float(i) for i in range(1, 7)], [0.0] * 6)
    assert extreme.p_value < 0.05
    assert not power_note(6).startswith("REFUSED")
    below = paired_wilcoxon([float(i) for i in range(1, 6)], [0.0] * 5)
    assert below.p_value > 0.05


def test_power_note_flags_underpowered_cells() -> None:
    """n=6..12 can only see |d| >= ~0.8: a win claim there is not supported."""
    for n in (6, 8, 10, 12):
        note = power_note(n)
        assert note.startswith("UNDERPOWERED"), n
        assert "no claim" in note


def test_power_note_permits_large_designs_only_about_their_mde() -> None:
    note = power_note(64)
    assert note.startswith("ADEQUATE")
    assert "|d| >= 0.35" in note
    assert "absence of evidence" in note


def test_power_note_never_returns_a_bare_warning() -> None:
    """Every note carries a machine-checkable verdict token and an explicit consequence."""
    for n in range(0, 80):
        note = power_note(n)
        assert note.split(" — ")[0] in {"REFUSED", "UNDERPOWERED", "ADEQUATE"}
        assert len(note) > 80


def test_power_note_validation() -> None:
    with pytest.raises(TypeError, match="n_pairs must be an int"):
        power_note(5.0)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="n_pairs must be >= 0"):
        power_note(-1)


# ------------------------------------------------------------------------ holm
def test_holm_known_answer_uniform_pvalues() -> None:
    """m=4, p=[0.01,0.02,0.03,0.04]: multipliers 4,3,2,1 -> 0.04,0.06,0.06,0.04.

    The step-down running maximum lifts the last value to 0.06, so the adjusted
    vector is [0.04, 0.06, 0.06, 0.06] and only the first test is rejected at
    alpha=0.05.
    """
    result = holm_bonferroni([0.01, 0.02, 0.03, 0.04])
    assert result.adjusted == pytest.approx((0.04, 0.06, 0.06, 0.06))
    assert result.rejected == (True, False, False, False)


def test_holm_known_answer_unsorted_pvalues() -> None:
    """p=[0.01,0.04,0.03,0.005]: sorted 0.005,0.01,0.03,0.04 -> 0.02,0.03,0.06,0.06.

    Back in input order: [0.03, 0.06, 0.06, 0.02].
    """
    result = holm_bonferroni([0.01, 0.04, 0.03, 0.005])
    assert result.adjusted == pytest.approx((0.03, 0.06, 0.06, 0.02))
    assert result.rejected == (True, False, False, True)


def test_holm_is_never_less_conservative_than_bonferroni() -> None:
    pvalues = [0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205]
    result = holm_bonferroni(pvalues, alpha=0.05)
    m = len(pvalues)
    for p, adjusted in zip(pvalues, result.adjusted, strict=True):
        assert adjusted >= p
        assert adjusted <= min(1.0, m * p)


def test_holm_is_order_independent() -> None:
    """Permuting the input permutes the output, it does not change the verdict set."""
    pvalues = [0.004, 0.031, 0.0009, 0.2, 0.045]
    base = holm_bonferroni(pvalues)
    shuffled = [pvalues[i] for i in (3, 0, 4, 2, 1)]
    permuted = holm_bonferroni(shuffled)
    restored = [permuted.adjusted[(3, 0, 4, 2, 1).index(i)] for i in range(len(pvalues))]
    assert restored == pytest.approx(list(base.adjusted))


def test_holm_caps_adjusted_values_at_one() -> None:
    result = holm_bonferroni([0.9, 0.95])
    assert all(value <= 1.0 for value in result.adjusted)


def test_holm_empty_and_validation() -> None:
    empty = holm_bonferroni([])
    assert empty.adjusted == ()
    assert empty.rejected == ()
    with pytest.raises(ValueError, match="p-values must be in"):
        holm_bonferroni([1.5])
    with pytest.raises(ValueError, match="p-values must be in"):
        holm_bonferroni([-0.1])
    with pytest.raises(ValueError, match="alpha"):
        holm_bonferroni([0.01], alpha=0.0)


def test_holm_rejects_exactly_at_alpha() -> None:
    """Adjusted p equal to alpha is a rejection (<=), matching the standard rule."""
    result = holm_bonferroni([0.05], alpha=0.05)
    assert result.adjusted == (0.05,)
    assert result.rejected == (True,)


# ------------------------------------------------------------- layer composes
def test_layer_composes_on_a_unanimous_cell() -> None:
    """Ten cells, system A above B in every one of them.

    Exact p = 2 / 2**10 = 0.001953, yet the design note still reads
    UNDERPOWERED: the cell can support "A beats B by a large margin", not "A
    beats B by a moderate one". Both facts hold at once, which is why the note
    describes the design and not the result.

    Cliff's delta is positive but well below 1.0 (0.56): it is a *cross-sample*
    statistic, so the spread of the b column still produces losing pairs even
    though every paired difference favours A. Paired and unpaired views of the
    same cell answer different questions.
    """
    a = [10.0, 12.5, 11.2, 15.7, 9.3, 13.1, 14.6, 16.4, 12.0, 18.2]
    b = [8.0, 9.0, 9.5, 10.0, 8.5, 11.0, 12.0, 13.0, 10.5, 15.0]
    test = paired_wilcoxon(a, b)
    assert test.p_value == pytest.approx(2 / 2**10)
    assert test.method == "exact"
    assert 0.5 < effect_size_cliffs_delta(a, b) < 1.0
    assert cohens_d(a, b) > 0.8
    assert power_note(len(a)).startswith("UNDERPOWERED")
    corrected = holm_bonferroni([test.p_value, 0.4], alpha=0.05)
    assert corrected.rejected == (True, False)
    assert corrected.adjusted[0] == pytest.approx(min(1.0, 2 * test.p_value))
