"""Fair-share interleave selector tests; metadata only, no corpus or disk access."""

from copy import deepcopy
from hashlib import sha256
from importlib import import_module

import pytest


def plan(files, requirements):
    # Import inside the test so a missing additive implementation is a RED failure.
    return import_module("bench.competitive.corpus.fair_share_plan").plan_fair_share(
        files, requirements
    )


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


def body(n, seed=b"x"):
    """n newlines, n+? bytes; distinct content per seed/value."""
    return seed * n + b"\n" * n


def sources_of(level):
    return {f["source_id"] for f in level["files"]}


def counts_of(level):
    return {name: row["file_count"] for name, row in level["by_source"].items() if row["file_count"]}


# --- the defect the ruling fixes -------------------------------------------------


def test_sorts_first_source_with_ample_pool_still_represents_every_source():
    # The exact blocker: 'codegraph' sorts first and alone satisfies the minimum.
    files = [record(f"a{n:03d}", body(5, b"c"), source_id="codegraph") for n in range(20)]
    files.append(record("g1", body(5, b"g"), source_id="graphify"))
    files.append(record("h1", body(5, b"h"), source_id="headroom"))
    level = plan(files, {"L1": minimum(3, 3, 3)})["levels"]["L1"]
    assert [f["source_id"] for f in level["files"]] == ["codegraph", "graphify", "headroom"]
    assert level["by_source"]["codegraph"]["file_count"] == 1
    assert level["by_source"]["graphify"]["file_count"] == 1
    assert level["by_source"]["headroom"]["file_count"] == 1
    assert level["degenerate_single_source"] is False
    assert level["degenerate_source_id"] is None


def test_rounds_give_equal_file_shares_while_every_source_has_content():
    files = []
    for source in ("alpha", "beta", "gamma"):
        files += [record(f"{n:02d}", body(n + 1, source[:1].encode()), source_id=source)
                  for n in range(10)]
    result = plan(files, {"L1": minimum(9)})
    level = result["levels"]["L1"]
    assert counts_of(level) == {"alpha": 3, "beta": 3, "gamma": 3}
    # Every round contributes one file per source, so order is a stable rotation.
    assert [f["source_id"] for f in level["files"]] == [
        "alpha", "beta", "gamma", "alpha", "beta", "gamma", "alpha", "beta", "gamma",
    ]


def test_exhausted_source_is_explicit_and_degenerate_level_is_named():
    # beta's only content duplicates alpha's, so beta has no unique content to give.
    files = [record(f"a{n}", body(n + 1, b"A"), source_id="alpha") for n in range(4)]
    files.append(record("b1", body(1, b"A"), source_id="beta"))
    result = plan(files, {"L1": minimum(3), "L2": minimum(5)})
    first = result["levels"]["L1"]
    assert counts_of(first) == {"alpha": 3}
    assert first["by_source"]["beta"]["file_count"] == 0
    assert first["by_source"]["beta"]["exhausted"] is True
    assert first["degenerate_single_source"] is True
    assert first["degenerate_source_id"] == "alpha"
    assert result["levels"]["L2"]["deficits"] == minimum(1)


def test_partially_exhausted_source_stops_but_level_completes_from_the_rest():
    files = [record(f"b{n}", body(n + 1, b"B"), source_id="beta") for n in range(2)]
    files += [record(f"a{n:02d}", body(n + 1, b"A"), source_id="alpha") for n in range(10)]
    level = plan(files, {"L1": minimum(6)})["levels"]["L1"]
    assert counts_of(level) == {"alpha": 4, "beta": 2}
    assert level["by_source"]["beta"]["exhausted"] is True
    assert level["by_source"]["alpha"]["exhausted"] is False
    assert level["degenerate_single_source"] is False
    assert level["status"] == "PLANNED"


# --- nesting, dedup, arithmetic --------------------------------------------------


def test_levels_nest_and_files_are_single_consistent_projections():
    files = []
    for source in ("alpha", "beta"):
        files += [record(f"{n:02d}", body(n + 1, source[:1].encode()), source_id=source)
                  for n in range(8)]
    result = plan(files, {"L1": minimum(4), "L2": minimum(10), "L3": minimum(12)})
    keys = [[(f["source_id"], f["path"]) for f in result["levels"][lv]["files"]]
            for lv in ("L1", "L2", "L3")]
    assert keys[0] == keys[1][:4] == keys[2][:4]
    assert keys[1] == keys[2][:10]
    totals = [result["levels"][lv]["actual"] for lv in ("L1", "L2", "L3")]
    assert totals[0]["file_count"] < totals[1]["file_count"] < totals[2]["file_count"]
    assert totals[0]["bytes"] <= totals[1]["bytes"] <= totals[2]["bytes"]


def test_identical_content_counts_once_per_level_but_may_appear_in_every_level():
    files = [
        record("a", b"same\n", source_id="alpha"),
        record("b", b"same\n", source_id="beta"),
        record("c", b"other\n", source_id="beta"),
    ]
    result = plan(files, {"L1": minimum(1), "L2": minimum(3)})
    first = result["levels"]["L1"]["files"]
    assert [(f["source_id"], f["path"]) for f in first] == [("alpha", "a")]
    second = result["levels"]["L2"]
    assert second["actual"] == minimum(2, 2, 11)  # 5 + 6 bytes, two raw newlines
    assert second["deficits"] == minimum(1, 0, 0)
    assert second["files"][0] == first[0]  # reuse across levels is expected
    assert [(f["source_id"], f["path"]) for f in second["files"]] == [("alpha", "a"), ("beta", "c")]


def test_short_total_capacity_reports_componentwise_deficits():
    files = [record("a", b"ab\n"), record("b", b"cd\n")]
    level = plan(files, {"L1": minimum(5, 10, 40)})["levels"]["L1"]
    assert level["actual"] == minimum(2, 2, 6)
    assert level["deficits"] == minimum(3, 8, 34)
    assert level["exact"] is False
    assert level["status"] == "INSUFFICIENT_CAPACITY"


def test_overshoot_is_reported_as_observed_not_disguised_as_exact():
    files = [record("a", b"x" * 50 + b"\n" * 10)]
    level = plan(files, {"L1": minimum(1, 1, 1)})["levels"]["L1"]
    assert level["actual"] == minimum(1, 10, 60)
    assert level["deficits"] == minimum()
    assert level["exact"] is False
    assert level["status"] == "PLANNED"


def test_by_source_totals_sum_exactly_to_level_totals():
    files = []
    for source in ("alpha", "beta", "gamma"):
        files += [record(f"{n:02d}", body(n + 3, source[:1].encode()), source_id=source)
                  for n in range(7)]
    result = plan(files, {"L1": minimum(5), "L2": minimum(13), "L3": minimum(21)})
    for name, level in result["levels"].items():
        assert sum(row["file_count"] for row in level["by_source"].values()) == (
            level["actual"]["file_count"]
        ), name
        assert sum(row["loc"] for row in level["by_source"].values()) == level["actual"]["loc"]
        assert sum(row["bytes"] for row in level["by_source"].values()) == level["actual"]["bytes"]
        assert [row["file_count"] for row in level["by_source"].values()] == [
            sum(1 for f in level["files"] if f["source_id"] == source)
            for source in level["by_source"]
        ]


def test_by_source_lists_every_pooled_source_even_when_it_contributes_nothing():
    files = [record("a", b"a\n", source_id="alpha"), record("z", b"z\n", source_id="zeta")]
    level = plan(files, {"L1": minimum(1)})["levels"]["L1"]
    assert list(level["by_source"]) == ["alpha", "zeta"]
    assert level["by_source"]["zeta"]["file_count"] == 0
    # Not exhausted by content: it still had one unused unique file at this level.
    assert level["by_source"]["zeta"]["exhausted"] is False
    assert level["by_source"]["zeta"]["unique_content_available"] == 1
    assert level["by_source"]["zeta"]["pool_file_count"] == 1


# --- determinism and input hygiene ----------------------------------------------


def test_output_is_deterministic_across_reordered_inputs_and_level_order():
    files = []
    for source in ("gamma", "alpha", "beta"):
        files += [record(f"{n:02d}", body(n + 2, source[:1].encode()), source_id=source)
                  for n in range(6)]
    requirements = {"L1": minimum(4, 3, 10), "L2": minimum(11, 20, 90), "L3": minimum(30)}
    result = plan(iter(files), requirements)
    shuffled = files[7:] + files[:7]
    reversed_levels = dict(reversed(list(requirements.items())))
    assert result == plan(shuffled, reversed_levels)
    assert list(result["levels"]) == ["L1", "L2", "L3"]


def test_inputs_are_not_mutated_and_levels_do_not_share_file_records():
    candidate = record("a", b"a\n")
    files = [candidate]
    requirements = {"L1": minimum(1), "L2": minimum(1)}
    original = deepcopy((files, requirements))
    result = plan(files, requirements)
    assert (files, requirements) == original
    result["levels"]["L1"]["files"][0]["bytes"] = 99
    assert result["levels"]["L2"]["files"][0]["bytes"] == 2
    assert candidate["bytes"] == 2


def test_plan_is_never_admitted_or_materialized():
    result = plan([record("a", b"a\n")], {"L1": minimum(1, 1, 2)})
    assert result["levels"]["L1"]["status"] == "PLANNED"
    assert result["status"] == "PLANNED"
    assert result["admitted"] is False
    assert result["materialized"] is False
    assert result["policy_version"] == "fair-share-interleave.v1"


def test_zero_minima_select_nothing_and_deeper_minima_keep_the_prefix():
    result = plan([record("a", b"a")], {"L1": minimum(), "L2": minimum(1, 0, 1), "L3": minimum()})
    assert result["levels"]["L1"]["files"] == []
    assert result["levels"]["L1"]["degenerate_single_source"] is False
    assert result["levels"]["L2"]["actual"] == minimum(1, 0, 1)
    assert result["levels"]["L3"]["actual"] == minimum(1, 0, 1)


def test_empty_pool_reports_every_level_without_a_degenerate_source_name():
    result = plan([], {"L1": minimum(1, 2, 3), "L4": minimum(2, 3, 4)})
    assert list(result["levels"]) == ["L1", "L4"]
    assert result["levels"]["L1"]["deficits"] == minimum(1, 2, 3)
    assert result["levels"]["L1"]["by_source"] == {}
    assert result["levels"]["L1"]["degenerate_single_source"] is False
    assert result["levels"]["L1"]["degenerate_source_id"] is None
    assert result["status"] == "INSUFFICIENT_CAPACITY"


# --- rejected input --------------------------------------------------------------


@pytest.mark.parametrize("changes", [
    {"sha256": "not-a-hash"}, {"sha256": "A" * 64}, {"bytes": 0}, {"bytes": -1},
    {"bytes": True}, {"loc": -1}, {"loc": False}, {"loc": 3}, {"bytes": 1.5},
    {"source_id": ""}, {"path": ""}, {"source_id": 7},
])
def test_rejects_invalid_or_empty_file_metadata(changes):
    with pytest.raises(ValueError):
        plan([record("a", b"x\n") | changes], {"L1": minimum()})


def test_rejects_conflicting_totals_for_one_hash_and_conflicting_paths():
    good = record("a", b"x\n")
    with pytest.raises(ValueError):
        plan([good, good | {"path": "b", "loc": 0}], {"L1": minimum()})
    with pytest.raises(ValueError):
        plan([record("a", b"x"), record("a", b"y")], {"L1": minimum()})


def test_rejects_identical_duplicate_rows_only_when_totals_conflict():
    row = record("a", b"x\n")
    level = plan([row, dict(row)], {"L1": minimum(1, 1, 2)})["levels"]["L1"]
    assert level["actual"] == minimum(1, 1, 2)


@pytest.mark.parametrize("requirements", [
    {}, {"L7": minimum()}, {"l1": minimum()}, {"L1": {"file_count": 1}},
    {"L1": minimum() | {"bytes": -1}}, {"L1": minimum() | {"loc": True}},
    {"L1": minimum() | {"file_count": 1.5}}, None, [],
])
def test_rejects_unknown_levels_and_malformed_minima(requirements):
    with pytest.raises(ValueError):
        plan([], requirements)


def test_rejects_non_mapping_records():
    with pytest.raises(ValueError):
        plan([("a", "b")], {"L1": minimum()})
