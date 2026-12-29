"""Cheap contract tests for the KYC preflight probe."""

from __future__ import annotations

import json

from bench.competitive.preflight import kyc


def test_probe_is_structured_and_does_not_report_performance(monkeypatch, tmp_path):
    monkeypatch.setattr(kyc, "_repo_head", lambda _root: "abc123")
    monkeypatch.setattr(kyc, "_repo_dirty", lambda _root: False)
    result = kyc.probe(tmp_path, required_artifacts=[], required_commands=[])

    assert result["schema"] == "kyc.preflight.v1"
    assert result["head"] == "abc123"
    assert result["repo"]["dirty"] is False
    assert result["status"] == "READY"
    assert "performance" not in json.dumps(result).lower()
    assert {"python", "pytest"} <= set(result["tools"])


def test_missing_required_artifact_refuses(monkeypatch, tmp_path):
    monkeypatch.setattr(kyc, "_repo_head", lambda _root: "abc123")
    monkeypatch.setattr(kyc, "_repo_dirty", lambda _root: False)
    result = kyc.probe(
        tmp_path,
        required_artifacts=[tmp_path / "approved-harness.py"],
        required_commands=[],
    )

    assert result["status"] == "REFUSED"
    assert result["refusal"]["code"] == "MISSING_REQUIRED_ARTIFACT"
    assert str(tmp_path / "approved-harness.py") in result["refusal"]["missing"]


def test_corpora_and_command_capabilities_are_explicit(monkeypatch, tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "manifest.json").write_text('{"files": 1}\n')
    monkeypatch.setattr(kyc, "_repo_head", lambda _root: "abc123")
    monkeypatch.setattr(kyc, "_repo_dirty", lambda _root: True)
    result = kyc.probe(
        tmp_path,
        corpus_paths=[corpus],
        required_commands=["definitely-not-installed"],
    )

    assert result["repo"]["dirty"] is True
    assert result["corpora"][0]["available"] is True
    capability = result["commands"]["definitely-not-installed"]
    assert capability["available"] is False
    assert result["status"] == "REFUSED"
    assert result["refusal"]["code"] == "MISSING_REQUIRED_COMMAND"
