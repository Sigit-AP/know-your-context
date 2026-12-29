import pytest

from bench.competitive.verifier import EXPECTED_CELLS, ValidationError, validate_manifest


def identity():
    return {
        "head": "a" * 40,
        "corpus_sha256": "b" * 64,
        "harness_sha256": "c" * 64,
        "hardware": "Linux test-host / 4 CPU",
        "command": ["python", "run-cell"],
        "exit_code": 0,
        "started_at": "2026-11-22T00:00:00Z",
        "ended_at": "2026-11-22T00:00:01Z",
    }


def cell(level, product, run_id="wave0-test"):
    return {
        "run_id": run_id,
        "level": level,
        "product": product,
        "identity": identity(),
        "status": "OK",
        "raw_output": f"raw/{level}/{product}.json",
        "raw_sha256": "d" * 64,
        "metrics": {"query_count": 1, "error_count": 0},
    }


def manifest():
    cells = [cell(level, product) for level, product in EXPECTED_CELLS]
    return {
        "schema": "wave0-competitive-manifest.v1",
        "run_id": "wave0-test",
        "status": "COMPLETE",
        "identity": identity(),
        "cells": cells,
        "ledgers": {
            "graphify": "ledger/graphify.jsonl",
            "codegraph": "ledger/codegraph.jsonl",
        },
    }


def test_complete_manifest_validates_all_six_levels_and_separate_ledgers():
    assert validate_manifest(manifest()) == []


def test_missing_cell_is_not_complete_and_is_reported_without_zero_filling():
    data = manifest()
    data["cells"] = data["cells"][:-1]
    with pytest.raises(ValidationError, match="missing cells"):
        validate_manifest(data)


def test_complete_status_rejected_when_cell_is_error_or_missing():
    data = manifest()
    data["cells"][0]["status"] = "ERROR"
    data["cells"][0]["error"] = {"type": "timeout", "message": "deadline"}
    with pytest.raises(ValidationError, match="not canonical"):
        validate_manifest(data)


def test_nonzero_cell_exit_cannot_be_valid_or_complete():
    data = manifest()
    data["cells"][0]["identity"]["exit_code"] = 1
    with pytest.raises(ValidationError, match="non-zero exit code"):
        validate_manifest(data)

    data["status"] = "RUNNING"
    data["cells"][0]["status"] = "FAILED"
    errors = validate_manifest(data, allow_incomplete=True)
    assert any("failed cell" in error for error in errors)

    data["status"] = "COMPLETE"
    with pytest.raises(ValidationError, match="not canonical"):
        validate_manifest(data)


def test_mixed_window_identity_is_rejected():
    data = manifest()
    data["cells"][1]["identity"]["head"] = "e" * 40
    with pytest.raises(ValidationError, match="mixed-window"):
        validate_manifest(data)


def test_error_count_cannot_exceed_query_count_or_be_negative():
    for error_count in (2, -1):
        data = manifest()
        data["cells"][0]["metrics"]["error_count"] = error_count
        with pytest.raises(ValidationError, match="error count"):
            validate_manifest(data)


def test_explicit_unmeasured_cells_have_no_arithmetic_claim():
    for status in ("BELUM TERUKUR", "N/A"):
        data = manifest()
        data["status"] = "RUNNING"
        data["cells"][0]["status"] = status
        data["cells"][0].pop("metrics")
        errors = validate_manifest(data, allow_incomplete=True)
        assert any(status.lower() in error for error in errors)


def test_competitor_ledgers_must_not_be_combined():
    data = manifest()
    data["ledgers"] = {"competitors": "ledger/all.jsonl"}
    with pytest.raises(ValidationError, match="separate"):
        validate_manifest(data)


def test_shared_product_ledger_path_is_rejected():
    data = manifest()
    data["ledgers"]["codegraph"] = data["ledgers"]["graphify"]
    with pytest.raises(ValidationError, match="unique"):
        validate_manifest(data)


def test_incomplete_run_may_be_recorded_but_cannot_claim_complete():
    data = manifest()
    data["status"] = "RUNNING"
    data["cells"][-1]["status"] = "MISSING"
    data["cells"][-1].pop("identity")
    errors = validate_manifest(data, allow_incomplete=True)
    assert any("missing" in error for error in errors)
    data["status"] = "COMPLETE"
    with pytest.raises(ValidationError, match="not canonical"):
        validate_manifest(data)
