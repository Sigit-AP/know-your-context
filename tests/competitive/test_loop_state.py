from __future__ import annotations

import json

import pytest
from bench.competitive.loop.state import (
    LoopPaused,
    MixedWindowError,
    RunBudgetExceeded,
    RunState,
    StateTransitionError,
)


def test_pause_resume_is_durable(tmp_path):
    run = RunState.start(tmp_path, run_id="r1", window_id="w1", iteration_budget=3)
    run.transition("handoff")
    run.pause("operator requested")
    assert run.state == "paused"
    with pytest.raises(LoopPaused):
        run.transition("diagnose")

    resumed = RunState.resume(tmp_path, "r1", window_id="w1")
    assert resumed.state == "paused"
    resumed.resume()
    resumed.transition("diagnose")
    assert RunState.resume(tmp_path, "r1", window_id="w1").state == "diagnose"


def test_rollback_restores_checkpoint_and_is_logged(tmp_path):
    run = RunState.start(tmp_path, run_id="r2", window_id="w1", iteration_budget=3)
    run.transition("handoff")
    run.checkpoint({"artifact": "good"})
    run.transition("diagnose")
    run.rollback("bad build")
    assert run.state == "rollback"
    assert run.checkpoint_data == {"artifact": "good"}
    events = [json.loads(line) for line in (tmp_path / "r2.events.jsonl").read_text().splitlines()]
    assert events[-1]["event"] == "rollback"
    assert events[-1]["reason"] == "bad build"


def test_resume_rejects_mixed_window(tmp_path):
    RunState.start(tmp_path, run_id="r3", window_id="window-a")
    with pytest.raises(MixedWindowError):
        RunState.resume(tmp_path, "r3", window_id="window-b")


def test_budget_kill_switches_run(tmp_path):
    run = RunState.start(tmp_path, run_id="r4", window_id="w1", iteration_budget=1)
    run.consume_budget()
    with pytest.raises(RunBudgetExceeded):
        run.consume_budget()
    assert run.state == "rejected"
    assert (tmp_path / "loop-pause-all").exists()


def test_only_valid_ordered_transitions_are_allowed(tmp_path):
    run = RunState.start(tmp_path, run_id="r5", window_id="w1")
    with pytest.raises(StateTransitionError):
        run.transition("build")
    for state in ("handoff", "diagnose", "build", "review", "audit", "retest", "accept"):
        run.transition(state)
    assert run.state == "accept"
