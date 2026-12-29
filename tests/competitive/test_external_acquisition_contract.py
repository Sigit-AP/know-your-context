"""Cheap, independent contract checks for external corpus acquisitions.

These checks intentionally sit beside the builder gates: they verify the
artifact evidence and status language without downloading or benchmarking.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import cast

import pytest
from bench.competitive.corpus.materialize_levels import materialize_levels
from bench.competitive.corpus_builder import MaterializationError, materialize_corpus
from bench.competitive.levels import LEVEL_BY_ID

REQUIRED_SOURCE_EVIDENCE = {
    "source_id", "official_remote", "pinned_commit", "license_record", "files",
}
REQUIRED_FILE_EVIDENCE = {"path", "sha256", "bytes", "loc"}


def _git(source: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(source), *args], text=True).strip()


def _source_record(source: Path, files: list[dict[str, object]]) -> dict[str, object]:
    return {
        "source_id": "fixture-source",
        "official_remote": _git(source, "remote", "get-url", "origin"),
        "pinned_commit": _git(source, "rev-parse", "HEAD"),
        "license_record": {"spdx": "MIT", "url": "https://example.test/LICENSE", "reviewed": True},
        "files": files,
    }


def test_source_evidence_requires_pin_remote_license_and_per_file_hash(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "LICENSE").write_text("MIT\n", encoding="utf-8")
    (source / "a.py").write_text("print(1)\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(source), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(source), "config", "user.email", "test@example.test"], check=True)
    subprocess.run(["git", "-C", str(source), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(source), "add", "."], check=True)
    subprocess.run(["git", "-C", str(source), "commit", "-qm", "fixture"], check=True)
    subprocess.run(
        ["git", "-C", str(source), "remote", "add", "origin", "https://example.test/fixture.git"],
        check=True,
    )
    digest = hashlib.sha256((source / "a.py").read_bytes()).hexdigest()
    record = _source_record(source, [{"path": "a.py", "sha256": digest, "bytes": 9, "loc": 1}])

    assert REQUIRED_SOURCE_EVIDENCE <= record.keys()
    pinned_commit = cast(str, record["pinned_commit"])
    official_remote = cast(str, record["official_remote"])
    license_record = cast(dict[str, object], record["license_record"])
    files = cast(list[dict[str, object]], record["files"])
    assert len(pinned_commit) == 40
    assert official_remote.startswith(("https://", "git@"))
    assert license_record["spdx"] and license_record["url"] and license_record["reviewed"] is True
    assert REQUIRED_FILE_EVIDENCE <= files[0].keys()
    assert files[0]["sha256"] == digest


def test_materialized_manifest_has_exact_observed_totals_and_no_duplicate_content(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "a.py").write_text("print(1)\n", encoding="utf-8")
    (source / "b.md").write_text("# title\n", encoding="utf-8")
    manifest = materialize_corpus(
        "L4", [source], tmp_path / "out",
        requirements={"file_count": 2, "loc": 2, "bytes": 17},
    )

    assert manifest["exact"] is True
    assert manifest["totals"] == {"file_count": 2, "loc": 2, "bytes": 17}
    hashes = [entry["sha256"] for entry in manifest["files"]]
    assert len(hashes) == len(set(hashes))
    assert all(len(digest) == 64 for digest in hashes)
    assert all(set(("path", "sha256", "bytes", "loc")) <= entry.keys() for entry in manifest["files"])


def test_overlap_padding_and_duplication_are_rejected_without_output(tmp_path: Path):
    source_a = tmp_path / "a"
    source_b = tmp_path / "b"
    source_a.mkdir()
    source_b.mkdir()
    (source_a / "one.txt").write_text("same\n", encoding="utf-8")
    (source_b / "renamed.txt").write_text("same\n", encoding="utf-8")
    destination = tmp_path / "out"

    with pytest.raises(MaterializationError, match="duplicate file content"):
        materialize_corpus(
            "L4", [source_a, source_b], destination,
            requirements={"file_count": 2, "loc": 2, "bytes": 10},
        )
    assert not destination.exists()


def test_atomic_staging_and_rollback_preserve_previous_generation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    source = tmp_path / "source"
    source.mkdir()
    (source / "a.py").write_text("x = 1\n", encoding="utf-8")
    destination = tmp_path / "corpus"
    destination.mkdir()
    (destination / "sentinel").write_text("accepted\n", encoding="utf-8")
    selection = tmp_path / "selection.json"
    selection.write_text(json.dumps({"levels": {"L4": {
        "status": "admitted", "sources": [str(source)],
        "requirements": {"file_count": 1, "loc": 1, "bytes": 6},
    }}}), encoding="utf-8")

    original_replace = __import__("os").replace
    publication_attempts = 0
    def fail_new_generation(src: str | Path, dst: str | Path) -> None:
        nonlocal publication_attempts
        if Path(dst) == destination:
            publication_attempts += 1
            if publication_attempts == 1:
                raise OSError("publication interrupted")
        original_replace(src, dst)
    monkeypatch.setattr("bench.competitive.corpus.materialize_levels.os.replace", fail_new_generation)

    with pytest.raises(OSError, match="publication interrupted"):
        materialize_levels(selection, destination)
    assert (destination / "sentinel").read_text(encoding="utf-8") == "accepted\n"
    assert not (destination / "manifest.json").exists()


def test_l4_l5_l6_semantics_are_escalation_contracts_not_measurements():
    l4, l5, l6 = (LEVEL_BY_ID[level] for level in ("L4", "L5", "L6"))
    assert l4.real_workload and l5.real_workload and l6.real_workload
    assert (l5.escalation_from, l6.escalation_from) == ("L4", "L4")
    assert (l5.escalation_step, l6.escalation_step) == (1, 2)
    assert l5.corpus.file_count == 2 * l4.corpus.file_count
    assert l6.corpus.file_count == 4 * l4.corpus.file_count
    for level in (l4, l5, l6):
        assert level.corpus.materialized is True
        assert level.corpus.manifest.endswith(f"{level.level_id}/manifest.json")


def test_acquisition_checklist_pins_fail_closed_status_terms():
    text = Path("docs/research/external-acquisition-verifier.md").read_text(encoding="utf-8")
    for term in ("pinned commit", "official remote", "license", "SHA256", "overlap",
                 "atomic", "rollback", "no padding", "BELUM TERUKUR", "ADMISSION_PENDING"):
        assert term.lower() in text.lower()
