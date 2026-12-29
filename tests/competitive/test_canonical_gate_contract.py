"""Independent contract tests for canonical verifier gate consumption.

These tests define the boundary expected of consumers; they do not alter the
verifier, allocator, or controller implementation.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from bench.competitive.corpus.allocate_global import AllocationError, materialize_global_allocation
from bench.competitive.loop.controller import ControllerError, LoopController

CONTRACT_DOC = Path(__file__).parents[2] / "docs/research/canonical-gate-exit-contract.md"


def canonical_gate_allows(status: str, exit_code: int) -> bool:
    """Independent expression of the status/exit gate contract."""
    return status == "PASS" and exit_code == 0


@pytest.mark.parametrize(
    ("status", "exit_code", "allowed"),
    [
        ("PASS", 0, True),
        ("PASS", 1, False),
        ("FAIL", 0, False),
        ("FAIL", 1, False),
        ("BLOCKED", 0, False),
        ("BLOCKED", 1, False),
        ("UNKNOWN", 0, False),
    ],
)
def test_canonical_status_and_process_exit_code_must_agree(status, exit_code, allowed):
    assert canonical_gate_allows(status, exit_code) is allowed


def test_contract_document_records_observed_fail_zero_mismatch():
    text = CONTRACT_DOC.read_text(encoding="utf-8")
    assert 'status == "PASS"  AND  process_exit_code == 0' in text
    assert "FAIL`/`0` mismatch" in text
    assert "allocation or materialization" in text
    assert "controller or next-wave dispatch" in text


def test_fail_or_blocked_allocation_cannot_materialize(tmp_path):
    for status in ("BLOCKED", "FAIL"):
        with pytest.raises(AllocationError, match="non-admitted"):
            materialize_global_allocation({"status": status, "levels": {}}, tmp_path / status)


def test_failed_controller_gate_cannot_dispatch_or_advance(tmp_path):
    controller = LoopController.start(
        tmp_path,
        run_id="contract-test",
        window_id="window-1",
        verifier_command="canonical-verifier",
        waves=("L4", "L5"),
    )
    dispatched: list[str] = []
    snapshot = controller.gate_fail("canonical verifier: FAIL", recovery_action="repair-pin")
    assert snapshot.status == "blocked"
    assert snapshot.next_action == "recover:repair-pin"

    with pytest.raises(ControllerError):
        controller.dispatch_next(dispatched.append)
    with pytest.raises(ControllerError):
        controller.gate_pass(dispatch=dispatched.append)
    assert dispatched == []


def test_document_is_scoped_to_contract_only():
    text = CONTRACT_DOC.read_text(encoding="utf-8")
    assert "must not alter the verifier" not in text.lower()
    assert "without\nchanging the verifier, allocator, or controller implementation" in text
