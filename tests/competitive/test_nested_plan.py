"""Pure metadata selector tests; no corpus materialization or benchmarks."""

from copy import deepcopy
from hashlib import sha256
from importlib import import_module

import pytest


def plan(files, requirements):
    # Import inside the test so a missing additive implementation is a RED failure.
    return import_module("bench.competitive.corpus.nested_plan").plan_nested(files, requirements)


def record(path, data, source_id="source"):
    return {
        "source_id": source_id,
        "path": path,
        "sha256": sha256(data).hexdigest(),
        "bytes": len(data),
        "loc": data.count(b"\n"),
    }


def minimum(files=0, loc=0, size=0):
    return {"file_count": files, "loc": loc, "bytes": size}


def test_six_levels_are_deterministic_nested_prefixes_without_mutating_inputs():
    # Catches per-level consumption, input-order dependence, or padding/truncation.
    files = [record("c", b"ccc\n"), record("a", b"a\n"), record("b", b"bb\n")]
    requirements = {
        "L6": minimum(6, 6, 12), "L4": minimum(3, 3, 9),
        "L2": minimum(2, 2, 5), "L1": minimum(1, 1, 2),
        "L5": minimum(4, 4, 10), "L3": minimum(2, 3, 6),
    }
    original = deepcopy((files, requirements))
    result = plan(iter(files), requirements)
    assert (files, requirements) == original
    assert result == plan(reversed(files), dict(reversed(list(requirements.items()))))
    assert list(result["levels"]) == ["L1", "L2", "L3", "L4", "L5", "L6"]
    assert [[f["path"] for f in level["files"]] for level in result["levels"].values()] == [
        ["a"], ["a", "b"], ["a", "b", "c"], ["a", "b", "c"],
        ["a", "b", "c"], ["a", "b", "c"],
    ]
    assert result["levels"]["L3"]["actual"] == minimum(3, 3, 9)
    assert result["levels"]["L3"]["exact"] is False
    assert result["levels"]["L4"]["exact"] is True
    assert result["levels"]["L5"]["deficits"] == minimum(1, 1, 1)
    assert result["levels"]["L6"]["deficits"] == minimum(3, 3, 3)
    assert result["levels"]["L6"]["status"] == "INSUFFICIENT_CAPACITY"
    assert result["status"] == "INSUFFICIENT_CAPACITY"
    assert result["admitted"] is False
    assert result["materialized"] is False


def test_aliases_count_once_per_level_with_canonical_provenance():
    # Catches inflated file counts/bytes from identical contents at different paths.
    files = [record("z", b"x\n"), record("a", b"x\n"), record("b", b"y\n")]
    result = plan(files, {"L1": minimum(2, 2, 4), "L2": minimum(3, 0, 7)})
    assert [f["path"] for f in result["levels"]["L1"]["files"]] == ["a", "b"]
    assert result["levels"]["L2"]["actual"] == minimum(2, 2, 4)
    assert result["levels"]["L2"]["deficits"] == minimum(1, 0, 3)
    assert result == plan(reversed(files), {"L2": minimum(3, 0, 7), "L1": minimum(2, 2, 4)})


def test_satisfied_plan_remains_explicitly_non_admitted():
    result = plan([record("a", b"a\n")], {"L1": minimum(1, 1, 1)})
    assert result["status"] == "PLANNED"
    assert result["levels"]["L1"]["status"] == "PLANNED"
    assert result["levels"]["L1"]["deficits"] == minimum()
    assert result["admitted"] is False
    assert result["materialized"] is False


def test_zero_minima_do_not_consume_a_file_and_decreasing_minima_keep_ancestors():
    result = plan([record("a", b"a")], {
        "L1": minimum(), "L2": minimum(1, 0, 1), "L3": minimum(),
    })
    assert result["levels"]["L1"]["files"] == []
    assert result["levels"]["L2"]["actual"] == minimum(1, 0, 1)
    assert result["levels"]["L3"]["actual"] == minimum(1, 0, 1)


def test_empty_pool_reports_every_requested_level_and_each_deficit():
    result = plan([], {"L1": minimum(1, 2, 3), "L6": minimum(2, 3, 4)})
    assert list(result["levels"]) == ["L1", "L6"]
    assert result["levels"]["L1"]["deficits"] == minimum(1, 2, 3)
    assert result["levels"]["L6"]["deficits"] == minimum(2, 3, 4)


@pytest.mark.parametrize("changes", [
    {"sha256": "not-a-hash"}, {"bytes": 0}, {"bytes": True},
    {"bytes": -1}, {"loc": -1}, {"loc": False}, {"loc": 3},
    {"source_id": ""}, {"path": ""},
])
def test_rejects_invalid_or_empty_file_metadata(changes):
    candidate = record("a", b"x\n") | changes
    with pytest.raises(ValueError):
        plan([candidate], {"L1": minimum()})


def test_rejects_conflicting_totals_for_same_content_hash_even_if_unused():
    a = record("a", b"x\n")
    with pytest.raises(ValueError):
        plan([a, a | {"path": "b", "loc": 0}], {"L1": minimum()})


def test_rejects_conflicting_files_at_same_source_path():
    with pytest.raises(ValueError):
        plan([record("a", b"x"), record("a", b"y")], {"L1": minimum()})


@pytest.mark.parametrize("requirements", [
    {}, {"L7": minimum()}, {"L1": {"file_count": 1}},
    {"L1": minimum() | {"bytes": -1}},
    {"L1": minimum() | {"loc": True}},
    {"L1": minimum() | {"file_count": 1.5}},
])
def test_rejects_unknown_levels_and_malformed_minima(requirements):
    with pytest.raises(ValueError):
        plan([], requirements)


def test_returned_levels_do_not_share_mutable_file_records():
    candidate = record("a", b"a")
    result = plan([candidate], {"L1": minimum(1), "L2": minimum(1)})
    result["levels"]["L1"]["files"][0]["bytes"] = 99
    assert result["levels"]["L2"]["files"][0]["bytes"] == 1
    assert candidate["bytes"] == 1
