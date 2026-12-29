"""run10 harness defects 1–3: the probe must be the cell it gates, and a probe
format mismatch must be its own refusal.

Evidence (``docs/research/l1-run10-report.md`` findings 01–02, and
``.cache/competitive-acquisition/benchmarks/L1/run10/``):

* attempt 1 wrote rows carrying only ``cpu_s``; ``load_prewindow_probe`` read only
  ``cg_cpu``, produced zero samples, and the refusal said "no calibration
  samples recorded" — a *format* failure reported as a host failure, exit 1.
* the admitted probe measured codegraph at f = 0.672 while the in-window
  calibration measured f = 1.2107 (6.578 CPU-s / 905,445 B in-repo vs
  3.931 CPU-s / 893,157 B outside any git root): the gate admitted a window
  using a number that does not exist inside the window.

Each test below fails on the pre-fix harness and pins one clause of the fix.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from bench.competitive.runners import l1_baseline as lb

RUN10_ATTEMPT1_CPU = [4.234, 4.039, 3.818]   # probe rows carried cpu_s only
RUN10_ADMITTED_CPU = [3.747, 3.730, 3.800]   # rows carried cg_cpu + cpu_s
# run10/run-manifest.json calibration.samples, in EXECUTION order (pre, mid, post).
RUN10_WINDOW_CPU = [7.493425, 6.702962999999999, 6.753252,
                    7.119616999999991, 6.666550000000015, 6.717819999999989,
                    7.457265000000007, 6.83130700000001, 6.463144999999997]
# The same nine values sorted — what the report's "6.463 -> 7.493, +16 %" quotes.
RUN10_WINDOW_CPU_SORTED = sorted(RUN10_WINDOW_CPU)


def _fake_repo(tmp_path: Path, name: str) -> Path:
    repo = tmp_path / name
    (repo / ".git").mkdir(parents=True)
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("def f():\n    return 1\n")
    return repo


def _canonical(tmp_path: Path, tree_digest: str = "c" * 64) -> Path:
    canonical = tmp_path / "corpus"
    canonical.mkdir(parents=True, exist_ok=True)
    (canonical / "manifest.json").write_text(json.dumps({"tree_digest": tree_digest}))
    (canonical / "a.py").write_text("x = 1\n")
    return canonical


def _cell(repo: Path, canonical: Path, *, sub: str = ".prewindow-probe/pre-01") -> dict:
    return lb.codegraph_cell(sample_dir=repo / sub, canonical=canonical,
                             exe=lb.DEFAULT_PRODUCTS["codegraph"]["executable"])


def _probe_file(tmp_path: Path, rows: list[dict], *, name: str = "prewindow-probe.jsonl") -> Path:
    path = tmp_path / name
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return path


def _sample_row(cpu: float, *, cell: dict | None = None, field: str = "cg_cpu",
                index: int = 1) -> dict:
    row = {
        "tag": f"gate{index}", "ts": "2026-11-26T12:43:51.551595Z",
        "exit": 0, "timed_out": False,
        "argv": [lb.DEFAULT_PRODUCTS["codegraph"]["executable"], "init", "-y", "input"],
        "sample_dir": f"/staged/probe-{index:02d}", "in_band": True,
    }
    row[field] = cpu
    if cell is not None:
        row["cell"] = cell
    return row


# ------------------------------------------------------------------ D1: one cell


def test_probe_and_window_cells_match_when_staged_in_the_same_git_root(tmp_path: Path) -> None:
    """The fix: probe staged under the same enclosing git root as the window."""
    repo = _fake_repo(tmp_path, "repo")
    canonical = _canonical(tmp_path)
    bench_root = repo / ".cache" / "benchmarks" / "L1"

    probe_cell = lb.codegraph_cell(sample_dir=bench_root / lb.PROBE_LOCATION_SUBDIR / "pre-01",
                                   canonical=canonical,
                                   exe=lb.DEFAULT_PRODUCTS["codegraph"]["executable"])
    window_cell = lb.codegraph_cell(sample_dir=bench_root / "run10" / "calibration" / "pre-01",
                                    canonical=canonical,
                                    exe=lb.DEFAULT_PRODUCTS["codegraph"]["executable"])

    assert lb.cell_mismatches(probe_cell, window_cell) == []
    assert probe_cell["staging_class"] == "inside-git-root"
    assert probe_cell["git_root"] == str(repo.resolve())


def test_probe_staged_outside_the_git_root_refuses_with_a_distinct_reason(tmp_path: Path) -> None:
    """run10's actual probe location: /root/.hermes/cache/scratch, outside the repo."""
    repo = _fake_repo(tmp_path, "repo")
    elsewhere = _fake_repo(tmp_path, "elsewhere")
    canonical = _canonical(tmp_path)
    bench_root = repo / ".cache" / "benchmarks" / "L1"

    probe_cell = _cell(elsewhere, canonical)
    window_cell = lb.codegraph_cell(sample_dir=bench_root / "run10" / "calibration" / "pre-01",
                                    canonical=canonical,
                                    exe=lb.DEFAULT_PRODUCTS["codegraph"]["executable"])

    mismatches = lb.cell_mismatches(probe_cell, window_cell)
    assert mismatches, "a probe staged outside the enclosing git root must not match"
    assert any("git_root" in m for m in mismatches)

    probe = {"cpu_samples": RUN10_ADMITTED_CPU, "in_band": True, "format_errors": [],
             "cells": [probe_cell]}
    admission = lb.prewindow_admission(probe, window_cell=window_cell)
    assert admission["admitted"] is False
    assert admission["refusal_class"] == "PROBE_CELL"
    assert admission["exit_code"] == lb.REFUSAL_EXIT_CODES["PROBE_CELL"] == 5


def test_probe_without_a_recorded_cell_cannot_be_shown_to_be_the_window_cell(tmp_path: Path) -> None:
    repo = _fake_repo(tmp_path, "repo")
    window_cell = _cell(repo, _canonical(tmp_path), sub="bench/run10/calibration/pre-01")
    probe = {"cpu_samples": RUN10_ADMITTED_CPU, "in_band": True, "format_errors": [], "cells": []}
    admission = lb.prewindow_admission(probe, window_cell=window_cell)
    assert admission["refusal_class"] == "PROBE_CELL"
    assert any("cell" in r for r in admission["reasons"])


def test_same_cell_measured_twice_agrees_within_the_stability_band() -> None:
    """Post-window audit: the probe's f and the window's f must describe one host."""
    agree = lb.probe_window_agreement({"f": 1.05}, {"f": 1.02})
    assert agree["agree"] is True
    assert agree["ratio"] == pytest.approx(1.0294, abs=1e-3)

    # run10 as measured: 0.672 (outside repo) vs 1.2107 (inside repo) — 1.80x apart.
    apart = lb.probe_window_agreement({"f": 0.672}, {"f": 1.2107})
    assert apart["agree"] is False
    assert apart["ratio"] == pytest.approx(1.8016, abs=1e-3)
    assert apart["reason"]


def test_run_prewindow_probe_emits_canonical_field_and_records_the_cell(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """One canonical name emitted (cg_cpu); the legacy mirror is read-only compat."""
    repo = _fake_repo(tmp_path, "repo")
    canonical = _canonical(tmp_path)
    bench_root = repo / ".cache" / "benchmarks" / "L1"

    calls: list[Path] = []

    def fake_run_timed(argv, *, cwd, env, timeout_s, stdout_path, stderr_path):  # noqa: ANN001
        calls.append(Path(cwd))
        return lb.TimedResult(wall_s=3.31, cpu_s=5.20, peak_rss_mb=10.0, exit_code=0,
                              timed_out=False, sigkill=False,
                              stdout_path=str(stdout_path), stderr_path=str(stderr_path),
                              stdout_sha256="0" * 64, stderr_sha256="0" * 64)

    monkeypatch.setattr(lb, "run_timed", fake_run_timed)
    probe = lb.run_prewindow_probe(bench_root=bench_root, canonical=canonical, count=3)

    assert probe["path"].endswith(lb.PREWINDOW_PROBE_FILENAME)
    assert probe["cpu_samples"] == [5.20, 5.20, 5.20]
    assert probe["format_errors"] == ()
    assert len(calls) == 3 and all(bench_root in c.parents for c in calls)

    lines = [json.loads(x) for x in Path(probe["path"]).read_text().splitlines() if x.strip()]
    sample_rows = [r for r in lines if "cg_cpu" in r]
    assert len(sample_rows) == 3
    for row in sample_rows:
        assert "cpu_s" not in row, "the harness emits one canonical CPU field"
        assert row["cell"]["git_root"] == str(repo.resolve())
        assert row["cell"]["staging_class"] == "inside-git-root"
    # the probe's own cell must match the cell cmd_run will calibrate with
    assert lb.cell_mismatches(probe["cell"], _cell(repo, canonical,
                                                  sub="bench/run10/calibration/pre-01")) == []


def test_cmd_run_refuses_a_probe_from_another_git_root_with_exit_5(tmp_path: Path) -> None:
    repo = _fake_repo(tmp_path, "repo")
    elsewhere = _fake_repo(tmp_path, "elsewhere")
    canonical = _canonical(tmp_path)
    bench_root = repo / ".cache" / "benchmarks" / "L1"

    rows = [_sample_row(cpu, cell=_cell(elsewhere, canonical), index=i)
            for i, cpu in enumerate(RUN10_ADMITTED_CPU, start=1)]
    probe_path = _probe_file(tmp_path, rows)

    with pytest.raises(SystemExit) as exc:
        lb.cmd_run(bench_root, "run10", canonical, tmp_path / "manifest.json",
                   probe_path=probe_path)
    assert exc.value.code == lb.REFUSAL_EXIT_CODES["PROBE_CELL"] == 5
    assert not (bench_root / "run10").exists()


# --------------------------------------------------- D2/D3: the field contract


def test_probe_rows_with_legacy_cpu_s_are_accepted(tmp_path: Path) -> None:
    """run10 attempt 1 wrote only cpu_s; that is a readable probe, not a host fault."""
    repo = _fake_repo(tmp_path, "repo")
    canonical = _canonical(tmp_path)
    cell = _cell(repo, canonical, sub="bench/run10/calibration/pre-01")

    rows = [_sample_row(cpu, cell=cell, field="cpu_s", index=i)
            for i, cpu in enumerate(RUN10_ATTEMPT1_CPU, start=1)]
    probe = lb.load_prewindow_probe(_probe_file(tmp_path, rows))

    assert probe["format_errors"] == ()
    assert probe["cpu_samples"] == RUN10_ATTEMPT1_CPU
    assert [c["field"] for c in probe["cells"]] == ["cpu_s", "cpu_s", "cpu_s"]

    admission = lb.prewindow_admission(probe, window_cell=cell)
    assert admission["admitted"] is True
    assert admission["refusal_class"] == "NONE"
    assert admission["exit_code"] == 0


def test_probe_rows_with_canonical_cg_cpu_are_accepted(tmp_path: Path) -> None:
    repo = _fake_repo(tmp_path, "repo")
    canonical = _canonical(tmp_path)
    cell = _cell(repo, canonical, sub="bench/run10/calibration/pre-01")
    rows = [_sample_row(cpu, cell=cell, index=i)
            for i, cpu in enumerate(RUN10_ADMITTED_CPU, start=1)]
    probe = lb.load_prewindow_probe(_probe_file(tmp_path, rows))
    assert probe["format_errors"] == ()
    assert lb.prewindow_admission(probe, window_cell=cell)["admitted"] is True


def test_unknown_probe_field_is_a_format_refusal_not_a_host_refusal(tmp_path: Path) -> None:
    row = _sample_row(4.1, index=1)
    del row["cg_cpu"]
    row["cpu_seconds"] = 4.1
    probe = lb.load_prewindow_probe(_probe_file(tmp_path, [row]))

    assert probe["format_errors"], "an unrecognised field must be reported, not skipped"
    assert any("cpu_seconds" in e for e in probe["format_errors"])

    admission = lb.prewindow_admission(probe, window_cell=None)
    assert admission["admitted"] is False
    assert admission["refusal_class"] == "FORMAT"
    assert admission["exit_code"] == lb.REFUSAL_EXIT_CODES["FORMAT"] == 4
    assert "host" not in " ".join(admission["reasons"]).lower()


def test_missing_cpu_field_is_a_format_refusal(tmp_path: Path) -> None:
    row = _sample_row(4.1, index=1)
    del row["cg_cpu"]
    probe = lb.load_prewindow_probe(_probe_file(tmp_path, [row]))
    assert any("cg_cpu" in e and "cpu_s" in e for e in probe["format_errors"])
    assert lb.prewindow_admission(probe)["refusal_class"] == "FORMAT"


def test_format_refusal_from_cmd_run_exits_4_and_writes_no_run_dir(tmp_path: Path) -> None:
    repo = _fake_repo(tmp_path, "repo")
    bench_root = repo / ".cache" / "benchmarks" / "L1"
    path = _probe_file(tmp_path, [{"tag": "gate1", "cpu_seconds": 4.1, "in_band": True}])

    with pytest.raises(SystemExit) as exc:
        lb.cmd_run(bench_root, "run10", _canonical(tmp_path), tmp_path / "manifest.json",
                   probe_path=path)
    assert exc.value.code == 4
    assert not (bench_root / "run10").exists()


def test_refusal_exit_codes_are_distinct_and_the_host_path_is_unchanged(tmp_path: Path) -> None:
    expected = {"NONE": 0, "HOST": 1, "FORMAT": 4, "PROBE_CELL": 5}
    assert lb.REFUSAL_EXIT_CODES == expected
    assert len(set(expected.values())) == len(expected)

    # a genuinely unstable host still refuses as HOST/exit 1
    drifting = [5.30, 5.40, 5.50, 5.60, 6.20]
    probe = {"cpu_samples": drifting, "in_band": True, "format_errors": (), "cells": []}
    admission = lb.prewindow_admission(probe)
    assert admission["refusal_class"] == "HOST"
    assert admission["exit_code"] == 1
    assert any("unstable" in r for r in admission["reasons"])


def test_cmd_run_host_refusal_still_exits_1(tmp_path: Path) -> None:
    """Same cell, bad host: the refusal is about the host and stays exit 1."""
    repo = _fake_repo(tmp_path, "repo")
    canonical = _canonical(tmp_path)
    bench_root = repo / ".cache" / "benchmarks" / "L1"
    cell = _cell(repo, canonical, sub=lb.PROBE_LOCATION_SUBDIR + "/pre-01")

    rows = [_sample_row(cpu, cell=cell, index=i)
            for i, cpu in enumerate([5.30, 5.40, 5.50, 5.60, 6.20], start=1)]
    path = _probe_file(tmp_path, rows)

    with pytest.raises(SystemExit) as exc:
        lb.cmd_run(bench_root, "run10", canonical, tmp_path / "manifest.json",
                   probe_path=path)
    assert exc.value.code == 1
    assert not (bench_root / "run10").exists()


# ------------------------------------------------------- drift (finding 06)


def test_run10_samples_are_a_within_block_cold_start_not_a_monotone_drift() -> None:
    """Recomputed from ``run10/run-manifest.json`` in execution order (L-010).

    The report reads "6.463 -> 7.493 (+16 %)" off the *sorted* sample list.  In
    execution order the same nine samples alternate: the first cell of every
    block is the slowest in its block, and the blocks themselves are flat.
    Both readings are recorded here; the spread rule fires on either.
    """
    cal = lb.calibration_factor(RUN10_WINDOW_CPU)
    assert cal["cpu_samples"] == pytest.approx(RUN10_WINDOW_CPU_SORTED)
    assert cal["spread"] == pytest.approx(1.1594, abs=1e-4)
    drift = cal["drift"]

    # execution order, not sorted: raw[0] is the max and raw[-1] is the min
    assert drift["first"] == pytest.approx(7.4934, abs=1e-4)
    assert drift["last"] == pytest.approx(6.4631, abs=1e-4)
    assert drift["first_to_last_ratio"] == pytest.approx(0.8625, abs=1e-3)
    # the report's reading is the sorted endpoints; it is a spread, not a trend
    assert max(RUN10_WINDOW_CPU) / min(RUN10_WINDOW_CPU) == pytest.approx(1.1594, abs=1e-4)

    # block medians are flat, so the host was not ramping
    assert drift["pre_block_median"] == pytest.approx(6.7533, abs=1e-3)
    assert drift["post_block_median"] == pytest.approx(6.8313, abs=1e-3)
    assert drift["block_ratio"] == pytest.approx(1.0116, abs=1e-3)
    assert drift["slope_cpu_per_sample"] == pytest.approx(-0.0455, abs=1e-3)
    assert drift["direction"] == "flat"

    # ... and the first cell of each block pays ~1.11x the rest of its block
    assert drift["first_of_block_ratio"] == pytest.approx(1.1137, abs=1e-3)
    assert drift["shape"] == "cold-start-within-block"


def test_unstable_window_reason_names_the_measured_shape() -> None:
    state = lb.window_state(lb.calibration_factor(RUN10_WINDOW_CPU))
    assert state["status"] == "WINDOW_UNSTABLE"
    assert state["certifiable"] is False
    joined = "; ".join(state["reasons"])
    assert "max/min=1.1594" in joined
    assert "shape=cold-start-within-block" in joined
    assert "block_ratio=1.0116" in joined
    assert "first-of-block=1.1137" in joined


def test_run10_rule_is_not_widened_to_pass() -> None:
    """run10 is classified and stays classified: no threshold may move."""
    assert lb.CALIB_MAX_SPREAD == 1.15
    assert lb.CALIB_MIN_SAMPLES == 9
    assert lb.CALIB_MAX_F == 2.50
    state = lb.window_state(lb.calibration_factor(RUN10_WINDOW_CPU))
    assert state["certifiable"] is False
    assert state["status"] == "WINDOW_UNSTABLE"


RUN10_DIR = (Path(__file__).resolve().parents[2] / ".cache" / "competitive-acquisition"
             / "benchmarks" / "L1" / "run10")


@pytest.mark.parametrize("artifact", (
    "prewindow-probe-attempt1-format-refused.jsonl",
    "prewindow-probe.jsonl",
))
def test_the_real_run10_probe_artifacts_round_trip(artifact: str) -> None:
    """The two artifacts on disk, through the fixed loader.

    Attempt 1 (``cpu_s`` only) must now yield samples instead of "no calibration
    samples recorded"; the admitted probe must be refused as PROBE_CELL rather
    than trusted, because run10's probe recorded no cell at all.
    """
    path = RUN10_DIR / artifact
    if not path.is_file():
        pytest.skip(f"{path} not present on this host")
    probe = lb.load_prewindow_probe(path)
    assert probe["format_errors"] == ()
    assert len(probe["cpu_samples"]) == 3
    assert all(3.0 < v < 5.0 for v in probe["cpu_samples"]), probe["cpu_samples"]
    # ... and neither artifact can name the cell it measured
    assert lb.cell_mismatches(probe["cell"], {"product": "codegraph"}) != []


def test_the_two_real_windows_on_disk_are_both_non_stationary() -> None:
    """run9 (three codegraph cells, the fallback band) and run10 (nine samples).
    These are the only two windows whose samples exist on disk.  Both are
    non-stationary, which is why the response is to keep the 1.15 rule and
    report the drift rather than to retune the window: there is no recorded
    calm window to retune against.
    """
    run9_cells = [9.6949, 7.6974, 9.4727]   # ledger-codegraph.jsonl, run9
    cal9 = lb.calibration_factor(run9_cells)
    assert cal9["spread"] == pytest.approx(1.2595, abs=1e-3)
    assert cal9["spread"] > lb.CALIB_MAX_SPREAD
    assert lb.window_state(cal9)["certifiable"] is False

    cal10 = lb.calibration_factor(RUN10_WINDOW_CPU)
    assert cal10["spread"] > lb.CALIB_MAX_SPREAD
    assert lb.window_state(cal10)["certifiable"] is False


def test_a_longer_window_cannot_fix_a_drifting_host() -> None:
    """Why the window length and sample count are unchanged (finding 06).

    The decision is arithmetic, not preference.  ``max/min`` is non-decreasing in
    the number of draws — a superset cannot have a smaller range, and every extra
    draw is taken later — so extending the window can only push further past the
    1.15 rule.  Projected from run10's own block: 9 samples 1.1594 (as measured),
    12 samples 1.1844, 18 samples 1.2378.  On a genuinely ramping host
    (5.0 -> 5.4 CPU-s) the same extension goes 1.0800 -> 1.1100 -> 1.1700, i.e.
    a 4-minute window that *passed* becomes a refusal at eight minutes.
    """
    baseline = lb.project_drifted_spread(RUN10_WINDOW_CPU, extra_samples=0)
    assert baseline["projected_spread"] == pytest.approx(1.1594, abs=1e-3)
    assert baseline["slope_cpu_per_sample"] == pytest.approx(-0.0455, abs=1e-3)

    six_min = lb.project_drifted_spread(RUN10_WINDOW_CPU, extra_samples=3)
    eight_min = lb.project_drifted_spread(RUN10_WINDOW_CPU, extra_samples=9)
    assert six_min["projected_spread"] == pytest.approx(1.1844, abs=1e-3)
    assert eight_min["projected_spread"] == pytest.approx(1.2378, abs=1e-3)
    assert baseline["projected_spread"] < six_min["projected_spread"] \
        < eight_min["projected_spread"]

    # a host that really is ramping: lengthening the window converts a pass into a refusal
    ramp = [5.0 + 0.05 * i for i in range(9)]
    assert lb.calibration_drift(ramp)["direction"] == "slowing"
    ramp_spread = lb.calibration_factor(ramp)["spread"]
    assert ramp_spread == pytest.approx(1.08, abs=1e-3)
    assert ramp_spread <= lb.CALIB_MAX_SPREAD          # 9 samples: inside the rule
    ramp9 = lb.project_drifted_spread(ramp, extra_samples=9)["projected_spread"]
    assert ramp9 == pytest.approx(1.17, abs=1e-3)
    assert ramp9 > lb.CALIB_MAX_SPREAD                 # 18 samples: refused

    # monotone in both series: each extra draw can only widen max/min
    for series in (RUN10_WINDOW_CPU, ramp):
        previous = 0.0
        for extra in range(0, 10):
            spread = lb.project_drifted_spread(series, extra_samples=extra)["projected_spread"]
            assert spread >= previous
            previous = spread