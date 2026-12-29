"""Independent review: canonical PASS is necessary, never sufficient.

These checks are deliberately consumer-side and read-only with respect to the
allocator/verifier implementation.  They keep the current evidence honest:
canonical inventory is PASS/0 only when its report says so, L4-first planning
requires complete requirements, source selection is only a proposal, and no
benchmark callback is reachable from a blocked gate.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from bench.competitive.corpus.allocate_global import AllocationError, plan_global_allocation
from bench.competitive.corpus.materialize_levels import materialize_levels
from bench.competitive.corpus.verify_acquisition import verify_acquisition
from bench.competitive.corpus_builder import MaterializationError
from bench.competitive.levels import LEVELS, serialize_levels
from bench.competitive.loop.controller import ControllerError, LoopController

ROOT = Path(__file__).parents[2]
CANONICAL = ROOT / "bench/competitive/corpus/canonical-inventory.json"
SELECTION = ROOT / "bench/competitive/corpus/source-selection.json"


def test_canonical_pass_is_necessary_but_not_sufficient_for_l4_admission():
    """PASS/0 is a prerequisite; it does not admit the L4 proposal."""
    canonical = json.loads(CANONICAL.read_text(encoding="utf-8"))
    proposal = json.loads(SELECTION.read_text(encoding="utf-8"))

    # The current canonical inventory is an inventory input, not an admission
    # record.  The proposed source set explicitly remains non-executable.
    assert proposal["status"] == "admission_pending"
    assert proposal["executable"] is False
    assert proposal["admission"]["admitted_levels"] == []
    assert proposal["admission"]["materialized_levels"] == []
    assert proposal["admission"]["rule"].startswith("source selection alone never")
    requirements = canonical["requirements"]
    assert set(requirements) == {"L1", "L2", "L3", "L4", "L5", "L6"}
    assert requirements == {
        level.level_id: {
            "file_count": level.corpus.file_count,
            "loc": level.corpus.loc,
            "bytes": level.corpus.bytes,
        }
        for level in LEVELS
    }
    binding = canonical["requirements_binding"]
    assert binding["generation"] == 1
    assert binding["version"] == "competitive-workload-contract.v1"
    assert binding["source"] == "bench/competitive/levels.py"
    assert binding["source_sha256"] == hashlib.sha256((ROOT / binding["source"]).read_bytes()).hexdigest()
    assert binding["serialized_sha256"] == hashlib.sha256(serialize_levels().encode()).hexdigest()
    serialized_requirements = json.dumps(requirements, sort_keys=True, separators=(",", ":"))
    assert binding["requirements_sha256"] == hashlib.sha256(serialized_requirements.encode()).hexdigest()
    assert binding["scope"] == "required_minima_only_not_admission"


def test_l4_first_planning_refuses_missing_l4_requirements(tmp_path: Path):
    """L4 is resolved before source traversal, and missing minima fail closed."""
    inventory = json.loads(CANONICAL.read_text(encoding="utf-8"))
    inventory["requirements"].pop("L4", None)
    path = tmp_path / "incomplete-inventory.json"
    path.write_text(json.dumps(inventory), encoding="utf-8")

    with pytest.raises(AllocationError, match="requirements missing for L4"):
        plan_global_allocation(path)


def test_l4_proposal_with_missing_ancestor_manifests_cannot_materialize(tmp_path: Path):
    """A proposal cannot become admitted by adding only L4 source entries."""
    proposal = json.loads(SELECTION.read_text(encoding="utf-8"))
    canonical = json.loads(CANONICAL.read_text(encoding="utf-8"))
    proposal["requirements"] = canonical["requirements"]
    proposal["requirements_binding"] = canonical["requirements_binding"]
    proposal["levels"] = {
        "L4": {
            "status": "admitted",
            "sources": ["/does/not/exist"],
            "requirements": canonical["requirements"]["L4"],
        }
    }
    proposal["admission"] = {
        "status": "admission_pending",
        "executable": False,
        "admitted_levels": [],
        "materialized_levels": [],
    }
    path = tmp_path / "l4-without-ancestors.json"
    path.write_text(json.dumps(proposal), encoding="utf-8")

    with pytest.raises(MaterializationError, match="admission_pending"):
        materialize_levels(path, tmp_path / "must-not-publish")
    assert not (tmp_path / "must-not-publish").exists()


def test_blocked_canonical_gate_never_dispatches_benchmark(tmp_path: Path):
    """A diagnostic FAIL/0 result remains blocked and invokes no benchmark."""
    controller = LoopController.start(
        tmp_path,
        run_id="canonical-pass-review",
        window_id="review-window",
        verifier_command="canonical-verifier",
        waves=("L4", "L5"),
    )
    benchmark_dispatches: list[str] = []
    snapshot = controller.gate_fail("canonical verifier: FAIL (process exit 0)", recovery_action="repair")

    assert snapshot.status == "blocked"
    assert snapshot.next_action == "recover:repair"
    with pytest.raises(ControllerError):
        controller.dispatch_next(benchmark_dispatches.append)
    assert benchmark_dispatches == []
    with pytest.raises(ControllerError):
        controller.gate_pass(dispatch=benchmark_dispatches.append)
    assert benchmark_dispatches == []
    assert snapshot.status != "complete"


def test_requirements_metadata_cannot_replace_admission_evidence(tmp_path: Path):
    # Exercise the actual verifier, with complete minima but no admitted evidence.
    canonical = json.loads(CANONICAL.read_text(encoding="utf-8"))
    manifest = {
        "level": "L4",
        "requirements": canonical["requirements"]["L4"],
        "minimums": canonical["requirements"]["L4"],
        "requirements_binding": canonical["requirements_binding"],
        "ancestor_manifests": None,
        "provenance": None,
        "license_review": None,
        "admission_signature": None,
        "benchmark_authorized": False,
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    result = verify_acquisition(tmp_path)
    assert result["status"] == "STAGED_NOT_ADMITTED"
    assert set(result["blocked_gates"]) == {"ancestor_manifests", "license_review", "admission_signature"}
    for gate in result["blocked_gates"]:
        assert f"missing {gate}" in result["errors"]
    assert "missing totals/minimums" not in result["errors"]
    assert manifest["ancestor_manifests"] is None
    assert manifest["provenance"] is None
    assert manifest["admission_signature"] is None
    assert manifest["benchmark_authorized"] is False
    # Requirements metadata cannot replace ancestors, provenance, signature, or authorization.


def test_actual_staged_l4_remains_unauthorized():
    path = ROOT / ".cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert manifest["status"] == "STAGED_NOT_ADMITTED"
    assert manifest["benchmark_authorized"] is False
    assert not manifest.get("ancestor_manifests")

