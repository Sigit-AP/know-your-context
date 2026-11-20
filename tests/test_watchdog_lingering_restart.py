"""A crashed incarnation that is still unwinding must not consume the episode.

Regression for the load-dependent flake where the writer supervisor marked the
worker ``dead`` after a single restart: the watchdog observed the crash while
the old thread was still running its ``finally`` block, ``restart()`` refused
because the thread was alive, and ``check_once`` escalated the refusal to
``dead`` — swallowing restarts the budget still allowed (alert count 1 instead
of ``max_restarts``).
"""

from __future__ import annotations

import threading
import time

from know_your_context.serve.watchdog import Heartbeat, SupervisedThread, WatchdogPolicy


def _policy(**overrides: float | int) -> WatchdogPolicy:
    base = {
        "suspect_seconds": 1.0,
        "stall_seconds": 2.0,
        "max_restarts": 2,
        "restart_window_seconds": 60.0,
        "check_interval_seconds": 0.05,
    }
    base.update(overrides)
    return WatchdogPolicy(**base)  # type: ignore[arg-type]


def test_restart_waits_for_a_lingering_crashed_incarnation() -> None:
    """The old thread exits 150 ms after the crash — restart must still succeed."""

    def lingering_body() -> None:
        try:
            raise RuntimeError("injected crash")
        finally:
            time.sleep(0.15)  # the unwinding window that used to lose the episode

    first = threading.Thread(target=lingering_body, name="lingering-0", daemon=True)
    first.start()
    spawned: list[threading.Thread] = []

    def factory() -> threading.Thread:
        fresh = threading.Thread(target=lambda: time.sleep(0.4), name=f"lingering-{len(spawned) + 1}", daemon=True)
        fresh.start()
        spawned.append(fresh)
        return fresh

    worker = SupervisedThread(
        "writer",
        first,
        heartbeat_getter=lambda: Heartbeat(),
        restart_factory=factory,
        policy=_policy(),
    )

    # Wait for the crash, but catch the thread while it is still unwinding.
    deadline = time.monotonic() + 1.0
    while first.is_alive() and time.monotonic() < deadline:
        time.sleep(0.01)
    # ``first`` has exited by now in CI; re-create the race deterministically.
    if not first.is_alive():
        second = threading.Thread(target=lingering_body, name="lingering-retry", daemon=True)
        worker._thread = second  # noqa: SLF001 - test seam: arm the exact race
        second.start()
        while not second.is_alive():
            time.sleep(0.001)
        time.sleep(0.02)  # inside the finally-block window

    assert worker.restart() is True, "a transiently-live crashed thread must not refuse the restart"
    assert worker.restart_count == 1
    assert spawned, "the factory must have produced the replacement"


def test_wedged_live_thread_still_refuses_the_restart() -> None:
    """The safety invariant is unchanged: a live wedged thread is never duplicated."""
    alive = threading.Thread(target=lambda: time.sleep(5), name="wedged", daemon=True)
    alive.start()
    worker = SupervisedThread(
        "wedged",
        alive,
        heartbeat_getter=lambda: Heartbeat(),
        restart_factory=lambda: threading.Thread(target=lambda: None, daemon=True),
        policy=_policy(restart_join_seconds=0.05),
    )
    assert worker.restart() is False, "duplicating a live consumer is forbidden"
    assert worker.restart_count == 0
    alive.join(timeout=5)


def test_join_grace_is_validated() -> None:
    import pytest

    with pytest.raises(ValueError):
        WatchdogPolicy(restart_join_seconds=0)