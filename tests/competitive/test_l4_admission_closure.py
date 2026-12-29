"""Independent closure gate for the staged L4 artifact.

This test is deliberately separate from acquisition verification.  It prevents
staging evidence from being mistaken for authorization evidence and uses only a
small temporary fixture to prove the admitted verifier control path.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from bench.competitive.corpus.verify_acquisition import verify_acquisition

ROOT = Path(__file__).parents[2]
L4_MANIFEST = ROOT / ".cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json"

REQUIRED_CLOSURE_EVIDENCE = {
    "declared_totals": "manifest.totals matching independently observed file_count/loc/bytes",
    "license_security_review": "attributable independent provenance/license/security decision",
    "accepted_l1_l3_ancestors": "immutable L1, L2, and L3 manifests linked by digest",
    "anti_padding_review": "attributable review of whole-file, no-reuse, anti-padding, and prohibited-content checks",
    "admission_signature": "real owner signature over the final manifest and corpus digests",
    "atomic_publication_rollback": "fresh atomic publication plus retained prior generation and rollback exercise",
}


def _closure_blockers(manifest: dict[str, Any]) -> set[str]:
    """Return missing closure evidence without changing the staged artifact."""
    blockers: set[str] = set()
    totals = manifest.get("totals")
    if not isinstance(totals, dict) or not all(key in totals for key in ("file_count", "loc", "bytes")):
        blockers.add("declared_totals")
    if not manifest.get("license_review"):
        blockers.add("license_security_review")
    ancestors = manifest.get("ancestor_manifests")
    if not isinstance(ancestors, dict) or set(ancestors) != {"L1", "L2", "L3"}:
        blockers.add("accepted_l1_l3_ancestors")
    if not manifest.get("anti_padding_review"):
        blockers.add("anti_padding_review")
    if not manifest.get("admission_signature"):
        blockers.add("admission_signature")
    if not manifest.get("atomic_publication_rollback"):
        blockers.add("atomic_publication_rollback")
    return blockers


def _temporary_admitted_fixture(tmp_path: Path) -> Path:
    root = tmp_path / "admitted"
    files = root / "files"
    files.mkdir(parents=True)
    (files / "one.py").write_text("print('control')\n", encoding="utf-8")
    data = (files / "one.py").read_bytes()
    digest = hashlib.sha256(b"one.py\0" + hashlib.sha256(data).hexdigest().encode() + b"\n").hexdigest()
    manifest = {
        "schema": "l4-staged-acquisition.v1",
        "status": "ADMITTED",
        "benchmark_authorized": True,
        "entries": [
            {
                "corpus_path": "one.py",
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
                "loc": 1,
            }
        ],
        "minimums": {"file_count": 1, "loc": 1, "bytes": len(data)},
        "totals": {"file_count": 1, "loc": 1, "bytes": len(data)},
        "corpus_sha256": digest,
        "license_review": {"reviewer": "control", "decision": "pass"},
        "ancestor_manifests": {"L1": "a" * 64, "L2": "b" * 64, "L3": "c" * 64},
        "anti_padding_review": {"reviewer": "control", "decision": "pass"},
        "admission_signature": "control-owner-signature",
        "atomic_publication_rollback": {"published": True, "rollback_exercised": True},
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def test_current_l4_is_staged_and_lists_every_required_closure_gate() -> None:
    manifest = json.loads(L4_MANIFEST.read_text(encoding="utf-8"))
    assert manifest["status"] == "STAGED_NOT_ADMITTED"
    assert manifest["benchmark_authorized"] is False
    assert manifest["totals"] == manifest["observed"]
    assert _closure_blockers(manifest) == {
        "license_security_review",
        "accepted_l1_l3_ancestors",
        "anti_padding_review",
        "admission_signature",
        "atomic_publication_rollback",
    }
    assert set(REQUIRED_CLOSURE_EVIDENCE) >= _closure_blockers(manifest)


def test_temporary_fully_admitted_fixture_controls_verifier_path(tmp_path: Path) -> None:
    """The fixture is verifier control only; it is never benchmark input."""
    fixture = _temporary_admitted_fixture(tmp_path)
    result = verify_acquisition(fixture)
    assert result["status"] == "ADMITTED"
    assert result["errors"] == []
    assert not str(fixture).startswith(str(ROOT / ".cache"))


def test_current_l4_is_not_used_as_benchmark_data() -> None:
    manifest = json.loads(L4_MANIFEST.read_text(encoding="utf-8"))
    assert manifest["status"] == "STAGED_NOT_ADMITTED"
    assert manifest["benchmark_authorized"] is False
    assert "BELUM TERUKUR" in (ROOT / "docs/research/l4-admission-closure-review.md").read_text()
