"""T2 provenance/license closure: unresolved review must fail closed."""
from __future__ import annotations

import json
from pathlib import Path

from bench.competitive.corpus.verify_acquisition import verify_acquisition

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "bench/competitive/corpus/canonical-inventory.json"
REPORT = ROOT / "docs/research/provenance-license-closure-wave.md"
RTK = ROOT.parent / "src/rtk"
SOURCE_IDS = {"graphify", "codegraph", "headroom", "pm-skills", "rtk", "skills", "superpowers"}


def test_t2_classifies_every_source_blocked_without_review_metadata() -> None:
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    sources = inventory["sources"]

    assert {source["source_id"] for source in sources} == SOURCE_IDS
    assert all(not source.get(field) for source in sources for field in (
        "url", "license", "rationale", "eligibility_policy", "eligibility"
    ))
    report = REPORT.read_text(encoding="utf-8")
    assert "`ELIGIBLE`: **none**" in report
    assert report.count("**BLOCKED**") >= 7
    assert "missing review **blocks allocation**" in report


def test_missing_license_review_blocks_allocation_verifier(tmp_path: Path) -> None:
    """A complete-looking staged manifest cannot allocate without review."""
    files = tmp_path / "files"
    files.mkdir()
    (files / "source.txt").write_text("pinned source\n", encoding="utf-8")
    data = (files / "source.txt").read_bytes()
    import hashlib

    digest = hashlib.sha256(b"source.txt\0" + hashlib.sha256(data).hexdigest().encode() + b"\n").hexdigest()
    manifest = {
        "entries": [{
            "corpus_path": "source.txt",
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
            "loc": 1,
        }],
        "minimums": {"file_count": 1, "loc": 1, "bytes": len(data)},
        "totals": {"file_count": 1, "loc": 1, "bytes": len(data)},
        "corpus_sha256": digest,
        "ancestor_manifests": [{"path": "ancestor.json"}],
        "admission_signature": {"signed": True},
        # Deliberately absent: T2 review is not implied by the other evidence.
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    result = verify_acquisition(tmp_path)

    assert result["status"] == "STAGED_NOT_ADMITTED"
    assert result["status"] != "ADMITTED"  # review is an allocation prerequisite
    assert result["blocked_gates"] == ["license_review"]
    assert "missing license_review" in result["errors"]


def test_rtk_mixed_license_paths_and_bsl_scope_are_explicit() -> None:
    root_license = RTK / "LICENSE"
    engine_license = RTK / "engine/LICENSE"
    proxy_license = RTK / "proxy/LICENSE"
    assert root_license.is_file()
    assert engine_license.is_file()
    assert proxy_license.is_file()

    root_text = root_license.read_text(encoding="utf-8")
    engine_text = engine_license.read_text(encoding="utf-8")
    proxy_text = proxy_license.read_text(encoding="utf-8")
    assert "Apache License" in root_text
    assert "Business Source License 1.1" in engine_text
    assert "Business Source License 1.1" in proxy_text
    assert "Licensed Work:" in engine_text and "rtk-engine" in engine_text
    assert "Licensed Work:" in proxy_text and "rtk-proxy" in proxy_text
    assert "Change Date: 2030-09-09" in " ".join(engine_text.split())
    assert "Change Date: 2030-09-09" in " ".join(proxy_text.split())

    report = REPORT.read_text(encoding="utf-8")
    assert "RTK BSL 1.1 boundary" in report
    assert "must not be treated as Apache-2.0 by inheritance" in report
    assert "/root/src/rtk/engine/LICENSE" in report
    assert "/root/src/rtk/proxy/LICENSE" in report
