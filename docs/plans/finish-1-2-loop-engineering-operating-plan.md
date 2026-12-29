# Finish #1/#2 — Red-Team and Loop-Engineering Operating Plan

**Status:** planning artifact only. No source change, no benchmark execution, no commit.
**Repo:** `/root/know-your-context`
**Planning baseline observed:** branch `main`, working tree already ahead of `origin/main` by 3 commits; audit documents target HEAD `bfc9cc1`, while the current HEAD must be frozen again before any execution wave.
**Primary evidence:** `docs/research/finish-1-2-audit.md`, `docs/research/finish-red-team.md`, `docs/research/finish1-gap-register.md`, `docs/verdict.md`.

## 1. Operating rule

Finish #1/#2 is not a single score or a one-shot benchmark. It is a resumable evidence loop:

`discover → freeze scope → research/red-team → plan wave → dispatch isolated subagents → verify independently → reconcile ledger → update state → pause/resume or advance`.

The loop is **report-only by default**. It may propose or prepare changes in isolated worktrees, but nothing merges and no finish claim changes without an independent verifier and a human release decision. This plan does not authorize source edits or heavy benchmark execution in the planning phase.

### Explicit separation

- **User plan:** close Finish #1/#2 honestly, use subagents, perform red-team research, preserve live/resumable execution, do not change source or commit, and prevent false 100% claims.
- **Engineering additions in this document:** the signal taxonomy, wave decomposition, immutable run manifest, semantic canonical-row rule, maker/checker gates, budgets, pause/recovery protocol, kill switch, and arithmetic/reproducibility invariants. These are operating safeguards, not claims that the user already approved implementation.

## 2. Current red-team baseline

The current documents contain useful evidence but do **not** support a final Finish #1/#2 claim:

| Finding | Operational consequence |
|---|---|
| Finish #1 official ledger is historical/old-HEAD | Current claims remain `HISTORICAL` until a fresh instrument run is pinned. |
| Headline and per-level WIN/SETARA/KALAH counts disagree | Mechanical regeneration is mandatory; hand-edited totals are rejected. |
| L1 is not canonically synchronized; `tail -1` is unsafe | Select rows by semantic identity, not append position. |
| L4 `storm_rss_mb` has a stable-band loss versus Graphify | Repeat serially and retain the band; do not promote one favorable sample. |
| Non-ASCII, isolated ambiguous-symbol, daemon/server, and relevance cells are open | Keep `BELUM TERUKUR`/`N/A`; do not infer coverage from another workload. |
| Hit/no-hit is not relevance or accuracy | A labelled relevance fixture and metric are required for any quality claim. |
| Learning evidence (LE), product proof (PP), and product stress (PS) are different | Every claim must carry its evidence class, denominator, window, and command. |
| “100% understanding” is only valid for a bounded rubric | Print rubric scope and exclusions beside every percentage. |

### Non-negotiable claim vocabulary

- `TERBUKTI`: required artifact exists, its command exited 0, and an independent verifier reproduced or checked it.
- `PARSIAL`: some acceptance conditions pass; named gaps remain.
- `HISTORICAL`: valid evidence from an older HEAD/window, not current proof.
- `BELUM TERUKUR`: required measurement is absent, partial, contaminated, stale, or not comparable.
- `N/A`: metric is not applicable or cannot be honestly measured under the no-AI/runtime boundary.
- `FINAL`: only after all required cells are complete, internally reconciled, and independently verified.

## 3. Discovery signals

The coordinator runs a cheap discovery pass before every wave and exits early when no signal is present.

| Signal | Detection | Priority | Required response |
|---|---|---:|---|
| New or changed Finish document | `git diff`, modified timestamps, or changed references under `docs/research`, `docs/verdict.md` | P0 | Red-team contradiction scan and citation refresh. |
| HEAD/branch drift | `git rev-parse HEAD`, branch, clean/dirty status | P0 | Freeze a new manifest; invalidate current-run claims if source changed. |
| Ledger mutation or duplicate row | digest/line count/schema validation; duplicate semantic keys | P0 | Reject `tail -1`; quarantine ambiguous rows and regenerate canonical selection. |
| Arithmetic mismatch | mechanical scorer assertion: per-level totals = headline totals | P0 | Stop publication; repair generator/input, never hand-edit. |
| Missing required cell | matrix scan for `BELUM TERUKUR`, `N/A`, absent product/mode | P0 | Keep finish blocked or narrow the claim explicitly. |
| Contaminated measurement | concurrent jobs, non-serial products, incomplete exit status, stale store | P0 | Mark row invalid and rerun the full affected cell/window. |
| Repeated same failure | normalized root-cause key in run log | P1 | Apply circuit breaker; ask for human decision or change the experiment, not blind retry. |
| CI/gate failure | fresh gate transcript or CI job log | P1 | Dispatch diagnosis wave; no finish closure while blocking gates are red. |
| Source/reference citation unavailable | missing clone, broken path, changed line range | P1 | Mark citation unverifiable; do not convert LE into PP/PS. |
| Resource pressure/time budget | token, wall-time, disk, RAM, child count | P1 | Pause safely, persist checkpoint, resume from the last verified artifact. |
| Kill-switch request | file/flag `loop-pause-all` or explicit operator instruction | P0 | Stop dispatch and mutation; let active read-only verification finish or terminate safely. |

## 4. Durable state and run logs

Use repository-visible state for coordination, but keep generated large ledgers outside git unless explicitly promoted as documentation.

### Required state

- `STATE.md` at repo root **may be created only if absent** and must remain a planning/operations artifact; it must not masquerade as product state. It is intentionally not created by this planning-only pass unless the coordinator initializes the loop.
- `docs/plans/finish-1-2-loop-engineering-operating-plan.md` — this operating contract.
- `.superpowers/collab/subagent-board.md` — wave assignments, ownership, milestones, and artifact paths; every child appends, never rewrites.
- `/root/.hermes/cache/scratch/finish-1-2-loop/STATE.md` — live checkpoint, current run ID, active wave, budgets, blockers, and resume pointer.
- `/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/manifest.json` — immutable HEAD, harness/corpus digests, host/tool manifest, commands, and product matrix.
- `/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/run.log` — append-only timestamped events, child IDs, exit codes, verifier decisions, pauses, and recovery actions.
- `/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/ledger.jsonl` — raw rows only; never manually edited after a run closes.
- `/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/verdict.json` — generated verdict plus reconciliation assertions.

Each event records: `run_id`, UTC timestamp, wave, actor, action, scope, input artifact digests, command, exit code, status, next action, and reason for any invalidation. A child’s prose is never the source of truth; the artifact, diff, and exit code are.

### Resume checkpoint

A resumable checkpoint must identify:

1. frozen commit and worktree path;
2. last completed wave and last verified artifact;
3. pending cells by semantic key (`finish`, `level`, `product`, `mode`, `metric`);
4. active child IDs and their scopes;
5. budget consumed/remaining;
6. invalidated artifacts and why;
7. next safe command and verifier required.

## 5. Handoff waves and agent scopes

Every wave uses disjoint scopes, explicit absolute paths, `.venv/bin/python`/`.venv/bin/pytest`, a report limit of 20–30 lines, and no commits. The coordinator dispatches at least five specialized subagents for a substantive wave; a child may read broadly but writes only its assigned artifact/worktree.

### Wave 0 — Freeze and red-team intake (report-only)

| Agent | Scope | Deliverable |
|---|---|---|
| A1 Evidence librarian | `docs/research/finish-1-2-audit.md`, `finish1-gap-register.md` | Citation/evidence-class inventory; no source edits. |
| A2 Arithmetic adversary | `docs/research/final-head-to-head.md`, referenced ledger | Contradiction table and mechanically testable reconciliation rules. |
| A3 Reproducibility auditor | benchmark commands and scratch dependencies | Missing digest/interpreter/exit-status inventory. |
| A4 Claim-language auditor | `docs/verdict.md`, Finish docs | False-100%, stale, mixed-window, and scope-overclaim findings. |
| A5 Loop operator | plan, state/log schema, kill-switch design | Wave manifest and recovery checklist. |

**Gate:** coordinator verifies every finding against files, records a frozen baseline, and produces a single blocker list. No benchmark starts here.

### Wave 1 — Finish #1 current-instrument closure

| Agent | Scope | Deliverable |
|---|---|---|
| B1 Instrument owner | `bench/verdict/` read/analysis only | Current command contract and raw-row schema check. |
| B2 Algorithms verifier | Finish #1 algorithm ledger/artifacts | Recompute per-opponent ratios, zero-denominator behavior, historical/current labels. |
| B3 Performance verifier | Finish #1 performance artifacts | Check same-window provenance, repeated samples, median/band requirements. |
| B4 Professionalism verifier | professionalism rubric/verdict docs | Preserve CodeGraph non-achievement unless fresh evidence changes it. |
| B5 Independent scorer | generated matrix only | Recompute totals from raw rows; reject hand transcription. |

**Gate:** one fresh, complete, deterministic Finish #1 ledger at a frozen HEAD; all ratios trace to raw rows and commands; professional score remains separately reported.

### Wave 2 — Finish #2 head-to-head closure

| Agent | Scope | Deliverable |
|---|---|---|
| C1 Canonical-row verifier | ledger selection logic | Semantic identity rules: run ID, HEAD, harness/corpus digest, exit code, complete query count, canonical marker. |
| C2 L1/L2 reconciler | L1/L2 rows and score tables | One-row-per-product reconciliation with denominators. |
| C3 L3/L4 verifier | L3/L4 rows, error/sigkill/hit metrics | Same-window checks and incomplete-row rejection. |
| C4 RSS stability verifier | L4 storm RSS measurements | Serial repeated band, contamination record, process breakdown. |
| C5 Matrix/scoring verifier | final generated verdict | Assert level totals, headline totals, and missing-cell statuses. |

**Gate:** no mixed-window cells; all required CLI cells have raw evidence; L4 RSS is reported as WIN/SETARA/KALAH only from a repeated same-window band.

### Wave 3 — Named residuals and scope boundaries

| Agent | Scope | Deliverable |
|---|---|---|
| D1 Non-ASCII verifier | pinned non-ASCII corpus and tests | Isolated correctness/stress evidence or explicit `BELUM TERUKUR`. |
| D2 Ambiguous-symbol verifier | isolated callers/traversal workload | Candidate/ambiguous payload, strict endpoint, parity evidence. |
| D3 Server/daemon verifier | common persistent-process harness | Comparable startup/steady-state/RSS/error matrix or `BELUM TERUKUR`. |
| D4 Relevance verifier | labelled query fixture and metric definition | Relevance result or explicit hit/no-hit-only boundary. |
| D5 Tier/learning verifier | tier proof and reference-study claims | Separate PP/LE proof from PS claims; bounded rubric language. |

**Gate:** each residual has a named acceptance test, evidence class, denominator, and kill criterion. Missing modes remain missing; they cannot be inferred from CLI results.

### Wave 4 — Release-readiness review (report-only)

Five fresh checkers independently review the generated report, state, ledger, arithmetic, and claim language. They may recommend closure, partial closure, or rollback to a prior wave. No implementer may be its own verifier.

## 6. Verifier gates

A wave is complete only when all applicable gates pass:

1. **Scope gate:** only assigned files/artifacts changed; no source mutation in this planning effort; no commits.
2. **Provenance gate:** HEAD, harness digest, corpus digest, host, interpreter, command, exit code, and timestamp are present.
3. **Completeness gate:** every required semantic cell is present or explicitly `BELUM TERUKUR`/`N/A` with reason.
4. **Determinism gate:** repeated deterministic output is byte-identical where the contract requires it; unstable performance uses median plus observed band.
5. **Arithmetic gate:** scorer derives every summary and asserts per-level and headline totals reconcile.
6. **Comparability gate:** same product set, mode, corpus, workload, timeout, and clean serial window; stale-store or cross-ledger numbers are invalid.
7. **Claim gate:** evidence class is printed; LE/PP cannot satisfy PS; hit/no-hit cannot satisfy relevance.
8. **Safety gate:** no model/provider/vector dependency is introduced; no frozen contract is altered; no source changes are accepted from this planning loop.
9. **Independent closure gate:** checker reads raw artifacts and reruns the relevant command or deterministic scorer; self-report is insufficient.
10. **Human release gate:** only the operator may authorize a final claim or merge; this plan itself authorizes neither.

## 7. Budgets and scheduling

Budgets are ceilings, not targets. Early exit is required when no discovery signal exists.

| Unit | Budget | Stop condition |
|---|---:|---|
| Discovery pass | 10 min / 50k tokens | No P0/P1 signal; persist no-op event. |
| Research/red-team child | 20 min / 30k tokens | Artifact written; report ≤30 lines. |
| Verification child | 30 min / 60k tokens | Required command/artifact checked. |
| Substantive wave | 5 children, 2 h wall, 250k tokens | Pause and checkpoint before cap. |
| Heavy benchmark window | Operator-approved only; serial | Never run during planning or with sibling workloads. |
| Retry budget | 2 attempts per normalized failure | Circuit-break and escalate after repeat. |
| Daily loop budget | 2M tokens, 8 h wall | Persist state and pause; never silently overrun. |

No child backgrounds a process and assumes it survives. Long commands run foreground under the coordinator or are relaunched by the coordinator and verified from the ledger.

## 8. Kill switch, pause, resume, and recovery

### Kill switch

`loop-pause-all` is a mandatory operator control. It may be represented by a root-level flag in the loop runtime, a scheduler disable, and a documented emergency command. On detection:

1. stop dispatching new children and mutation-capable work;
2. mark the run `PAUSED_BY_OPERATOR` in the append-only log;
3. allow only safe cleanup/read-only verification;
4. record active child IDs, commands, and partial artifacts;
5. do not delete evidence or rewrite the ledger;
6. require explicit operator acknowledgement to resume.

### Pause/resume

Pause at wave boundaries or on budget/resource pressure. Resume only after checking that HEAD, worktree, harness, corpus, and external artifacts still match the manifest. If any digest changes, fork a new run ID and invalidate dependent verdicts.

### Recovery

- Child timeout/provider failure: retain completed siblings’ artifacts, verify the tree, dispatch only the missing scope.
- Partial file mutation: inspect `git diff` for every touched file; restore or quarantine before continuing.
- Failed verifier: record root cause, smallest recovery plan, regression probe, and rollback; never relabel the finding.
- Contaminated benchmark: mark rows invalid and rerun the complete affected product/window, not only KYC.
- Ledger/schema mismatch: stop scoring, preserve raw rows, repair the parser/generator in an isolated worktree, then regenerate.
- Repeated non-improvement: trigger the circuit breaker after two attempts with the same normalized failure; require a new hypothesis or human decision.
- Lost scratch artifacts: mark claims unverifiable; do not reconstruct synthetic numbers.

## 9. Preventing false 100% claims

The loop must reject a completion claim when any of these is true:

- “100%” lacks an explicit numerator, denominator, rubric, and exclusions.
- A planned capability is counted without a passing proof test or fresh PS row.
- A missing competitor/mode is treated as zero, pass, or inferred.
- A stale HEAD, stale store, mixed ledger, or append-position row is used as current evidence.
- One performance sample is presented without repetitions/band on this host.
- A hit/no-hit count is renamed accuracy, relevance, or quality.
- A headline total does not equal the mechanically generated per-level totals.
- A child’s completion prose is the only evidence.
- A red gate, unresolved `KALAH`, or `BELUM TERUKUR` cell is hidden by changing labels or thresholds.
- “All reference repositories understood” is inferred from selected questions or source reading rather than the bounded rubric.

The strongest permitted final wording is bounded: “100% of **N/N defined rubric items** verified in **run ID**, with **excluded/unmeasured items listed**.” Repository-wide understanding, universal superiority, and all-conditions completion remain prohibited unless separately evidenced.

## 10. Seven expert questions (answer per wave)

Each wave’s artifact must answer these seven questions before its verifier gate:

1. **Problem:** What concrete Finish #1/#2 failure or uncertainty are we resolving, and where is the evidence?
2. **Constraints:** Which source, contract, hardware, time, mode, dependency, and no-benchmark/no-source-change constraints bind this wave?
3. **Measurable goal:** What exact metric, denominator, command, exit code, and evidence class will change from `BELUM TERUKUR`/`HISTORICAL` to `TERBUKTI`?
4. **Benefit:** Who benefits from closing this cell, and what decision becomes safer or cheaper because of the evidence?
5. **Lesson:** What prior red-team finding, failure mode, or reference pattern is this wave deliberately applying?
6. **Principle:** Which invariant must not be traded away (honesty, reproducibility, frozen contracts, no volume inflation, fail-closed data/security boundaries)?
7. **Kill criteria:** What exact result stops this wave or blocks the claim—repeat failure, missing artifact, arithmetic mismatch, contaminated run, budget cap, or non-improving repair?

## 11. Definition of done for the operating loop

The operating plan is successfully executed only when a run log, budget record, verifier result, and kill-switch history exist; the current Finish #1/#2 report is generated from one frozen, internally consistent evidence set; unresolved gaps remain visible; and the operator can resume from `STATE.md` without relying on chat memory. Until then the correct status is **partially measured, not final**.
