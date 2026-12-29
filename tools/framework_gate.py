"""Mechanical conformance gate for the four frameworks in docs/frameworks/.

This tool does not judge quality. It refuses to certify the mechanical
preconditions of quality: a task record must state what done means, prove it
with commands, stay inside its declared scope, and admit failure with a ledger
entry instead of hiding it.

Usage:
    python tools/framework_gate.py record.json
    python tools/framework_gate.py record.json --json
    python tools/framework_gate.py --sweep [--records-dir DIR]

Exit codes:
    0  the record satisfies every mechanical precondition (or, with --sweep,
       every record matched its declared verdict in expected.json)
    1  one or more violations (listed, each with the rule it breaks) — or, with
       --sweep, at least one verdict drifted from expected.json
    2  the record is malformed (not JSON, or missing/wrong-typed fields)

Design note: every check below exists because of a specific ledger entry in
docs/frameworks/LEDGER.md. The docstring of each check names it. A check without
a ledger entry is an opinion and should be deleted rather than enforced.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MAX_OBJECTIVE_CHARS = 200
REQUIRED_FIELDS = ("task_id", "kind", "objective", "scope", "dod", "files_touched")
VALID_KINDS = ("fix", "build", "docs", "analysis", "benchmark")
VALID_DOD_STATUS = ("pass", "fail", "blocked", "not_run")
DEFAULT_RECORDS_DIR = Path(__file__).resolve().parents[1] / "docs" / "frameworks" / "records"
MANIFEST_NAME = "expected.json"


@dataclass
class Violation:
    """One broken precondition, tied to the ledger entry that produced it."""

    rule: str
    ledger: str
    detail: str


@dataclass
class Report:
    task_id: str
    violations: list[Violation] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.violations

    def as_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "ok": self.ok,
            "violation_count": len(self.violations),
            "violations": [
                {"rule": v.rule, "ledger": v.ledger, "detail": v.detail}
                for v in self.violations
            ],
        }


class MalformedRecord(Exception):
    """The record cannot be evaluated at all."""


def load_record(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise MalformedRecord(f"cannot read {path}: {error}") from error
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise MalformedRecord(f"{path} is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise MalformedRecord(f"{path} must contain a JSON object")
    return data


def _require_str(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise MalformedRecord(f"field {key!r} must be a non-empty string")
    return value


def _require_list(data: dict[str, Any], key: str) -> list[Any]:
    value = data.get(key)
    if not isinstance(value, list):
        raise MalformedRecord(f"field {key!r} must be a list")
    return value


def check_structure(data: dict[str, Any], report: Report) -> None:
    """PM (L-001 as process): a record must state objective, scope and DoD.

    Missing structure is evaluated as a violation rather than a crash so the
    caller sees every problem at once instead of one per run.
    """
    for key in REQUIRED_FIELDS:
        if key not in data:
            report.violations.append(
                Violation("missing_field", "PM", f"required field {key!r} is absent")
            )
    kind = data.get("kind")
    if isinstance(kind, str) and kind not in VALID_KINDS:
        report.violations.append(
            Violation(
                "unknown_kind",
                "PM",
                f"kind {kind!r} is not one of {', '.join(VALID_KINDS)}",
            )
        )


def check_objective(data: dict[str, Any], report: Report) -> None:
    """PM: the objective is one outcome-shaped sentence, not a topic."""
    objective = data.get("objective")
    if not isinstance(objective, str) or not objective.strip():
        return
    if len(objective) > MAX_OBJECTIVE_CHARS:
        report.violations.append(
            Violation(
                "objective_too_long",
                "PM",
                f"objective is {len(objective)} chars (max {MAX_OBJECTIVE_CHARS}); "
                "split it or state the outcome instead of the plan",
            )
        )
    if objective.count(".") > 1 and "\n" in objective:
        report.violations.append(
            Violation(
                "objective_is_a_plan",
                "PM",
                "objective spans multiple lines and sentences; the DoD is where "
                "steps belong",
            )
        )


def check_dod(data: dict[str, Any], report: Report) -> None:
    """PM + L-005: every DoD item names a command and carries evidence.

    A DoD item without a command cannot be judged. An item marked pass without
    evidence is the "gate that ran zero times" failure: the sample size and the
    output are part of the proof.
    """
    dod = data.get("dod")
    if not isinstance(dod, list):
        return
    if not dod:
        report.violations.append(
            Violation("empty_dod", "PM", "dod is empty; a task without DoD is not ready")
        )
        return
    for index, item in enumerate(dod):
        label = f"dod[{index}]"
        if not isinstance(item, dict):
            report.violations.append(
                Violation("dod_item_not_object", "PM", f"{label} must be an object")
            )
            continue
        item_id = item.get("id")
        if not isinstance(item_id, str) or not item_id.strip():
            report.violations.append(
                Violation("dod_item_without_id", "PM", f"{label} has no id")
            )
        command = item.get("command")
        if not isinstance(command, str) or not command.strip():
            report.violations.append(
                Violation(
                    "dod_item_without_command",
                    "PM",
                    f"{label} has no command; 'tests pass' is not verifiable",
                )
            )
        status = item.get("status")
        if status not in VALID_DOD_STATUS:
            report.violations.append(
                Violation(
                    "dod_item_bad_status",
                    "PM",
                    f"{label} status {status!r} not in {', '.join(VALID_DOD_STATUS)}",
                )
            )
            continue
        if status == "pass":
            evidence = item.get("evidence")
            if not isinstance(evidence, str) or not evidence.strip():
                report.violations.append(
                    Violation(
                        "dod_pass_without_evidence",
                        "Superpowers (L-005)",
                        f"{label} is marked pass with no evidence; quote the output",
                    )
                )


def check_red(data: dict[str, Any], report: Report) -> None:
    """Superpowers + L-002: a fix must reproduce the failure before fixing it."""
    if data.get("kind") != "fix":
        return
    red = data.get("red")
    if not isinstance(red, dict):
        report.violations.append(
            Violation(
                "fix_without_reproduction",
                "Superpowers",
                "kind=fix requires a 'red' block with the failing command and its output",
            )
        )
        return
    for key in ("command", "evidence"):
        value = red.get(key)
        if not isinstance(value, str) or not value.strip():
            report.violations.append(
                Violation(
                    "fix_without_reproduction",
                    "Superpowers",
                    f"red.{key} is missing; a fix without a reproduction is a guess",
                )
            )


def _normalise(path: str) -> str:
    return path.strip().lstrip("./")


def check_scope(data: dict[str, Any], report: Report) -> None:
    """Matt Pocock + L-011: every touched file must be inside the declared scope.

    A directory in scope covers its descendants; a file in scope covers itself.
    Anything else is scope creep, even when the change is good.
    """
    scope = data.get("scope")
    touched = data.get("files_touched")
    if not isinstance(scope, list) or not isinstance(touched, list):
        return
    entries = [_normalise(item) for item in scope if isinstance(item, str) and item.strip()]
    if not entries:
        report.violations.append(
            Violation("empty_scope", "Matt Pocock", "scope is empty; nothing may change")
        )
        return
    for item in touched:
        if not isinstance(item, str) or not item.strip():
            report.violations.append(
                Violation("bad_touched_entry", "Matt Pocock", f"files_touched contains {item!r}")
            )
            continue
        target = _normalise(item)
        allowed = any(
            target == entry or target.startswith(entry.rstrip("/") + "/") for entry in entries
        )
        if not allowed:
            report.violations.append(
                Violation(
                    "scope_creep",
                    "Matt Pocock (L-011)",
                    f"{target} is outside the declared scope {entries}",
                )
            )


def check_tests(data: dict[str, Any], report: Report) -> None:
    """Matt Pocock: tests are never deleted or skipped to turn a suite green."""
    removed = data.get("tests_removed", [])
    if removed:
        report.violations.append(
            Violation(
                "tests_removed",
                "Matt Pocock",
                f"tests were removed: {removed}; re-express them on the new surface",
            )
        )
    skipped = data.get("tests_skipped", [])
    if isinstance(skipped, list):
        for entry in skipped:
            reason = entry.get("reason") if isinstance(entry, dict) else None
            if not isinstance(reason, str) or not reason.strip():
                report.violations.append(
                    Violation(
                        "test_skipped_without_reason",
                        "Matt Pocock",
                        f"skipped test {entry!r} has no recorded reason",
                    )
                )


def check_honest_failure(data: dict[str, Any], report: Report) -> None:
    """PM + L-002: a failed or blocked DoD item requires a ledger entry.

    The rule is not "never fail" — it is "never fail silently". A wave that
    learned something must record it, or the next wave pays the same price.
    """
    dod = data.get("dod")
    if not isinstance(dod, list):
        return
    unfinished = [
        item
        for item in dod
        if isinstance(item, dict) and item.get("status") in ("fail", "blocked")
    ]
    if not unfinished:
        return
    entries = data.get("ledger_entries")
    if not isinstance(entries, list) or not entries:
        report.violations.append(
            Violation(
                "failure_without_ledger_entry",
                "PM (L-002)",
                f"{len(unfinished)} DoD item(s) failed or blocked with no ledger entry; "
                "record the rule the failure taught",
            )
        )
        return
    for entry in entries:
        if not isinstance(entry, str) or not entry.strip().upper().startswith("L-"):
            report.violations.append(
                Violation(
                    "bad_ledger_entry",
                    "PM",
                    f"ledger entry {entry!r} must look like 'L-00N'",
                )
            )


CHECKS = (
    check_structure,
    check_objective,
    check_dod,
    check_red,
    check_scope,
    check_tests,
    check_honest_failure,
)


def evaluate(data: dict[str, Any]) -> Report:
    task_id = data.get("task_id")
    report = Report(task_id=task_id if isinstance(task_id, str) else "<unknown>")
    for check in CHECKS:
        check(data, report)
    return report


def gate_verdict(path: Path) -> tuple[int, list[str]]:
    """Return the exit code the CLI would produce for `path`, plus its rule ids.

    Shares load_record/evaluate with the single-record path, so a sweep and a
    manual run can never disagree about what the gate thinks of a record.
    """
    try:
        data = load_record(path)
    except MalformedRecord:
        return 2, []
    report = evaluate(data)
    return (0 if report.ok else 1), sorted({violation.rule for violation in report.violations})


def _load_manifest(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise MalformedRecord(f"cannot read manifest {path}: {error}") from error
    except json.JSONDecodeError as error:
        raise MalformedRecord(f"manifest {path} is not valid JSON: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("records"), dict):
        raise MalformedRecord(f"manifest {path} must be an object with a 'records' object")
    return data


def sweep(records_dir: Path) -> int:
    """Compare every record's actual verdict with the one declared in expected.json.

    Exits 0 only when the directory is fully accounted for: every declared
    record exists, every verdict matches its declared exit code (and declared
    rule set), and no *.json file is undeclared. Drift fails closed in both
    directions — a by-design failure that starts passing is a regression in the
    gate, not good news.
    """
    try:
        manifest = _load_manifest(records_dir / MANIFEST_NAME)
    except MalformedRecord as error:
        print(f"MALFORMED: {error}", file=sys.stderr)
        return 2

    expected: dict[str, Any] = manifest["records"]
    non_records: dict[str, Any] = manifest.get("non_records") or {}
    problems: list[str] = []

    present = {path.name for path in records_dir.glob("*.json")}
    for name in sorted(set(expected) - present):
        problems.append(f"{name}: declared in {MANIFEST_NAME} but absent from {records_dir}")
    for name in sorted(present - set(expected) - set(non_records)):
        problems.append(f"{name}: present in {records_dir} but undeclared in {MANIFEST_NAME}")

    checked = 0
    for name in sorted(set(expected) & present):
        entry = expected[name]
        want = entry.get("expected_exit") if isinstance(entry, dict) else None
        declared_rules = entry.get("expected_rules") if isinstance(entry, dict) else None
        want_rules: list[str] | None = (
            [str(rule) for rule in declared_rules] if isinstance(declared_rules, list) else None
        )
        actual, rules = gate_verdict(records_dir / name)
        rule_mismatch = want_rules is not None and sorted(want_rules) != rules
        ok = actual == want and not rule_mismatch
        checked += 1
        print(f"{'OK  ' if ok else 'FAIL'} {name}: exit={actual} expected={want}")
        if not ok:
            detail = f"{name}: exit={actual} expected={want}"
            if rule_mismatch and want_rules is not None:
                detail += f", rules={rules} expected={sorted(want_rules)}"
            problems.append(detail)

    print(
        f"SWEEP {'OK' if not problems else 'FAIL'}: {checked} record(s) checked, "
        f"{len(problems)} problem(s) in {records_dir}"
    )
    for problem in problems:
        print(f"  - {problem}")
    return 0 if not problems else 1


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check a task record against the repository framework rules."
    )
    parser.add_argument("record", type=Path, nargs="?", help="path to the task record JSON")
    parser.add_argument("--json", action="store_true", help="emit the report as JSON")
    parser.add_argument(
        "--sweep",
        action="store_true",
        help=f"compare every record in --records-dir with the verdicts in {MANIFEST_NAME}",
    )
    parser.add_argument(
        "--records-dir",
        type=Path,
        default=DEFAULT_RECORDS_DIR,
        help="directory examined by --sweep (default: docs/frameworks/records)",
    )
    args = parser.parse_args(argv)

    if args.sweep:
        return sweep(args.records_dir)
    if args.record is None:
        parser.error("a record path is required unless --sweep is given")

    try:
        data = load_record(args.record)
    except MalformedRecord as error:
        if args.json:
            print(json.dumps({"ok": False, "malformed": str(error)}))
        else:
            print(f"MALFORMED: {error}", file=sys.stderr)
        return 2

    report = evaluate(data)
    if args.json:
        print(json.dumps(report.as_dict(), indent=2))
    elif report.ok:
        print(f"OK {report.task_id}: every mechanical precondition holds")
    else:
        print(f"FAIL {report.task_id}: {len(report.violations)} violation(s)")
        for violation in report.violations:
            print(f"  [{violation.rule}] ({violation.ledger}) {violation.detail}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
