from __future__ import annotations

import json

import pytest
from bench.competitive.loop.controller import ControllerError, LoopController


@pytest.mark.parametrize("damage", ["stale", "missing", "torn"])
def test_resume_replays_wave_and_state_from_durable_event(tmp_path, damage):
    controller = LoopController.start(
        tmp_path, run_id="replay", window_id="w1", verifier_command="verify", waves=("L1", "L2")
    )
    state_path = tmp_path / "replay.state.json"
    stale = state_path.read_text()
    controller.gate_pass()
    if damage == "stale":
        state_path.write_text(stale)
    elif damage == "missing":
        state_path.unlink()
    else:
        state_path.write_text('{"state":')
    resumed = LoopController.resume(tmp_path, "replay", window_id="w1")
    assert resumed.snapshot.current_wave == "L2"
    assert resumed.snapshot.next_action == "verify:L2"
    assert resumed.run.state == "retest"
    persisted = json.loads(state_path.read_text())
    assert persisted["state"] == "retest"
    assert persisted["checkpoint_data"]["current_wave"] == "L2"


def test_gate_pass_dispatches_next_wave_and_records_it(tmp_path):
    dispatched: list[str] = []
    controller = LoopController.start(
        tmp_path, run_id="loop-1", window_id="window-1", verifier_command="pytest -q", waves=("L1", "L2")
    )

    snapshot = controller.gate_pass(dispatch=dispatched.append)

    assert dispatched == ["L2"]
    assert snapshot.current_wave == "L2"
    assert snapshot.next_eligible_wave is None
    assert snapshot.next_action == "verify:L2"
    persisted = json.loads((tmp_path / "loop-1.state.json").read_text())
    assert persisted["checkpoint_data"]["current_wave"] == "L2"


def test_gate_fail_records_blocker_and_recovery_without_completion(tmp_path):
    controller = LoopController.start(
        tmp_path, run_id="loop-2", window_id="window-1", verifier_command="verify", retry_budget=2
    )

    snapshot = controller.gate_fail("verifier rejected evidence", recovery_action="rebuild-evidence")

    assert snapshot.status == "blocked"
    assert snapshot.blocker == "verifier rejected evidence"
    assert snapshot.recovery_action == "rebuild-evidence"
    assert snapshot.retries_remaining == 1
    assert snapshot.next_action == "recover:rebuild-evidence"
    with pytest.raises(ControllerError):
        controller.gate_pass()


def test_active_controller_cannot_have_idle_state_and_resume_is_durable(tmp_path):
    controller = LoopController.start(
        tmp_path, run_id="loop-3", window_id="window-1", verifier_command="verify"
    )
    controller.run.checkpoint({**controller._data, "next_action": ""})

    with pytest.raises(ControllerError, match="next action"):
        LoopController.resume(tmp_path, "loop-3", window_id="window-1")

    controller.gate_fail("missing artifact", recovery_action="collect-artifact")
    resumed = LoopController.resume(tmp_path, "loop-3", window_id="window-1")
    assert resumed.snapshot.blocker == "missing artifact"
    assert resumed.snapshot.next_action == "recover:collect-artifact"
