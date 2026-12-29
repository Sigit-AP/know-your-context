"""Integrity contract for benchmark evidence: real code identity, per-run freeze, window-scoped verdicts.

Five defects these tests pin down (docs/frameworks/LEDGER.md L-014/L-015;
docs/research/l1-throughput-calibration.md §1.3, §2.5; docs/research/l1-run9-verification.md §5;
docs/research/l1-run10-verification.md D5/D12):

1. ``executable_sha256`` hashed a 327-byte editable-install launcher, which is constant across
   every run and therefore pins nothing about the code that executes.
2. The freeze was written to the shared ``L1/wave6/`` directory, so each run overwrote the
   previous run's tree digest — run8's freeze is gone, replaced by run9's.
3. ``pairwise_verdict``'s tolerance is a within-window band; a between-window comparison moves
   4.4-4.6x further than that tolerance, so a cross-window verdict is decided by host state.
4. L-014: the per-run freeze pinned ``src/`` only (0 ``bench/`` entries), so run10's harness
   (``21798cbd…``, 71 772 B) is identified but unrecoverable — auditable, not re-executable.
   The instrument must be a *second, distinct* identity beside the product.
5. L-015: each product ingested a different subset of the 100-file L1 corpus (45 / 82 / 26)
   and the split was declared nowhere, so every cross-product number compares different inputs.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from bench.competitive.verifier import (
    INSTRUMENT_DIGEST_ALGORITHM,
    POINTER_FILENAME,
    CrossWindowComparison,
    IntegrityError,
    ValidationError,
    assert_per_run_freeze,
    assess_run_manifest,
    code_identity,
    code_identity_diff,
    instrument_identity,
    pairwise_verdict,
    read_run_freeze,
    validate_manifest,
    validate_run_coverage,
    write_run_freeze,
)

REPO = Path(__file__).resolve().parents[2]
RUNS = REPO / ".cache" / "competitive-acquisition" / "benchmarks" / "L1"


def _fake_repo(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Minimal editable-install layout: launcher shim + module tree under src/."""
    repo = tmp_path / "repo"
    pkg = repo / "src" / "know_your_context"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "store.py").write_text("SCHEMA = 8\n")
    (pkg / "service.py").write_text("def query(): ...\n")
    launcher = repo / ".venv" / "bin" / "know-your-context"
    launcher.parent.mkdir(parents=True)
    launcher.write_text("#!/usr/bin/env python\nfrom know_your_context.cli import main\n")
    return repo, pkg, launcher


def _fake_instrument(repo: Path) -> Path:
    """The measurement instrument: bench/competitive, exactly as the runner ships it."""
    bench = repo / "bench" / "competitive"
    (bench / "runners").mkdir(parents=True)
    (bench / "__init__.py").write_text("")
    (bench / "verifier.py").write_text("CODE_DIGEST_ALGORITHM = 'v1'\n")
    (bench / "run.py").write_text("def main(): ...\n")
    (bench / "runners" / "__init__.py").write_text("")
    (bench / "runners" / "l1_baseline.py").write_text("RUNNER_VERSION = 'v3'\n")
    return bench


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _coverage(corpus: int = 100) -> dict:
    """Per-product accepted-file declaration, shaped like the L1 run manifest's."""
    return {
        "schema": "competitive.product-coverage.v1",
        "corpus_files": corpus,
        "products": {
            "kyc": {"product": "kyc", "corpus_files": corpus, "accepted_files": 45,
                    "rejected_files": 55, "scanned_files": 100,
                    "reject_reason": "UNDECLARED by product: 55 failed, no per-file code emitted",
                    "source": "ingest.stdout:stats"},
            "graphify": {"product": "graphify", "corpus_files": corpus, "accepted_files": 82,
                         "rejected_files": 18, "scanned_files": corpus,
                         "reject_reason": "no supported extension or shebang",
                         "source": "ingest.stdout:not-classified"},
            "codegraph": {"product": "codegraph", "corpus_files": corpus, "accepted_files": 26,
                          "rejected_files": 74, "scanned_files": corpus,
                          "reject_reason": "UNDECLARED by product: 74 not indexed, no reason emitted",
                          "source": "ingest.stdout:indexed"},
        },
    }


# ------------------------------------------------------------------ 1. code identity


def test_code_digest_changes_when_module_source_changes(tmp_path: Path) -> None:
    """The recorded digest must track the module tree, not the launcher."""
    repo, pkg, launcher = _fake_repo(tmp_path)
    before = code_identity(pkg, launcher=launcher)
    (pkg / "store.py").write_text("SCHEMA = 9\n")
    after = code_identity(pkg, launcher=launcher)
    assert before["code_sha256"] != after["code_sha256"]

    diff = code_identity_diff(before, after)
    assert diff["comparable"] is True
    assert diff["same"] is False
    assert diff["changed"] == ["store.py"]


def test_launcher_digest_is_constant_which_is_why_it_pins_nothing(tmp_path: Path) -> None:
    """The launcher hash cannot move with the code, so it cannot be the code pin."""
    repo, pkg, launcher = _fake_repo(tmp_path)
    before = code_identity(pkg, launcher=launcher)
    (pkg / "store.py").write_text("SCHEMA = 9\n")
    (pkg / "service.py").write_text("def query(): return 1\n")
    after = code_identity(pkg, launcher=launcher)

    assert before["launcher"]["sha256"] == after["launcher"]["sha256"]
    assert before["code_sha256"] != after["code_sha256"]
    assert before["code_sha256"] != before["launcher"]["sha256"]


def test_identity_records_what_it_pins_and_what_it_cannot(tmp_path: Path) -> None:
    _, pkg, launcher = _fake_repo(tmp_path)
    identity = code_identity(pkg, launcher=launcher)
    assert identity["digest_algorithm"]
    assert identity["code_file_count"] == 3
    assert sorted(identity["code_files"]) == ["__init__.py", "service.py", "store.py"]
    assert identity["pins"] and identity["cannot_pin"]


def test_identity_diff_refuses_to_compare_across_digest_algorithms(tmp_path: Path) -> None:
    _, pkg, launcher = _fake_repo(tmp_path)
    before = code_identity(pkg, launcher=launcher)
    after = {**before, "digest_algorithm": "something-else-v9"}
    diff = code_identity_diff(before, after)
    assert diff["comparable"] is False
    assert diff["same"] is False


def test_real_kyc_launcher_is_not_the_code_that_executes() -> None:
    """Real evidence: the editable shim and the module tree are different identities."""
    launcher = REPO / ".venv" / "bin" / "know-your-context"
    module_root = REPO / "src" / "know_your_context"
    if not (launcher.is_file() and module_root.is_dir()):
        pytest.skip("editable install not present on this host")
    identity = code_identity(module_root, launcher=launcher)
    assert identity["code_file_count"] > 100
    assert identity["code_sha256"] != identity["launcher"]["sha256"]


# ------------------------------------------------- 1b. instrument identity (L-014)


def test_code_identity_now_moves_when_a_bench_module_changes(tmp_path: Path) -> None:
    """L-014 RED: before this change the identity was blind to ``bench/``.

    The product bytes do not change; the *instrument* does. The identity as a whole
    must still move, and the diff must name the file so an auditor can see which one.
    """
    repo, pkg, launcher = _fake_repo(tmp_path)
    bench = _fake_instrument(repo)

    before = code_identity(pkg, launcher=launcher, instrument_root=bench)
    (bench / "runners" / "l1_baseline.py").write_text("RUNNER_VERSION = 'v4'\n")
    after = code_identity(pkg, launcher=launcher, instrument_root=bench)

    # the product is untouched...
    assert before["code_sha256"] == after["code_sha256"]
    # ...but the instrument moved, and so did the identity a result rests on
    assert before["instrument"]["instrument_sha256"] != after["instrument"]["instrument_sha256"]
    assert before["result_sha256"] != after["result_sha256"]

    diff = code_identity_diff(before, after)
    assert diff["comparable"] is True
    assert diff["same"] is False
    assert diff["changed"] == []
    assert diff["instrument_changed"] == ["runners/l1_baseline.py"]


def test_instrument_identity_covers_every_bench_module_and_names_the_entry_points(
        tmp_path: Path) -> None:
    """The instrument is the tree that ran plus the entry points that were executed."""
    repo, _, _ = _fake_repo(tmp_path)
    bench = _fake_instrument(repo)
    instrument = instrument_identity(bench)

    assert instrument["kind"] == "bench-instrument-tree"
    assert instrument["digest_algorithm"] == INSTRUMENT_DIGEST_ALGORITHM
    assert sorted(instrument["instrument_files"]) == [
        "__init__.py", "run.py", "runners/__init__.py", "runners/l1_baseline.py", "verifier.py"]
    assert instrument["instrument_file_count"] == 5
    assert instrument["instrument_bytes"] > 0
    # the declared entry points are hashed separately and are a subset of the tree
    assert set(instrument["entry_points"]) <= set(instrument["instrument_files"])
    assert "runners/l1_baseline.py" in instrument["entry_points"]
    assert instrument["entry_points"]["runners/l1_baseline.py"] == \
        instrument["instrument_files"]["runners/l1_baseline.py"]
    assert instrument["pins"] and instrument["cannot_pin"]


def test_instrument_identity_refuses_a_missing_declared_entry_point(tmp_path: Path) -> None:
    """A declared entry point that is not in the tree means the freeze pins the wrong harness."""
    repo, _, _ = _fake_repo(tmp_path)
    bench = _fake_instrument(repo)
    with pytest.raises(IntegrityError, match="entry point"):
        instrument_identity(bench, entry_points=("runners/l1_baseline.py", "runners/ghost.py"))


def test_editing_the_harness_self_tests_does_not_move_the_instrument(tmp_path: Path) -> None:
    """The instrument is what measures; its own tests never run inside a measured window."""
    repo, _, _ = _fake_repo(tmp_path)
    bench = _fake_instrument(repo)
    (bench / "test_wave0_verifier.py").write_text("def test_x(): ...\n")
    before = instrument_identity(bench)
    assert "test_wave0_verifier.py" not in before["instrument_files"]

    (bench / "test_wave0_verifier.py").write_text("def test_x(): assert 1\n")
    after = instrument_identity(bench)
    assert before["instrument_sha256"] == after["instrument_sha256"]

    (bench / "verifier.py").write_text("CODE_DIGEST_ALGORITHM = 'v2'\n")
    assert instrument_identity(bench)["instrument_sha256"] != before["instrument_sha256"]


def test_real_instrument_identity_covers_the_l1_runner() -> None:
    """Real evidence: the shipped instrument is ~30 modules and includes the L1 runner."""
    bench = REPO / "bench" / "competitive"
    instrument = instrument_identity(bench)
    assert instrument["instrument_file_count"] >= 20
    assert "runners/l1_baseline.py" in instrument["instrument_files"]
    assert "verifier.py" in instrument["instrument_files"]
    # run10's harness was 71 772 B and is gone; the archive cost is the tree it lived in
    assert instrument["instrument_bytes"] > 300_000


# ------------------------------------------------------------------ 2. per-run freeze


def test_two_run_freezes_land_on_distinct_paths_and_neither_is_overwritten(tmp_path: Path) -> None:
    """Two cmd_run invocations must not share a mutable freeze target."""
    repo, pkg, launcher = _fake_repo(tmp_path)
    bench_root = tmp_path / "bench"
    shared = bench_root / "wave6"

    first = write_run_freeze(bench_root / "run-a", run_id="run-a", module_root=pkg,
                             launcher=launcher, shared_root=shared)
    second = write_run_freeze(bench_root / "run-b", run_id="run-b", module_root=pkg,
                              launcher=launcher, shared_root=shared)

    assert first["freeze_path"] != second["freeze_path"]
    assert Path(first["freeze_path"]).is_file()
    assert Path(second["freeze_path"]).is_file()
    assert Path(first["freeze_path"]).parent.parent == (bench_root / "run-a").resolve()
    assert Path(second["freeze_path"]).parent.parent == (bench_root / "run-b").resolve()

    kept = json.loads(Path(first["freeze_path"]).read_text())
    assert kept["run_id"] == "run-a"
    assert kept["code_sha256"] == first["code_sha256"]


def test_shared_root_only_carries_a_pointer_not_the_freeze(tmp_path: Path) -> None:
    repo, pkg, launcher = _fake_repo(tmp_path)
    bench_root = tmp_path / "bench"
    shared = bench_root / "wave6"

    write_run_freeze(bench_root / "run-a", run_id="run-a", module_root=pkg,
                     launcher=launcher, shared_root=shared)
    second = write_run_freeze(bench_root / "run-b", run_id="run-b", module_root=pkg,
                              launcher=launcher, shared_root=shared)

    pointer = json.loads((shared / POINTER_FILENAME).read_text())
    assert pointer["run_id"] == "run-b"
    assert pointer["freeze_path"] == second["freeze_path"]
    assert not list(shared.glob("run-freeze.json"))


def test_reading_a_run_freeze_refuses_a_shared_or_unnamed_target(tmp_path: Path) -> None:
    run_dir = tmp_path / "L1" / "run8"
    run_dir.mkdir(parents=True)
    with pytest.raises(IntegrityError, match="no run freeze"):
        read_run_freeze(run_dir)

    shared_shape = {"tree_digest": "a" * 64, "frozen_at_utc": "2026-11-26T06:42:26Z",
                    "hashed_file_count": 21858}
    (run_dir / "wave6").mkdir()
    (run_dir / "wave6" / "run-freeze.json").write_text(json.dumps(shared_shape))
    with pytest.raises(IntegrityError, match="run_id"):
        read_run_freeze(run_dir)


def test_run_freeze_pointing_at_the_shared_path_is_rejected(tmp_path: Path) -> None:
    repo, pkg, launcher = _fake_repo(tmp_path)
    bench_root = tmp_path / "bench"
    freeze = write_run_freeze(bench_root / "run-a", run_id="run-a", module_root=pkg,
                              launcher=launcher)
    freeze["freeze_path"] = str(bench_root / "wave6" / "run-freeze.json")
    with pytest.raises(IntegrityError, match="per-run"):
        assert_per_run_freeze(freeze, bench_root / "run-a")


# --------------------------------- 2b. freeze the instrument, not only the product (L-014)


def test_freeze_records_two_distinct_identities_and_says_which_claim_each_supports(
        tmp_path: Path) -> None:
    repo, pkg, launcher = _fake_repo(tmp_path)
    bench = _fake_instrument(repo)
    freeze = write_run_freeze(tmp_path / "bench" / "run-a", run_id="run-a", module_root=pkg,
                              launcher=launcher, instrument_root=bench)

    identities = freeze["identities"]
    assert identities["product"]["kind"] == "product"
    assert identities["product"]["sha256"] == freeze["code_sha256"]
    assert identities["instrument"]["kind"] == "instrument"
    assert identities["instrument"]["sha256"] == freeze["instrument_identity"]["instrument_sha256"]
    assert identities["product"]["sha256"] != identities["instrument"]["sha256"]
    # the manifest states which identity a "same result" claim rests on: both, named
    assert "product" in identities["same_result_rests_on"]
    assert "instrument" in identities["same_result_rests_on"]
    assert freeze["identities"]["result_sha256"] == freeze["code_identity"]["result_sha256"]
    # a product-identical rerun under a different instrument is a different experiment
    assert "different experiment" in freeze["identities"]["claim"]


def test_freeze_archives_the_executed_instrument_so_the_run_is_re_executable(
        tmp_path: Path) -> None:
    """run10 kept the harness sha but not the bytes; a copied tree turns audit into rerun."""
    repo, pkg, launcher = _fake_repo(tmp_path)
    bench = _fake_instrument(repo)
    run_dir = tmp_path / "bench" / "run-a"
    freeze = write_run_freeze(run_dir, run_id="run-a", module_root=pkg,
                              launcher=launcher, instrument_root=bench)

    archive = freeze["instrument_archive"]
    assert archive["files"] == 5
    assert archive["bytes"] > 0
    copied = Path(archive["path"]) / "runners" / "l1_baseline.py"
    assert copied.is_file()
    assert copied.read_bytes() == (bench / "runners" / "l1_baseline.py").read_bytes()
    # the archived bytes reproduce the recorded digest: this is what re-executable means
    assert _sha256(copied) == freeze["instrument_identity"]["instrument_files"][
        "runners/l1_baseline.py"]
    # and the archive lives with the run, not in a shared folder
    assert Path(archive["path"]).resolve().is_relative_to(run_dir.resolve())
    assert (Path(archive["path"]).parent / "instrument-file-manifest.txt").is_file()


def test_freeze_without_an_instrument_root_states_the_gap_rather_than_omitting_it(
        tmp_path: Path) -> None:
    """Old call sites must not silently produce a manifest that looks fully pinned."""
    repo, pkg, launcher = _fake_repo(tmp_path)
    freeze = write_run_freeze(tmp_path / "bench" / "run-a", run_id="run-a",
                              module_root=pkg, launcher=launcher)
    assert "instrument_identity" not in freeze
    assert freeze["identities"]["instrument"] is None
    assert "instrument" in freeze["identities"]["same_result_rests_on"] or \
        "not recorded" in freeze["identities"]["claim"]


# ------------------------------------------------------------------ 3. window-scoped verdicts


def test_cross_window_pairwise_comparison_is_refused() -> None:
    """run8 and run9 are different host windows; the tolerance cannot span them."""
    with pytest.raises(CrossWindowComparison, match="cross-window"):
        pairwise_verdict("query_all_p50_ms", 582.8, 1021.3,
                         window_a="run8@2026-11-25T22:04Z",
                         window_b="run9@2026-11-26T06:42Z")


def test_unknown_window_is_refused_rather_than_assumed() -> None:
    with pytest.raises(CrossWindowComparison, match="window"):
        pairwise_verdict("ingest_wall_s", 2.885, 2.90, window_a="run8@22:04Z", window_b=None)


def test_same_window_pairwise_still_compares() -> None:
    window = "run9@2026-11-26T06:42Z"
    assert pairwise_verdict("ingest_wall_s", 2.885, 2.90, window_a=window, window_b=window) == "SETARA"
    assert pairwise_verdict("ingest_wall_s", 2.885, 4.631, window_a=window, window_b=window) == "MENANG"
    assert pairwise_verdict("w1_hit_rate", 1.0, 5 / 6, window_a=window, window_b=window) == "MENANG"


def test_tolerances_match_the_runner_registry() -> None:
    """Two copies of the tolerance table must not drift (repo invariant 2, schema parity)."""
    from bench.competitive.runners.l1_baseline import METRICS
    from bench.competitive.verifier import PAIRWISE_TOLERANCE

    # Compare only the terms the verdict math uses; the runner also carries
    # normalization/gate metadata that is not a tolerance.
    ours = {m: (spec["direction"], spec["floor"]) for m, spec in PAIRWISE_TOLERANCE.items()}
    theirs = {m: (spec["direction"], spec["floor"]) for m, spec in METRICS.items()}
    assert ours == theirs


# ------------------------------------------------------------------ 4. manifest compatibility


def _wave0_manifest() -> dict:
    identity = {
        "head": "a" * 40, "corpus_sha256": "b" * 64, "harness_sha256": "c" * 64,
        "hardware": "Linux test-host", "command": ["pytest"], "exit_code": 0,
        "started_at": "2026-11-22T00:00:00Z", "ended_at": "2026-11-22T00:00:01Z",
    }
    cells = [
        {"run_id": "r", "level": lvl, "product": prod, "status": "OK", "identity": dict(identity),
         "raw_output": "raw/x", "raw_sha256": "d" * 64,
         "metrics": {"query_count": 1, "error_count": 0}}
        for lvl in ("L1", "L2", "L3", "L4", "L5", "L6")
        for prod in ("kyc", "graphify", "codegraph")
    ]
    return {"schema": "wave0-competitive-manifest.v1", "run_id": "r", "status": "COMPLETE",
            "identity": identity, "cells": cells,
            "ledgers": {"graphify": "g.jsonl", "codegraph": "c.jsonl"}}


def test_legacy_wave0_manifest_without_code_identity_still_validates() -> None:
    assert validate_manifest(_wave0_manifest()) == []


def test_wave0_manifest_accepts_and_checks_a_code_identity_block() -> None:
    data = _wave0_manifest()
    code = {"code_sha256": "e" * 64, "digest_algorithm": "module-source-path-sha256-v1",
            "module_root": "/repo/src/know_your_context", "code_file_count": 162}
    data["identity"]["code_identity"] = code
    for cell in data["cells"]:
        cell["identity"]["code_identity"] = dict(code)
    assert validate_manifest(data) == []

    data["identity"]["code_identity"]["code_sha256"] = "not-a-digest"
    with pytest.raises(ValidationError, match="code_identity.code_sha256"):
        validate_manifest(data)


def test_schema_keeps_the_new_blocks_optional() -> None:
    """A schema change that made either block required would invalidate every run7-9 manifest."""
    schema = json.loads((REPO / "bench/competitive/wave0-manifest.schema.json").read_text())
    assert "code_identity" not in schema["$defs"]["identity"]["required"]
    assert "freeze" not in schema["required"]
    assert "code_identity" in schema["$defs"]["identity"]["properties"]
    assert "freeze" in schema["properties"]


@pytest.mark.parametrize("run_id", ("run7", "run8", "run9", "run10"))
def test_legacy_run_manifests_load_but_are_classified_unpinned(run_id: str) -> None:
    """Existing manifests must stay readable; the finding is 'unpinned', not a parse break."""
    path = RUNS / run_id / "run-manifest.json"
    if not path.is_file():
        pytest.skip(f"{path} not present on this host")
    manifest = json.loads(path.read_text())
    report = assess_run_manifest(manifest, run_dir=path.parent)

    assert report["claimable"] is False
    codes = {finding["code"] for finding in report["findings"]}
    # L-014/L-015: every run up to and including run10 predates both declarations
    assert "UNPINNED_INSTRUMENT" in codes
    assert "COVERAGE_UNDECLARED" in codes
    if run_id == "run10":
        # the run where the defects were found: product pinned, per-run freeze written,
        # instrument and coverage still missing
        assert "UNPINNED_EXECUTABLE" not in codes
        assert "FREEZE_NOT_RECORDED" not in codes
        assert report["code_sha256"] == "bb088d1a6f18fa2acce20296f1cdb2f3584dc21c85f106d48585bdf611f9caa9"
    else:
        assert "UNPINNED_EXECUTABLE" in codes
        assert "FREEZE_NOT_RECORDED" in codes
    assert report["recorded_executable_sha256"] == \
        manifest["products"]["kyc"]["executable_sha256"]


def test_manifest_with_real_code_pin_and_per_run_freeze_is_claimable(tmp_path: Path) -> None:
    repo, pkg, launcher = _fake_repo(tmp_path)
    bench_root = tmp_path / "bench"
    bench = _fake_instrument(repo)
    freeze = write_run_freeze(bench_root / "run-a", run_id="run-a", module_root=pkg,
                              launcher=launcher, instrument_root=bench)
    manifest = {
        "run_id": "run-a",
        "products": {"kyc": {"executable_sha256": freeze["code_identity"]["launcher"]["sha256"],
                             "code_identity": freeze["code_identity"]}},
        "freeze": {"run_id": "run-a", "path": freeze["freeze_path"],
                   "code_sha256": freeze["code_sha256"]},
        "instrument_identity": freeze["instrument_identity"],
        "coverage": _coverage(),
    }
    report = assess_run_manifest(manifest, run_dir=bench_root / "run-a")
    assert report["claimable"] is True, report["findings"]
    assert report["findings"] == []
    assert report["instrument_sha256"] == freeze["instrument_identity"]["instrument_sha256"]
    assert report["coverage"]["products"]["codegraph"]["accepted_files"] == 26


def test_manifest_without_an_instrument_identity_is_classified_unpinned_instrument(
        tmp_path: Path) -> None:
    """L-014: the product is pinned and the freeze is per-run, yet the run cannot be re-executed."""
    repo, pkg, launcher = _fake_repo(tmp_path)
    bench_root = tmp_path / "bench"
    freeze = write_run_freeze(bench_root / "run-a", run_id="run-a", module_root=pkg,
                              launcher=launcher)  # no instrument_root: the run10 shape
    manifest = {
        "run_id": "run-a",
        "products": {"kyc": {"code_identity": freeze["code_identity"]}},
        "freeze": {"run_id": "run-a", "path": freeze["freeze_path"],
                   "code_sha256": freeze["code_sha256"]},
        "coverage": _coverage(),
    }
    report = assess_run_manifest(manifest, run_dir=bench_root / "run-a")

    assert report["claimable"] is False
    codes = {f["code"] for f in report["findings"]}
    assert codes == {"UNPINNED_INSTRUMENT"}
    detail = next(f["detail"] for f in report["findings"] if f["code"] == "UNPINNED_INSTRUMENT")
    assert "re-executable" in detail


def test_manifest_without_per_product_coverage_fails_validation(tmp_path: Path) -> None:
    """L-015: no coverage, no comparison — the split is part of the metric's meaning."""
    repo, pkg, launcher = _fake_repo(tmp_path)
    bench = _fake_instrument(repo)
    bench_root = tmp_path / "bench"
    freeze = write_run_freeze(bench_root / "run-a", run_id="run-a", module_root=pkg,
                              launcher=launcher, instrument_root=bench)
    manifest = {
        "run_id": "run-a",
        "products": {"kyc": {"code_identity": freeze["code_identity"]}},
        "freeze": {"run_id": "run-a", "path": freeze["freeze_path"],
                   "code_sha256": freeze["code_sha256"]},
        "instrument_identity": freeze["instrument_identity"],
    }

    with pytest.raises(ValidationError, match="coverage"):
        validate_run_coverage(manifest)
    report = assess_run_manifest(manifest, run_dir=bench_root / "run-a")
    assert "COVERAGE_UNDECLARED" in {f["code"] for f in report["findings"]}

    manifest["coverage"] = _coverage()
    assert validate_run_coverage(manifest) == []
    assert assess_run_manifest(manifest, run_dir=bench_root / "run-a")["claimable"] is True


def test_coverage_validation_rejects_a_partial_or_inconsistent_declaration() -> None:
    """A product with no accepted count, or accepted > corpus, is not a declaration."""
    partial = _coverage()
    del partial["products"]["codegraph"]
    with pytest.raises(ValidationError, match="codegraph"):
        validate_run_coverage({"coverage": partial})

    over = _coverage()
    over["products"]["kyc"]["accepted_files"] = 101
    with pytest.raises(ValidationError, match="accepted"):
        validate_run_coverage({"coverage": over})

    undeclared_reason = _coverage()
    undeclared_reason["products"]["graphify"]["reject_reason"] = ""
    with pytest.raises(ValidationError, match="reject_reason"):
        validate_run_coverage({"coverage": undeclared_reason})


def test_legacy_run_manifest_without_instrument_or_coverage_still_loads() -> None:
    """run7-run10 predate both fields: reading them must not raise (additive only)."""
    manifest = {
        "run_id": "run10",
        "products": {"kyc": {"executable_sha256": "a" * 64}},
        "ctx": {"harness_sha256": "b" * 64},
    }
    report = assess_run_manifest(manifest)
    codes = {f["code"] for f in report["findings"]}
    assert {"UNPINNED_EXECUTABLE", "FREEZE_NOT_RECORDED",
            "UNPINNED_INSTRUMENT", "COVERAGE_UNDECLARED"} <= codes
    assert report["instrument_sha256"] is None


def test_schema_keeps_the_instrument_and_coverage_blocks_optional() -> None:
    """A required field would invalidate every run7-10 manifest — the evidence of the defect."""
    schema = json.loads((REPO / "bench/competitive/wave0-manifest.schema.json").read_text())
    assert "instrument_identity" not in schema["$defs"]["identity"]["required"]
    assert "instrument_identity" in schema["$defs"]["identity"]["properties"]
    assert "instrument_identity" not in schema["required"]
    assert "instrument_identity" in schema["properties"]
    assert "coverage" not in schema["required"]
    assert "coverage" in schema["properties"]


def test_freeze_referenced_from_the_shared_path_is_not_claimable(tmp_path: Path) -> None:
    repo, pkg, launcher = _fake_repo(tmp_path)
    bench_root = tmp_path / "bench"
    freeze = write_run_freeze(bench_root / "run-a", run_id="run-a", module_root=pkg,
                              launcher=launcher)
    manifest = {
        "run_id": "run-a",
        "products": {"kyc": {"code_identity": freeze["code_identity"]}},
        "freeze": {"run_id": "run-a", "path": str(bench_root / "wave6" / "run-freeze.json"),
                   "code_sha256": freeze["code_sha256"]},
    }
    report = assess_run_manifest(manifest, run_dir=bench_root / "run-a")
    assert report["claimable"] is False
    assert {f["code"] for f in report["findings"]} == {
        "FREEZE_NOT_PER_RUN", "COVERAGE_UNDECLARED", "UNPINNED_INSTRUMENT"}