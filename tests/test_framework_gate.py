"""Tests for tools/framework_gate.py.

Each test names the ledger entry it protects. A test that passes for the wrong
reason is worse than no test, so each violation test also asserts the rule id.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "tools" / "framework_gate.py"

sys.path.insert(0, str(ROOT))

from tools.framework_gate import evaluate  # noqa: E402


def _base(**overrides: object) -> dict[str, object]:
    record: dict[str, object] = {
        "task_id": "T-1",
        "kind": "build",
        "objective": "Reduce artifact bytes below the graphify reference without changing read behaviour.",
        "scope": ["src/know_your_context/store.py", "tests/test_store_v9.py"],
        "files_touched": ["src/know_your_context/store.py", "tests/test_store_v9.py"],
        "dod": [
            {
                "id": "D1",
                "check": "v9 tests green",
                "command": ".venv/bin/pytest -q tests/test_store_v9.py",
                "evidence": "21 passed, exit 0",
                "status": "pass",
            }
        ],
    }
    record.update(overrides)
    return record


def _rules(record: dict[str, object]) -> set[str]:
    return {violation.rule for violation in evaluate(record).violations}


def test_clean_record_passes() -> None:
    assert evaluate(_base()).ok


def test_missing_field_is_a_violation_not_a_crash() -> None:
    record = _base()
    del record["scope"]
    assert "missing_field" in _rules(record)


def test_objective_must_be_one_sentence() -> None:
    record = _base(objective="x" * 250)
    assert "objective_too_long" in _rules(record)


def test_dod_item_without_command_is_rejected() -> None:
    """PM: 'tests pass' is not verifiable."""
    record = _base(
        dod=[{"id": "D1", "check": "tests pass", "status": "pass", "evidence": "ok"}]
    )
    assert "dod_item_without_command" in _rules(record)


def test_pass_without_evidence_is_rejected() -> None:
    """L-005: a gate that ran zero times looks like a pass."""
    record = _base(
        dod=[
            {
                "id": "D1",
                "check": "green",
                "command": ".venv/bin/pytest -q tests/x.py",
                "status": "pass",
            }
        ]
    )
    assert "dod_pass_without_evidence" in _rules(record)


def test_fix_requires_reproduction() -> None:
    """Superpowers: a fix without a reproduction is a guess."""
    record = _base(kind="fix")
    assert "fix_without_reproduction" in _rules(record)


def test_fix_with_reproduction_passes() -> None:
    record = _base(
        kind="fix",
        red={"command": "pytest tests/x.py::test_y", "evidence": "1 failed, KeyError: 'kind'"},
    )
    assert evaluate(record).ok


def test_scope_creep_is_rejected() -> None:
    """L-011: unrelated cleanup bundled into a fix destroys auditability."""
    record = _base(files_touched=["src/know_your_context/store.py", "src/elsewhere.py"])
    assert "scope_creep" in _rules(record)


def test_directory_scope_covers_descendants() -> None:
    record = _base(
        scope=["src/know_your_context"],
        files_touched=["src/know_your_context/ingest/pipeline.py"],
    )
    assert evaluate(record).ok


def test_prefix_that_is_not_a_path_segment_does_not_count() -> None:
    record = _base(scope=["src/store"], files_touched=["src/store_extra.py"])
    assert "scope_creep" in _rules(record)


def test_removed_tests_are_rejected() -> None:
    """Matt Pocock: re-express on the new surface, never delete."""
    record = _base(tests_removed=["tests/test_store_v8.py::test_surface"])
    assert "tests_removed" in _rules(record)


def test_skipped_test_needs_a_reason() -> None:
    record = _base(tests_skipped=[{"id": "tests/x.py::test_y"}])
    assert "test_skipped_without_reason" in _rules(record)


def test_failure_requires_a_ledger_entry() -> None:
    """L-002: never fail silently; record the rule the failure taught."""
    record = _base(
        dod=[
            {
                "id": "D1",
                "check": "wall clock",
                "command": "bench run",
                "status": "blocked",
                "evidence": "host out of band, window refused",
            }
        ]
    )
    assert "failure_without_ledger_entry" in _rules(record)


def test_failure_with_ledger_entry_passes() -> None:
    record = _base(
        dod=[
            {
                "id": "D1",
                "check": "wall clock",
                "command": "bench run",
                "status": "blocked",
                "evidence": "host out of band, window refused",
            }
        ],
        ledger_entries=["L-009"],
    )
    assert evaluate(record).ok


def test_cli_exit_codes(tmp_path: Path) -> None:
    good = tmp_path / "good.json"
    good.write_text(json.dumps(_base()), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(_base(files_touched=["outside.py"])), encoding="utf-8")
    malformed = tmp_path / "malformed.json"
    malformed.write_text("{not json", encoding="utf-8")

    def run(path: Path) -> int:
        result = subprocess.run(
            [sys.executable, str(GATE), str(path), "--json"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        return result.returncode

    assert run(good) == 0
    assert run(bad) == 1
    assert run(malformed) == 2


# --- records/ sweep: expected verdicts are declared, not hoped for -------------

RECORDS = ROOT / "docs" / "frameworks" / "records"
NEGATIVE_FIXTURE = RECORDS / "T-0003-negative-case.json"


def _sweep(records_dir: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(GATE), "--sweep", "--records-dir", str(records_dir)],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=ROOT,
    )


def _copied_records(tmp_path: Path) -> Path:
    """A writable copy of records/, minus the vote pin (declared, not gated)."""
    records = tmp_path / "records"
    records.mkdir()
    for path in RECORDS.glob("*.json"):
        if path.name == "decision-next-step.expected.json":
            continue
        records.joinpath(path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    return records


def test_sweep_passes_when_verdicts_match_the_manifest() -> None:
    """L-005 for the gate itself: the directory certifies, by design, not by luck."""
    result = _sweep(RECORDS)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "SWEEP OK: 4 record(s) checked, 0 problem(s)" in result.stdout


def test_negative_fixture_still_fails() -> None:
    """Gate integrity preserved: the by-design failure is still a failure."""
    result = subprocess.run(
        [sys.executable, str(GATE), str(NEGATIVE_FIXTURE)],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=ROOT,
    )
    assert result.returncode == 1
    assert "dod_pass_without_evidence" in result.stdout


def test_sweep_fails_if_the_negative_fixture_starts_passing(tmp_path: Path) -> None:
    """A declared failure that passes is a regression in the gate, not progress."""
    records = _copied_records(tmp_path)
    fixture = records / NEGATIVE_FIXTURE.name
    data = json.loads(fixture.read_text(encoding="utf-8"))
    data["dod"][0]["evidence"] = "fabricated output quoted to make the record pass"
    fixture.write_text(json.dumps(data), encoding="utf-8")

    result = _sweep(records)
    assert result.returncode == 1
    assert f"{NEGATIVE_FIXTURE.name}: exit=0 expected=1" in result.stdout


def test_sweep_fails_on_an_undeclared_record(tmp_path: Path) -> None:
    """Fail closed: a new record must declare its expected verdict before it counts."""
    records = _copied_records(tmp_path)
    (records / "T-0005-unlisted.json").write_text(json.dumps(_base()), encoding="utf-8")

    result = _sweep(records)
    assert result.returncode == 1
    assert "T-0005-unlisted.json: present" in result.stdout
