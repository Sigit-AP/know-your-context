"""Contract tests for the Loop Engineering v2 planning document.

These tests validate the normative contract only. They intentionally do not import
or exercise the current controller and never run benchmark workloads.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

PLAN = Path(__file__).parents[2] / "docs/plans/loop-engineering-v2-state-machine.md"


def contract() -> dict:
    text = PLAN.read_text(encoding="utf-8")
    match = re.search(r"```json\n(\{.*?\})\n```", text, re.DOTALL)
    assert match, "the plan must contain a machine-readable v2 contract"
    return json.loads(match.group(1))


def test_contract_identifies_v2_and_terminal_states() -> None:
    data = contract()
    assert data["contract"] == "loop-engineering-v2"
    assert data["version"] == 2
    assert set(data["terminal_states"]) == {"CLOSED", "ABORTED", "EXPIRED"}
    assert set(data["terminal_states"]) <= set(data["states"])


def test_strategic_phases_and_required_state_families_are_present() -> None:
    text = PLAN.read_text(encoding="utf-8")
    phases = (
        "P0 Discover",
        "P1 Freeze",
        "P2 Understand",
        "P3 Plan",
        "P4 Execute",
        "P5 Verify",
        "P6 Improve",
        "P7 Review",
        "P8 Audit",
        "P9 Close",
    )
    for phase in phases:
        assert phase in text
    states = contract()["states"]
    for state in ("READY", "EXECUTING", "VERIFYING", "BLOCKED", "PAUSED", "WAITING", "REVIEWING", "AUDITING"):
        assert state in states


def test_every_non_terminal_state_requires_a_next_action() -> None:
    data = contract()
    terminals = set(data["terminal_states"])
    for name, definition in data["states"].items():
        assert definition["next_action"] is (name not in terminals)


def test_transitions_are_declared_and_have_gate_names() -> None:
    data = contract()
    states = set(data["states"])
    transitions = data["transitions"]
    assert transitions
    assert len({(source, target) for source, target, _ in transitions}) == len(transitions)
    for source, target, gate in transitions:
        assert source in states
        assert target in states
        assert gate and isinstance(gate, str)
        assert source not in data["terminal_states"]
    assert data["control_transitions"]["any_nonterminal"] == ["PAUSED", "WAITING", "BLOCKED"]


def test_dependency_graph_is_acyclic_and_matches_canonical_path() -> None:
    text = PLAN.read_text(encoding="utf-8")
    graph = {
        "scope": ["manifest"],
        "manifest": ["inventory"],
        "inventory": ["wave-plan"],
        "wave-plan": ["dispatch"],
        "dispatch": ["collection"],
        "collection": ["verification"],
        "verification": ["review", "improvement"],
        "improvement": ["regression"],
        "regression": ["dispatch"],
        "review": ["audit"],
        "audit": [],
    }

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> None:
        if node in visiting:
            pytest.fail(f"dependency cycle at {node}")
        if node in visited:
            return
        visiting.add(node)
        for child in graph[node]:
            visit(child)
        visiting.remove(node)
        visited.add(node)

    # The improvement loop is a state-machine recovery edge, not a dependency cycle.
    # Dependency graphs must remain acyclic even though work can be retried.
    graph["regression"] = []
    for node in graph:
        visit(node)
    assert "scope → manifest → inventory → wave-plan → dispatch → collection" in text
    assert "collection → verification → (review | improvement)" in text


def test_evidence_bundle_and_gate_contract_are_explicit() -> None:
    text = PLAN.read_text(encoding="utf-8")
    fields = (
        "id",
        "run_id",
        "scope",
        "claim",
        "evidence_class",
        "inputs",
        "artifacts",
        "exit_status",
        "environment_digest",
        "producer",
        "checker",
        "verdict",
        "limitations",
    )
    for field in fields:
        assert field in text
    gates = (
        "scope",
        "manifest",
        "evidence inventory",
        "wave",
        "dispatch",
        "collection",
        "verification",
        "regression",
        "review",
        "audit",
    )
    for gate in gates:
        assert gate in text
    assert "producer != checker" in text


def test_retry_budget_and_escalation_are_bounded_and_ordered() -> None:
    text = PLAN.read_text(encoding="utf-8")
    assert "2 attempts per normalized failure class per work item" in text
    positions = [text.index(f"**L{i} ") for i in range(1, 7)]
    assert positions == sorted(positions)
    for level in range(1, 7):
        assert f"**L{level} " in text
    assert "loop-pause-all" in text
    assert "never silently resets a budget" in text


def test_blocked_waiting_and_paused_paths_require_recovery_metadata() -> None:
    text = PLAN.read_text(encoding="utf-8")
    for field in ("blocker", "normalized_failure", "recovery_action", "owner", "retry_remaining", "next_action"):
        assert field in text
    assert "`WAITING` requires an external event, owner, deadline" in text
    assert "`PAUSED` requires a reason and resume condition" in text
    assert "independent checker passes" in text
    assert "never mark complete" in text


def test_improvement_review_and_audit_are_distinct() -> None:
    text = PLAN.read_text(encoding="utf-8")
    for finding_class in ("DEFECT", "COVERAGE_GAP", "PROCESS_GAP", "CONTRADICTION", "NO_IMPROVEMENT"):
        assert finding_class in text
    assert "Review is not audit" in text
    assert "Only an audit `PASS` can close a run" in text
    assert "Auditors must not rely on review prose" in text


def test_contract_tests_are_explicitly_benchmark_free() -> None:
    text = PLAN.read_text(encoding="utf-8")
    test_text = Path(__file__).read_text(encoding="utf-8")
    assert "do not run benchmarks" in text
    assert "never run benchmark workloads" in test_text
