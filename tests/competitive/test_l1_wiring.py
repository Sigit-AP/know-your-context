"""Wiring tests: the runner must *call* the verifier's three integrity primitives.

The primitives exist in ``bench.competitive.verifier`` and are unit-tested there
(``tests/competitive/test_verifier_integrity.py``), but the runner was still:

1. recording ``executable_sha256`` of a 327-byte editable-install launcher as if it
   were a code pin (``l1_baseline.py:1198``);
2. writing the run freeze into the *shared* ``L1/wave6/`` so each run overwrote its
   predecessor's tree digest (``_ensure_wave6`` + ``_write_wave6_artifacts``);
3. calling ``pairwise_verdict`` with no window ids, so a comparison between two host
   windows was decided silently by host drift (``l1_baseline.py:866/916``).

Each test below drives the production entry point (``cmd_run`` / ``cmd_report``) and
asserts the artifact it leaves on disk — not the helper it happens to call.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import bench.competitive.runners.l1_baseline as l1b
from bench.competitive.runners.l1_baseline import (
    BELUM_TERUKUR,
    CROSS_WINDOW,
    TimedResult,
    append_ledger,
    cmd_report,
    cmd_run,
    pairwise_verdict,
    sha256_bytes,
    sha256_file,
)
from bench.competitive.verifier import (
    CrossWindowComparison,
    assert_per_run_freeze,
    assess_run_manifest,
    code_identity,
    read_run_freeze,
    validate_run_coverage,
)

REPO = Path(__file__).resolve().parents[2]
RUN9 = REPO / ".cache" / "competitive-acquisition" / "benchmarks" / "L1" / "run9"

WINDOW_A = "run8@2026-11-25T22:04:00.000000Z"
WINDOW_B = "run9@2026-11-26T06:42:26.000000Z"


# ------------------------------------------------------------------ fixtures


def _fake_repo(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Editable-install shape: a launcher shim beside a real module tree."""
    repo = tmp_path / "repo"
    pkg = repo / "src" / "know_your_context"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "store.py").write_text("SCHEMA = 8\n")
    (pkg / "service.py").write_text("def query(): ...\n")
    launcher = repo / ".venv" / "bin" / "know-your-context"
    launcher.parent.mkdir(parents=True)
    launcher.write_text("#!/bin/sh\nexit 0\n")
    launcher.chmod(0o755)
    return repo, pkg, launcher


def _stub_measurement(monkeypatch: pytest.MonkeyPatch, launcher: Path) -> None:
    """Replace only the subprocess/corpus layer; every other line of cmd_run runs.

    ``executable`` is the launcher shim, exactly as run7/run8/run9 recorded it: the
    editable install puts a constant script where the product binary would be.
    """
    products = {
        name: {"executable": str(launcher), "version_argv": ["--version"],
               "artifact": f"{name} artifact"}
        for name in ("kyc", "graphify", "codegraph")
    }
    monkeypatch.setattr(l1b, "DEFAULT_PRODUCTS", products)

    def fake_run_timed(argv, *, cwd, env, timeout_s, stdout_path, stderr_path) -> TimedResult:
        out, err = Path(stdout_path), Path(stderr_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        # Ingest stdout carries each product's own accepted-file count, in the shape
        # run10 emitted them (L-015): kyc a JSON stats block, graphify a skip line,
        # codegraph an "Indexed N files" line.
        payload = b"{}"
        if out.name == "ingest.stdout":
            product = out.parent.parent.name
            payload = {
                "kyc": json.dumps({"stats": {"scanned": 3, "proposed": 2, "failed": 1,
                                             "skipped": 0, "deleted": 0}}),
                "graphify": "[graphify watch] 1 file(s) not classified (no supported extension "
                            "or shebang), skipped: LICENSE\n",
                "codegraph": "\u25c6  Indexed 2 files\n",
            }.get(product, "{}").encode()
        out.write_bytes(payload)
        err.write_bytes(b"")
        return TimedResult(wall_s=1.25, cpu_s=5.5, peak_rss_mb=64.0, exit_code=0,
                           timed_out=False, sigkill=False, stdout_path=str(out),
                           stderr_path=str(err), stdout_sha256=sha256_bytes(payload),
                           stderr_sha256=sha256_bytes(b""))

    def fake_stage(product: str, canonical: Path, rep_dir: Path) -> None:
        staged = Path(rep_dir) / "input"
        staged.mkdir(parents=True, exist_ok=True)
        for name in ("a.py", "b.py", "LICENSE"):
            (staged / name).write_text("x = 1\n")

    def fake_fanout(canonical: Path, inputs_root: Path, out_path: Path) -> dict:
        report = {"canonical": str(canonical), "tree_digest": "2" * 64, "products": {},
                  "mismatches": 0, "checked_files": 0, "excluded_files": ["manifest.json"]}
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report))
        return report

    def fake_contamination(out_path: Path) -> dict:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text("")
        return {"snapshot_path": str(out_path), "snapshot_sha256": "e" * 64,
                "contaminants": [], "clean": True}

    monkeypatch.setattr(l1b, "run_timed", fake_run_timed)
    monkeypatch.setattr(l1b, "stage_fresh_input", fake_stage)
    monkeypatch.setattr(l1b, "artifact_bytes", lambda product, rep_dir: 5 * 1024 * 1024)
    monkeypatch.setattr(l1b, "cmd_fanout", fake_fanout)
    monkeypatch.setattr(l1b, "contamination_snapshot", fake_contamination)
    monkeypatch.setattr(l1b, "_compute_tree_digest", lambda root, excluded=None: ("d" * 64, ["a.py", "b.py"]))


def _bench_inputs(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    """Corpus, query manifest and the probe the harness itself produces.

    The probe is no longer a hand-written summary: cmd_run compares its recorded
    cell against the cell the window will calibrate with, so the fixture uses
    ``run_prewindow_probe`` (stubbed subprocess layer) exactly as the launcher
    path now does.  A hand-written probe with no cell would — correctly — be
    refused as PROBE_CELL.
    """
    bench_root = tmp_path / "bench"
    canonical = tmp_path / "canonical"
    canonical.mkdir()
    (canonical / "manifest.json").write_text(json.dumps({"tree_digest": "c" * 64, "files": []}))
    query_manifest = tmp_path / "query-manifest-L1.json"
    query_manifest.write_text(json.dumps({"queries": []}))
    probe = l1b.run_prewindow_probe(bench_root=bench_root, canonical=canonical, count=3)
    return bench_root, canonical, query_manifest, Path(probe["path"])


def _run(bench_root: Path, run_id: str, canonical: Path, manifest: Path,
         probe: Path, *, pkg: Path, launcher: Path) -> dict:
    return cmd_run(bench_root, run_id, canonical, manifest, reps=(1,),
                   probe_path=probe, module_root=pkg, launcher=launcher)


# ------------------------------------------------------- 1. real code identity


def test_cmd_run_records_a_code_identity_that_tracks_the_module_tree(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The pin must move when module source moves; the launcher hash must not."""
    _, pkg, launcher = _fake_repo(tmp_path)
    _stub_measurement(monkeypatch, launcher)
    bench_root, canonical, query_manifest, probe = _bench_inputs(tmp_path)

    first = _run(bench_root, "run-a", canonical, query_manifest, probe, pkg=pkg, launcher=launcher)
    on_disk = json.loads((bench_root / "run-a" / "run-manifest.json").read_text())

    for manifest in (first, on_disk):
        kyc = manifest["products"]["kyc"]
        identity = kyc["code_identity"]
        assert identity["digest_algorithm"] == "module-source-path-sha256-v1"
        assert identity["code_sha256"] == code_identity(pkg)["code_sha256"]
        assert identity["code_files"] == {"__init__.py": sha256_file(pkg / "__init__.py"),
                                          "service.py": sha256_file(pkg / "service.py"),
                                          "store.py": sha256_file(pkg / "store.py")}
        # the launcher is still recorded, but labelled as pinning nothing
        assert identity["launcher"]["sha256"] == sha256_file(launcher)
        assert kyc["executable_sha256"] == sha256_file(launcher)
        assert "pins nothing about the code that executes" in identity["launcher"]["pins"]
        # and the manifest says which field the "same code" claim rests on
        assert manifest["identity_claim"]["same_code_rests_on"] == \
            "products.kyc.code_identity.code_sha256"
        assert manifest["identity_claim"]["launcher_sha256_pins_code"] is False

    before = first["products"]["kyc"]["code_identity"]["code_sha256"]
    before_launcher = first["products"]["kyc"]["code_identity"]["launcher"]["sha256"]
    # both on-disk identity artifacts carry the pin, not just the returned manifest
    for identity_file in (bench_root / "run-a" / "product-identity.json",
                          bench_root / "run-a" / "wave6" / "product-identity.json"):
        record = json.loads(identity_file.read_text())
        assert record["code_identity"]["code_sha256"] == before
        assert record["products"]["kyc"]["executable_sha256"] == before_launcher
    (pkg / "store.py").write_text("SCHEMA = 9\n")

    second = _run(bench_root, "run-b", canonical, query_manifest, probe, pkg=pkg, launcher=launcher)
    after = second["products"]["kyc"]["code_identity"]["code_sha256"]
    after_launcher = second["products"]["kyc"]["code_identity"]["launcher"]["sha256"]

    assert after != before, "a module source change must move the recorded code identity"
    assert after_launcher == before_launcher, "the launcher shim cannot be the code pin"


# ------------------------------------------------------------ 2. per-run freeze


def test_two_runs_freeze_into_their_own_run_dirs(tmp_path: Path,
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    """Two runs, two freeze files, neither overwritten; the shared root gets a pointer."""
    _, pkg, launcher = _fake_repo(tmp_path)
    _stub_measurement(monkeypatch, launcher)
    bench_root, canonical, query_manifest, probe = _bench_inputs(tmp_path)

    first = _run(bench_root, "run-a", canonical, query_manifest, probe, pkg=pkg, launcher=launcher)
    second = _run(bench_root, "run-b", canonical, query_manifest, probe, pkg=pkg, launcher=launcher)

    run_a, run_b = bench_root / "run-a", bench_root / "run-b"
    assert first["freeze"]["path"] != second["freeze"]["path"]
    assert Path(first["freeze"]["path"]) == (run_a / "wave6" / "run-freeze.json").resolve()
    assert Path(second["freeze"]["path"]) == (run_b / "wave6" / "run-freeze.json").resolve()

    kept_a = read_run_freeze(run_a)
    kept_b = read_run_freeze(run_b)
    assert (kept_a["run_id"], kept_b["run_id"]) == ("run-a", "run-b")
    assert kept_a["code_sha256"] == first["freeze"]["code_sha256"]
    assert kept_b["code_sha256"] == second["freeze"]["code_sha256"]
    assert_per_run_freeze(kept_a, run_a)
    assert_per_run_freeze(kept_b, run_b)

    # the shared root holds a pointer, never a mutable freeze
    shared = bench_root / "wave6"
    pointer = json.loads((shared / "run-freeze-pointer.json").read_text())
    assert pointer["run_id"] == "run-b"
    assert pointer["freeze_path"] == second["freeze"]["path"]
    assert not (shared / "run-freeze.json").exists()

    # the verifier's own manifest contract accepts a run written by the wired path
    report = assess_run_manifest(json.loads((run_a / "run-manifest.json").read_text()), run_dir=run_a)
    assert report["claimable"] is True, report["findings"]


def test_a_shared_freeze_written_by_an_old_run_is_left_untouched(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """run8's digest is gone because a later run rewrote the shared file; never again."""
    _, pkg, launcher = _fake_repo(tmp_path)
    _stub_measurement(monkeypatch, launcher)
    bench_root, canonical, query_manifest, probe = _bench_inputs(tmp_path)

    shared = bench_root / "wave6"
    shared.mkdir(parents=True)
    legacy = shared / "run-freeze.json"
    legacy.write_text(json.dumps({"tree_digest": "f" * 64, "hashed_file_count": 21858,
                                  "frozen_at_utc": "2026-11-26T06:42:26Z"}))
    before = legacy.read_bytes()

    _run(bench_root, "run-c", canonical, query_manifest, probe, pkg=pkg, launcher=launcher)

    assert legacy.read_bytes() == before, "a run must not overwrite the shared freeze"
    assert (shared / "run-freeze-pointer.json").is_file()


# --------------------------- 2b. instrument pinned beside the product (L-014)


def test_cmd_run_pins_the_instrument_beside_the_product_and_archives_it(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The run must carry the harness's bytes, not only its hash (run10 lost the bytes)."""
    _, pkg, launcher = _fake_repo(tmp_path)
    _stub_measurement(monkeypatch, launcher)
    bench_root, canonical, query_manifest, probe = _bench_inputs(tmp_path)

    _run(bench_root, "run-a", canonical, query_manifest, probe, pkg=pkg, launcher=launcher)
    manifest = json.loads((bench_root / "run-a" / "run-manifest.json").read_text())

    instrument = manifest["instrument_identity"]
    assert instrument["digest_algorithm"] == "instrument-source-path-sha256-v1"
    assert instrument["instrument_file_count"] >= 20
    assert "runners/l1_baseline.py" in instrument["instrument_files"]
    assert "verifier.py" in instrument["instrument_files"]

    # two distinct identities, and the manifest says which one each claim rests on
    identities = manifest["identities"]
    assert identities["product"]["sha256"] == manifest["products"]["kyc"]["code_identity"]["code_sha256"]
    assert identities["instrument"]["sha256"] == instrument["instrument_sha256"]
    assert manifest["identity_claim"]["same_result_rests_on"] == \
        "identities.product.sha256 + identities.instrument.sha256"

    # the executed instrument is on disk in the run dir, byte-identical to the tree it came from
    archive = manifest["instrument_archive"]
    source = REPO / "bench" / "competitive" / "runners" / "l1_baseline.py"
    copied = Path(archive["path"]) / "runners" / "l1_baseline.py"
    assert copied.is_file()
    assert copied.read_bytes() == source.read_bytes()
    assert archive["bytes"] > 0
    freeze = read_run_freeze(bench_root / "run-a")
    assert freeze["instrument_identity"]["instrument_sha256"] == instrument["instrument_sha256"]


def test_a_bench_module_edit_moves_the_recorded_instrument_and_not_the_product(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """L-014 RED at the wired level: editing the harness must move the run's identity."""
    _, pkg, launcher = _fake_repo(tmp_path)
    _stub_measurement(monkeypatch, launcher)
    bench_root, canonical, query_manifest, probe = _bench_inputs(tmp_path)

    fake_bench = tmp_path / "instrument" / "bench" / "competitive"
    (fake_bench / "runners").mkdir(parents=True)
    (fake_bench / "run.py").write_text("def main(): ...\n")
    (fake_bench / "verifier.py").write_text("V = 1\n")
    (fake_bench / "runners" / "l1_baseline.py").write_text("RUNNER_VERSION = 'v3'\n")

    def run(run_id: str) -> dict:
        return cmd_run(bench_root, run_id, canonical, query_manifest, reps=(1,),
                       probe_path=probe, module_root=pkg, launcher=launcher,
                       instrument_root=fake_bench)

    first = run("run-a")
    (fake_bench / "runners" / "l1_baseline.py").write_text("RUNNER_VERSION = 'v4'\n")
    second = run("run-b")

    assert first["products"]["kyc"]["code_identity"]["code_sha256"] == \
        second["products"]["kyc"]["code_identity"]["code_sha256"]
    assert first["instrument_identity"]["instrument_sha256"] != \
        second["instrument_identity"]["instrument_sha256"]


# ------------------------- 2c. per-product coverage declared with the metric (L-015)


def test_cmd_run_declares_each_products_accepted_file_count(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, pkg, launcher = _fake_repo(tmp_path)
    _stub_measurement(monkeypatch, launcher)
    bench_root, canonical, query_manifest, probe = _bench_inputs(tmp_path)

    _run(bench_root, "run-a", canonical, query_manifest, probe, pkg=pkg, launcher=launcher)
    manifest = json.loads((bench_root / "run-a" / "run-manifest.json").read_text())

    assert validate_run_coverage(manifest) == []
    coverage = manifest["coverage"]
    assert coverage["corpus_files"] == 3
    assert {p: c["accepted_files"] for p, c in coverage["products"].items()} == \
        {"kyc": 2, "graphify": 2, "codegraph": 2}
    assert coverage["products"]["graphify"]["reject_reason"].startswith("no supported extension")
    assert coverage["products"]["codegraph"]["rejected_files"] == 1

    # the ledger row carries it beside the metric it qualifies, not only the manifest
    row = json.loads((bench_root / "run-a" / "ledger-kyc.jsonl").read_text().splitlines()[0])
    assert row["ingest"]["coverage"]["accepted_files"] == 2
    assert row["ingest"]["coverage"]["corpus_files"] == 3


def test_report_table_shows_coverage_per_product(tmp_path: Path,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    _, pkg, launcher = _fake_repo(tmp_path)
    _stub_measurement(monkeypatch, launcher)
    bench_root, canonical, query_manifest, probe = _bench_inputs(tmp_path)
    _run(bench_root, "run-a", canonical, query_manifest, probe, pkg=pkg, launcher=launcher)

    cmd_report(bench_root / "run-a")
    md = (bench_root / "run-a" / "PARSIAL-verdict-L1.md").read_text()

    assert "coverage" in md.lower()
    for product, accepted in (("kyc", 2), ("graphify", 2), ("codegraph", 2)):
        assert f"{product} {accepted}/3" in md
    # the reason a product rejected files is part of the declaration
    assert "no supported extension or shebang" in md


def test_report_of_a_run_without_coverage_says_undeclared(tmp_path: Path) -> None:
    """run7-run10 carry no coverage block; the table must state that, not imply full coverage."""
    run_dir = tmp_path / "legacy"
    run_dir.mkdir()
    for rep in (1, 2, 3):
        append_ledger(run_dir / "ledger-kyc.jsonl",
                      _row("kyc", rep, ingest_wall=2.885, window_id=WINDOW_A))
        for product in ("graphify", "codegraph"):
            append_ledger(run_dir / f"ledger-{product}.jsonl",
                          _row(product, rep, ingest_wall=5.460, window_id=WINDOW_A))
    _legacy_manifest(run_dir)

    cmd_report(run_dir)
    md = (run_dir / "PARSIAL-verdict-L1.md").read_text()
    assert "Undeclared" in md or "undeclared" in md
    assert "different" in md.lower()


# --------------------------------------------------- 3. window-aware pairwise


def _row(product: str, rep: int, *, ingest_wall: float, window_id: str | None) -> dict:
    row = {
        "run_id": "t", "level": "L1", "product": product, "repetition": rep,
        "ingest": {"wall_s": ingest_wall, "peak_rss_mb": 100.0, "artifact_mb": 5.0,
                   "exit": 0, "timed_out": False, "sigkill": False},
        "query": {"all": {"p50_ms": 500.0}, "w1": {"hits": 6, "n": 6},
                  "w2": {"hits": 4, "n": 4}, "error_count": 0, "queries": 10,
                  "sigkill": 0, "peak_agg_rss_mb": 120.0,
                  "solo_w1_stats": {"p50_ms": 500.0, "n": 6}},
    }
    if window_id is not None:
        row["window_id"] = window_id
    return row


def _legacy_manifest(run_dir: Path) -> None:
    (run_dir / "run-manifest.json").write_text(json.dumps({
        "ctx": {"run_id": "t", "workload_id": "w", "corpus_id": "c", "corpus_sha256": "s",
                "harness_sha256": "h", "host_id": {"uname": {"nodename": "host"}}},
        "products": {p: {"executable_sha256": p} for p in ("kyc", "graphify", "codegraph")},
    }))


def test_report_refuses_a_pairwise_comparison_across_two_windows(tmp_path: Path) -> None:
    """kyc from one host window, opponents from another: no verdict, marked why."""
    run_dir = tmp_path / "merged"
    run_dir.mkdir()
    for rep in (1, 2, 3):
        append_ledger(run_dir / "ledger-kyc.jsonl",
                      _row("kyc", rep, ingest_wall=2.885, window_id=WINDOW_A))
        append_ledger(run_dir / "ledger-graphify.jsonl",
                      _row("graphify", rep, ingest_wall=5.460, window_id=WINDOW_B))
        append_ledger(run_dir / "ledger-codegraph.jsonl",
                      _row("codegraph", rep, ingest_wall=5.266, window_id=WINDOW_B))
    _legacy_manifest(run_dir)

    scored = cmd_report(run_dir)

    for metric in ("ingest_wall_s", "query_all_p50_ms", "solo_w1_p50_ms"):
        for opponent in ("graphify", "codegraph"):
            cell = scored["verdicts"][metric]["vs"][opponent]
            assert cell["verdict"] == CROSS_WINDOW
            assert cell["verdict"] not in {"MENANG", "SETARA", "KALAH"}
            assert cell["non_comparable"]["window_kyc"] == WINDOW_A
            assert cell["non_comparable"]["window_opponent"] == WINDOW_B
    md = (run_dir / "PARSIAL-verdict-L1.md").read_text()
    assert CROSS_WINDOW in md

    # nothing was silently scored: no improvement finding was emitted for the refusal
    for opponent in ("graphify", "codegraph"):
        ledger = run_dir / f"improvement-ledger-{opponent}.jsonl"
        assert not ledger.exists() or ledger.read_text().strip() == ""


def test_runner_pairwise_delegates_window_refusal(tmp_path: Path) -> None:
    with pytest.raises(CrossWindowComparison, match="cross-window"):
        pairwise_verdict("ingest_wall_s", 2.885, 4.631, window_a=WINDOW_A, window_b=WINDOW_B)
    with pytest.raises(CrossWindowComparison, match="window id missing"):
        pairwise_verdict("ingest_wall_s", 2.885, 2.90, window_a=WINDOW_A, window_b=None)
    # same window: the within-window tolerance still decides
    assert pairwise_verdict("ingest_wall_s", 2.885, 2.90,
                            window_a=WINDOW_A, window_b=WINDOW_A) == "SETARA"
    assert pairwise_verdict("ingest_wall_s", 2.885, 4.631,
                            window_a=WINDOW_A, window_b=WINDOW_A) == "MENANG"


def test_mixed_stamped_and_legacy_rows_are_not_compared(tmp_path: Path) -> None:
    """A v3 row (window id) and a v2 row (run id only) in one ledger cannot agree on
    a window, so the cell refuses instead of comparing a window with itself."""
    run_dir = tmp_path / "mixed-version"
    run_dir.mkdir()
    for rep in (1, 2, 3):
        append_ledger(run_dir / "ledger-kyc.jsonl",
                      _row("kyc", rep, ingest_wall=2.885,
                           window_id=WINDOW_A if rep == 1 else None))
        for product in ("graphify", "codegraph"):
            append_ledger(run_dir / f"ledger-{product}.jsonl",
                          _row(product, rep, ingest_wall=5.460, window_id=None))
    _legacy_manifest(run_dir)

    scored = cmd_report(run_dir)
    assert scored["windows"]["kyc"] is None
    assert scored["verdicts"]["ingest_wall_s"]["vs"]["graphify"]["verdict"] == CROSS_WINDOW


def test_report_with_one_window_still_compares(tmp_path: Path) -> None:
    run_dir = tmp_path / "single"
    run_dir.mkdir()
    for rep in (1, 2, 3):
        append_ledger(run_dir / "ledger-kyc.jsonl",
                      _row("kyc", rep, ingest_wall=2.885, window_id=WINDOW_A))
        append_ledger(run_dir / "ledger-graphify.jsonl",
                      _row("graphify", rep, ingest_wall=5.460, window_id=WINDOW_A))
        append_ledger(run_dir / "ledger-codegraph.jsonl",
                      _row("codegraph", rep, ingest_wall=5.266, window_id=WINDOW_A))
    _legacy_manifest(run_dir)

    scored = cmd_report(run_dir)
    assert scored["verdicts"]["ingest_wall_s"]["vs"]["graphify"]["verdict"] == "MENANG"


# ------------------------------------------------- 4. legacy manifests / run9


def test_run9_ledgers_through_the_wired_report_stay_indeterminate(tmp_path: Path) -> None:
    """run9 recorded no window ids and no per-run freeze; it must still report,
    still refuse to pass P5, and never be compared across a window boundary."""
    if not (RUN9 / "run-manifest.json").is_file():
        pytest.skip(f"{RUN9} not present on this host")
    run_dir = tmp_path / "run9"
    run_dir.mkdir()
    (run_dir / "run-manifest.json").write_text((RUN9 / "run-manifest.json").read_text())
    for product in ("kyc", "graphify", "codegraph"):
        (run_dir / f"ledger-{product}.jsonl").write_text(
            (RUN9 / f"ledger-{product}.jsonl").read_text())

    scored = cmd_report(run_dir)

    assert scored["protected"]["publishable"] is False
    p5 = scored["protected"]["metrics"]["ingest_wall_s"]
    assert p5["verdict"] == "INDETERMINATE"
    assert p5["verdict"] != "PASS"
    # the legacy ledgers fall back to their own run id, which is one window
    assert scored["windows"] == {"kyc": "run9", "graphify": "run9", "codegraph": "run9"}
    assert scored["verdicts"]["ingest_wall_s"]["vs"]["graphify"]["verdict"] != CROSS_WINDOW
    assert scored["verdicts"]["ingest_wall_s"]["vs"]["graphify"]["verdict"] != BELUM_TERUKUR