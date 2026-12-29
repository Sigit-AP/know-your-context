"""Independent current admission diagnostics.

These checks intentionally do not import the admission implementation's private
status decisions.  They inspect the current artifacts and recompute the facts
that determine whether a benchmark may start.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest
from bench.competitive.corpus.allocate_admitted import AllocationError, allocate_admitted
from bench.competitive.loop.wave_runner import AdmissionError, WaveRunner

ROOT = Path(__file__).parents[2]
INVENTORY = ROOT / ".cache/competitive-acquisition/20261122-admission/inventory.json"
L4 = ROOT / ".cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json"
L4_STAGED = ROOT / ".cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json"


def _tree_sha256(repo: Path, commit: str) -> str:
    names = subprocess.check_output(
        ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", commit], text=True
    ).splitlines()
    digest = hashlib.sha256()
    for name in sorted(names):
        data = subprocess.check_output(["git", "-C", str(repo), "show", f"{commit}:{name}"])
        digest.update(name.encode())
        digest.update(b"\0")
        digest.update(hashlib.sha256(data).digest())
    return digest.hexdigest()


def _current_source_facts() -> tuple[list[dict], int]:
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    empty: list[dict] = []
    hashes: set[str] = set()
    for source in inventory["sources"]:
        repo = Path(source["path"])
        commit = source["commit"]
        assert subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
        ).strip() == commit
        assert not subprocess.check_output(
            ["git", "-C", str(repo), "status", "--porcelain"], text=True
        ).strip()
        for name in subprocess.check_output(
            ["git", "-C", str(repo), "ls-tree", "-r", "--name-only", commit], text=True
        ).splitlines():
            data = subprocess.check_output(["git", "-C", str(repo), "show", f"{commit}:{name}"])
            if not data:
                empty.append({"source_id": source["source_id"], "path": name})
            else:
                hashes.add(hashlib.sha256(data).hexdigest())
    return empty, len(hashes)


def test_current_pinned_sources_have_a_tree_mismatch_or_empty_file_blocker() -> None:
    """A current source-tree defect cannot silently become an admission."""
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    empty, _ = _current_source_facts()
    assert empty, "the current admission must retain an independently observed blocker"
    assert any(item["path"] == "tests/__init__.py" for item in empty)

    # A changed expected tree identity is a hard admission failure, not a
    # warning.  This uses a temporary inventory copy and leaves the source tree
    # and the real destination untouched.
    source = inventory["sources"][0]
    source["tree_sha256"] = "0" * 64
    tampered = ROOT / ".cache" / "competitive-admission-diagnostic-tampered.json"
    tampered.write_text(json.dumps(inventory), encoding="utf-8")
    try:
        with pytest.raises(AllocationError, match="tree hash mismatch"):
            allocate_admitted(tampered, tampered.with_suffix(".out"))
    finally:
        tampered.unlink(missing_ok=True)


def test_empty_files_are_rejected_but_recorded_in_current_admission_run() -> None:
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    empty, _ = _current_source_facts()
    run_log = (ROOT / ".cache/competitive-acquisition/20261122-admission/run.log").read_text()
    assert empty
    assert "empty file" in run_log
    assert not (ROOT / ".cache/competitive-acquisition/20261122-admission/admitted/manifest.json").exists()
    assert inventory["sources"]


def test_global_unique_pool_is_short_of_l1_to_l4_file_minimum() -> None:
    _, unique_files = _current_source_facts()
    required = sum((100, 1000, 5000, 5137))
    assert unique_files < required


def test_current_l4_remains_staged_not_admitted_and_records_shortfall() -> None:
    manifest = json.loads(L4.read_text(encoding="utf-8"))
    staged = json.loads(L4_STAGED.read_text(encoding="utf-8"))
    assert manifest["status"] == "STAGED_NOT_ADMITTED"
    assert manifest["benchmark_authorized"] is False
    assert manifest["admission_signature"] is None
    assert manifest["ancestor_manifests"] is None
    assert manifest["blocked_gates"]
    assert staged["shortfall"] == {"file_count": 0, "loc": 0, "bytes": 0}


def test_missing_ancestors_or_signature_prevent_runner_start(monkeypatch, tmp_path: Path) -> None:
    admission = {
        "status": "STAGED_NOT_ADMITTED",
        "admitted": False,
        "corpus_sha256": json.loads(L4.read_text())["corpus_sha256"],
        "manifest_sha256": "0" * 64,
        "ancestor_manifests": None,
        "admission_signature": None,
    }
    called = False

    def no_run(*args, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("benchmark adapter must not start")

    runner = WaveRunner(tmp_path, {}, admission)
    monkeypatch.setattr(runner, "_check_products", no_run)
    with pytest.raises(AdmissionError):
        runner.run_level("L4")
    assert called is False
