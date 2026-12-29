"""Tests for tools/level_gate.py — the plan's ordering rule, mechanised.

Each test protects a rule from docs/plans/LEVEL-LOOP-V4.md. If one fails, the
gate has stopped enforcing the plan and I could jump levels again.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "level_gate.py"

sys.path.insert(0, str(ROOT))

from tools.level_gate import CONDITIONS, check_level, level_is_closed, load_state  # noqa: E402


def _cond(all_true: bool = True) -> dict:
    return {name: all_true for name in CONDITIONS}


def _state(**levels) -> dict:
    base = {
        level: {"state": "NOT_STARTED", "blocker_class": None, "conditions": _cond(False)}
        for level in ("L1", "L2", "L3", "L4", "L5", "L6")
    }
    for level, entry in levels.items():
        base[level] = entry
    return {"plan": "x", "levels": base}


def _write(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "state.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_nine_of_ten_conditions_is_open_not_closed():
    """§2: a level is closed only when ALL ten hold. Nine is open."""
    conditions = _cond(True)
    conditions["no_threshold_lowered"] = False
    closed, unmet = level_is_closed({"state": "OPEN", "conditions": conditions})
    assert closed is False
    assert unmet == ["no_threshold_lowered"]


def test_open_level_blocks_the_next_level():
    """§2: no skipping. L1 open means L2 may not start."""
    data = _state(L1={"state": "OPEN", "blocker_class": "E", "conditions": _cond(False)})
    allowed, reasons = check_level(data, "L2")
    assert allowed is False
    assert any("L1" in r for r in reasons)


def test_closed_level_unblocks_the_next():
    data = _state(L1={"state": "CLOSED-WON", "blocker_class": None, "conditions": _cond(True)})
    allowed, reasons = check_level(data, "L2")
    assert allowed is True, reasons


def test_blocked_level_also_blocks_the_next():
    """§4: blocked is a legitimate state, and still not closed."""
    data = _state(L3={"state": "BLOCKED", "blocker_class": "B", "conditions": _cond(True)})
    allowed, reasons = check_level(data, "L4")
    assert allowed is False
    assert any("L3" in r for r in reasons)


def test_cannot_skip_two_levels_ahead():
    data = _state(L1={"state": "CLOSED-WON", "blocker_class": None, "conditions": _cond(True)})
    allowed, reasons = check_level(data, "L3")
    assert allowed is False
    assert any("L2" in r for r in reasons)


def test_state_without_conditions_is_rejected(tmp_path: Path):
    """A bare state string is not auditable."""
    data = _state(L1={"state": "CLOSED-WON", "blocker_class": None})
    try:
        load_state(_write(tmp_path, data))
    except Exception as error:
        assert "conditions" in str(error)
    else:
        raise AssertionError("a state without conditions was accepted")


def test_invalid_blocker_class_is_rejected(tmp_path: Path):
    data = _state(L1={"state": "BLOCKED", "blocker_class": "Z", "conditions": _cond(False)})
    try:
        load_state(_write(tmp_path, data))
    except Exception as error:
        assert "blocker_class" in str(error)
    else:
        raise AssertionError("an unknown blocker class was accepted")


def test_cli_blocks_and_allows(tmp_path: Path):
    open_state = _write(tmp_path, _state(L1={"state": "OPEN", "blocker_class": "E", "conditions": _cond(False)}))
    closed = tmp_path / "closed.json"
    closed.write_text(
        json.dumps(_state(L1={"state": "CLOSED-WON", "blocker_class": None, "conditions": _cond(True)})),
        encoding="utf-8",
    )

    def run(state: Path, level: str) -> int:
        return subprocess.run(
            [sys.executable, str(TOOL), "check", "--level", level, "--state", str(state), "--json"],
            capture_output=True,
            text=True,
            timeout=60,
        ).returncode

    assert run(open_state, "L2") == 1
    assert run(closed, "L2") == 0


def test_malformed_state_exits_two(tmp_path: Path):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(TOOL), "status", "--state", str(path), "--json"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 2