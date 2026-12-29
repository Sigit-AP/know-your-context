# Loop Engineering v2 — State Machine and Operating Contract

**Status:** normative design contract; planning-only. It does not change or claim to implement the current controller.
**Scope:** orchestration, evidence, recovery, review, and audit semantics. Benchmark execution is outside this contract.

## 1. Purpose and invariants

Loop v2 is a resumable, fail-closed state machine. Every run has one active state, one next action, a bounded budget, and a durable evidence pointer. A run may be paused or blocked, but it may never become silently idle.

The following are hard invariants:

1. **No idle:** every non-terminal state has a non-empty `next_action`; a waiting state names its event, owner, and deadline.
2. **Evidence before advancement:** a transition can advance only when its gate has a passing evidence bundle from an independent verifier.
3. **Fail closed:** missing, stale, contradictory, contaminated, or unverifiable evidence blocks advancement; it is never treated as success.
4. **Immutable run identity:** changing commit, harness, corpus, environment, scope, or contract version starts a new run and invalidates dependent claims.
5. **Bounded retries:** retries consume the state and failure-class budget; exhaustion escalates rather than looping.
6. **Review is not audit:** a review recommends a disposition; an audit independently establishes whether the disposition and evidence satisfy policy.
7. **Report-only default:** orchestration may produce reports and isolated proposals. It does not merge, release, or claim benchmark superiority.
8. **No benchmark implication:** contract tests validate this document and synthetic fixtures only; they do not run benchmarks.

## 2. Strategic phases and sub-phases

| Phase | Sub-phases | Exit outcome |
|---|---|---|
| **P0 Discover** | intake, signal scan, scope declaration | bounded objective and signal register |
| **P1 Freeze** | identity manifest, dependency graph, budget allocation | immutable run manifest |
| **P2 Understand** | evidence inventory, red-team, hypothesis register | prioritized work queue |
| **P3 Plan** | wave design, ownership, verifier design, recovery plan | executable wave packet |
| **P4 Execute** | dispatch, observe, collect, checkpoint | candidate evidence bundles |
| **P5 Verify** | maker/checker, gate evaluation, reconciliation | verified or blocked transition |
| **P6 Improve** | finding classification, smallest repair, regression probe | accepted improvement or escalation |
| **P7 Review** | synthesis, claim-boundary review, release recommendation | review disposition |
| **P8 Audit** | independent policy/provenance/completeness audit | audit disposition |
| **P9 Close** | publish bounded report, archive manifest, handoff | `CLOSED` or explicit `PARTIAL` |

P0–P3 are planning and control-plane work. P4 is the only execution phase. P5–P8 are verification and governance; P9 records the result. A phase may be revisited only through a named recovery transition, never by silently rewinding state.

## 3. State machine

The machine is defined by the JSON contract below. `READY` is not an idle state: it must have a queued action and dispatch deadline. `WAITING` is permitted only for an external event and must identify the event and owner. `BLOCKED` always has a recovery action. `PAUSED` always has a resume condition. `CLOSED`, `ABORTED`, and `EXPIRED` are terminal.

```json
{
  "contract": "loop-engineering-v2",
  "version": 2,
  "terminal_states": ["CLOSED", "ABORTED", "EXPIRED"],
  "states": {
    "DISCOVERING": {"phase": "P0", "next_action": true},
    "FROZEN": {"phase": "P1", "next_action": true},
    "UNDERSTANDING": {"phase": "P2", "next_action": true},
    "PLANNED": {"phase": "P3", "next_action": true},
    "READY": {"phase": "P4", "next_action": true},
    "EXECUTING": {"phase": "P4", "next_action": true},
    "VERIFYING": {"phase": "P5", "next_action": true},
    "IMPROVING": {"phase": "P6", "next_action": true},
    "REVIEWING": {"phase": "P7", "next_action": true},
    "AUDITING": {"phase": "P8", "next_action": true},
    "WAITING": {"phase": "control", "next_action": true},
    "BLOCKED": {"phase": "control", "next_action": true},
    "PAUSED": {"phase": "control", "next_action": true},
    "CLOSED": {"phase": "P9", "next_action": false},
    "ABORTED": {"phase": "P9", "next_action": false},
    "EXPIRED": {"phase": "P9", "next_action": false}
  },
  "transitions": [
    ["DISCOVERING", "FROZEN", "scope_gate"],
    ["FROZEN", "UNDERSTANDING", "manifest_gate"],
    ["UNDERSTANDING", "PLANNED", "evidence_inventory_gate"],
    ["PLANNED", "READY", "wave_gate"],
    ["READY", "EXECUTING", "dispatch_gate"],
    ["EXECUTING", "VERIFYING", "collection_gate"],
    ["VERIFYING", "REVIEWING", "verification_gate"],
    ["VERIFYING", "IMPROVING", "improvement_required"],
    ["IMPROVING", "READY", "regression_gate"],
    ["REVIEWING", "AUDITING", "review_gate"],
    ["AUDITING", "CLOSED", "audit_pass"],
    ["AUDITING", "IMPROVING", "audit_findings"],
    ["REVIEWING", "BLOCKED", "review_blocker"],
    ["AUDITING", "BLOCKED", "audit_blocker"],
    ["BLOCKED", "READY", "recovery_verified"],
    ["BLOCKED", "ABORTED", "escalation_exhausted"],
    ["WAITING", "READY", "event_received"],
    ["PAUSED", "READY", "resume_authorized"]
  ],
  "control_transitions": {
    "any_nonterminal": ["PAUSED", "WAITING", "BLOCKED"],
    "any_state": ["ABORTED", "EXPIRED"]
  }
}
```

A transition record must include `from`, `to`, `gate`, `run_id`, `state_version`, `actor`, `timestamp`, `next_action`, and the evidence-bundle IDs used by the gate. Illegal transitions, phase skips, and transitions without a gate result are rejected.

## 4. Gates and evidence bundles

Every gate has a maker and an independent checker. Gate results are `PASS`, `FAIL`, or `NOT_APPLICABLE` (with a written scope reason); absence is not a result. Minimum gates are: scope, manifest, evidence inventory, wave, dispatch, collection, verification, regression, review, and audit.

An evidence bundle is an append-only, content-addressed record:

```text
EvidenceBundle = {
  id, run_id, scope, claim, evidence_class,
  inputs[{id, digest}], artifacts[{uri, digest, kind}],
  command_or_method, exit_status, started_at, finished_at,
  environment_digest, producer, checker, verdict, limitations
}
```

A bundle is admissible only when its run identity matches, artifacts are readable, scope is complete, exit status is recorded, limitations are explicit, and `producer != checker`. Synthetic contract fixtures may satisfy shape tests; they do not establish product or benchmark claims. Evidence classes remain distinct: `PLAN`, `RESEARCH`, `IMPLEMENTATION`, `VERIFICATION`, `REVIEW`, and `AUDIT`.

## 5. Dependency graph and scheduling

Each work item declares `depends_on`, `blocks`, an owner, a verifier, and a bounded resource budget. The dependency graph must be acyclic. A node is dispatchable only when all dependencies have a passing gate and no invalidation descendant is active. Independent nodes may run in parallel; dependent nodes may not.

Canonical control-plane dependencies are:

```text
scope → manifest → inventory → wave-plan → dispatch → collection
collection → verification → (review | improvement)
improvement → regression → dispatch
review → audit → (close | improvement)
```

Invalidation propagates forward through descendants. Evidence from a failed or superseded ancestor cannot be reused by a child.

## 6. Retry budgets and escalation L1→L6

Budgets are ceilings, not targets. Default retry budget is **2 attempts per normalized failure class per work item**. An attempt must change the hypothesis, input, or recovery action; repeating the same attempt is a circuit-breaker violation. Budget accounting is durable and includes consumed, remaining, reason, and owner.

| Level | Trigger | Required action | Exit |
|---|---|---|---|
| **L1 Observe** | first failure or missing artifact | capture failure and preserve evidence | retry with same scope only if transient |
| **L2 Diagnose** | repeated failure class | classify root cause and write recovery hypothesis | bounded recovery attempt |
| **L3 Isolate** | recovery may contaminate siblings | quarantine work item and invalidate descendants | isolated rerun or block |
| **L4 Re-plan** | budget exhausted or gate contradiction | change scope/dependency/experiment design | new wave packet and checker |
| **L5 Escalate** | policy, safety, resource, or provenance blocker | operator decision with explicit options | authorize, narrow claim, or stop |
| **L6 Stop** | unsafe, unverifiable, expired, or no-progress run | abort/expire; retain all evidence and finding | terminal, no automatic retry |

Escalation never silently resets a budget. L5 and L6 require an operator/audit record. A kill switch (`loop-pause-all`) immediately prevents new dispatch and mutation-capable work.

## 7. Blocked and recovery paths

`BLOCKED` requires `blocker`, `normalized_failure`, `recovery_action`, `owner`, `retry_remaining`, and `next_action`. Recovery must first preserve the failed bundle, then classify impact, repair or re-plan in isolation, run a regression gate, and return to `READY` only after an independent checker passes. If no safe recovery exists, transition to `ABORTED` or `EXPIRED`; never mark complete.

`PAUSED` requires a reason and resume condition. Resume revalidates run identity, dependencies, budgets, and kill-switch state. Any digest drift creates a new run. `WAITING` requires an external event, owner, deadline, and timeout transition to `BLOCKED` or `EXPIRED`.

## 8. Improvement findings

Findings are durable records with `finding_id`, observed evidence, invariant violated, severity, normalized failure, suspected cause, smallest safe change, regression probe, owner, and disposition. Findings are classified `DEFECT`, `COVERAGE_GAP`, `PROCESS_GAP`, `CONTRADICTION`, or `NO_IMPROVEMENT`. A `NO_IMPROVEMENT` result is evidence, not permission to retry indefinitely. Improvement is complete only after the probe passes and the original finding is linked to the new bundle.

## 9. Review/audit separation

The **review** asks whether the work is coherent and whether a bounded claim is recommendable. Reviewers may be implementers, but they may not approve their own work. The **audit** independently checks provenance, completeness, policy, gate ordering, retry/escalation compliance, and claim boundaries against raw bundles. Auditors must not rely on review prose and may not be the producer or reviewer for the audited scope.

Only an audit `PASS` can close a run. Review `PASS` alone transitions to `AUDITING`; audit findings transition to `IMPROVING` or `BLOCKED`. Closure publishes the bounded denominator, exclusions, unresolved findings, run ID, and audit bundle.

## 10. Contract-test boundary

`tests/competitive/test_loop_v2_contract.py` tests the normative structure above: JSON validity, phase/state coverage, transition legality, gate/evidence requirements, dependency acyclicity, bounded retries, escalation ordering, blocked/recovery requirements, review/audit separation, and the no-idle invariant. It uses document parsing and synthetic values only. It must not import or invoke the current controller, run a benchmark, mutate source, or claim implementation conformance. Controller integration is a later change under a separate plan.
