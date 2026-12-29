from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, overload

STATES = (
    "discovery", "handoff", "diagnose", "build", "review", "audit",
    "retest", "accept", "reject", "rollback",
)
_NEXT = {
    "discovery": {"handoff"}, "handoff": {"diagnose"}, "diagnose": {"build"},
    "build": {"review"}, "review": {"audit"}, "audit": {"retest"},
    "retest": {"accept", "reject", "rollback"}, "rollback": {"diagnose", "reject"},
}
_FIELDS = (
    "run_id", "window_id", "state", "iteration_budget", "iterations", "paused",
    "paused_from", "checkpoint_data",
)


class StateTransitionError(ValueError):
    pass


class LoopPaused(RuntimeError):
    pass


class MixedWindowError(ValueError):
    pass


class RunBudgetExceeded(RuntimeError):
    pass


def _load(root: Path, run_id: str, window_id: str) -> RunState:
    data = json.loads((root / f"{run_id}.state.json").read_text(encoding="utf-8"))
    if data["window_id"] != window_id:
        raise MixedWindowError("run belongs to another window")
    return RunState(root, **{key: data[key] for key in _FIELDS})


class _Resume:
    @overload
    def __get__(self, obj: None, owner: type[RunState]) -> Any: ...

    @overload
    def __get__(self, obj: RunState, owner: type[RunState]) -> Any: ...

    def __get__(self, obj: RunState | None, owner: type[RunState]) -> Any:
        if obj is None:
            def load(root: Path, run_id: str, *, window_id: str) -> RunState:
                return _load(Path(root), run_id, window_id)

            return load
        return obj._resume_instance


@dataclass
class RunState:
    root: Path
    run_id: str
    window_id: str
    state: str = "discovery"
    iteration_budget: int = 10
    iterations: int = 0
    paused: bool = False
    paused_from: str | None = None
    checkpoint_data: dict[str, Any] = field(default_factory=dict)

    resume = _Resume()

    @property
    def event_path(self) -> Path:
        return self.root / f"{self.run_id}.events.jsonl"

    @property
    def state_path(self) -> Path:
        return self.root / f"{self.run_id}.state.json"

    @classmethod
    def start(
        cls, root: Path, *, run_id: str, window_id: str, iteration_budget: int = 10
    ) -> RunState:
        if iteration_budget < 1:
            raise ValueError("iteration_budget must be positive")
        root.mkdir(parents=True, exist_ok=True)
        run = cls(root, run_id, window_id, iteration_budget=iteration_budget)
        run._persist("start")
        return run

    def _resume_instance(self) -> RunState:
        self.paused = False
        if self.state == "paused":
            self.state = self.paused_from or "discovery"
        (self.root / "loop-pause-all").unlink(missing_ok=True)
        self._persist("resume")
        return self

    def _persist(self, event: str, **extra: Any) -> None:
        record = {
            "event": event, "run_id": self.run_id, "window_id": self.window_id,
            "state": self.state, "iterations": self.iterations, **extra,
        }
        with self.event_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
        state_record = {
            "run_id": self.run_id, "window_id": self.window_id, "state": self.state,
            "iteration_budget": self.iteration_budget, "iterations": self.iterations,
            "paused": self.paused, "paused_from": self.paused_from,
            "checkpoint_data": self.checkpoint_data,
        }
        self.state_path.write_text(json.dumps(state_record, sort_keys=True), encoding="utf-8")

    def transition(self, target: str) -> None:
        if self.paused:
            raise LoopPaused("loop-pause-all is active")
        if target not in _NEXT.get(self.state, set()):
            raise StateTransitionError(f"cannot transition {self.state} -> {target}")
        self.state = target
        self._persist("transition", target=target)

    def pause(self, reason: str = "operator") -> None:
        self.paused_from = self.state
        self.paused = True
        self.state = "paused"
        (self.root / "loop-pause-all").touch()
        self._persist("pause", reason=reason)

    def checkpoint(self, data: dict[str, Any]) -> None:
        self.checkpoint_data = dict(data)
        self._persist("checkpoint")

    def rollback(self, reason: str) -> None:
        self.state = "rollback"
        self._persist("rollback", reason=reason, restored_checkpoint=self.checkpoint_data)

    def consume_budget(self) -> None:
        if self.iterations >= self.iteration_budget:
            self.state = "rejected"
            self.paused = True
            (self.root / "loop-pause-all").touch()
            self._persist("budget_kill", budget=self.iteration_budget)
            raise RunBudgetExceeded("iteration budget exhausted")
        self.iterations += 1
        self._persist("iteration")
