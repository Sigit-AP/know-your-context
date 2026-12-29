"""run10 harness defect 4: the artifact tolerance floor masked a real 5.72 % win.

``docs/research/l1-run10-report.md`` finding 01/04:

* KYC ``ingest_artifact_mb`` = 729,088 B = 0.6953125 MB
* graphify ``ingest_artifact_mb`` = 773,363 B = 0.7375364 MB
* codegraph (paired) = 905,445 B = 0.8634996 MB

The old rule was ``tol = max(floor=1.0 MB, 5 %, band/2)``.  A 1.0 MB floor is
*larger than the whole artifact*, so ``|a - b| <= tol`` held for every pair and
all three cells reported SETARA.  The replacement is a relative band with an
absolute cap far below the smallest artifact, clamped so it can never reach the
measured value it is judging.

Vocabulary: ``MENANG`` is the runner's name for "KYC ahead", ``KALAH`` for
"KYC behind", ``SETARA`` for "equal within tolerance".
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from bench.competitive.runners.l1_baseline import METRICS, score_ledgers
from bench.competitive.verifier import PAIRWISE_TOLERANCE, pair_tolerance, pairwise_verdict

WINDOW = "run10@2026-11-26T12:44:11.732581Z"

KYC_BYTES = 729_088
GRAPHIFY_BYTES = 773_363
CODEGRAPH_BYTES = 905_445
MB = 1024 * 1024

KYC_MB = KYC_BYTES / MB              # 0.6953125
GRAPHIFY_MB = GRAPHIFY_BYTES / MB    # 0.7375364
CODEGRAPH_MB = CODEGRAPH_BYTES / MB  # 0.8634996


def _verdict(a: float, b: float, *, band_a: float = 0.0, band_b: float = 0.0) -> str:
    return pairwise_verdict("ingest_artifact_mb", a, b, window_a=WINDOW, window_b=WINDOW,
                            band_a=band_a, band_b=band_b)


def _row(product: str, rep: int, artifact_bytes: int) -> dict:
    return {
        "run_id": "run10", "level": "L1", "product": product, "repetition": rep,
        "window_id": WINDOW,
        "ingest": {"wall_s": 3.0, "peak_rss_mb": 64.0, "cpu_s": 2.8,
                   "artifact_mb": artifact_bytes / MB, "exit": 0,
                   "timed_out": False, "sigkill": False},
        "query": {"all": {"p50_ms": 583.2}, "w1": {"hits": 6, "n": 6},
                  "w2": {"hits": 4, "n": 4}, "error_count": 0, "queries": 10,
                  "sigkill": 0, "peak_agg_rss_mb": 38.86,
                  "solo_w1_stats": {"p50_ms": 545.42, "n": 6}},
    }


# --------------------------------------------------------------- the three pins


def test_run10_artifact_pair_reports_ahead_at_minus_5_72_percent() -> None:
    """729,088 B vs 773,363 B is a real win and must stop reading SETARA."""
    verdict = _verdict(KYC_MB, GRAPHIFY_MB)
    assert verdict == "MENANG", "KYC ahead = MENANG (AHEAD)"
    assert verdict != "SETARA"

    tol = pair_tolerance("ingest_artifact_mb", KYC_MB, GRAPHIFY_MB)
    delta_pct = (GRAPHIFY_BYTES - KYC_BYTES) / GRAPHIFY_BYTES * 100
    assert delta_pct == pytest.approx(5.724, abs=1e-3)
    assert (GRAPHIFY_MB - KYC_MB) > tol


def test_identical_artifacts_report_setara() -> None:
    assert _verdict(KYC_MB, KYC_MB) == "SETARA"
    # byte-identical across reps is what run10 measured; a real band of 0 stays SETARA
    assert _verdict(KYC_MB, KYC_MB, band_a=0.0, band_b=0.0) == "SETARA"


def test_artifact_behind_beyond_tolerance_reports_behind() -> None:
    """KYC larger than the opponent on a lower-is-better metric is KALAH."""
    assert _verdict(GRAPHIFY_MB, KYC_MB) == "KALAH"
    assert _verdict(CODEGRAPH_MB, KYC_MB) == "KALAH"
    # the paired run10 comparison: KYC ahead of codegraph by 19.48 %
    assert _verdict(KYC_MB, CODEGRAPH_MB) == "MENANG"


# ----------------------------------------------------------- the rule's shape


def test_tolerance_can_never_reach_the_value_it_judges() -> None:
    """The old floor (1.0 MB) exceeded the artifact (0.695 MB); that cannot recur."""
    for a, b in ((KYC_MB, GRAPHIFY_MB), (KYC_MB, CODEGRAPH_MB), (KYC_MB, KYC_MB)):
        tol = pair_tolerance("ingest_artifact_mb", a, b)
        assert tol < min(abs(a), abs(b))
        assert tol <= 0.5 * min(abs(a), abs(b))


def test_tolerance_is_a_relative_band_with_a_small_absolute_cap() -> None:
    tol = pair_tolerance("ingest_artifact_mb", KYC_MB, GRAPHIFY_MB)
    spec = PAIRWISE_TOLERANCE["ingest_artifact_mb"]
    assert spec["rel"] == 0.02
    assert spec["abs_cap"] == 0.02      # 20,971 B — 2.9 % of the smallest artifact
    assert tol == pytest.approx(0.02 * GRAPHIFY_MB, abs=1e-9)
    assert tol < 0.05                  # the 1.0 MB floor is gone
    assert PAIRWISE_TOLERANCE["ingest_artifact_mb"]["floor"] == 0.0


def test_tolerance_cap_dominates_for_a_large_artifact() -> None:
    """A 200 MB artifact keeps a 20 KB-ish cap, not a 4 MB relative band."""
    tol = pair_tolerance("ingest_artifact_mb", 200.0, 210.0)
    assert tol == pytest.approx(0.02, abs=1e-9)


def test_tolerance_shrinks_with_the_value_instead_of_exceeding_it() -> None:
    tol = pair_tolerance("ingest_artifact_mb", 0.0001, 0.00012)
    assert tol > 0
    assert tol <= 0.5 * 0.0001


def test_reproducible_noise_on_a_deterministic_metric_stays_setara() -> None:
    """L-012's ±1 % seed variance must not be published as a win."""
    noisy = KYC_MB * 1.009
    assert _verdict(KYC_MB, noisy) == "SETARA"


def test_hit_rate_tolerance_is_advertised_as_zero() -> None:
    """The verdict math is exact-fraction; the helper must not claim 5 %."""
    assert pair_tolerance("w1_hit_rate", 1.0, 5 / 6) == 0.0
    assert pair_tolerance("w2_hit_rate", 1.0, 1.0) == 0.0


# ------------------------------------------------- through the production path


def test_score_ledgers_publishes_the_run10_artifact_cell_as_a_win() -> None:
    """The report path, not just the primitive: the cell is no longer SETARA."""
    ledgers = {
        "kyc": [_row("kyc", r, KYC_BYTES) for r in (1, 2, 3)],
        "graphify": [_row("graphify", r, GRAPHIFY_BYTES) for r in (1, 2, 3)],
        "codegraph": [_row("codegraph", r, CODEGRAPH_BYTES) for r in (1, 2, 3)],
    }
    scored = score_ledgers(ledgers)

    cell = scored["verdicts"]["ingest_artifact_mb"]
    assert cell["vs"]["graphify"]["verdict"] == "MENANG"
    assert cell["vs"]["codegraph"]["verdict"] == "MENANG"
    assert cell["kyc"]["median"] == pytest.approx(KYC_MB)
    assert cell["vs"]["graphify"]["opponent"]["median"] == pytest.approx(GRAPHIFY_MB)


RUN10_DIR = (Path(__file__).resolve().parents[2] / ".cache" / "competitive-acquisition"
             / "benchmarks" / "L1" / "run10")


def test_real_run10_ledgers_produce_both_artifact_wins(tmp_path: Path) -> None:
    """End to end on run10's own ledgers: 5.72 % and 19.48 % were both masked.

    The fixture is copied because ``cmd_report`` writes the verdict files; the
    numbers are run10's, read from the ledgers it recorded.
    """
    if not (RUN10_DIR / "ledger-kyc.jsonl").is_file():
        pytest.skip("run10 artifacts not present on this host")

    from bench.competitive.runners.l1_baseline import cmd_report

    # cmd_report reads the manifest and the three ledgers; the 57 MB of stores
    # and calibration stdout is not its input, so it is not copied.
    run_dir = tmp_path / "run10"
    run_dir.mkdir()
    for name in ("run-manifest.json", "ledger-kyc.jsonl",
                 "ledger-graphify.jsonl", "ledger-codegraph.jsonl"):
        (run_dir / name).write_bytes((RUN10_DIR / name).read_bytes())
    scored = cmd_report(run_dir)

    cell = scored["verdicts"]["ingest_artifact_mb"]
    assert round(cell["kyc"]["median"] * MB) == KYC_BYTES
    assert round(cell["vs"]["graphify"]["opponent"]["median"] * MB) == GRAPHIFY_BYTES
    assert round(cell["vs"]["codegraph"]["opponent"]["median"] * MB) == CODEGRAPH_BYTES
    assert cell["vs"]["graphify"]["verdict"] == "MENANG"
    assert cell["vs"]["codegraph"]["verdict"] == "MENANG"

    # the old 1.0 MB floor made both of these SETARA; prove the rule that replaced it
    for opponent, delta in (("graphify", GRAPHIFY_MB - KYC_MB),
                            ("codegraph", CODEGRAPH_MB - KYC_MB)):
        tol = pair_tolerance("ingest_artifact_mb", KYC_MB,
                             cell["vs"][opponent]["opponent"]["median"])
        assert delta > tol
    assert pair_tolerance("ingest_artifact_mb", KYC_MB, GRAPHIFY_MB) < 0.05


def test_runner_and_verifier_registries_agree_on_the_new_terms() -> None:
    ours = PAIRWISE_TOLERANCE["ingest_artifact_mb"]
    theirs = METRICS["ingest_artifact_mb"]
    assert (ours["direction"], ours["floor"]) == (theirs["direction"], theirs["floor"])
    assert (ours.get("rel"), ours.get("abs_cap")) == (theirs.get("rel"), theirs.get("abs_cap"))