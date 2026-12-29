"""Read-only contract binding checks; requirements are not admission evidence."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest
from bench.competitive.levels import LEVELS, admission_check, serialize_levels

ROOT = Path(__file__).parents[2]
CANONICAL = ROOT / "bench/competitive/corpus/canonical-inventory.json"
SOURCE = "bench/competitive/levels.py"
TOTAL_KEYS = ("file_count", "loc", "bytes")


def _canonical_sha256(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _validate_requirements(document):
    """Fail closed on missing, stale, or weakened metadata without source traversal."""
    expected = {
        level.level_id: {key: getattr(level.corpus, key) for key in TOTAL_KEYS}
        for level in LEVELS
    }
    assert document.get("requirements") == expected, "requirements differ from levels.py"
    # bool compares equal to int in Python, but is not valid numeric metadata.
    assert all(
        type(value) is int
        for row in document["requirements"].values()
        for value in row.values()
    ), "requirements must be integers"
    binding = document.get("requirements_binding", {})
    assert binding == {
        "generation": 1,
        "version": "competitive-workload-contract.v1",
        "source": SOURCE,
        "source_sha256": hashlib.sha256((ROOT / SOURCE).read_bytes()).hexdigest(),
        "serialized_sha256": hashlib.sha256(serialize_levels().encode("utf-8")).hexdigest(),
        "requirements_sha256": _canonical_sha256(expected),
        "scope": "required_minima_only_not_admission",
    }, "requirements binding missing or stale"
    assert type(binding["generation"]) is int


def _inventory():
    return json.loads(CANONICAL.read_text(encoding="utf-8"))


def test_canonical_inventory_requirements_match_all_six_executable_contracts():
    _validate_requirements(_inventory())


@pytest.mark.parametrize("level_id", [level.level_id for level in LEVELS])
@pytest.mark.parametrize("key", TOTAL_KEYS)
def test_changed_or_missing_requirement_fails_closed(level_id, key):
    document = _inventory()
    document["requirements"][level_id][key] -= 1
    with pytest.raises(AssertionError, match="requirements differ"):
        _validate_requirements(document)
    del document["requirements"][level_id][key]
    with pytest.raises(AssertionError, match="requirements differ"):
        _validate_requirements(document)


@pytest.mark.parametrize("level_id", [level.level_id for level in LEVELS])
def test_missing_level_fails_closed(level_id):
    document = _inventory()
    del document["requirements"][level_id]
    with pytest.raises(AssertionError, match="requirements differ"):
        _validate_requirements(document)


@pytest.mark.parametrize("key", [
    "generation", "version", "source", "source_sha256", "serialized_sha256",
    "requirements_sha256", "scope",
])
def test_missing_or_stale_binding_fails_closed(key):
    document = _inventory()
    del document["requirements_binding"][key]
    with pytest.raises(AssertionError, match="binding missing or stale"):
        _validate_requirements(document)
    document = _inventory()
    document["requirements_binding"][key] = "stale"
    with pytest.raises(AssertionError, match="binding missing or stale"):
        _validate_requirements(document)


@pytest.mark.parametrize("invalid", [None, {}, {"L7": {"file_count": 1, "loc": 1, "bytes": 1}}])
def test_missing_or_unknown_requirements_fail_closed(invalid):
    document = _inventory()
    document["requirements"] = invalid
    with pytest.raises(AssertionError, match="requirements differ"):
        _validate_requirements(document)


def test_missing_binding_fails_closed():
    document = _inventory()
    del document["requirements_binding"]
    with pytest.raises(AssertionError, match="binding missing or stale"):
        _validate_requirements(document)


def test_boolean_generation_is_not_an_integer_version():
    document = _inventory()
    document["requirements_binding"]["generation"] = True
    with pytest.raises(AssertionError):
        _validate_requirements(document)


def test_requirement_metadata_does_not_admit_or_materialize_any_level():
    document = _inventory()
    assert set(document) == {
        "schema", "sources", "requirements", "hash_algorithm", "requirements_binding",
    }
    for level in LEVELS:
        # Required corpus minima alone are not observations of real materialization,
        # exact queries/concurrency, or host resources.
        admitted, reasons = admission_check(level, copy.deepcopy(document["requirements"][level.level_id]))
        assert not admitted
        assert "corpus must be real and materialized" in reasons
        assert any(reason.startswith("query_count") for reason in reasons)
        assert any(reason.startswith("ram_bytes") for reason in reasons)
