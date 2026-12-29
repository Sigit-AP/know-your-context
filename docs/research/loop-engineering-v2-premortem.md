# Loop Engineering v2 — Pre-Mortem

**Status:** planning artifact; assume the v2 loop fails after launch and work backward.
**Scope:** the operating loop, not a particular product feature.
**Method:** PM pre-mortem categories (Tigers, Paper Tigers, Elephants) plus explicit owner, trigger, mitigation, and recovery. Risks are ranked by harm to decision quality and recoverability, not by how dramatic they sound.

## Failure scenario

Six weeks after adoption, the team reports that Loop Engineering v2 is “500% better.” In practice, it has produced polished plans, more dashboards, and many agent runs, but the important outcome has not improved. A competitor-shaped benchmark drove design choices; several metrics were optimized at the expense of correctness and recovery; a provider outage left state unclear; and the loop kept retrying after its evidence had stopped improving. Nobody can say which claims are current, reproducible, or safe to roll back.

The prevention principle is simple: **no loop advances on narrative, volume, or a single metric. It advances only on a bounded outcome, a red-capable probe, fresh raw evidence, and an independent closure decision.**

## Tigers — real risks

### T1. Oversimplification turns four frameworks into slogans

- **Failure mode:** PM becomes “pick a priority,” Matt becomes “make a module,” Superpowers becomes “write tests,” and measure-first becomes “run a benchmark.” Trade-offs, seams, failure modes, and recovery disappear.
- **Early signal:** artifacts mention framework names but omit an owner, denominator, test seam, kill criterion, or recovery path.
- **Mitigation:** require the cross-framework contract: outcome, hypothesis, interface/invariants, RED test, evidence command, independent verifier, and stop condition. Reject incomplete wave manifests.
- **Owner / gate:** coordinator; pre-dispatch schema check.
- **Recovery:** mark the wave `PARSIAL`, return to framing, and rewrite only the missing decision/artifact; do not proceed from a framework label.

### T2. Metric gaming and false “500%” claims

- **Failure mode:** inflate the numerator with planned capabilities, duplicate rows, easy fixtures, changed thresholds, favorable samples, or a denominator that excludes failures. “500%” is treated as a product outcome.
- **Early signal:** headline total does not mechanically reconcile; denominator changes after measurement; raw rows are absent; competitor and internal rows use different workloads; hit/no-hit is called accuracy or relevance.
- **Mitigation:** freeze rubric, numerator, denominator, selection rule, HEAD, corpus/harness digest, and formula before execution. Generate totals from raw rows. Report research depth, planned capabilities, implemented capabilities, and performance as separate figures. Print exclusions beside every percentage.
- **Owner / gate:** independent scorer; arithmetic and claim gates are launch-blocking.
- **Recovery:** invalidate the verdict, preserve raw rows, regenerate from a clean manifest, and downgrade claims to `BELUM TERUKUR` or `PARSIAL`. Never repair a headline by hand.

### T3. Competitor overfit displaces the actual outcome

- **Failure mode:** imitate a competitor’s visible feature or workload, tune to its corpus, or chase its score while degrading correctness, latency variance, memory, fairness, security, or recovery.
- **Early signal:** a change has no user outcome except “beat competitor”; it wins only on the reference-shaped corpus; holdout or negative control regresses; competitor observation is being treated as proof of causality.
- **Mitigation:** keep competitor rows separate from KYC rows. Require a causal hypothesis, holdout corpus, negative control, seed/process variation, and at least one adversarial case absent from tuning. Preserve frozen contracts and no-model/no-provider boundaries.
- **Owner / gate:** PM plus independent performance/correctness verifier; holdout gate is launch-blocking.
- **Recovery:** kill switch the optimization, restore last known-safe implementation, rerun the original regression and baseline, and retain the rejected experiment with its reason.

### T4. Endless loops consume budget without learning

- **Failure mode:** agents retry a failing benchmark, provider, or repair indefinitely; each attempt changes wording but not hypothesis, input, or conditions.
- **Early signal:** repeated normalized failure key; no new evidence; budget or wall-time crosses the ceiling; state has no next safe command; “try again” is the only recovery plan.
- **Mitigation:** cap retries (default two per normalized failure), use circuit breakers, require a changed hypothesis or human decision, and enforce per-wave/daily token, wall, child, disk, and RAM budgets. `loop-pause-all` must stop dispatch and mutation.
- **Owner / gate:** coordinator/operator; budget and kill-switch gate.
- **Recovery:** pause, persist checkpoint, classify the blocker, and resume only with a new experiment or explicit scope reduction. If no decision remains, close as no-op.

### T5. Blocked dependencies are mistaken for coding work

- **Failure mode:** missing corpus, unavailable reference, stale service, required credential, incompatible tool, or upstream decision is hidden inside a task. Agents produce speculative code or fabricate evidence.
- **Early signal:** task cannot state its exact input; required artifact is inaccessible; provider/service is not in the manifest; a child reports completion without the required command output.
- **Mitigation:** dependency preflight before dispatch: access, version, digest, health, permissions, and expected exit code. Make dependencies explicit in the task interface. Mark unavailable evidence `BLOCKED`/`N/A`; never substitute plausible output.
- **Owner / gate:** wave owner; preflight gate before any mutation or benchmark.
- **Recovery:** preserve completed independent work, record the blocker and unblock condition, narrow to a dependency-free slice, or ask the operator. Do not infer results from adjacent modes.

### T6. Provider or agent failure corrupts continuity

- **Failure mode:** provider outage, timeout, context loss, child crash, partial write, or stale worktree leaves state ambiguous. A coordinator trusts the agent’s prose and advances.
- **Early signal:** missing exit code, incomplete artifact, orphan process, dirty unexpected files, provider error without retry classification, or state checkpoint older than the last mutation.
- **Mitigation:** artifacts and exit codes are authoritative; child reports are advisory. Use isolated worktrees, foreground commands, immutable manifests, append-only run logs, periodic checkpoints, and independent diff inspection. Keep a direct fallback provider path where configured, but do not claim equivalence without evidence.
- **Owner / gate:** coordinator plus independent verifier; state/provenance gate.
- **Recovery:** stop mutation, inspect `git diff` and process state, quarantine partial artifacts, restore or roll back to the last verified checkpoint, and dispatch only missing scopes. If evidence is lost, mark the claim unverifiable; never reconstruct numbers.

### T7. False confidence from “500%” coverage hides missing behavior

- **Failure mode:** a broad scorecard reports dramatic coverage while ambiguous symbols, non-ASCII inputs, server mode, relevance, crash recovery, or error semantics remain unmeasured.
- **Early signal:** planned or source-read items counted as implemented; required cells silently absent; no adversarial/negative controls; percentage has no exclusions.
- **Mitigation:** semantic-cell matrix with explicit `TERBUKTI`, `PARSIAL`, `HISTORICAL`, `BELUM TERUKUR`, and `N/A`. A capability counts only with a fresh passing proof. Keep learning evidence, product proof, and product stress distinct.
- **Owner / gate:** claim-language auditor; completeness gate.
- **Recovery:** narrow the headline to the bounded rubric, list gaps, and create named residual waves with acceptance tests.

### T8. A shallow design makes verification meaningless

- **Failure mode:** logic is scattered through callers, the interface exposes implementation details, or the test seam bypasses the real call chain. The focused test passes while the system behavior remains wrong.
- **Early signal:** many callers duplicate policy; tests need internal knowledge or heavy setup; a module has one adapter and a growing public surface; deleting it would not remove complexity.
- **Mitigation:** design the deep module and seam before implementation. Test through the interface at the smallest seam that reproduces the outcome; document internal seams separately. Use the deletion test and require an independent design review.
- **Owner / gate:** design owner/reviewer; architecture and regression gate.
- **Recovery:** stop feature expansion, create a minimal reproducer at the real seam, move policy behind a smaller interface, and re-run RED/GREEN plus the original end-to-end probe.

### T9. Recovery changes the goal or silently weakens contracts

- **Failure mode:** after a failed gate, the team changes the target, threshold, error meaning, frozen payload, or denominator so the wave can pass.
- **Early signal:** acceptance criteria edited after results; “temporary” compatibility exceptions; rollback does not restore bytes, scores, or generation state; a missing capability is relabelled.
- **Mitigation:** keep global outcome and acceptance stable; allow only local recovery plans to change. Freeze v1/v2 contracts, require explicit versioned addenda, and test rollback/crash behavior.
- **Owner / gate:** operator/release reviewer; contract and rollback gates.
- **Recovery:** restore last known-safe artifact, fork a new run ID if the manifest changed, and record the failed hypothesis. Any changed goal requires a new PM decision, not a repaired verdict.

## Paper Tigers — concerns to keep proportional

These are plausible worries but should not consume the loop unless evidence promotes them to Tigers.

1. **“Four frameworks are too many for small tasks.”** For a one-line deterministic fix, use a compressed loop: outcome, focused test, implementation, fresh verification. The full artifact set is for non-trivial waves; the invariants still apply.
2. **“Independent review always doubles the cost.”** A lightweight checker can inspect the exact diff and command. The cost is justified when the claim is consequential; do not build a committee for a trivial patch.
3. **“Determinism forbids useful exploration.”** Exploration is allowed; it is simply labelled exploratory and cannot be promoted to product proof without a pinned follow-up measurement.
4. **“A competitor benchmark is inherently invalid.”** It is useful as context when workload, version, environment, and limits are comparable. It becomes invalid when treated as causal or universal proof.
5. **“A kill switch means the system lacks confidence.”** A kill switch is evidence of operational maturity. It is only a risk if it is untested or cannot restore a safe state.

## Elephants — unspoken worries requiring investigation

### E1. The team optimizes for artifacts because outcomes are harder to measure

- **Question:** What user decision or system behavior changes if this wave succeeds?
- **Probe:** ask the owner to name the pre/post outcome, beneficiary, and decision; reject artifact-only objectives.
- **Escalation:** if no outcome can be measured, classify as research/design only, not a shipped improvement.

### E2. “Independent” verification may share the maker’s assumptions

- **Question:** Did the checker see the raw evidence and have permission to reject the hypothesis?
- **Probe:** fresh reviewer receives spec, plan, diff, and artifacts—not the maker’s conclusion—and records an independent verdict.
- **Escalation:** rotate reviewer or use a blind/generated scorer when the same team owns the rubric and implementation.

### E3. The operator cannot safely pause or resume a live loop

- **Question:** Can a kill-switch event leave no mutation ambiguity and can a fresh session resume without chat memory?
- **Probe:** run a pause/resume drill at a wave boundary; inspect `STATE.md`, run log, manifest, active children, and next command.
- **Escalation:** no unattended operation until the drill passes.

### E4. Budgets are recorded but not enforced

- **Question:** What actually stops a runaway child, provider retry, disk growth, or benchmark storm?
- **Probe:** inject a timeout/repeated failure and verify circuit breaker, checkpoint, and operator-visible status.
- **Escalation:** treat missing enforcement as launch-blocking, not a documentation gap.

### E5. “Simple deterministic evidence” excludes important human or qualitative outcomes

- **Question:** Which outcomes need judgement, and how is that judgement bounded and audited?
- **Probe:** pair qualitative review with a rubric, examples, independent reviewers, and explicit uncertainty; do not convert it into fake precision.
- **Escalation:** report qualitative evidence separately from deterministic product metrics.

## Launch-blocking action table

| Risk | Required action before unattended v2 use | Owner | Evidence of closure |
|---|---|---|---|
| Oversimplification | Validate a wave schema containing all four roles and recovery fields | Coordinator | Rejected incomplete fixture + passing complete fixture |
| Metric gaming / false 500% | Mechanical scorer with frozen denominator and claim vocabulary | Evidence owner | Generated totals reconcile from raw rows |
| Competitor overfit | Holdout, negative control, adversarial case, separate competitor ledger | PM + verifier | Same change passes holdout without contract/cost regression |
| Endless loops | Enforced retry/budget circuit breaker and `loop-pause-all` drill | Operator | Run log shows pause, checkpoint, and safe resume |
| Blocked dependencies | Dependency preflight and explicit BLOCKED/N/A status | Wave owner | Preflight transcript with expected failure handling |
| Provider/agent failure | Crash/timeout/partial-write recovery drill | Coordinator | Last verified artifact restored; no fabricated rows |
| Shallow seam | Design review identifies interface, seam, invariants, and real regression test | Design owner | Independent reviewer accepts seam test |
| Contract/goal drift | Immutable manifest and new-run rule on changed acceptance | Release reviewer | Drift invalidates old verdict; new run is linked |

## Recovery protocol

When any Tiger triggers:

1. **Stop promotion:** no merge, release claim, threshold change, or score publication.
2. **Preserve evidence:** append the event; do not rewrite raw rows or delete failed artifacts.
3. **Classify:** `BLOCKED`, `INVALIDATED`, `PARSIAL`, or `PAUSED_BY_OPERATOR`; name the normalized root cause.
4. **Freeze state:** record run ID, HEAD, worktree, active children, budget, last verified artifact, and next safe command.
5. **Choose the smallest recovery:** rerun a clean affected window, repair the scorer in isolation, narrow scope, restore the last known-safe implementation, or escalate to the operator.
6. **Require a changed condition:** a new hypothesis, fixed dependency, corrected harness, or explicit decision. Do not blind-retry.
7. **Verify independently:** rerun the red-capable probe, adjacent/full gates, and claim arithmetic. The original failure must be explained or remain open.
8. **Resume or close honestly:** resume only with a matching manifest; otherwise fork a new run. If evidence cannot be recovered, say `BELUM TERUKUR`.

## Pre-mortem decision

The largest risks are Tigers T2, T4, T5, and T6 because they can make the loop look productive while destroying trust in its evidence or continuity. They are launch-blocking until the mechanical scorer, budgets/circuit breaker, dependency preflight, durable state, and recovery drills have fresh transcripts. T1, T3, T7, T8, and T9 remain launch-blocking when they affect a consequential claim; otherwise they may be fast-follow only with the affected claim explicitly narrowed.

The safe v2 posture is therefore **report-only first, isolated mutation second, independent verifier before promotion, and a kill switch always present**. No “500%” or “complete” statement is permitted without its bounded rubric, denominator, raw evidence, verifier result, and exclusions.
