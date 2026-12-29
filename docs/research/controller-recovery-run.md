# Controller recovery run

## Durable replay invariant

`LoopController` treats the latest `controller_checkpoint` event as the commit record and `state.json` as a materialized view. Resume restores the checkpoint's wave, next action, blocker, and recovery action together, then rewrites the view. A missing, torn, or stale view is recoverable only when the event record is intact; a corrupt event log is fail-closed and requires operator recovery.

An active controller may never resume with an empty `next_action`. A blocked controller keeps its recovery action until the blocker is cleared. After every gate, the controller either advances to verification, records completion, or records blocked recovery; it never becomes idle.

## Verification

Focused controller tests cover stale, missing, and torn materialized state, no-idle rejection, wave advancement, and blocked recovery. Run:

```text
.venv/bin/pytest tests/competitive/test_controller.py -q
.venv/bin/ruff check bench/competitive/loop/controller.py tests/competitive/test_controller.py
.venv/bin/pyright bench/competitive/loop/controller.py tests/competitive/test_controller.py
```
