"""Independent fail-closed audit of the staged external L4 artifact.

This test deliberately does not trust the acquisition producer's verifier result.
It checks the admission evidence needed before a staged manifest can become an
admitted benchmark input.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, cast

import pytest

ROOT = Path(__file__).parents[2]
RUN_DIR = ROOT / ".cache/competitive-acquisition/20261122-l4"
MANIFEST = RUN_DIR / "staging/L4/manifest.json"
SUMMARY = RUN_DIR / "artifacts/staging-summary.json"
PROVENANCE = RUN_DIR / "artifacts/provenance-license.json"
AUDIT = ROOT / "docs/research/external-acquisition-artifact-audit.md"
RUN_LOG = RUN_DIR / "run.log"

REQUIRED_TOTALS = ("file_count", "loc", "bytes")


def _load(path: Path) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))


def _load_list(path: Path) -> list[dict[str, Any]]:
    return cast(list[dict[str, Any]], json.loads(path.read_text(encoding="utf-8")))


def _admission_failures(manifest: dict[str, Any]) -> list[str]:
    """Return independent reasons why *manifest* cannot be ADMITTED."""
    failures: list[str] = []
    entries = manifest.get("entries")
    if not isinstance(entries, list) or not entries:
        failures.append("non-empty per-file list")
    else:
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict) or not all(
                entry.get(field) not in (None, "")
                for field in ("path", "sha256", "bytes", "loc")
            ):
                failures.append(f"per-file evidence at index {index}")
                break

    minimums = manifest.get("minimums")
    if not isinstance(minimums, dict) or any(
        minimums.get(field) is None for field in REQUIRED_TOTALS
    ):
        failures.append("exact requirements")

    observed = manifest.get("observed")
    if not isinstance(observed, dict) or any(
        observed.get(field) is None for field in REQUIRED_TOTALS
    ):
        failures.append("non-null observed totals")

    provenance = manifest.get("provenance")
    license_evidence = manifest.get("license_evidence")
    if not provenance or not license_evidence:
        failures.append("provenance/license evidence")

    ancestors = manifest.get("ancestor_manifests")
    if not isinstance(ancestors, dict) or any(
        not ancestors.get(level) for level in ("L1", "L2", "L3")
    ):
        failures.append("L1-L3 ancestor manifests")

    signature = manifest.get("admission_signature")
    if not isinstance(signature, str) or not signature.strip():
        failures.append("admission signature")
    return failures


def test_incomplete_manifest_cannot_be_admitted() -> None:
    """Every missing admission prerequisite remains a distinct hard failure."""
    base = {
        "entries": [{"path": "x", "sha256": "a", "bytes": 1, "loc": 1}],
        "minimums": {field: 1 for field in REQUIRED_TOTALS},
        "observed": {field: 1 for field in REQUIRED_TOTALS},
        "provenance": {"sources": ["source"]},
        "license_evidence": {"sources": ["MIT"]},
        "ancestor_manifests": {"L1": "l1", "L2": "l2", "L3": "l3"},
        "admission_signature": "signed-by-owner",
    }
    for field, expected_reason in (
        ("entries", "non-empty per-file list"),
        ("minimums", "exact requirements"),
        ("observed", "non-null observed totals"),
        ("provenance", "provenance/license evidence"),
        ("license_evidence", "provenance/license evidence"),
        ("ancestor_manifests", "L1-L3 ancestor manifests"),
        ("admission_signature", "admission signature"),
    ):
        incomplete = copy.deepcopy(base)
        if field == "entries":
            incomplete[field] = []
        elif field == "ancestor_manifests":
            incomplete[field] = {"L1": "l1", "L2": None, "L3": "l3"}
        elif field == "observed":
            incomplete[field]["bytes"] = None
        else:
            incomplete.pop(field)
        assert expected_reason in _admission_failures(incomplete)


def test_current_l4_fails_closed_and_is_not_measurable() -> None:
    manifest = _load(MANIFEST)
    summary = _load(SUMMARY)
    assert isinstance(manifest, dict)
    failures = _admission_failures(manifest)

    assert manifest["status"] == "STAGED_NOT_ADMITTED"
    assert manifest["benchmark_authorized"] is False
    assert summary["status"] == "STAGED_NOT_ADMITTED"
    assert "BELUM TERUKUR" in RUN_LOG.read_text(encoding="utf-8") or (
        manifest["benchmark_authorized"] is False
    )
    assert {
        "provenance/license evidence",
        "L1-L3 ancestor manifests",
        "admission signature",
    } <= set(failures)


def test_audit_records_fail_closed_decision() -> None:
    text = AUDIT.read_text(encoding="utf-8")
    for term in (
        "STAGED_NOT_ADMITTED",
        "BELUM TERUKUR",
        "non-empty",
        "observed totals",
        "exact requirements",
        "provenance",
        "license",
        "L1–L3",
        "admission signature",
    ):
        assert term.lower() in text.lower()


def test_current_artifact_has_no_admission_evidence_hidden_in_sidecars() -> None:
    manifest = _load(MANIFEST)
    provenance = _load_list(PROVENANCE)
    assert provenance
    assert all(item["status"] != "independently_reviewed" for item in provenance)
    assert "admission_signature" not in manifest
    assert "ancestor_manifests" not in manifest


@pytest.mark.parametrize("field", ["entries", "minimums", "observed"])
def test_required_manifest_sections_are_not_nullable(field: str) -> None:
    manifest = _load(MANIFEST)
    assert manifest.get(field) not in (None, [], {})
