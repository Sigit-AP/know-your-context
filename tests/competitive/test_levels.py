import json

from bench.competitive.levels import LEVELS, admission_check, escalation_above_l4, serialize_levels


def test_exactly_six_ordered_levels():
    assert [level.level_id for level in LEVELS] == ["L1", "L2", "L3", "L4", "L5", "L6"]


def test_workload_and_resource_requirements_are_monotonic():
    fields = (
        lambda x: x.corpus.file_count,
        lambda x: x.corpus.loc,
        lambda x: x.corpus.bytes,
        lambda x: x.concurrency,
        lambda x: x.queries.total,
        lambda x: x.resources.physical_cores,
        lambda x: x.resources.ram_bytes,
        lambda x: x.resources.free_disk_bytes,
    )
    for field in fields:
        values = [field(level) for level in LEVELS]
        assert values == sorted(values)
    assert LEVELS[4].escalation_step == 1
    assert LEVELS[5].escalation_step == 2


def test_contracts_are_real_and_have_no_placeholder_or_dummy_flags():
    for level in LEVELS:
        assert level.real_workload is True
        assert level.corpus.materialized is True
        assert level.corpus.manifest
        assert level.corpus.file_count > 0
        assert level.corpus.loc > 0
        assert level.corpus.bytes > 0
        assert "placeholder" not in level.serialize().lower()
        assert "dummy" not in level.serialize().lower()
    assert all(level.level_id in {"L5", "L6"} for level in escalation_above_l4())


def test_l5_and_l6_are_two_explicit_escalation_levels_above_l4():
    l5, l6 = escalation_above_l4()
    assert l5.escalation_from == l6.escalation_from == "L4"
    assert l5.corpus.file_count > LEVELS[3].corpus.file_count
    assert l6.corpus.file_count > l5.corpus.file_count
    assert l5.concurrency > LEVELS[3].concurrency
    assert l6.concurrency > l5.concurrency


def test_admission_requires_real_exact_equal_level_workload():
    level = LEVELS[0]
    observed = {
        "corpus_real": True,
        "materialized": True,
        "file_count": level.corpus.file_count,
        "loc": level.corpus.loc,
        "bytes": level.corpus.bytes,
        "concurrency": level.concurrency,
        "query_count": level.queries.total,
        "physical_cores": level.resources.physical_cores,
        "ram_bytes": level.resources.ram_bytes,
        "free_disk_bytes": level.resources.free_disk_bytes,
    }
    assert admission_check(level, observed) == (True, ())
    observed["query_count"] += 1
    admitted, reasons = admission_check(level, observed)
    assert not admitted
    assert "query_count must equal contract (10)" in reasons


def test_admission_fails_closed_for_synthetic_or_missing_resources():
    admitted, reasons = admission_check("L6", {"corpus_real": False, "materialized": False})
    assert not admitted
    assert "corpus must be real and materialized" in reasons
    assert any(reason.startswith("ram_bytes") for reason in reasons)


def test_serialization_is_deterministic_canonical_json():
    first = serialize_levels()
    assert first == serialize_levels()
    assert first == json.dumps(json.loads(first), sort_keys=True, separators=(",", ":"))
    assert first.startswith("[") and first.endswith("]")
