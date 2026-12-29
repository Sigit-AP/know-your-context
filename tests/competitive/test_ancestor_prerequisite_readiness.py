"""Readiness contract for L1–L3 ancestors; deliberately does not build a corpus.

These tests exercise the admission evidence shape with small in-memory records and
assert that the checked-in state remains fail-closed.  They are a gate contract,
not a corpus-generation test.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parents[2]
DOC = ROOT / "docs/research/ancestor-prerequisite-readiness.md"
SOURCE_SELECTION = ROOT / "bench/competitive/corpus/source-selection.json"
L4 = ROOT / ".cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json"
SHA = "a" * 64


def _complete_ancestor(level: str = "L1") -> dict[str, Any]:
    """Return metadata only: no file or corpus is created."""
    return {
        "level": level,
        "status": "ADMITTED",
        "generation_id": f"gen-{level.lower()}-001",
        "manifest_sha256": SHA,
        "corpus_sha256": "b" * 64,
        "requirements": {"file_count": 1, "loc": 1, "bytes": 1},
        "observed": {"file_count": 1, "loc": 1, "bytes": 1},
        "entries": [
            {
                "source_id": "source",
                "revision": "1" * 40,
                "path": "one.py",
                "sha256": ("c" if level == "L1" else "d" if level == "L2" else "e") * 64,
                "loc": 1,
                "bytes": 1,
            }
        ],
        "reservation": {"generation_id": "reserve-001", "ledger_sha256": "d" * 64},
        "publication": {"generation_id": f"gen-{level.lower()}-001", "atomic": True},
        "rollback": {"generation_id": "rollback-001", "verified": True},
    }


def _blockers(ancestors: dict[str, Any], *, l4: dict[str, Any] | None = None) -> set[str]:
    """Model the fail-closed prerequisite gate."""
    blockers: set[str] = set()
    if set(ancestors) != {"L1", "L2", "L3"}:
        blockers.add("accepted_l1_l3_ancestors")
    for level in ("L1", "L2", "L3"):
        record = ancestors.get(level)
        if not isinstance(record, dict) or record.get("status") != "ADMITTED":
            blockers.add("accepted_l1_l3_ancestors")
            continue
        required = {
            "generation_id", "manifest_sha256", "corpus_sha256", "requirements",
            "observed", "entries", "reservation", "publication", "rollback",
        }
        if not required <= record.keys() or not record.get("entries"):
            blockers.add("manifest_or_lineage_evidence")
            continue
        hashes = [entry.get("sha256") for entry in record["entries"]]
        if len(hashes) != len(set(hashes)):
            blockers.add("global_uniqueness")
        if record.get("publication", {}).get("generation_id") != record.get("generation_id"):
            blockers.add("generation_lineage")
        if record.get("reservation", {}).get("generation_id") == record.get("generation_id"):
            blockers.add("generation_lineage")
        if not record.get("publication", {}).get("atomic") or not record.get("rollback", {}).get("verified"):
            blockers.add("publication_or_rollback")
    all_hashes = [
        entry.get("sha256")
        for record in ancestors.values()
        if isinstance(record, dict)
        for entry in record.get("entries", [])
        if isinstance(entry, dict)
    ]
    if len(all_hashes) != len(set(all_hashes)):
        blockers.add("global_uniqueness")
    if l4 is None or l4.get("status") != "ADMITTED":
        blockers.add("l4_dependency")
    else:
        refs = l4.get("ancestor_manifests")
        expected = {level: ancestors[level]["manifest_sha256"] for level in ("L1", "L2", "L3")}
        if refs != expected:
            blockers.add("l4_dependency")
    return blockers


def test_current_state_is_blocked_without_generating_corpus() -> None:
    staged = json.loads(L4.read_text(encoding="utf-8"))
    selection = json.loads(SOURCE_SELECTION.read_text(encoding="utf-8"))

    assert staged["status"] == "STAGED_NOT_ADMITTED"
    assert staged["benchmark_authorized"] is False
    assert staged.get("ancestor_manifests") is None
    assert selection["status"] == "admission_pending"
    assert selection["measurement"]["materialized"] is False
    assert _blockers({}) == {
        "accepted_l1_l3_ancestors", "l4_dependency"
    }


def test_readiness_document_preserves_blocked_boundary() -> None:
    text = DOC.read_text(encoding="utf-8")
    assert "**Decision: BLOCKED.**" in text
    assert "benchmark dispatch none" in text
    assert "does not generate, materialize, reserve" in text


@pytest.mark.parametrize("field", ["generation_id", "manifest_sha256", "corpus_sha256", "entries"])
def test_missing_manifest_identity_or_entries_blocks(field: str) -> None:
    ancestors = {level: _complete_ancestor(level) for level in ("L1", "L2", "L3")}
    del ancestors["L2"][field]
    assert "manifest_or_lineage_evidence" in _blockers(ancestors)


def test_reservation_publication_and_rollback_are_required() -> None:
    ancestors = {level: _complete_ancestor(level) for level in ("L1", "L2", "L3")}
    del ancestors["L1"]["reservation"]
    ancestors["L2"]["publication"]["atomic"] = False
    ancestors["L3"]["rollback"]["verified"] = False
    blockers = _blockers(ancestors)
    assert "manifest_or_lineage_evidence" in blockers
    assert "publication_or_rollback" in blockers


def test_duplicate_content_hash_blocks_global_uniqueness() -> None:
    ancestors = {level: _complete_ancestor(level) for level in ("L1", "L2", "L3")}
    ancestors["L3"]["entries"].append(copy.deepcopy(ancestors["L1"]["entries"][0]))
    assert "global_uniqueness" in _blockers(ancestors)


def test_l4_must_reference_exact_immutable_ancestor_digests() -> None:
    ancestors = {level: _complete_ancestor(level) for level in ("L1", "L2", "L3")}
    l4 = {
        "status": "ADMITTED",
        "ancestor_manifests": {level: ancestors[level]["manifest_sha256"] for level in ("L1", "L2", "L3")},
    }
    assert _blockers(ancestors, l4=l4) == set()
    l4["ancestor_manifests"]["L2"] = "e" * 64
    assert "l4_dependency" in _blockers(ancestors, l4=l4)


def test_generation_ids_are_part_of_reservation_and_publication_lineage() -> None:
    ancestors = {level: _complete_ancestor(level) for level in ("L1", "L2", "L3")}
    ancestors["L1"]["publication"]["generation_id"] = "other-generation"
    assert "generation_lineage" in _blockers(ancestors)
    assert ancestors["L1"]["publication"]["generation_id"] != ancestors["L1"]["generation_id"]
    # The mismatch is an explicit readiness failure, not grounds to infer admission.
    assert ancestors["L1"]["status"] == "ADMITTED"  # fixture remains metadata-only


def test_digest_shape_is_sha256_for_metadata_fixture() -> None:
    assert hashlib.sha256(b"metadata-only").hexdigest()
    assert len(SHA) == 64
