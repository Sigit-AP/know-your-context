"""Throughput-calibration tests: pre-window refusal, executable P5/P6/P7 gates,
and in-window normalization against the pinned codegraph control.

The fixtures are the raw ledger values of the two windows analysed in
``docs/research/l1-throughput-calibration.md``:

* run8 codegraph ingest ``cpu_s`` (2026-11-25T22:04Z, the reference window)
  ``[5.5776, 5.4918, 6.0571]`` — from
  ``.cache/competitive-acquisition/benchmarks/L1/run8/ledger-codegraph.jsonl``
* run9 codegraph ingest ``cpu_s`` (2026-11-26T06:42Z, the degraded window)
  ``[9.6949, 7.6974, 9.4727]``;
  kyc medians wall 4.6311 s, query p50 1021.28 ms, solo W1 p50 994.18 ms.

The worked table in §4.2 of that doc is the acceptance oracle: run8 passes at
both ends of its band, run9's P5 normalizes to 3.356 s and stays INDETERMINATE.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from bench.competitive.runners.l1_baseline import (
    BELUM_TERUKUR,
    CALIB_MAX_F,
    CALIB_MAX_SPREAD,
    CALIB_MIN_PREWINDOW_SAMPLES,
    CALIB_MIN_SAMPLES,
    CALIB_REF_CPU_S,
    METRICS,
    append_ledger,
    calibration_factor,
    cmd_report,
    cmd_run,
    load_prewindow_probe,
    normalized_values,
    prewindow_refusal,
    protected_gate,
    protected_metric_verdict,
    window_state,
)

RUN8_CALIB_CPU = [5.5776, 5.4918, 6.0571]
RUN9_CALIB_CPU = [9.6949, 7.6974, 9.4727]

RUN8_KYC = {"ingest_wall": 2.8851, "p50": 582.81, "solo": 537.59}
RUN9_KYC = {"ingest_wall": 4.6311, "p50": 1021.28, "solo": 994.18}

# Nine in-window samples on a healthy, steady host: f = 1.004, max/min = 1.091.
STABLE_9 = [5.30, 5.40, 5.50, 5.578, 5.60, 5.62, 5.66, 5.70, 5.78]
# Same band but drifting during the window: max/min = 1.170 > 1.15.
UNSTABLE_9 = [5.30, 5.40, 5.50, 5.60, 5.70, 5.80, 5.90, 6.00, 6.20]
# Per-cycle slowdown of a broken host: f = 2.564 > 2.50.
BROKEN_9 = [13.9, 14.0, 14.1, 14.2, 14.3, 14.4, 14.5, 14.6, 14.7]

DETERMINISTIC_METRICS = (
    "ingest_artifact_mb", "ingest_peak_rss_mb", "query_peak_agg_rss_mb",
    "w1_hit_rate", "w2_hit_rate", "query_error_rate", "query_sigkill",
)


def _row(product: str, rep: int, *, ingest_wall: float, p50: float,
         solo_p50: float, artifact_mb: float = 5.0, cpu_s: float = 5.0) -> dict:
    return {
        "run_id": "t", "level": "L1", "product": product, "repetition": rep,
        "ingest": {"wall_s": ingest_wall, "peak_rss_mb": 100.0, "cpu_s": cpu_s,
                   "artifact_mb": artifact_mb, "exit": 0,
                   "timed_out": False, "sigkill": False},
        "query": {
            "all": {"p50_ms": p50},
            "w1": {"hits": 6, "n": 6},
            "w2": {"hits": 4, "n": 4},
            "error_count": 0, "queries": 10, "sigkill": 0,
            "peak_agg_rss_mb": 120.0,
            "solo_w1_stats": {"p50_ms": solo_p50, "n": 6},
        },
    }


# --------------------------------------------------------------- §4.1 factor


def test_calibration_factor_reproduces_run8_reference() -> None:
    cal = calibration_factor(RUN8_CALIB_CPU)
    assert cal["ref_cpu_s"] == CALIB_REF_CPU_S == 5.578
    assert cal["n"] == 3
    assert cal["f"] == pytest.approx(1.000, abs=1e-3)
    assert cal["f_lo"] == pytest.approx(0.985, abs=1e-3)
    assert cal["f_hi"] == pytest.approx(1.086, abs=1e-3)
    assert cal["spread"] == pytest.approx(1.103, abs=1e-3)


def test_calibration_factor_reproduces_run9_band() -> None:
    cal = calibration_factor(RUN9_CALIB_CPU)
    assert cal["f"] == pytest.approx(1.698, abs=1e-3)
    assert cal["f_lo"] == pytest.approx(1.380, abs=1e-3)
    assert cal["f_hi"] == pytest.approx(1.738, abs=1e-3)
    # Q1 of three samples is the minimum — the same number the doc's table used.
    assert cal["f_lo"] == pytest.approx(min(RUN9_CALIB_CPU) / CALIB_REF_CPU_S)


def test_calibration_factor_without_samples_is_unmeasured() -> None:
    cal = calibration_factor([])
    assert cal["f"] is None and cal["f_lo"] is None and cal["n"] == 0


# ------------------------------------------------- §4.2 worked checks (doc)


def test_normalization_run8_passes_at_both_ends() -> None:
    cal = calibration_factor(RUN8_CALIB_CPU)
    p5 = protected_metric_verdict("ingest_wall_s", RUN8_KYC["ingest_wall"], cal)
    assert p5["normalized"] == pytest.approx(2.885, abs=2e-3)      # doc: 2.885
    assert p5["normalized_lo"] == pytest.approx(2.657, abs=2e-3)   # doc: 2.657
    assert p5["normalized_hi"] == pytest.approx(2.930, abs=2e-3)   # doc: 2.930
    assert p5["verdict"] == "PASS"
    assert protected_metric_verdict("query_all_p50_ms", RUN8_KYC["p50"], cal)["verdict"] == "PASS"
    assert protected_metric_verdict("solo_w1_p50_ms", RUN8_KYC["solo"], cal)["verdict"] == "PASS"


def test_normalization_run9_p5_is_indeterminate_not_rescued() -> None:
    """The whole point of gating on f_lo: the point estimate would pass."""
    cal = calibration_factor(RUN9_CALIB_CPU)
    p5 = protected_metric_verdict("ingest_wall_s", RUN9_KYC["ingest_wall"], cal)
    assert p5["normalized"] == pytest.approx(2.727, abs=2e-3)      # doc: 2.727 (passes)
    assert p5["normalized_hi"] == pytest.approx(3.356, abs=2e-3)   # doc: 3.356
    assert p5["verdict"] == "INDETERMINATE"
    assert p5["verdict"] != "PASS"
    assert p5["threshold"] == 3.29


def test_normalization_run9_p6_and_p7_follow_the_doc_table() -> None:
    cal = calibration_factor(RUN9_CALIB_CPU)
    p6 = protected_metric_verdict("query_all_p50_ms", RUN9_KYC["p50"], cal)
    assert p6["normalized_hi"] == pytest.approx(740.1, abs=0.5)    # doc: 740.1
    assert p6["verdict"] == "INDETERMINATE"
    p7 = protected_metric_verdict("solo_w1_p50_ms", RUN9_KYC["solo"], cal)
    assert p7["normalized_hi"] == pytest.approx(720.5, abs=0.5)    # doc: 720.5
    assert p7["verdict"] == "PASS"


# -------------------------------------------- executable P5/P6/P7 (bug #2)


def test_metrics_expose_executable_p5_p6_p7_gates() -> None:
    assert METRICS["ingest_wall_s"]["threshold"] == 3.29
    assert METRICS["query_all_p50_ms"]["threshold"] == 685.0
    assert METRICS["solo_w1_p50_ms"]["threshold"] == 723.0
    for metric in ("ingest_wall_s", "query_all_p50_ms", "solo_w1_p50_ms"):
        assert METRICS[metric]["normalize"] is True


def test_deterministic_metrics_are_never_normalized() -> None:
    cal = calibration_factor(RUN9_CALIB_CPU)
    for metric in DETERMINISTIC_METRICS:
        assert METRICS[metric]["normalize"] is False
        assert METRICS[metric].get("threshold") is None
        values = normalized_values(metric, 0.78125, cal)
        assert values == {"raw": 0.78125, "normalized": 0.78125,
                          "normalized_lo": 0.78125, "normalized_hi": 0.78125}
    with pytest.raises(ValueError, match="no absolute threshold"):
        protected_metric_verdict("ingest_artifact_mb", 0.78125, cal)


def test_protected_gate_fails_in_band_failing_rep() -> None:
    cal = calibration_factor(STABLE_9)
    assert window_state(cal)["certifiable"] is True
    rows = [_row("kyc", r, ingest_wall=4.631, p50=900.0, solo_p50=800.0) for r in (1, 2, 3)]
    gate = protected_gate(rows, cal)
    assert gate["publishable"] is True
    assert gate["metrics"]["ingest_wall_s"]["verdict"] == "FAIL"


def test_protected_gate_never_passes_an_out_of_band_window() -> None:
    cal = calibration_factor(UNSTABLE_9)
    state = window_state(cal)
    assert state["certifiable"] is False
    assert state["status"] == "WINDOW_UNSTABLE"
    # this rep would clear 3.29 s at the band's pessimistic end ...
    rows = [_row("kyc", r, ingest_wall=2.80, p50=300.0, solo_p50=300.0) for r in (1, 2, 3)]
    assert protected_metric_verdict("ingest_wall_s", 2.80, cal)["verdict"] == "PASS"
    # ... but the window cannot certify it, so nothing is published as PASS.
    gate = protected_gate(rows, cal)
    assert gate["publishable"] is False
    assert gate["metrics"]["ingest_wall_s"]["verdict"] == "INDETERMINATE"


def test_protected_gate_without_calibration_fails_closed() -> None:
    rows = [_row("kyc", r, ingest_wall=2.80, p50=300.0, solo_p50=300.0) for r in (1, 2, 3)]
    gate = protected_gate(rows, None)
    assert gate["publishable"] is False
    assert gate["window"]["status"] == "NO_CALIBRATION"
    assert gate["metrics"]["ingest_wall_s"]["verdict"] == BELUM_TERUKUR


# ---------------------------------------------- window / pre-window refusal


def test_window_state_refuses_broken_host_above_max_factor() -> None:
    state = window_state(calibration_factor(BROKEN_9))
    assert state["certifiable"] is False
    assert state["status"] == "HOST_NOT_CERTIFIABLE"
    assert state["f"] > CALIB_MAX_F == 2.50


def test_window_state_refuses_wide_band() -> None:
    state = window_state(calibration_factor(UNSTABLE_9))
    assert state["spread"] > CALIB_MAX_SPREAD == 1.15
    assert state["status"] == "WINDOW_UNSTABLE"


def test_window_state_refuses_too_few_samples() -> None:
    state = window_state(calibration_factor(STABLE_9[:3]))
    assert state["status"] == "INSUFFICIENT_CALIBRATION"
    assert state["certifiable"] is False
    assert CALIB_MIN_SAMPLES == 9


def test_prewindow_refusal_without_probe() -> None:
    admitted, reasons = prewindow_refusal(None)
    assert admitted is False
    assert "no pre-window probe" in reasons[0]


def test_prewindow_refusal_when_probe_reports_out_of_band() -> None:
    probe = {"in_band": False, "cpu_samples": list(RUN8_CALIB_CPU)}
    admitted, reasons = prewindow_refusal(probe)
    assert admitted is False
    assert any("out of band" in r for r in reasons)


def test_prewindow_refusal_when_factor_exceeds_limit() -> None:
    probe = {"in_band": True, "cpu_samples": list(BROKEN_9[:5])}
    admitted, reasons = prewindow_refusal(probe)
    assert admitted is False
    assert any("not certifiable" in r for r in reasons)


def test_prewindow_refusal_when_probe_drifts() -> None:
    drifting = [5.30, 5.40, 5.50, 5.60, 6.20]   # max/min = 1.170
    probe = {"in_band": True, "cpu_samples": drifting}
    admitted, reasons = prewindow_refusal(probe)
    assert admitted is False
    assert any("unstable" in r for r in reasons)


def test_prewindow_refusal_when_probe_has_too_few_samples() -> None:
    probe = {"in_band": True, "cpu_samples": [CALIB_REF_CPU_S]}
    admitted, reasons = prewindow_refusal(probe)
    assert admitted is False
    assert any("insufficient" in r for r in reasons)
    assert CALIB_MIN_PREWINDOW_SAMPLES == 3


def test_prewindow_admits_a_healthy_probe() -> None:
    probe = {"in_band": True, "cpu_samples": [5.30, 5.50, 5.70]}
    admitted, reasons = prewindow_refusal(probe)
    assert (admitted, reasons) == (True, ())


def test_load_prewindow_probe_reads_jsonl_probe_log(tmp_path: Path) -> None:
    log = tmp_path / "host-throughput-gate.jsonl"
    log.write_text(
        "2026-11-26T06:41:07Z WINDOW_START\n"
        + "\n".join(json.dumps({"kyc_cpu": 4.3, "cg_cpu": 5.2, "in_band": False})
                    for _ in range(3))
        + "\n2026-11-26T06:46:34Z WINDOW_END\n"
    )
    probe = load_prewindow_probe(log)
    assert probe["rows"] == 3
    assert probe["cpu_samples"] == [5.2, 5.2, 5.2]
    assert probe["in_band"] is False
    assert prewindow_refusal(probe)[0] is False


def test_load_prewindow_probe_reads_summary_json(tmp_path: Path) -> None:
    path = tmp_path / "probe.json"
    path.write_text(json.dumps({"in_band": True, "cpu_samples": [5.4, 5.5, 5.6]}))
    probe = load_prewindow_probe(path)
    assert probe["in_band"] is True
    assert prewindow_refusal(probe)[0] is True


def test_cmd_run_refuses_to_open_the_window_before_any_measurement(tmp_path: Path) -> None:
    """Bug #1: the launcher chain ran the window after a probe said in_band=false."""
    probe = tmp_path / "probe.json"
    probe.write_text(json.dumps({"in_band": False, "cpu_samples": [5.4, 5.5, 5.6]}))
    bench_root = tmp_path / "bench"
    with pytest.raises(SystemExit, match="window refused"):
        cmd_run(bench_root, "run10", tmp_path / "canonical", tmp_path / "manifest.json",
                probe_path=probe)
    # refusal happens before the run directory is even created
    assert not (bench_root / "run10").exists()


def test_cmd_run_refuses_without_a_prewindow_probe(tmp_path: Path) -> None:
    bench_root = tmp_path / "bench"
    with pytest.raises(SystemExit, match="window refused"):
        cmd_run(bench_root, "run10", tmp_path / "canonical", tmp_path / "manifest.json")
    assert not (bench_root / "run10").exists()


# ------------------------------------------- worked check on the real ledgers


def _write_run(run_dir: Path, *, kyc: list[tuple], codegraph_cpu: list[float]) -> None:
    """Write a run dir shaped like run8/run9: 3 reps per product + manifest."""
    run_dir.mkdir(parents=True, exist_ok=True)
    for rep, (wall, p50, solo, cpu) in zip((1, 2, 3), kyc, strict=True):
        append_ledger(run_dir / "ledger-kyc.jsonl",
                      _row("kyc", rep, ingest_wall=wall, p50=p50, solo_p50=solo, cpu_s=cpu))
    for rep, cpu in zip((1, 2, 3), codegraph_cpu, strict=True):
        append_ledger(run_dir / "ledger-codegraph.jsonl",
                      _row("codegraph", rep, ingest_wall=8.8, p50=900.0,
                           solo_p50=800.0, cpu_s=cpu))
    (run_dir / "run-manifest.json").write_text(json.dumps({
        "ctx": {"run_id": "t", "workload_id": "w", "corpus_id": "c",
                "corpus_sha256": "s", "harness_sha256": "h",
                "host_id": {"uname": {"nodename": "h"}}},
        "products": {p: {"executable_sha256": p} for p in ("kyc", "graphify", "codegraph")},
    }))


# run9 kyc cells: (ingest wall_s, query p50 ms, solo W1 p50 ms, ingest cpu_s)
RUN9_KYC_REPS = [
    (4.6311, 1030.24, 994.18, 4.2338),
    (5.1998, 971.58, 737.48, 4.6350),
    (4.4382, 1021.28, 1046.60, 4.0331),
]
RUN8_KYC_REPS = [
    (2.8966, 529.88, 507.36, 2.6182),
    (2.8851, 582.81, 543.55, 2.6773),
    (2.7322, 613.33, 537.59, 2.5936),
]


def test_report_does_not_rescue_run9_from_its_own_cells(tmp_path: Path) -> None:
    """The doc's worked table, through the production report path (§4.2).

    run9 recorded no calibration block, so its three codegraph cells are the
    fallback band: P5 normalizes to 2.727 at the point estimate and 3.356 at
    f_lo — INDETERMINATE, never PASS, and the verdict is not published.
    """
    run_dir = tmp_path / "run9"
    _write_run(run_dir, kyc=RUN9_KYC_REPS, codegraph_cpu=RUN9_CALIB_CPU)

    scored = cmd_report(run_dir)

    protected = scored["protected"]
    assert protected["publishable"] is False
    assert protected["window"]["certifiable"] is False
    p5 = protected["metrics"]["ingest_wall_s"]
    assert p5["normalized"] == pytest.approx(2.727, abs=2e-3)      # doc §4.2
    assert p5["normalized_hi"] == pytest.approx(3.356, abs=2e-3)   # doc §4.2
    assert p5["verdict"] == "INDETERMINATE"
    assert p5["verdict"] != "PASS"
    assert protected["metrics"]["query_all_p50_ms"]["normalized_hi"] == pytest.approx(740.1, abs=0.5)


def test_report_ratifies_run8_arithmetic_but_publishes_nothing(tmp_path: Path) -> None:
    """run8's band clears every gate at both ends; 3 of 9 samples still blocks
    publication, so the report shows the numbers and withholds the verdict."""
    run_dir = tmp_path / "run8"
    _write_run(run_dir, kyc=RUN8_KYC_REPS, codegraph_cpu=RUN8_CALIB_CPU)

    scored = cmd_report(run_dir)

    protected = scored["protected"]
    p5 = protected["metrics"]["ingest_wall_s"]
    assert p5["normalized_hi"] == pytest.approx(2.930, abs=2e-3)
    assert p5["normalized_hi"] <= p5["threshold"]
    assert protected["window"]["status"] == "INSUFFICIENT_CALIBRATION"
    assert protected["publishable"] is False
    assert p5["verdict"] == "INDETERMINATE"   # arithmetic PASS, but not certifiable