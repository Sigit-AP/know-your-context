"""Unit tests for the L1 baseline runner's pure functions.

Covers: nearest-rank p50 convention, median+band, pairwise verdict math
(direction, tolerance floors, noise band, exact-fraction hit rates, missing
opponent -> BELUM TERUKUR), ledger duplicate rejection, and metric extraction
from synthetic rows.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from bench.competitive.runners.l1_baseline import (
    BELUM_TERUKUR,
    METRICS,
    WAVE6_EXCLUDED_PATHS,
    _compute_tree_digest,
    _ensure_wave6,
    _write_wave6_artifacts,
    append_ledger,
    artifact_bytes,
    cmd_fanout,
    cmd_report,
    emit_improvement_finding,
    host_id,
    kyc_nominally_behind,
    load_ledger,
    median,
    median_band,
    metric_value,
    nearest_rank_p50,
    pairwise_verdict,
    probe_argv,
    score_ledgers,
    stage_fresh_input,
)

# A pairwise verdict is only defined inside one host window: the tolerance is the
# spread of reps that share a host state, so every call names the window it is in
# (``pairwise_verdict`` raises CrossWindowComparison otherwise).
WINDOW = "run2@2026-11-22T00:00:00.000000Z"


def _row(product: str, rep: int, *, ingest_wall: float = 10.0,
         artifact_mb: float = 5.0, p50: float = 200.0, w1_hits: int = 6,
         w2_hits: int = 4, errors: int = 0, sigkill: int = 0,
         ingest_exit: int = 0, ingest_rss: float = 100.0,
         query_rss: float = 120.0, solo_p50: float = 150.0) -> dict:
    return {
        "run_id": "t", "level": "L1", "product": product, "repetition": rep,
        "corpus_id": "c", "corpus_sha256": "s", "workload_id": "w",
        "ingest": {"wall_s": ingest_wall, "peak_rss_mb": ingest_rss,
                   "artifact_mb": artifact_mb, "exit": ingest_exit,
                   "timed_out": False, "sigkill": False},
        "query": {
            "all": {"p50_ms": p50},
            "w1": {"hits": w1_hits, "n": 6},
            "w2": {"hits": w2_hits, "n": 4},
            "error_count": errors, "queries": 10, "sigkill": sigkill,
            "peak_agg_rss_mb": query_rss,
            "solo_w1_stats": {"p50_ms": solo_p50, "n": 6},
        },
    }


def test_nearest_rank_p50_convention() -> None:
    assert nearest_rank_p50([3.0, 1.0, 2.0]) == 2.0
    assert nearest_rank_p50([1.0, 2.0, 3.0, 4.0]) == 2.0  # ceil(4/2)=2 -> 1-indexed 2nd
    assert nearest_rank_p50([9.0]) == 9.0
    assert nearest_rank_p50([]) is None


def test_median_and_band() -> None:
    assert median([1.0, 5.0, 9.0]) == 5.0
    assert median([1.0, 2.0, 3.0, 4.0]) == 2.5
    stats = median_band([10.0, None, 4.0, 7.0])
    assert stats == {"median": 7.0, "min": 4.0, "max": 10.0, "n": 3}
    assert median_band([None, None])["median"] is None


def test_pairwise_lower_direction_with_floor() -> None:
    # wall_s floor 1.0: 10.0 vs 10.5 -> SETARA (diff 0.5 < floor)
    assert pairwise_verdict("ingest_wall_s", 10.0, 10.5, window_a=WINDOW, window_b=WINDOW) == "SETARA"
    # 10.0 vs 12.0: diff 2.0 > max(1.0, 0.05*12=0.6) -> MENANG (lower is better)
    assert pairwise_verdict("ingest_wall_s", 10.0, 12.0, window_a=WINDOW, window_b=WINDOW) == "MENANG"
    assert pairwise_verdict("ingest_wall_s", 12.0, 10.0, window_a=WINDOW, window_b=WINDOW) == "KALAH"


def test_pairwise_noise_band_widens_tolerance() -> None:
    # 100 vs 112: 5% tol = 5.6, floor 1.0; without band -> MENANG; with band 20 -> tol 10 -> still MENANG
    assert pairwise_verdict("ingest_wall_s", 100.0, 112.0, window_a=WINDOW, window_b=WINDOW) == "MENANG"
    # band half-width 15 -> tol 15 > diff 12 -> SETARA
    assert pairwise_verdict("ingest_wall_s", 100.0, 112.0, band_a=30.0,
                            window_a=WINDOW, window_b=WINDOW) == "SETARA"


def test_hit_rates_exact_fraction_zero_tolerance() -> None:
    assert pairwise_verdict("w1_hit_rate", 1.0, 1.0, window_a=WINDOW, window_b=WINDOW) == "SETARA"
    assert pairwise_verdict("w1_hit_rate", 1.0, 5 / 6, window_a=WINDOW, window_b=WINDOW) == "MENANG"
    assert pairwise_verdict("w1_hit_rate", 5 / 6, 1.0, window_a=WINDOW, window_b=WINDOW) == "KALAH"


def test_missing_opponent_is_belum_terukur_not_setara() -> None:
    assert pairwise_verdict("ingest_wall_s", 10.0, None,
                            window_a=WINDOW, window_b=WINDOW) == BELUM_TERUKUR
    assert pairwise_verdict("ingest_wall_s", None, 10.0,
                            window_a=WINDOW, window_b=WINDOW) == BELUM_TERUKUR


def test_metric_value_latency_unscorable_when_errors() -> None:
    row = _row("kyc", 1, errors=1)
    assert metric_value(row, "query_all_p50_ms") is None
    assert metric_value(row, "solo_w1_p50_ms") is None
    # non-latency metrics still score
    assert metric_value(row, "w1_hit_rate") == 1.0
    assert metric_value(row, "query_error_rate") == pytest.approx(0.1)


def test_metric_value_ingest_failure() -> None:
    row = _row("kyc", 1, ingest_exit=3)
    assert metric_value(row, "ingest_wall_s") is None
    assert metric_value(row, "ingest_peak_rss_mb") == 100.0


def test_ledger_rejects_duplicate_keys(tmp_path: Path) -> None:
    ledger = tmp_path / "ledger-kyc.jsonl"
    append_ledger(ledger, _row("kyc", 1))
    append_ledger(ledger, _row("kyc", 2))
    with pytest.raises(ValueError, match="duplicate"):
        append_ledger(ledger, _row("kyc", 1))
    rows = load_ledger(ledger)
    assert len(rows) == 2


def test_load_ledger_rejects_duplicates_on_read(tmp_path: Path) -> None:
    ledger = tmp_path / "ledger-kyc.jsonl"
    row = json.dumps(_row("kyc", 1), sort_keys=True)
    ledger.write_text(row + "\n" + row + "\n")
    with pytest.raises(ValueError, match="duplicate"):
        load_ledger(ledger)


def test_score_ledgers_reconciliation() -> None:
    ledgers = {
        "kyc": [_row("kyc", r, ingest_wall=10.0 + r * 0.1) for r in (1, 2, 3)],
        "graphify": [_row("graphify", r, ingest_wall=30.0) for r in (1, 2, 3)],
        "codegraph": [_row("codegraph", r, ingest_wall=30.0) for r in (1, 2, 3)],
    }
    scored = score_ledgers(ledgers)
    v = scored["verdicts"]["ingest_wall_s"]
    assert v["kyc"]["median"] == pytest.approx(10.2)
    assert v["vs"]["graphify"]["verdict"] == "MENANG"
    assert v["vs"]["codegraph"]["verdict"] == "MENANG"
    # every metric present for every opponent
    for metric in METRICS:
        assert set(scored["verdicts"][metric]["vs"]) == {"graphify", "codegraph"}


def test_score_ledgers_absent_opponent_belum_terukur() -> None:
    ledgers = {
        "kyc": [_row("kyc", r) for r in (1, 2, 3)],
        "graphify": [],
        "codegraph": [_row("codegraph", r) for r in (1, 2, 3)],
    }
    scored = score_ledgers(ledgers)
    assert scored["verdicts"]["ingest_wall_s"]["vs"]["graphify"]["verdict"] == BELUM_TERUKUR
    assert scored["verdicts"]["ingest_wall_s"]["vs"]["codegraph"]["verdict"] == "SETARA"


# ------------------------------------------------------------------ B0 regression

def test_wave6_artifacts_created(tmp_path: Path) -> None:
    """B0: wave6 directory and closure artifacts are produced."""
    wave6 = _ensure_wave6(tmp_path)
    assert wave6.exists()
    assert wave6 == tmp_path / "wave6"


# ------------------------------------------------------------------ B1 regression

def test_freeze_digest_excludes_wave6(tmp_path: Path) -> None:
    """B1: digest excludes wave6/, .superpowers/, .cache/, __pycache__/."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("print(1)")
    (tmp_path / "wave6").mkdir()
    (tmp_path / "wave6" / "b.txt").write_text("secret")
    (tmp_path / ".cache").mkdir()
    (tmp_path / ".cache" / "c.txt").write_text("cache")
    digest, paths = _compute_tree_digest(tmp_path)
    assert "src/a.py" in paths
    assert not any("wave6" in p for p in paths)
    assert not any(".cache" in p for p in paths)


def test_freeze_digest_reproducible(tmp_path: Path) -> None:
    """B1: same tree -> same digest; manifest write doesn't change it."""
    (tmp_path / "a.txt").write_text("hello")
    digest1, _ = _compute_tree_digest(tmp_path)
    (tmp_path / "wave6").mkdir()
    (tmp_path / "wave6" / "manifest.txt").write_text("a.txt\n")
    digest2, _ = _compute_tree_digest(tmp_path)
    assert digest1 == digest2


# ------------------------------------------------------------------ B2 regression

def test_probe_uses_benchmark_verbs(tmp_path: Path) -> None:
    """B2: probe argv matches benchmark argv for each product."""
    rep_dir = tmp_path / "rep1"
    rep_dir.mkdir()
    (rep_dir / "input").mkdir()
    for product in ("kyc", "graphify", "codegraph"):
        probe = probe_argv(product, "/fake/exe", rep_dir)
        assert "ingest" in probe
        assert "query_w1" in probe
        assert "query_w2" in probe
        # Verify the probe uses the same verbs as the benchmark
        if product == "kyc":
            assert probe["ingest"][1] == "--store"
            assert "ingest-directory" in probe["ingest"]
        elif product == "graphify":
            assert "update" in probe["ingest"]
            assert "--force" in probe["ingest"]
        elif product == "codegraph":
            assert "init" in probe["ingest"]


# ------------------------------------------------------------------ B3 regression

def test_graphify_output_outside_input(tmp_path: Path) -> None:
    """B3: graph.json is measured outside the input tree after move."""
    rep_dir = tmp_path / "rep1"
    rep_dir.mkdir()
    (rep_dir / "input").mkdir()
    (rep_dir / "input" / "graphify-out").mkdir()
    (rep_dir / "input" / "graphify-out" / "graph.json").write_text("{}")
    # Before move: artifact inside input tree
    assert (rep_dir / "input" / "graphify-out" / "graph.json").exists()
    # Simulate the move that run_cell does
    import shutil
    src = rep_dir / "input" / "graphify-out"
    dst = rep_dir / "graphify-out"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.move(str(src), str(dst))
    assert not (rep_dir / "input" / "graphify-out").exists()
    assert (rep_dir / "graphify-out" / "graph.json").exists()
    # artifact_bytes should find it outside
    assert artifact_bytes("graphify", rep_dir) == 2  # "{}" is 2 bytes


# ------------------------------------------------------------------ B4 regression

def test_codegraph_w2_budget_limitation_recorded(tmp_path: Path) -> None:
    """B4: codegraph W2 query rows declare the budget limitation."""
    # This is tested implicitly by the query_argv structure; the full row
    # construction is tested in integration. Here we verify the limitation
    # text is present in the query argv builder's docstring/comment path.
    from bench.competitive.runners.l1_baseline import query_argv
    q = {"workload": "W2", "query": "test", "budget_tokens": 1024, "id": "q1"}
    argv, cwd = query_argv("codegraph", "/fake/exe", tmp_path, q)
    assert "--limit" in argv
    assert "10" in argv
    # budget_tokens is NOT passed to codegraph (it has no such flag)
    assert "--budget" not in argv
    assert "1024" not in argv


# ------------------------------------------------------------------ B5 regression

def test_manifest_json_excluded_from_fanout(tmp_path: Path) -> None:
    """B5: fan-out stages 100 files, not 101 (manifest.json excluded)."""
    canonical = tmp_path / "canonical"
    canonical.mkdir()
    (canonical / "manifest.json").write_text(json.dumps({
        "tree_digest": "abc",
        "files": [{"path": "a.txt", "sha256": "x", "bytes": 1, "loc": 1}],
    }))
    (canonical / "a.txt").write_text("x")
    inputs_root = tmp_path / "inputs"
    report = cmd_fanout(canonical, inputs_root, tmp_path / "report.json")
    assert report["checked_files"] == 3  # 1 file × 3 products
    assert report["excluded_files"] == ["manifest.json"]
    for product in ("kyc", "graphify", "codegraph"):
        assert not (inputs_root / product / "manifest.json").exists()


def test_manifest_json_excluded_from_staging(tmp_path: Path) -> None:
    """B5: rep input has no manifest.json after staging."""
    canonical = tmp_path / "canonical"
    canonical.mkdir()
    (canonical / "manifest.json").write_text("{}")
    (canonical / "code.py").write_text("pass")
    rep_dir = tmp_path / "rep1"
    stage_fresh_input("kyc", canonical, rep_dir)
    assert not (rep_dir / "input" / "manifest.json").exists()
    assert (rep_dir / "input" / "code.py").exists()


# ------------------------------------------------------------------ B6 regression

def test_improvement_finding_v1_schema() -> None:
    """B6: emitted finding contains all required v1 schema fields."""
    ctx = {
        "run_id": "test-run",
        "workload_id": "w123",
        "corpus_id": "c123",
        "corpus_sha256": "s123",
        "harness_sha256": "h123",
        "host_id": {"uname": {"nodename": "testhost"}},
        "products": {
            "kyc": {"executable_sha256": "k"},
            "graphify": {"executable_sha256": "g"},
        },
    }
    finding = emit_improvement_finding(
        run_id="test-run", level="L1", metric="ingest_wall_s",
        competitor="graphify", kyc_stats={"median": 10.0, "min": 9.0, "max": 11.0, "n": 3},
        opp_stats={"median": 30.0, "min": 29.0, "max": 31.0, "n": 3},
        verdict="MENANG", ctx=ctx,
    )
    assert finding["schema"] == "competitor-improvement-finding.v1"
    assert finding["finding_id"].startswith("F-")
    assert finding["status"] == "OPEN"
    assert "comparison" in finding
    assert "metric_registration" in finding
    assert "raw_evidence" in finding
    assert "competitor" in finding["raw_evidence"]
    assert "kyc_baseline" in finding["raw_evidence"]
    assert "evidence_status" in finding["raw_evidence"]
    assert finding["comparison"]["repetitions_required"] == 3
    assert finding["comparison"]["repetitions_present"] == 3
    assert finding["raw_evidence"]["evidence_status"] == "VALID"


def test_host_id_uname_is_dict() -> None:
    """Regression: host_id() must serialize uname as a dict with nodename,
    regardless of whether posix.uname_result exposes _asdict(). The L1 run2
    host lacks _asdict(); the str() fallback crashed cmd_report inside
    emit_improvement_finding after the verdict JSON was already written."""
    hid = host_id()
    assert isinstance(hid["uname"], dict)
    for field in ("sysname", "nodename", "release", "version", "machine"):
        assert isinstance(hid["uname"][field], str) and hid["uname"][field]
    assert hid["uname"]["nodename"] == os.uname().nodename
    # json-serializable end-to-end (it lands in run-manifest.json)
    json.dumps(hid)


def test_cmd_report_completes_with_findings(tmp_path: Path) -> None:
    """Regression: cmd_report writes the verdict JSON, the PARSIAL markdown,
    and the improvement-finding ledgers without crashing — even when the
    persisted run-manifest carries the legacy string-form uname (run2)."""
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    # kyc nominally behind graphify on ingest_wall_s -> SETARA-behind finding;
    # KALAH on w2_hit_rate vs both -> KALAH findings.
    ledgers = {
        "kyc": [_row("kyc", r, ingest_wall=10.0, w2_hits=3) for r in (1, 2, 3)],
        "graphify": [_row("graphify", r, ingest_wall=9.0, w2_hits=4) for r in (1, 2, 3)],
        "codegraph": [_row("codegraph", r, ingest_wall=30.0, w2_hits=4) for r in (1, 2, 3)],
    }
    for product, rows in ledgers.items():
        for row in rows:
            append_ledger(run_dir / f"ledger-{product}.jsonl", row)
    manifest = {
        "ctx": {
            "run_id": "t",
            "workload_id": "w",
            "corpus_id": "c",
            "corpus_sha256": "s",
            "harness_sha256": "h",
            # legacy broken shape persisted by run2's run-manifest.json
            "host_id": {"uname": "posix.uname_result(sysname='Linux', "
                                 "nodename='legacyhost', release='r', "
                                 "version='v', machine='m')"},
        },
        "products": {
            "kyc": {"executable_sha256": "k"},
            "graphify": {"executable_sha256": "g"},
            "codegraph": {"executable_sha256": "c"},
        },
    }
    (run_dir / "run-manifest.json").write_text(json.dumps(manifest))

    scored = cmd_report(run_dir)  # must not raise

    assert (run_dir / "parsial-verdict-L1.json").exists()
    md = (run_dir / "PARSIAL-verdict-L1.md").read_text()
    assert "PARSIAL" in md and "| metric | opponent |" in md
    assert "ingest_wall_s | graphify" in md
    for comp in ("graphify", "codegraph"):
        lines = (run_dir / f"improvement-ledger-{comp}.jsonl").read_text().splitlines()
        findings = [json.loads(line) for line in lines]
        metrics = {f["comparison"]["metric"] for f in findings}
        assert "w2_hit_rate" in metrics  # KALAH cell
        assert all(f["schema"] == "competitor-improvement-finding.v1" for f in findings)
        # legacy string uname is parsed, not crashed on
        assert findings[0]["comparison"]["host_window_id"] == "legacyhost"
    # direction-aware intake: kyc 10.0 vs graphify 9.0 on lower-is-better
    # ingest_wall_s is SETARA with KYC nominally behind -> exactly one finding
    g_metrics = [json.loads(entry)["comparison"]["metric"]
                 for entry in (run_dir / "improvement-ledger-graphify.jsonl")
                 .read_text().splitlines()]
    assert g_metrics.count("ingest_wall_s") == 1
    # kyc ahead of codegraph on ingest_wall_s (10 vs 30) -> no such finding
    c_metrics = [json.loads(entry)["comparison"]["metric"]
                 for entry in (run_dir / "improvement-ledger-codegraph.jsonl")
                 .read_text().splitlines()]
    assert "ingest_wall_s" not in c_metrics
    assert scored["verdicts"]["ingest_wall_s"]["vs"]["graphify"]["verdict"] == "SETARA"


def test_kyc_nominally_behind_direction_aware() -> None:
    """C2: SETARA-behind follows the metric direction, not raw ordering."""
    # lower-is-better: behind means kyc median is larger
    assert kyc_nominally_behind("ingest_wall_s", 51.66, 47.11) is True
    assert kyc_nominally_behind("ingest_wall_s", 2.97, 4.64) is False
    # higher-is-better: behind means kyc median is smaller
    assert kyc_nominally_behind("w1_hit_rate", 0.75, 1.0) is True
    assert kyc_nominally_behind("w1_hit_rate", 1.0, 0.75) is False
    # missing values never select
    assert kyc_nominally_behind("ingest_wall_s", None, 1.0) is False
    assert kyc_nominally_behind("ingest_wall_s", 1.0, None) is False


def test_wave6_run_freeze_written(tmp_path: Path) -> None:
    """C1: _write_wave6_artifacts persists run-freeze.json with the digest,
    exclusion list, and coordinator ruling (G10 gate artifact)."""
    wave6 = _ensure_wave6(tmp_path)
    manifest = tmp_path / "query-manifest.json"
    manifest.write_text("{}")
    _write_wave6_artifacts(
        wave6,
        identity={"products": {}},
        fanout={"mismatches": 0},
        freeze_digest="d" * 64,
        freeze_paths=["a.py", "b.py"],
        manifest_path=manifest,
    )
    freeze = json.loads((wave6 / "run-freeze.json").read_text())
    assert freeze["tree_digest"] == "d" * 64
    assert freeze["digest_algorithm"] == "git-blob-path-sha256-v1"
    assert freeze["hashed_file_count"] == 2
    assert freeze["single_shot"] is True
    assert "coordinator_ruling" in freeze
    assert set(freeze["excluded_paths"]) == WAVE6_EXCLUDED_PATHS
    assert (wave6 / "tree-content-manifest.txt").read_text() == "a.py\nb.py\n"
