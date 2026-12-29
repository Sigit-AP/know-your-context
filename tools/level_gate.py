"""Level gate — refuses to start a level until every earlier level is closed.

This exists because the plan in docs/plans/LEVEL-LOOP-V4.md says a level may not
begin while an earlier one is open, and prose does not enforce anything. The gate
reads a state file and answers one question: may work begin on level N?

A level is closed only when all ten conditions in §2 of the plan hold. Nine of ten
is open. The tool never rounds up, and it never accepts a bare "state": "closed"
without the conditions that justify it.

Usage:
    python tools/level_gate.py status [--json]
    python tools/level_gate.py check --level L3 [--json]

Exit codes:
    0  the level is allowed to start
    1  refused — an earlier level is open or blocked
    2  state file missing or malformed
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

DEFAULT_STATE = Path(".superpowers/finish-loop/LOOP-V4-STATE.json")
LEVELS = ("L1", "L2", "L3", "L4", "L5", "L6")

# The ten conditions from LEVEL-LOOP-V4.md §2. Order matters only for reporting.
CONDITIONS = (
    "ahead_of_both_opponents",
    "statistically_significant",
    "effect_size_adequate",
    "power_adequate",
    "no_open_minus",
    "engineering_not_regressed",
    "institutional_suites_green",
    "reproducible",
    "independently_verified",
    "no_threshold_lowered",
)

# Blocker classes: only class A may be resolved without asking the user.
BLOCKER_CLASSES = ("A", "B", "C", "D", "E")


class StateError(Exception):
    """The state file cannot be read or is not shaped like a state file."""


def load_state(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise StateError(f"cannot read {path}: {error}") from error
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise StateError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(data, dict) or "levels" not in data:
        raise StateError(f"{path} must contain a 'levels' object")
    levels = data["levels"]
    if not isinstance(levels, dict):
        raise StateError("'levels' must be an object keyed by level id")
    for level_id, entry in levels.items():
        if level_id not in LEVELS:
            raise StateError(f"unknown level {level_id!r}")
        if not isinstance(entry, dict):
            raise StateError(f"level {level_id} must be an object")
        missing = [c for c in CONDITIONS if c not in entry.get("conditions", {})]
        if missing and entry.get("state") != "NOT_STARTED":
            raise StateError(
                f"level {level_id} does not declare condition(s) {missing}; "
                "a state without its conditions is not auditable"
            )
        blocker = entry.get("blocker_class")
        if blocker is not None and blocker not in BLOCKER_CLASSES:
            raise StateError(f"level {level_id} blocker_class {blocker!r} invalid")
    return data


def level_is_closed(entry: dict) -> tuple[bool, list[str]]:
    """Closed means every condition is true. Anything else is open, by name."""
    if entry.get("state") in ("NOT_STARTED", "BLOCKED"):
        return False, [f"state={entry.get('state')}"]
    conditions = entry.get("conditions", {})
    unmet = [name for name in CONDITIONS if conditions.get(name) is not True]
    return (not unmet), unmet


def check_level(data: dict, target: str) -> tuple[bool, list[str]]:
    """May work begin on ``target``? Returns (allowed, reasons)."""
    if target not in LEVELS:
        return False, [f"unknown level {target!r}"]
    index = LEVELS.index(target)
    reasons: list[str] = []
    for level_id in LEVELS[:index]:
        entry = data["levels"].get(level_id, {"state": "NOT_STARTED", "conditions": {}})
        closed, unmet = level_is_closed(entry)
        if not closed:
            detail = ", ".join(unmet) if unmet else entry.get("state", "open")
            reasons.append(f"{level_id} is not closed ({detail})")
    return (not reasons), reasons


def render_status(data: dict) -> str:
    lines = [f"{'level':6}{'state':14}{'blocker':9}unmet conditions"]
    lines.append("-" * 78)
    for level_id in LEVELS:
        entry = data["levels"].get(level_id, {"state": "NOT_STARTED", "conditions": {}})
        closed, unmet = level_is_closed(entry)
        state = "CLOSED-WON" if closed else entry.get("state", "OPEN")
        blocker = entry.get("blocker_class") or "-"
        lines.append(
            f"{level_id:6}{state:14}{blocker:9}"
            f"{'; '.join(unmet) if unmet else 'none'}"
        )
    closed_count = sum(
        1
        for level_id in LEVELS
        if level_is_closed(data["levels"].get(level_id, {"state": "NOT_STARTED", "conditions": {}}))[0]
    )
    lines.append("")
    lines.append(f"levels closed: {closed_count}/6  →  project {closed_count / 6:.1%}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Enforce level ordering for the loop.")
    parser.add_argument("command", choices=("status", "check"))
    parser.add_argument("--level", help="level to check, e.g. L3")
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        data = load_state(args.state)
    except StateError as error:
        print(json.dumps({"ok": False, "error": str(error)}) if args.json else f"STATE ERROR: {error}")
        return 2

    if args.command == "status":
        print(json.dumps(data, indent=2) if args.json else render_status(data))
        return 0

    if not args.level:
        print("check requires --level")
        return 2
    allowed, reasons = check_level(data, args.level)
    payload = {"level": args.level, "allowed": allowed, "reasons": reasons}
    if args.json:
        print(json.dumps(payload, indent=2))
    elif allowed:
        print(f"ALLOWED: {args.level} — every earlier level is closed")
    else:
        print(f"REFUSED: {args.level} may not start")
        for reason in reasons:
            print(f"  - {reason}")
    return 0 if allowed else 1


if __name__ == "__main__":
    raise SystemExit(main())