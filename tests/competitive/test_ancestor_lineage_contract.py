"""Contract tests for immutable ancestor lineage; never generate corpus data.

The temporary bytes below are control fixtures only.  They are not benchmark
input, capacity evidence, or a substitute for admitted L1-L3 ancestors.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parents[2]
PLAN = ROOT / "docs/research/ancestor-lineage-construction-plan.md"
L4 = ROOT / ".cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json"


def _digest(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def _fixture_manifest(
    generation_id: str,
    level: str,
    hashes: list[str],
    *,
    parents: dict[str, str] | None = None,
    reservation_id: str = "reservation-control",
    allocation_generation: str | None = None,
) -> dict[str, Any]:
    allocation_generation = allocation_generation or generation_id
    entries = [
        {
            "source_id": "temporary-control",
            "source_revision": "control-revision",
            "source_path": f"control/{index}.txt",
            "sha256": content_hash,
        }
        for index, content_hash in enumerate(hashes)
    ]
    return {
        "generation_id": generation_id,
        "level": level,
        "status": "ADMITTED",
        "parent_manifests": parents or {},
        "reservation": {
            "reservation_id": reservation_id,
            "source_revision": "control-revision",
            "allocation_generation": allocation_generation,
            "content_hashes": sorted(hashes),
        },
        "entries": entries,
        "global_hash_set": sorted(hashes),
    }


def _manifest_digest(manifest: dict[str, Any]) -> str:
    return _digest(manifest)


def _validate_candidate(
    candidate: dict[str, Any],
    accepted: dict[str, dict[str, Any]],
    reservations: dict[str, dict[str, Any]],
) -> None:
    generation_id = candidate["generation_id"]
    if generation_id in accepted:
        raise ValueError("generation_id already published")
    reservation = candidate["reservation"]
    recorded = reservations.get(reservation["reservation_id"])
    if recorded != reservation:
        raise ValueError("reservation lineage mismatch")
    for parent_level, parent_digest in candidate["parent_manifests"].items():
        parent = next(
            (manifest for manifest in accepted.values() if _manifest_digest(manifest) == parent_digest),
            None,
        )
        if parent is None or parent["level"] != parent_level:
            raise ValueError("parent manifest is not accepted")
        if set(candidate["global_hash_set"]) & set(parent["global_hash_set"]):
            raise ValueError("global content hash reused")


def _publish(
    candidate: dict[str, Any],
    accepted: dict[str, dict[str, Any]],
    reservations: dict[str, dict[str, Any]],
) -> str:
    _validate_candidate(candidate, accepted, reservations)
    accepted[candidate["generation_id"]] = copy.deepcopy(candidate)
    return candidate["generation_id"]


def _require_l4_ancestors(candidate: dict[str, Any], accepted: dict[str, dict[str, Any]]) -> None:
    parents = candidate.get("parent_manifests")
    if not isinstance(parents, dict) or set(parents) != {"L1", "L2", "L3"}:
        raise ValueError("L4 requires exactly L1, L2, and L3")
    _validate_candidate(candidate, accepted, {candidate["reservation"]["reservation_id"]: candidate["reservation"]})


def _control_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def test_generation_ids_are_immutable_and_not_reused() -> None:
    accepted: dict[str, dict[str, Any]] = {}
    manifest = _fixture_manifest("generation-1", "L1", [_control_hash("one")])
    reservation = manifest["reservation"]
    _publish(manifest, accepted, {"reservation-control": reservation})
    changed = copy.deepcopy(manifest)
    changed["entries"][0]["source_path"] = "control/changed.txt"
    with pytest.raises(ValueError, match="already published"):
        _publish(changed, accepted, {"reservation-control": reservation})


def test_source_allocation_and_reservation_lineage_is_required() -> None:
    accepted: dict[str, dict[str, Any]] = {}
    candidate = _fixture_manifest("generation-1", "L1", [_control_hash("one")])
    with pytest.raises(ValueError, match="reservation lineage"):
        _publish(candidate, accepted, {})
    reservations: dict[str, dict[str, Any]] = {
        "reservation-control": dict(candidate["reservation"])
    }
    candidate["reservation"]["allocation_generation"] = "other-generation"
    with pytest.raises(ValueError, match="reservation lineage"):
        _publish(candidate, accepted, reservations)


def test_global_hash_set_rejects_cross_generation_reuse() -> None:
    accepted: dict[str, dict[str, Any]] = {}
    content_hash = _control_hash("same control byte")
    first = _fixture_manifest("generation-1", "L1", [content_hash])
    _publish(first, accepted, {"reservation-control": first["reservation"]})
    second = _fixture_manifest("generation-2", "L2", [content_hash], parents={"L1": _manifest_digest(first)})
    with pytest.raises(ValueError, match="global content hash reused"):
        _publish(second, accepted, {"reservation-control": second["reservation"]})


def test_l4_requires_exact_accepted_l1_l2_l3_parent_manifests() -> None:
    accepted: dict[str, dict[str, Any]] = {}
    parents: dict[str, str] = {}
    for level in ("L1", "L2", "L3"):
        manifest = _fixture_manifest(f"{level}-generation", level, [_control_hash(level)])
        _publish(manifest, accepted, {"reservation-control": manifest["reservation"]})
        parents[level] = _manifest_digest(manifest)
    l4 = _fixture_manifest("L4-generation", "L4", [_control_hash("L4")], parents=parents)
    _require_l4_ancestors(l4, accepted)
    for missing in ("L1", "L2", "L3"):
        incomplete = copy.deepcopy(l4)
        del incomplete["parent_manifests"][missing]
        with pytest.raises(ValueError, match="exactly L1, L2, and L3"):
            _require_l4_ancestors(incomplete, accepted)


def test_failed_publication_and_rollback_keep_previous_generation(tmp_path: Path) -> None:
    accepted: dict[str, dict[str, Any]] = {}
    first = _fixture_manifest("generation-1", "L1", [_control_hash("one")])
    _publish(first, accepted, {"reservation-control": first["reservation"]})
    pointer = tmp_path / "CURRENT"
    pointer.write_text(first["generation_id"], encoding="utf-8")
    failed = _fixture_manifest("generation-2", "L2", [_control_hash("two")])
    with pytest.raises(ValueError, match="reservation lineage"):
        _publish(failed, accepted, {})
    assert pointer.read_text(encoding="utf-8") == "generation-1"
    pointer.write_text(first["generation_id"], encoding="utf-8")
    assert pointer.read_text(encoding="utf-8") == first["generation_id"]
    assert set(accepted) == {"generation-1"}


def test_current_state_remains_blocked_and_no_benchmark_dispatch() -> None:
    manifest = json.loads(L4.read_text(encoding="utf-8"))
    plan = PLAN.read_text(encoding="utf-8")
    assert manifest["status"] == "STAGED_NOT_ADMITTED"
    assert manifest["benchmark_authorized"] is False
    assert manifest["ancestor_manifests"] is None
    assert "**BLOCKED.**" in plan
    assert "No corpus generation" in plan or "No corpus generation".lower() in plan.lower()
    assert "do not generate a corpus" in plan
