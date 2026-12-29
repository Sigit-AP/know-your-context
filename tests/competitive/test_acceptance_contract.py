"""Independent Wave Build 0 acceptance oracle; NOT benchmark evidence.

Only tiny, explicitly artificial contract records are used. No harness, product,
competitor, network, or corpus generator is invoked. Passing these tests proves
this review oracle rejects the listed bad claims, not that any product wins.
The implementation under review must later be cross-checked against this oracle.
"""

from __future__ import annotations

import importlib.util
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from statistics import median
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
LEVELS = tuple(f"L{i}" for i in range(1, 7))
PRODUCTS = ("kyc", "graphify", "codegraph")
OPPONENTS = ("graphify", "codegraph")
EXPECTED_CELLS = {(level, product) for level in LEVELS for product in PRODUCTS}
IDENTITY = ("run_id", "head", "harness_sha256", "corpus_sha256", "query_sha256", "mode", "host")


def _require_complete_matrix(cells: list[dict[str, Any]]) -> None:
    """Set equality alone misses duplicate canonical rows; check multiplicity too."""
    selected = [cell for cell in cells if cell.get("canonical") is True]
    counts = Counter((cell["level"], cell["product"]) for cell in selected)
    assert set(counts) == EXPECTED_CELLS, "exact L1-L6 x three-product matrix required"
    assert all(count == 1 for count in counts.values()), "duplicate canonical cell"
    assert all(cell.get("status") == "COMPLETE" for cell in selected), "incomplete cell"


def _require_claim_evidence(record: dict[str, Any]) -> None:
    """Review-side minimum only; path/digest truth requires the artifact audit."""
    assert record["opponent"] in OPPONENTS, "separate opponent required"
    assert record["level"] in LEVELS
    assert record["evidence_kind"] == "measured", "dummy/smoke/placeholder is not evidence"
    assert record["metric"] and record["unit"] and record["formula"]
    assert record["preregistered"] is True
    assert record["guardrails_pass"] is True
    assert record["reviewer"] != record["author"], "implementer cannot self-approve"
    assert record["reviewer"] and record["author"]
    assert record["review_decision"] == "PASS" and not record["open_blockers"]
    assert record["review_artifact"], "review prose alone is insufficient"
    for side in ("kyc", record["opponent"]):
        runs = record["samples"][side]
        assert len(runs) >= 3, "three repeated clean runs per side required"
        assert len({sample["attempt_id"] for sample in runs}) == len(runs), "reused attempt"
        assert len({sample["artifact"] for sample in runs}) == len(runs), "reused artifact"
        for sample in runs:
            assert all(sample[key] == record[key] for key in IDENTITY), "mixed identity/window"
            assert sample["clean"] is True and sample["fresh_store"] is True
            assert sample["exit_code"] == 0 and sample["errors"] == 0 and sample["kills"] == 0
            assert sample["timeouts"] == 0 and sample["truncated"] is False
            assert sample["expected_queries"] > 0
            assert sample["completed_queries"] == sample["expected_queries"], "partial workload"
            assert sample["command"] and sample["stdout"] and sample["stderr"]
            assert sample["artifact"] and sample["artifact_sha256"]
            assert sample["started_at"] and sample["ended_at"]
            assert Decimal(str(sample["value"])).is_finite(), "non-finite metric"
            assert sample["value"] >= 0


def _improvement_percent(ours: Decimal, baseline: Decimal, formula: str) -> Decimal | None:
    """500% improvement is 6x, NOT 5x. Savings and speedup are different units."""
    if formula == "higher_gain":
        return None if baseline == 0 else (ours / baseline - 1) * 100
    if formula == "lower_speedup_gain":
        return None if ours == 0 else (baseline / ours - 1) * 100
    if formula == "lower_reduction":
        return None if baseline == 0 else (1 - ours / baseline) * 100
    raise AssertionError("unregistered formula")


def _claim_delta(record: dict[str, Any]) -> Decimal | None:
    _require_claim_evidence(record)
    ours = median(Decimal(str(s["value"])) for s in record["samples"]["kyc"])
    theirs = median(Decimal(str(s["value"])) for s in record["samples"][record["opponent"]])
    return _improvement_percent(ours, theirs, record["formula"])


def _example_record() -> dict[str, Any]:
    """Artificial unit-test input, never a measured product result."""
    record: dict[str, Any] = {
        "opponent": "graphify",
        "level": "L1",
        "evidence_kind": "measured",
        "metric": "query_p50_ms",
        "unit": "ms",
        "formula": "lower_speedup_gain",
        "preregistered": True,
        "guardrails_pass": True,
        "reviewer": "reviewer-B",
        "author": "author-A",
        "review_decision": "PASS",
        "open_blockers": [],
        "review_artifact": "unit-test-only/review.json",
        "run_id": "unit-test-only",
        "head": "test-head",
        "harness_sha256": "test-harness",
        "corpus_sha256": "test-corpus",
        "query_sha256": "test-queries",
        "mode": "cli",
        "host": "test-host",
        "samples": {},
    }
    for side, value in (("kyc", 10), ("graphify", 60)):
        record["samples"][side] = [
            {
                **{key: record[key] for key in IDENTITY},
                "attempt_id": f"{side}-{i}",
                "clean": True,
                "fresh_store": True,
                "exit_code": 0,
                "errors": 0,
                "kills": 0,
                "timeouts": 0,
                "truncated": False,
                "expected_queries": 10,
                "completed_queries": 10,
                "command": ["unit-test-only"],
                "stdout": "unit-test-only/stdout",
                "stderr": "unit-test-only/stderr",
                "artifact": f"unit-test-only/{side}-{i}",
                "artifact_sha256": "test-digest",
                "started_at": "test-start",
                "ended_at": "test-end",
                "value": value,
            }
            for i in range(3)
        ]
    return record


def test_exact_matrix_accepts_18_unique_cells_and_preserves_failed_attempts():
    cells = [
        {"level": level, "product": product, "canonical": True, "status": "COMPLETE"}
        for level, product in sorted(EXPECTED_CELLS)
    ]
    _require_complete_matrix(cells + [{"canonical": False, "status": "INVALID"}])
    assert len(cells) == 18


@pytest.mark.parametrize("defect", ["missing_L6", "duplicate", "extra_level", "wrong_product", "incomplete"])
def test_matrix_rejects_inexact_cells(defect):
    cells = [
        {"level": level, "product": product, "canonical": True, "status": "COMPLETE"}
        for level, product in sorted(EXPECTED_CELLS)
    ]
    if defect == "missing_L6":
        cells = [cell for cell in cells if cell["level"] != "L6"]
    elif defect == "duplicate":
        cells.append(dict(cells[0]))
    elif defect == "extra_level":
        cells.append({**cells[0], "level": "L7"})
    elif defect == "wrong_product":
        cells[0]["product"] = "combined-opponents"
    else:
        cells[0]["status"] = "BELUM TERUKUR"
    with pytest.raises(AssertionError):
        _require_complete_matrix(cells)


@pytest.mark.parametrize("kind", ["dummy", "smoke", "placeholder", "synthetic-as-real", "historical"])
def test_no_dummy_smoke_or_historical_claim(kind):
    record = _example_record()
    record["evidence_kind"] = kind
    with pytest.raises(AssertionError, match="not evidence"):
        _claim_delta(record)


@pytest.mark.parametrize(
    "field,value",
    [
        ("clean", False),
        ("fresh_store", False),
        ("exit_code", 1),
        ("errors", 1),
        ("kills", 1),
        ("timeouts", 1),
        ("completed_queries", 9),
        ("expected_queries", 0),
        ("truncated", True),
        ("command", []),
        ("artifact_sha256", ""),
        ("stdout", ""),
        ("stderr", ""),
        ("value", float("inf")),
        ("value", -1),
    ],
)
def test_contamination_censoring_partial_work_and_missing_evidence_block_claim(field, value):
    record = _example_record()
    record["samples"]["graphify"][0][field] = value
    with pytest.raises(AssertionError):
        _claim_delta(record)


@pytest.mark.parametrize("field", IDENTITY)
def test_mixed_windows_modes_corpora_and_stale_heads_block_claim(field):
    record = _example_record()
    record["samples"]["kyc"][0][field] = "different"
    with pytest.raises(AssertionError, match="mixed identity"):
        _claim_delta(record)


@pytest.mark.parametrize("defect", ["one_run", "duplicate_attempt", "duplicate_artifact"])
def test_repetitions_must_be_real_distinct_attempts(defect):
    record = _example_record()
    runs = record["samples"]["kyc"]
    if defect == "one_run":
        record["samples"]["kyc"] = runs[:1]
    else:
        key = "attempt_id" if defect == "duplicate_attempt" else "artifact"
        runs[1][key] = runs[0][key]
    with pytest.raises(AssertionError):
        _claim_delta(record)


@pytest.mark.parametrize(
    "field,value",
    [
        ("reviewer", "author-A"),
        ("review_decision", "FAIL"),
        ("review_artifact", ""),
        ("open_blockers", ["arithmetic mismatch"]),
        ("preregistered", False),
        ("guardrails_pass", False),
        ("opponent", "combined"),
    ],
)
def test_independent_review_preregistration_and_guardrails_are_fail_closed(field, value):
    record = _example_record()
    record[field] = value
    with pytest.raises(AssertionError):
        _claim_delta(record)


@pytest.mark.parametrize(
    "ours,baseline,formula,expected",
    [
        (60, 10, "higher_gain", 500),
        (50, 10, "higher_gain", 400),
        (10, 60, "lower_speedup_gain", 500),
        (10, 50, "lower_speedup_gain", 400),
        (10, 60, "lower_reduction", Decimal(250) / 3),
        (0, 10, "lower_reduction", 100),
        (10, 0, "higher_gain", None),
        (0, 10, "lower_speedup_gain", None),
        (0, 0, "lower_reduction", None),
    ],
)
def test_per_metric_500_percent_arithmetic(ours, baseline, formula, expected):
    actual = _improvement_percent(Decimal(ours), Decimal(baseline), formula)
    if expected is None:
        assert actual is None  # never infinity or a fabricated percent
    else:
        assert actual is not None
        assert abs(actual - Decimal(expected)) < Decimal("1e-24")


def test_pairwise_numbers_never_average_opponents_or_metrics():
    graphify = _example_record()
    codegraph = deepcopy(graphify)
    codegraph["opponent"] = "codegraph"
    codegraph["samples"]["codegraph"] = codegraph["samples"].pop("graphify")
    for sample in codegraph["samples"]["codegraph"]:
        sample["value"] = 20
    assert {"graphify": _claim_delta(graphify), "codegraph": _claim_delta(codegraph)} == {
        "graphify": Decimal(500),
        "codegraph": Decimal(100),
    }
    # A 500% Graphify metric cannot authorize a 500% CodeGraph or overall claim.


def test_median_prevents_cherry_picking_the_fastest_sample():
    record = _example_record()
    for sample, value in zip(record["samples"]["kyc"], [1, 20, 30], strict=True):
        sample["value"] = value
    assert _claim_delta(record) == Decimal(200)


def _wave0_verifier():
    spec = importlib.util.spec_from_file_location("independent_wave0", ROOT / "bench/competitive/verifier.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _wave0_manifest():
    identity = {
        "head": "a" * 40,
        "corpus_sha256": "b" * 64,
        "harness_sha256": "c" * 64,
        "hardware": "unit-test-only",
        "command": ["unit-test-only"],
        "exit_code": 0,
        "started_at": "2026-11-22T00:00:00Z",
        "ended_at": "2026-11-22T00:00:01Z",
    }
    return {
        "schema": "wave0-competitive-manifest.v1",
        "status": "COMPLETE",
        "run_id": "unit-test-only",
        "identity": identity,
        "ledgers": {"graphify": "graphify.jsonl", "codegraph": "codegraph.jsonl"},
        "cells": [
            {
                "level": level,
                "product": product,
                "run_id": "unit-test-only",
                "status": "OK",
                "identity": dict(identity),
                "raw_output": f"{level}/{product}.json",
                "raw_sha256": "d" * 64,
                "metrics": {"query_count": 1, "error_count": 0},
            }
            for level, product in sorted(EXPECTED_CELLS)
        ],
    }


def test_implementation_rejects_shared_competitor_ledger():
    verifier = _wave0_verifier()
    data = _wave0_manifest()
    data["ledgers"]["codegraph"] = data["ledgers"]["graphify"]
    with pytest.raises(verifier.ValidationError):
        verifier.validate_manifest(data)


def test_implementation_rejects_success_status_with_nonzero_exit():
    verifier = _wave0_verifier()
    data = _wave0_manifest()
    data["identity"]["exit_code"] = 1
    for cell in data["cells"]:
        cell["identity"]["exit_code"] = 1
    with pytest.raises(verifier.ValidationError):
        verifier.validate_manifest(data)


def test_implementation_rejects_error_count_exceeding_denominator():
    verifier = _wave0_verifier()
    data = _wave0_manifest()
    data["cells"][0]["metrics"]["error_count"] = 2
    with pytest.raises(verifier.ValidationError):
        verifier.validate_manifest(data)


def test_plan_retains_explicit_no_dummy_reviewer_and_kill_gates():
    plan = (ROOT / "docs/plans/finish-2-competitive-verdict.md").read_text()
    for clause in (
        "No-dummy/no-smoke/no-false-claim gate",
        "Independent review/audit",
        "two consecutive iterations",
        "root cause remains unconfirmed",
        "safety/correctness guardrail",
        "Stop the run",
        "18 canonical raw cells",
    ):
        assert clause in plan, f"missing acceptance clause: {clause}"
    loop = (ROOT / "docs/plans/finish-1-2-loop-engineering-operating-plan.md").read_text()
    for clause in ("loop-pause-all", "no source mutation", "No implementer may be its own verifier"):
        assert clause in loop, f"missing operating boundary: {clause}"
