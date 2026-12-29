"""Independent L4 blocker probes; never run benchmark workloads.

Temporary files are verifier controls only, never corpus capacity evidence.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from bench.competitive.corpus.allocate_global import (
    AllocationError,
    materialize_global_allocation,
    plan_global_allocation,
)
from bench.competitive.corpus.verify_acquisition import verify_acquisition
from bench.competitive.loop.wave_runner import AdmissionError, WaveRunner

ROOT = Path(__file__).parents[2]


def _inventory(tmp_path: Path, document: dict[str, Any]) -> Path:
    path = tmp_path / "inventory.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def _assert_publication_and_wave_disabled(tmp_path: Path, report: dict[str, Any]) -> None:
    destination = tmp_path / "admitted"
    destination.mkdir()
    sentinel = destination / "SENTINEL"
    sentinel.write_bytes(b"retain accepted generation\n")
    before = {p.name: p.read_bytes() for p in destination.iterdir()}
    with pytest.raises(AllocationError, match="non-admitted"):
        materialize_global_allocation(report, destination)
    assert {p.name: p.read_bytes() for p in destination.iterdir()} == before
    # No adapters are installed: admission must reject before product discovery,
    # adapter invocation, or ledger-directory creation.
    runner = WaveRunner(tmp_path / "wave", {}, {"admitted": False, "benchmark_authorized": False})
    with pytest.raises(AdmissionError, match="corpus is not admitted"):
        runner.run_level("L4")
    assert not (tmp_path / "wave").exists()


def test_missing_requirements_blocks_and_preserves_sentinel(tmp_path: Path) -> None:
    path = _inventory(tmp_path, {"sources": [], "requirements": {}})
    with pytest.raises(AllocationError, match="requirements missing"):
        plan_global_allocation(path)
    _assert_publication_and_wave_disabled(tmp_path, {"status": "BLOCKED"})


@pytest.mark.parametrize("field", ["source_id", "path", "commit"])
def test_missing_source_provenance_blocks_and_preserves_sentinel(tmp_path: Path, field: str) -> None:
    source = {"source_id": "control", "path": "/not-accessed", "commit": "a" * 40}
    source.pop(field)
    requirements = {level: {"file_count": 1, "loc": 1, "bytes": 1} for level in ("L1", "L2", "L3", "L4")}
    path = _inventory(tmp_path, {"sources": [source], "requirements": requirements})
    with pytest.raises(AllocationError, match="source_id, path, and commit"):
        plan_global_allocation(path)
    _assert_publication_and_wave_disabled(tmp_path, {"status": "BLOCKED"})


def test_missing_ancestors_independently_blocks_admission_and_publication(tmp_path: Path) -> None:
    stage = tmp_path / "control"
    (stage / "files").mkdir(parents=True)
    data = b"control only\n"
    (stage / "files/one.txt").write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    totals = {"file_count": 1, "loc": 1, "bytes": len(data)}
    manifest = {
        "entries": [{"corpus_path": "one.txt", "sha256": sha, "bytes": len(data), "loc": 1}],
        "minimums": totals,
        "totals": totals,
        "corpus_sha256": hashlib.sha256(b"one.txt\0" + sha.encode() + b"\n").hexdigest(),
        "license_review": {"decision": "pass", "reviewer": "temporary control"},
        "admission_signature": "temporary control only",
        "ancestor_manifests": {"L1": "a" * 64, "L2": "b" * 64, "L3": "c" * 64},
    }
    path = stage / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    assert verify_acquisition(stage)["status"] == "ADMITTED"
    manifest.pop("ancestor_manifests")
    path.write_text(json.dumps(manifest), encoding="utf-8")
    report = verify_acquisition(stage)
    assert report["status"] == "STAGED_NOT_ADMITTED"
    assert report["errors"] == ["missing ancestor_manifests"]
    assert report["blocked_gates"] == ["ancestor_manifests"]
    _assert_publication_and_wave_disabled(tmp_path, report)


def test_missing_unique_capacity_blocks_and_preserves_sentinel(tmp_path: Path) -> None:
    requirements = {level: {"file_count": 1, "loc": 1, "bytes": 1} for level in ("L1", "L2", "L3", "L4")}
    path = _inventory(tmp_path, {"sources": [], "requirements": requirements})
    report = plan_global_allocation(path)
    assert report["status"] == "BLOCKED"
    assert set(report["levels"]) == {"L4"}
    assert report["levels"]["L4"]["status"] == "INSUFFICIENT_UNIQUE_CAPACITY"
    assert report["levels"]["L4"]["deficits"] == {"file_count": 1, "loc": 1, "bytes": 1}
    _assert_publication_and_wave_disabled(tmp_path, report)


def test_actual_execution_artifacts_remain_blocked_without_publication() -> None:
    run = ROOT / ".cache/competitive-acquisition/20261123-l4-first"
    first = (run / "pass-1.json").read_bytes()
    assert first == (run / "pass-2.json").read_bytes()
    report = json.loads(first)
    assert report["status"] == "BLOCKED"
    assert report["benchmark_authorized"] is False
    assert report["native_planning_error"] == "requirements missing for L4"
    assert report["publication"] == "REFUSED"
    assert report["sentinel_before"] == report["sentinel_after"]
    assert set(report["sentinel_after"]) == {"SENTINEL"}
    assert report["global_capacity_deficits"]["file_count"] == 4753
    assert len(report["missing_requirements"]) == 29  # L4 + four fields for seven sources.


def test_blocker_review_preserves_sentinel_and_exact_next_action() -> None:
    review = (ROOT / "docs/research/l4-first-blocker-review.md").read_text(encoding="utf-8")
    assert "BELUM TERUKUR" in review
    assert "next_action: recover:l4-first-blockers" in review
    assert "`wave_runner` remains disabled" in review
