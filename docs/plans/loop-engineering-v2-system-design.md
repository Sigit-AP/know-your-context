# Loop Engineering v2 — Competitive Improvement Operating System

**Status:** design only. This document authorizes no source change, benchmark run, merge, or commit.
**Scope:** the competitive-improvement loop for Know Your Context (KYC), Graphify, and CodeGraph.
**Design intent:** replace a linear wave/task queue with a closed-loop operating system that can discover evidence, make decisions, coordinate work, preserve lineage, and stop safely.

## 1. System purpose, context, and meaning

### Purpose

The loop exists to make KYC measurably better than both reference products across declared levels and conditions, without confusing a plan, a capability listing, or a favorable sample with proof. It converts observed competitive gaps into independently verified KYC improvements and durable learning.

### Context

The loop operates under these conditions:

- Graphify and CodeGraph are separate comparison subjects, not one combined opponent.
- A competitor observation is a reference input. It is never proof that KYC is correct.
- Claims are bounded by a frozen rubric, level, corpus, workload, metric, and evidence class.
- KYC has a no-model/provider/vector runtime boundary and frozen contracts; the loop must not weaken either.
- Performance measurements are noisy and must be same-window, serial, repeated, and accompanied by errors and bands.
- A missing, stale, contaminated, or non-comparable cell is `BELUM TERUKUR`, not zero.

### Meaning

The loop is not a backlog, scheduler, or “run six waves” script. A work item is meaningful only as a causal chain:

`purpose → objective → signal → baseline → weakness → cause → decision → change → independent proof → learning`

A level describes the maturity of evidence and control, not merely the order in which tasks run. A cycle may return to an earlier level, split into multiple cycles, or terminate without a fix when the evidence does not support action.

## 2. North-star objectives

The operating system optimizes four objectives simultaneously:

1. **Competitive superiority:** improve KYC on the declared metric and condition against each competitor, with a separate ledger and no denominator manipulation.
2. **Evidence integrity:** every claim is reproducible from raw artifacts, exact commands, exit codes, immutable inputs, and independent verification.
3. **Causal improvement:** fix root causes rather than benchmark symptoms; preserve correctness, security, frozen contracts, and generality outside the observed fixture.
4. **Operational continuity:** the loop is resumable, budgeted, observable, pausable, killable, and able to continue from durable state without chat memory.

North-star completion is not “100%.” The strongest claim is bounded: `N/N` defined rubric items verified in one named run, with exclusions and unmeasured cells shown.

### Success measures

- Every accepted improvement has a pre-change baseline, a named root cause, an original design, a regression probe, an audit, and a same-manifest retest.
- Every headline is mechanically derived from raw cells; arithmetic reconciles.
- No protected metric regresses, no errors are censored, and no evidence crosses windows silently.
- Residual weaknesses become new discovery signals rather than disappearing at closure.
- A pause, rollback, or provider failure leaves sufficient state to resume or explain the decision.

## 3. Requirements versus engineering additions

### User requirements carried into v2

- Continuously improve KYC against both Graphify and CodeGraph.
- Use the competitive-improvement sequence: discover weakness, research the root cause, plan, build, review/audit, retest, and close or continue.
- Keep L1–L6 progression and do not simplify it into a task queue.
- Harvest weaknesses from both competitors and from KYC’s own results.
- Expand the gap toward a 500% aspiration rather than stopping at a small local win.
- Preserve state, lineage, evidence, rollback, pause, and kill controls.
- Report positive and negative conditions honestly; do not claim completion from missing evidence.

### Engineering additions in this design

These are safeguards and operating mechanisms added to make the requirements executable:

- a purpose/context/meaning model and objective hierarchy;
- a signal bus and typed intake records;
- separate competitor lanes plus a KYC self-regression lane;
- semantic baseline and canonical-row selection;
- explicit hypothesis/root-cause confidence and falsification controls;
- portfolio prioritization, budget allocation, and 500% gap expansion math;
- maker/checker/auditor separation;
- immutable manifests, append-only events, artifact lineage, and derived views;
- condition matrices, negative evidence, rollback transactions, and circuit breakers;
- closure as a decision with residual learning, not a status edit.

## 4. Operating model: planes and roles

The system has five cooperating planes:

| Plane | Responsibility | Forbidden shortcut |
|---|---|---|
| **Sense** | discover changes, regressions, competitor weaknesses, and environmental risk | treating a README or capability list as proof |
| **Decide** | establish baseline, root cause, priority, budget, and acceptance | building before a falsifiable cause exists |
| **Change** | plan and build an original KYC improvement in an isolated worktree | copying competitor source/tests or benchmark-specific branches |
| **Prove** | review, audit, retest, score, and compare raw evidence | allowing the maker to verify their own result |
| **Remember** | persist state, lineage, lessons, residuals, and rollback pointers | relying on chat, append order, or mutable summaries |

### Required roles

- **Operator/owner:** sets purpose, authorizes mutation windows, approves final claims, and controls pause/kill.
- **Loop coordinator:** owns the state machine, dispatches disjoint scopes, enforces budgets, and performs the post-wave transaction.
- **Evidence/REA investigator:** cites real paths, traces, commands, and raw outputs; separates observation, hypothesis, and confirmed cause.
- **Measure-first analyst:** freezes the question, controls confounders, computes baseline, repeats noisy measures, and attempts falsification.
- **Planner/PM:** defines benefit, acceptance, denominator, scope, risk, budget, owner, and kill criteria.
- **Maker:** implements the original KYC design and focused tests in an isolated worktree.
- **Reviewer:** checks design, diff, tests, contracts, and failure behavior; does not replace the auditor.
- **Independent auditor/verifier:** checks provenance, copy boundary, raw artifacts, arithmetic, reproducibility, and retest.
- **Release/closure authority:** accepts, partially accepts, rejects, or rolls back the cycle.

One actor may hold multiple non-conflicting roles only when the run records that fact; maker and independent verifier must remain distinct.

## 5. The v2 lifecycle

The lifecycle is a controlled graph, not a fixed queue:

`SENSE → FREEZE → BASELINE → HARVEST → DIAGNOSE → PRIORITIZE → PLAN → BUILD → REVIEW → AUDIT → RETEST → DECIDE → CLOSE | ROLLBACK | REOPEN`

At every transition the coordinator checks `loop-pause-all`, input digests, scope, budgets, and blockers. A failed gate returns to the smallest explanatory state. A new signal can fork a new cycle without mutating the active cycle.

### Phase contracts

1. **Sense:** detect a signal and create an intake record; no claim or build yet.
2. **Freeze:** pin HEAD, worktree, corpus, harness, binaries, host, interpreter, workload, and time window.
3. **Baseline:** measure KYC and both competitors under identical declared conditions; capture controls and negative cases.
4. **Harvest:** enumerate weaknesses independently for Graphify, CodeGraph, and KYC; preserve separate evidence.
5. **Diagnose:** reproduce, isolate setup/data/harness faults, and test competing root causes.
6. **Prioritize:** rank by impact, confidence, reach, risk, cost, and gap-expansion value; reserve capacity for regressions and correctness.
7. **Plan:** define original design, acceptance, holdout, regression probes, rollback, and kill conditions.
8. **Build:** use isolated worktree and RED/GREEN/regression discipline; no benchmark-specific cheating.
9. **Review:** inspect design and diff independently before expensive measurement.
10. **Audit:** verify provenance, contracts, licenses, copy boundary, raw ledger, scorer, and negative conditions.
11. **Retest:** run the identical frozen matrix, repetitions, controls, and holdout; invalidate contaminated cells.
12. **Decide:** classify `IMPROVED`, `NO_CHANGE`, `REGRESSED`, or `INVALID`; never upgrade by prose.
13. **Close:** publish bounded result, preserve rollback, record residuals, and emit next signals.

## 6. L1–L6 progression

Levels are cumulative evidence gates. L5/L6 do not excuse missing L1–L4 proof.

| Level | Operating meaning | Required evidence | Failure disposition |
|---|---|---|---|
| **L1 — Observe and reproduce** | The weakness is real and scoped. | Separate competitor observation, KYC baseline, pinned input, exact command, raw output, exit code, and negative/control case. | `OPEN` if not reproducible; `INVALID` if harness/data fault. |
| **L2 — Explain** | A falsifiable root cause is more likely than alternatives. | Reproduction, controls, traces/source evidence, excluded causes, confidence, and independent diagnosis review. | Return to baseline or create a new experiment. |
| **L3 — Commit to a change** | A bounded original intervention is worth attempting. | Priority decision, design, acceptance metrics, holdout, regression probes, budget, owner, dependencies, rollback, and kill criteria. | Reject/defer without building. |
| **L4 — Build and inspect** | The change exists without violating boundaries. | Isolated worktree, RED/GREEN/regression results, focused gates, diff review, frozen-contract and copy scans. | Quarantine and return to plan/build. |
| **L5 — Prove improvement** | The change improves the target without hidden regression. | Same-manifest retest for KYC and both competitors, repeated noisy metrics with band, errors, denominator, holdout, audit, and mechanical scoring. | Roll back on protected regression; reopen diagnosis on no change. |
| **L6 — Institutionalize** | The improvement is durable and the loop learns. | Closure decision, lineage-complete artifacts, rollback pointer, residual weaknesses, updated discovery rules/rubric, and reproducible resume checkpoint. | Keep `PARSIAL`/`OPEN`; do not erase residuals. |

## 7. Discovery signal system

Signals are typed, deduplicated by normalized identity, and assigned severity:

- **Integrity:** changed HEAD, corpus/harness/binary digest, mixed window, stale store, duplicate or non-canonical ledger row, arithmetic mismatch.
- **Competitive:** new Graphify weakness, new CodeGraph weakness, KYC loss/tie, capability change, competitor version change.
- **Quality:** correctness failure, ambiguity, non-ASCII, relevance gap, missing proof test, error-rate increase, censoring.
- **Performance:** latency/RSS/throughput regression, storm failure, resource pressure, unstable band.
- **Safety:** security, provenance, license, frozen-contract, forbidden dependency, or copy-boundary concern.
- **Operational:** child/provider failure, budget exhaustion, missing artifact, deadlock, repeated normalized failure, pause/kill request.

P0 integrity/safety/kill signals stop publication and mutation. P1 signals create prioritized cycles. P2 signals are queued only when their evidence is actionable. Repeated identical failures trip a circuit breaker and require a changed hypothesis or operator decision.

## 8. Baseline and weakness harvesting

### Baseline contract

A baseline is a semantic record, not “the latest row.” It contains: run ID, cycle ID, HEAD, product, level, surface, metric, mode, query/corpus IDs, exact argv/env (redacted), tool/harness/corpus digests, host, repetitions, raw values, error counts, denominator, confidence/band, and canonical-selection reason.

The baseline must include:

1. KYC before the change;
2. Graphify in its own ledger;
3. CodeGraph in its own ledger;
4. control workload and negative condition;
5. prior accepted KYC baseline where available;
6. missing/unmeasured cells explicitly labeled.

A valid baseline is same-window and admitted. Historical data can guide intake but cannot satisfy a current retest.

### Harvest matrix

For each competitor separately, inspect the same surfaces: ingest, query, code intelligence, CLI, daemon/server, correctness, ambiguity, non-ASCII, errors, latency, RSS, throughput, and resilience. Record both:

- **Observed weakness:** what the competitor demonstrably cannot do or does poorly, with raw proof.
- **Observed strength:** what KYC must not regress while closing the gap.

Also harvest KYC weaknesses even when both competitors are weaker. The goal is robust superiority, not exploiting a shared defect. Never copy implementation; extract behavior, contract, limitation, and testable lesson only.

## 9. Root-cause and prioritization system

Every finding produces a root-cause record with hypothesis, evidence, controls, excluded causes, confidence, diagnostic commands, and verifier. Classify causes as product, data, harness, environment, integration, or measurement. A competitor weakness without a KYC causal path remains a reference finding, not a build ticket.

Prioritize as a portfolio, not a first-in/first-out queue:

`priority = (impact × reach × evidence_confidence × gap_expansion_value × safety_value) / (cost × change_risk)`

The formula is a decision aid, not a fabricated precision score. The record must explain each factor and preserve ties/uncertainty. Reserve capacity for correctness, regressions, safety, and infrastructure; do not spend all capacity on headline performance.

## 10. Gap expansion toward 500%

“500%” is an aspiration for gap expansion, not permission to invent a product-wide score. It must be declared per metric, level, competitor, and direction.

For a beneficial metric, define a normalized gap against the relevant opponent and baseline. For lower-is-better metrics invert the ratio; for zero/absent denominators use `null` plus `unbounded`, never infinity. Report raw values first, then the derived gap. A cycle may claim a 500% expansion only when:

- the denominator is non-zero and defined;
- baseline and retest share the manifest and condition;
- errors and query counts are unchanged or explicitly explained;
- the result survives repetition/band rules;
- a holdout/regression set does not materially worsen;
- both competitor lanes and KYC self-regression are accounted for.

Track three separate targets: **close the observed loss**, **create durable headroom**, and **expand the verified margin toward 500%**. If a metric is not comparable, keep it `BELUM TERUKUR`; do not convert an aspiration into a pass/fail product score.

## 11. State, lineage, and evidence

### Durable state

The live checkpoint contains current run/cycle, phase, L-level, frozen identities, active owners, pending semantic cells, budget consumed/remaining, blockers, pause/kill state, last verified artifact, rollback pointer, and exact next safe action. Every active item has `owner`, `verifier`, `depends_on`, `artifact`, `digest`, `command`, `exit_code`, `observed`, `denominator`, `root_cause`, `next_action`, and `recheck_condition`.

### Lineage graph

Artifacts form an append-only DAG:

`signal → baseline → finding → root cause → priority decision → plan → worktree/build → review → audit → retest cells → verdict → closure/rollback → next signal`

Every node records parent IDs, schema, actor, UTC timestamps, input digests, output digests, status, and invalidation reason. Derived verdicts are regenerated from raw cells. Mutable summaries are views, never evidence. Semantic identity selects canonical rows; append position never does.

### Evidence classes

- `PS`: product stress evidence.
- `PP`: product proof/test evidence.
- `LE`: learning/reference evidence.
- `HISTORICAL`: valid old-window evidence.
- `BELUM TERUKUR`: required evidence absent, invalid, stale, or incomparable.
- `N/A`: genuinely inapplicable under the runtime boundary.

`LE` cannot satisfy `PS`; a unit test cannot satisfy a cross-product stress claim. Child prose is routing metadata only.

## 12. Positive and negative conditions

The loop records success and failure conditions symmetrically.

### Positive conditions

- reproduced weakness and baseline;
- accepted root cause and original design;
- focused tests and relevant gates pass;
- same-window retest improves the target;
- errors do not rise or censor latency;
- holdout and protected metrics remain within threshold;
- raw artifacts, arithmetic, lineage, and independent audit pass.

### Negative conditions

- setup/data/harness fault explains the observation;
- output is faster only because failures exit early;
- missing competitor/mode is treated as zero;
- mixed window, stale store, duplicate, synthetic, or hand-edited evidence;
- planned capability has no proof test;
- frozen contract, security, license, provenance, or copy boundary violation;
- budget, resource, or kill criterion breached;
- repeated attempt produces no causal improvement;
- any protected metric regresses.

Negative conditions block closure or trigger rollback; they are not footnotes.

## 13. Review, audit, rollback, pause, and kill

### Review and audit

Review checks design and diff before retest. Audit independently checks raw evidence, exact commands, input digests, separate ledgers, scorer arithmetic, copy boundary, contracts, and failure semantics. The maker cannot approve their own result.

### Rollback

Rollback is a transaction: preserve failed worktree and raw evidence, mark the cycle `ROLLED_BACK`, restore the last verified artifact/commit atomically, rerun the regression probe, record the trigger and verifier, and open a new diagnosis. Never weaken thresholds to avoid rollback.

### Pause

`loop-pause-all` is checked before dispatch, build, measurement, and publication. On activation: stop new mutation and measurement, checkpoint state, append `PAUSED_BY_OPERATOR`, preserve artifacts, safely terminate active mutation, and require explicit resume after digest/worktree checks. Read-only verification may finish only if safe.

### Kill

Kill on operator request, integrity/safety violation, repeated normalized failure after the retry budget, unrecoverable manifest drift, resource danger, or a violated hard invariant. Kill is not deletion: preserve the run log, evidence, reason, and resume/closure disposition. A killed cycle cannot be relabeled complete.

## 14. Closure and continuation

A cycle closes only when L1–L6 pass, both competitors retain separate evidence, KYC baseline and improvement are reproducible, the root cause/design are accepted, gates and audit pass, retest is complete, arithmetic reconciles, no protected metric regresses, rollback is documented, and residuals are explicit.

Closure emits:

- bounded verdict and evidence class;
- raw and derived metric deltas, bands, denominators, and exclusions;
- accepted/rejected/rolled-back decision;
- lineage and reproducibility manifest;
- lessons and new discovery signals;
- next safe action or explicit operator pause.

An unresolved weakness is not hidden by closure. It becomes `OPEN` or `BLOCKED` with an owner and recheck condition. The coordinator must never end after a gate with unexplained pending work: the next state is dispatch, recovery, or logged pause.

## 15. v2 acceptance test for the design

The design is operationally real only when one live run demonstrates: a signal, frozen baseline, separate Graphify/CodeGraph/KYC findings, a root-cause decision, a prioritized plan, independent review/audit, same-manifest retest, a positive or negative decision, durable lineage, and either closure, rollback, recovery, or explicit pause. A document or controller that merely advances `L1 → L6` without these artifacts is a task queue, not Loop Engineering v2.

The current controller/wave runner and RunState tests provide useful persistence, phase-transition, admission, repetition, separate-ledger, and fail-closed primitives. They are implementation inputs for a later build; this document intentionally does not prescribe product-source changes or claim that v2 is implemented.
