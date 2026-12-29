from __future__ import annotations

import hashlib
import json
from pathlib import Path

from bench.competitive.corpus.verify_acquisition import verify_acquisition


def _write_manifest(root: Path, *, entries: list[dict], **overrides: object) -> None:
    data = {
        "schema": "l4-acquisition-manifest.v1",
        "entries": entries,
        "totals": {
            "file_count": len(entries),
            "loc": sum(item["loc"] for item in entries),
            "bytes": sum(item["bytes"] for item in entries),
        },
        "minimums": {"file_count": 1, "loc": 1, "bytes": 1},
        "corpus_sha256": hashlib.sha256(
            b"".join(
                item["corpus_path"].encode()
                + b"\0"
                + item["sha256"].encode()
                + b"\n"
                for item in sorted(entries, key=lambda x: x["corpus_path"])
            )
        ).hexdigest(),
        "license_review": {"status": "reviewed"},
        "ancestor_manifests": ["l1.json", "l2.json", "l3.json"],
        "admission_signature": "owner-signature",
    }
    data.update(overrides)
    (root / "manifest.json").write_text(json.dumps(data), encoding="utf-8")


def _valid_tree(tmp_path: Path) -> Path:
    root = tmp_path / "staged"
    file = root / "files" / "one.txt"
    file.parent.mkdir(parents=True)
    content = b"one\ntwo\n"
    file.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    _write_manifest(root, entries=[{"corpus_path": "one.txt", "sha256": digest, "bytes": len(content), "loc": 2}])
    return root


def test_valid_staged_tree_is_admitted_and_reports_exact_observations(tmp_path: Path) -> None:
    result = verify_acquisition(_valid_tree(tmp_path))
    assert result["status"] == "ADMITTED"
    assert result["shortfall"] == {"file_count": 0, "loc": 0, "bytes": 0}
    assert result["observed"] == {"file_count": 1, "loc": 2, "bytes": 8}
    assert result["corpus_sha256"] == result["manifest_corpus_sha256"]


def test_empty_or_missing_manifest_fails_closed_without_inventing_totals(tmp_path: Path) -> None:
    root = tmp_path / "staged"
    (root / "files").mkdir(parents=True)
    (root / "manifest.json").write_text(json.dumps({"entries": []}), encoding="utf-8")
    result = verify_acquisition(root)
    assert result["status"] == "STAGED_NOT_ADMITTED"
    assert result["observed"] == {"file_count": 0, "loc": 0, "bytes": 0}
    assert "empty manifest entries" in result["errors"]
    assert result["shortfall"] == {"file_count": None, "loc": None, "bytes": None}


def test_missing_gates_are_explicit_and_prevent_admission(tmp_path: Path) -> None:
    root = _valid_tree(tmp_path)
    manifest = json.loads((root / "manifest.json").read_text())
    for key in ("license_review", "ancestor_manifests", "admission_signature"):
        manifest.pop(key)
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    result = verify_acquisition(root)
    assert result["status"] == "STAGED_NOT_ADMITTED"
    assert result["blocked_gates"] == ["license_review", "ancestor_manifests", "admission_signature"]


def test_drift_and_declared_total_mismatch_are_not_hidden(tmp_path: Path) -> None:
    root = _valid_tree(tmp_path)
    (root / "files" / "one.txt").write_bytes(b"changed\n")
    manifest = json.loads((root / "manifest.json").read_text())
    manifest["totals"]["bytes"] = 999
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    result = verify_acquisition(root)
    assert result["status"] == "STAGED_NOT_ADMITTED"
    assert any(error.startswith("drift:") for error in result["errors"])
    assert "declared totals do not match observed" in result["errors"]


def test_shortfall_is_computed_from_observed_files_not_claimed_totals(tmp_path: Path) -> None:
    root = _valid_tree(tmp_path)
    manifest = json.loads((root / "manifest.json").read_text())
    manifest["minimums"] = {"file_count": 3, "loc": 10, "bytes": 100}
    manifest["totals"] = {"file_count": 999, "loc": 999, "bytes": 999}
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    result = verify_acquisition(root)
    assert result["shortfall"] == {"file_count": 2, "loc": 8, "bytes": 92}
