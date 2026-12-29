"""Independent, read-only contract for the requirements-bound inventory generation."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "bench/competitive/corpus/canonical-inventory.json"
REPORT = ROOT / "docs/research/provenance-revalidation-wave.md"
DIGEST = "7efa7d314501e6fe3db19bb89a5f08221cb00917ff0ca00def71d379f8599670"
SOURCE_IDS = {"graphify", "codegraph", "headroom", "pm-skills", "rtk", "skills", "superpowers"}
FIELDS = {"url", "license", "rationale", "eligibility_policy"}


def _contract():
    text = REPORT.read_text(encoding="utf-8")
    return json.loads(text.split("```json\n", 1)[1].split("```", 1)[0])


def _assert_pin_result(result, sources):
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["status"] == "PASS"
    rows = payload["sources"]
    assert len(rows) == 7
    assert {row["source_id"] for row in rows} == SOURCE_IDS
    for row in rows:
        source = sources[row["source_id"]]
        assert row["status"] == "PASS"
        assert row["commit"] == source["commit"]
        assert row["computed_tree_sha256"] == source["tree_sha256"]
        assert row["expected_tree_sha256"] == source["tree_sha256"]


def test_report_contract_is_generation_bound_and_fail_closed():
    contract = _contract()
    assert contract["inventory_sha256"] == DIGEST
    assert contract["canonical_runs_required"] == 2
    assert contract["canonical_status"] == "PASS"
    assert contract["canonical_exit"] == 0
    assert set(contract["source_ids"]) == SOURCE_IDS
    assert set(contract["required_inventory_fields"]) == FIELDS
    assert contract["missing_inventory_fields"] == 28
    assert contract["rationale"] == "MISSING"
    assert contract["eligibility"] == "NOT_REVIEWED"
    assert contract["license_scope"] == "REVIEW_REQUIRED"
    assert contract["rtk_bsl_scope"] == "REVIEW_REQUIRED"
    assert contract["admission"] == "BLOCKED"


def test_live_inventory_missing_fields_are_not_approval():
    assert hashlib.sha256(INVENTORY.read_bytes()).hexdigest() == DIGEST
    inventory = json.loads(INVENTORY.read_bytes())
    sources = inventory["sources"]
    assert len(sources) == 7
    assert {source["source_id"] for source in sources} == SOURCE_IDS
    missing = [(source["source_id"], field) for source in sources for field in FIELDS
               if not source.get(field)]
    assert len(missing) == 28
    assert all(not source.get("eligibility") for source in sources)
    assert inventory["requirements_binding"]["scope"] == "required_minima_only_not_admission"


def test_canonical_pass_exit_zero_twice_with_all_seven_pins():
    before = INVENTORY.read_bytes()
    assert hashlib.sha256(before).hexdigest() == DIGEST
    sources = {source["source_id"]: source for source in json.loads(before)["sources"]}
    outputs = []
    for _ in range(2):
        assert INVENTORY.read_bytes() == before
        result = subprocess.run(
            [str(ROOT / ".venv/bin/python"), "-m",
             "bench.competitive.corpus.allocate_admitted",
             "bench/competitive/corpus/canonical-inventory.json", "--validate"],
            cwd=ROOT, capture_output=True, text=True, check=False, timeout=180,
        )
        _assert_pin_result(result, sources)
        outputs.append(json.loads(result.stdout))
        assert INVENTORY.read_bytes() == before
    assert outputs[0] == outputs[1]


@pytest.mark.parametrize("status,exit_code", [("PASS", 2), ("FAIL", 0), ("BLOCKED", 0)])
def test_status_exit_mismatch_never_counts_as_pin_pass(status, exit_code):
    result = subprocess.CompletedProcess([], exit_code, json.dumps({"status": status}))
    with pytest.raises(AssertionError):
        _assert_pin_result(result, {})
