"""Durable, fail-closed controller for continuous competitive waves."""
from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .state import RunState

DEFAULT_WAVES = ("L1", "L2", "L3", "L4", "L5", "L6")


class ControllerError(RuntimeError):
    """The loop cannot perform the requested action."""


@dataclass(frozen=True)
class LoopSnapshot:
    current_wave: str
    next_eligible_wave: str | None
    blocker: str | None
    verifier_command: str
    retry_budget: int
    retries_remaining: int
    paused: bool
    killed: bool
    recovery_action: str | None
    next_action: str
    status: str


class LoopController:
    """Persist every decision needed to resume the loop after a parent turn.

    The controller deliberately does not infer a passing gate: callers must provide
    the verifier result, and a blocker always wins over completion or dispatch.
    """

    def __init__(self, run: RunState, data: dict[str, Any]):
        self.run = run
        self._data = data
        self._validate()

    @classmethod
    def start(
        cls,
        root: Path,
        *,
        run_id: str,
        window_id: str,
        verifier_command: str,
        retry_budget: int = 3,
        waves: Iterable[str] = DEFAULT_WAVES,
        current_wave: str | None = None,
    ) -> LoopController:
        waves = tuple(waves)
        if not waves or len(set(waves)) != len(waves):
            raise ValueError("waves must be a non-empty sequence of unique names")
        if retry_budget < 0:
            raise ValueError("retry_budget must be non-negative")
        wave = current_wave or waves[0]
        if wave not in waves:
            raise ValueError(f"unknown wave: {wave}")
        run = RunState.start(root, run_id=run_id, window_id=window_id, iteration_budget=max(1, retry_budget or 1))
        data = {
            "waves": list(waves), "current_wave": wave,
            "next_eligible_wave": waves[waves.index(wave) + 1] if wave != waves[-1] else None,
            "blocker": None, "verifier_command": verifier_command,
            "retry_budget": retry_budget, "retries_remaining": retry_budget,
            "paused": False, "killed": False, "recovery_action": None,
            "next_action": f"verify:{wave}", "status": "active",
        }
        controller = cls(run, data)
        controller._save("controller_start")
        return controller

    @classmethod
    def resume(cls, root: Path, run_id: str, *, window_id: str) -> LoopController:
        # The event is the commit record; state.json is only a materialized view.
        # Never combine a wave from one write with an action from another.
        event_path = root / f"{run_id}.events.jsonl"
        latest = None
        state_file = root / f"{run_id}.state.json"
        if state_file.exists():
            try:
                materialized = json.loads(state_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                materialized = None
            checkpoint = materialized.get("checkpoint_data", {}) if isinstance(materialized, dict) else {}
            if (
                checkpoint
                and not checkpoint.get("next_action")
                and isinstance(materialized, dict)
                and materialized.get("state") != "paused"
            ):
                raise ControllerError("active loop must have a next action")
        if event_path.exists():
            for line in event_path.read_text(encoding="utf-8").splitlines():
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ControllerError("corrupt controller event log; operator recovery required") from exc
                if record.get("event") == "controller_checkpoint":
                    latest = record
        if latest is None:
            # Legacy checkpoints are usable, but old events contain no payload
            # and cannot reconstruct a lost wave. Normalize their lifecycle state.
            run = RunState.resume(root, run_id, window_id=window_id)
        else:
            if latest["run_id"] != run_id or latest["window_id"] != window_id:
                raise ControllerError("controller event belongs to another run or window")
            run_record = latest["run"]
            run_record["root"] = Path(run_record["root"])
            run = RunState(**run_record)
        data = dict(run.checkpoint_data)
        if not data:
            raise ControllerError("run has no controller checkpoint")
        controller = cls(run, data)
        controller._sync_run()
        controller._write_state()
        return controller

    def _validate(self) -> None:
        required = {"current_wave", "next_eligible_wave", "blocker", "verifier_command",
                    "retry_budget", "retries_remaining", "paused", "killed",
                    "recovery_action", "next_action", "status", "waves"}
        missing = required - self._data.keys()
        if missing:
            raise ControllerError("incomplete controller state: " + ", ".join(sorted(missing)))
        if self._data["blocker"] and self._data["status"] == "complete":
            raise ControllerError("blocked loop cannot be complete")
        if not self._data["next_action"] and self._data["status"] not in {"paused", "blocked", "killed"}:
            raise ControllerError("active loop must have a next action")

    def _save(self, event: str) -> None:
        self.run.checkpoint({**self._data, "event": event})
        record = {
            "event": "controller_checkpoint", "run_id": self.run.run_id,
            "window_id": self.run.window_id, "run": {
                "root": self.run.root, "run_id": self.run.run_id,
                "window_id": self.run.window_id, "state": "retest",
                "iteration_budget": self.run.iteration_budget,
                "iterations": self.run.iterations, "paused": self.run.paused,
                "paused_from": self.run.paused_from,
                "checkpoint_data": {**self._data, "event": event},
            },
        }
        with self.run.event_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True, default=str) + "\n")

    def _sync_run(self) -> None:
        self.run.state = "retest"
        self.run.checkpoint_data = dict(self._data)

    def _write_state(self) -> None:
        record = {
            "run_id": self.run.run_id, "window_id": self.run.window_id,
            "state": self.run.state, "iteration_budget": self.run.iteration_budget,
            "iterations": self.run.iterations, "paused": self.run.paused,
            "paused_from": self.run.paused_from, "checkpoint_data": self.run.checkpoint_data,
        }
        self.run.state_path.write_text(json.dumps(record, sort_keys=True), encoding="utf-8")

    @property
    def snapshot(self) -> LoopSnapshot:
        return LoopSnapshot(**{key: self._data[key] for key in LoopSnapshot.__dataclass_fields__})

    def gate_pass(self, *, wave: str | None = None, dispatch: Callable[[str], Any] | None = None) -> LoopSnapshot:
        self._ensure_running()
        if self._data["blocker"]:
            raise ControllerError("cannot pass a blocked gate")
        if wave is not None and wave != self._data["current_wave"]:
            raise ControllerError("gate result is for a different wave")
        next_wave = self._data["next_eligible_wave"]
        if next_wave is None:
            self._data.update(status="complete", next_action="complete", recovery_action=None)
        else:
            if dispatch is not None:
                dispatch(next_wave)
            self._data.update(current_wave=next_wave,
                              next_eligible_wave=self._following(next_wave),
                              next_action=f"verify:{next_wave}", status="active")
        self._save("gate_pass")
        return self.snapshot

    def dispatch_next(self, dispatch: Callable[[str], Any] | None = None) -> LoopSnapshot:
        """Dispatch the persisted next action; useful when resuming mid-turn."""
        self._ensure_running()
        action = self._data["next_action"]
        if not action.startswith("dispatch:"):
            raise ControllerError(f"next action is not dispatchable: {action}")
        wave = action.split(":", 1)[1]
        if dispatch is not None:
            dispatch(wave)
        self._data.update(current_wave=wave, next_eligible_wave=self._following(wave),
                          next_action=f"verify:{wave}")
        self._save("dispatch_next")
        return self.snapshot

    def gate_fail(self, blocker: str, *, recovery_action: str) -> LoopSnapshot:
        self._ensure_running()
        if not blocker.strip() or not recovery_action.strip():
            raise ValueError("blocker and recovery_action are required")
        self._data.update(blocker=blocker, recovery_action=recovery_action,
                          retries_remaining=max(0, self._data["retries_remaining"] - 1),
                          status="blocked", next_action=f"recover:{recovery_action}")
        self._save("gate_fail")
        return self.snapshot

    def pause(self, reason: str = "operator") -> LoopSnapshot:
        self.run.pause(reason)
        self._data.update(paused=True, status="paused", next_action=f"resume:{reason}")
        self._save("pause")
        return self.snapshot

    def kill(self, reason: str = "operator") -> LoopSnapshot:
        self._data.update(killed=True, status="killed", blocker=reason,
                          next_action=f"recover:{reason}")
        self._save("kill")
        return self.snapshot

    def _following(self, wave: str) -> str | None:
        waves = self._data["waves"]
        index = waves.index(wave)
        return waves[index + 1] if index + 1 < len(waves) else None

    def _ensure_running(self) -> None:
        if self._data["paused"] or self._data["killed"]:
            raise ControllerError("loop is paused or killed")
        if self._data["status"] == "complete":
            raise ControllerError("loop is complete")
