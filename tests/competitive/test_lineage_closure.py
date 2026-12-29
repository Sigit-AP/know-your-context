"""T2 contract tests for L4 ancestor lineage and dispatch refusal."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parents[2]
AUDIT = ROOT / "docs/research/lineage-ancestor-closure-wave.md"
L4 = ROOT / ".cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json"


def _lineage_blockers(manifest: dict[str, Any]) -> set[str]:
    """Model the fail-closed L4 lineage gate used by the audit contract."""
    ancestors = manifest.get("ancestor_manifests")
    if not isinstance(ancestors, dict) or set(ancestors) != {"L1", "L2", "L3"}:
        return {"accepted_l1_l3_ancestors"}
    if any(not isinstance(ancestors[level], str) or len(ancestors[level]) != 64 for level in ("L1", "L2", "L3")):
        return {"accepted_l1_l3_ancestors"}
    return set()


def _staged_manifest() -> dict[str, Any]:
    return json.loads(L4.read_text(encoding="utf-8"))


def test_current_l4_refuses_missing_l1_l3_ancestors() -> None:
    manifest = _staged_manifest()

    assert manifest["status"] == "STAGED_NOT_ADMITTED"
    assert manifest["benchmark_authorized"] is False
    assert manifest["ancestor_manifests"] is None
    assert _lineage_blockers(manifest) == {"accepted_l1_l3_ancestors"}


def test_each_missing_ancestor_refuses_l4_first_admission() -> None:
    complete = {"ancestor_manifests": {level: "a" * 64 for level in ("L1", "L2", "L3")}}

    for missing in ("L1", "L2", "L3"):
        candidate = copy.deepcopy(complete)
        del candidate["ancestor_manifests"][missing]
        assert _lineage_blockers(candidate) == {"accepted_l1_l3_ancestors"}, missing


@pytest.mark.parametrize("bad_value", [None, "", "not-a-digest", "a" * 63, "a" * 65])
def test_non_digest_ancestor_reference_refuses_admission(bad_value: object) -> None:
    manifest: dict[str, Any] = {
        "ancestor_manifests": {"L1": "a" * 64, "L2": "b" * 64, "L3": "c" * 64}
    }
    manifest["ancestor_manifests"]["L2"] = bad_value

    assert _lineage_blockers(manifest) == {"accepted_l1_l3_ancestors"}


def test_audit_records_no_benchmark_dispatch_while_lineage_is_missing() -> None:
    text = AUDIT.read_text(encoding="utf-8")

    assert "benchmark dispatch = none" in text
    assert "STAGED_NOT_ADMITTED" in text
    assert "BELUM TERUKUR" in text
    assert "L1-L3 admitted manifests" in text
