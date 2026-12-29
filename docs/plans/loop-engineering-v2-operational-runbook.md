# Loop Engineering v2 — Operational Runbook

**Status:** coordinator operating contract; planning artifact only.
**Repository:** `/root/know-your-context`
**Scope:** wave orchestration, evidence, review, improvement, and resumability. This document does not authorize source edits, corpus admission, benchmark execution, or commits by itself.
**Interpreter rule:** use `.venv/bin/python` and `.venv/bin/pytest`; never substitute system `python3` or `pytest`.
**Default:** report-only, fail-closed, serial measurements, isolated worktrees.

> **Non-idle invariant:** a green gate is a transition, not a stopping point. After every wave, the coordinator must either dispatch the next action, start the required verifier/retest, recover a failed scope, or explicitly activate and log `loop-pause-all`. “Waiting”, “monitoring”, “benchmark later”, and an empty child list are not valid states.

## 1. Mission and operating doctrine

The loop is the user's ordered improvement method:

```text
equal-level test → inspect both competitors → harvest weaknesses
→ research root cause → plan → build → review/audit
→ retest same or higher level → become equal → win
→ create L5/L6 → pursue a measured 500% per-metric gap
```

Graphify and CodeGraph are separate opponents. Their results, weaknesses, denominators, revisions, and ledgers are never pooled. A competitor observation is a behavioral input, not permission to copy source, tests, fixtures, prompts, corpus construction, names, or implementation structure.

The loop has four hard principles:

1. **Measure before claiming.** A capability, win, or improvement exists only when raw evidence, an exact command, exit code, immutable inputs, and an independent check exist.
2. **Diagnose before building.** A scoreboard gap is not a root cause. Reproduce it with controls and state a falsifiable hypothesis.
3. **Advance only through gates.** Do not use L5/L6 to fill missing L1–L4 evidence, or historical rows to fill a current run.
4. **Continue or pause explicitly.** The coordinator owns the next action; it may not hand an idle state to the parent.

### 1.1 Evidence vocabulary

| State | Meaning |
|---|---|
| `DONE` | Artifact exists, exact command exited 0, and an independent verifier checked it. |
| `OPEN` | Action is defined but not yet verified. It must have an owner and next action. |
| `BLOCKED` | A named prerequisite or failed gate prevents progress; an unblock condition is recorded. |
| `BELUM_TERUKUR` | Evidence is absent, stale, contaminated, incomplete, incomparable, or invalid. Never zero or pass. |
| `HISTORICAL` | Valid evidence from another HEAD/window; never current proof. |
| `N/A` | Metric is genuinely inapplicable under the runtime/no-AI boundary, with a reason. |
| `ACCEPTED` | Finding passed independent audit, same-level retest, holdout, negative control, and guardrails. |

No final, superior, equal, 100%, or 500% claim is allowed while a required cell is `OPEN`, `BLOCKED`, `BELUM_TERUKUR`, unreconciled, or red.

## 2. Durable controller state

Chat is not state. The coordinator persists state outside the conversation:

```text
/root/.hermes/cache/scratch/loop-engineering-v2/STATE.md
/root/.hermes/cache/scratch/loop-engineering-v2/CURRENT_RUN
/root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all
/root/.hermes/cache/scratch/loop-engineering-v2/runs/<run-id>/manifest.json
/root/.hermes/cache/scratch/loop-engineering-v2/runs/<run-id>/run.log
/root/.hermes/cache/scratch/loop-engineering-v2/runs/<run-id>/ledger.jsonl
/root/.hermes/cache/scratch/loop-engineering-v2/runs/<run-id>/verdict.json
/root/.hermes/cache/scratch/loop-engineering-v2/runs/<run-id>/findings.jsonl
/root/.hermes/cache/scratch/loop-engineering-v2/runs/<run-id>/checkpoints/
```

`STATE.md` is rewritten atomically at every transition and contains:

```yaml
run_id: <immutable run id>
state: DISCOVER | FROZEN | WAVE_OPEN | VERIFYING | RETESTING | PAUSED_BY_OPERATOR | BLOCKED | COMPLETE
frozen_head: <commit>
worktree: <absolute path>
active_wave: <wave id>
active_children: [{id: <id>, role: <role>, scope: <absolute paths>}]
pending_items: [<stable item ids>]
open_findings: [<finding ids>]
completed_waves: [<wave ids>]
corpus_lineage: <corpus id and digest, or null>
harness_digest: <sha256 or null>
budget: {wall_minutes: <n>, tokens: <n>, retries: <n>, disk_mb: <n>}
consumed: {wall_minutes: <n>, tokens: <n>, retries: <n>, disk_mb: <n>}
last_verified_artifact: <path and sha256>
last_verifier: {command: <argv>, exit_code: <n>, timestamp_utc: <time>}
blockers: [<classification and evidence path>]
kill_switch: ABSENT | PRESENT
next_action: <one exact dispatch, command, recovery, or pause action>
```

Every `run.log` event is append-only and includes `run_id`, timestamp, wave, actor, role, action, exact scope, input digests, command, exit code, artifact path/digest, status, budget delta, invalidation reason, and `next_action`. A child response is never evidence by itself.

## 3. Run IDs, freeze, and corpus lineage

### 3.1 Run identity

Create a new run ID before discovery and whenever any comparison input changes:

```text
<UTC timestamp>-<purpose>-<sequence>
```

The immutable comparison key is:

```text
run_id + level + corpus_id + corpus_sha256 + workload_id + product + metric + repetition
```

The run manifest pins:

- KYC `HEAD`, branch, worktree path, and dirty/clean status;
- Graphify revision/version and binary digest;
- CodeGraph revision/version and binary digest;
- harness, parser, scorer, and query-manifest digests;
- host, OS, CPU/RAM, interpreter, environment (secrets redacted), and measurement-window ID;
- level, mode, timeout, repetition policy, metric formulas, tie bands, and error semantics;
- corpus ID, source revisions, per-file manifest digest, corpus digest, admission status, and lineage;
- product input paths and output paths, with product ledgers kept separate.

A changed HEAD, binary, harness, scorer, query manifest, corpus, host window, or admission status invalidates dependent rows and requires a new run ID. Never repair identity by editing a prior row.

### 3.2 Corpus lineage

A level is measurable only when its corpus is admitted. Each level manifest records:

```yaml
corpus_id: corpus-L3-<stable id>
level: L3
parent_corpus_id: corpus-L2-<id> # null for L1
source_revisions: [{source_id: <id>, url: <url>, revision: <commit/archive digest>}]
files: [{source_id: <id>, relative_path: <path>, sha256: <digest>, bytes: <n>, loc: <n>}]
requested_minima: {files: <n>, loc: <n>, bytes: <n>}
observed_totals: {files: <n>, unique_content: <n>, loc: <n>, bytes: <n>}
exact: false
ancestor_exclusions: [<sha256>]
corpus_sha256: sha256:<digest>
admission: ADMITTED | ADMISSION_PENDING | BLOCKED
```

Lineage must prove immutable ancestors and global duplicate exclusion. Whole-file overshoot is allowed only when `exact: false` and both requested minima and exact observed totals are present. No padding, truncation, generated files, duplicated repositories, or reuse of content hashes across levels. Admission pending, estimated, partial, or unverified material is `BELUM_TERUKUR`.

L5 and L6 each require their own admitted manifests and fan-out proof. They are not inferred from L4. The 500% objective is an aspiration checked independently per metric and opponent, never a blended product score.

## 4. Wave packets

A wave packet is the smallest schedulable unit. It contains:

```yaml
wave_id: W<level>-<sequence>
run_id: <run id>
objective: <one measurable problem>
level: L1 | L2 | L3 | L4 | L5 | L6
mode: research | plan | build | audit | measure | retest
inputs: [{path: <absolute>, sha256: <digest>}]
children: [{child_id: <id>, role: <role>, worktree: <absolute>, write_scope: [<paths>]}]
forbidden_scope: [<paths or actions>]
artifact_schema: <schema name/version>
acceptance: [{command: <exact argv>, exit_code: 0, assertion: <predicate>}]
budget: {wall_minutes: <n>, tokens: <n>, retries: <n>}
kill_criteria: [<exact conditions>]
next_actions: [<ordered coordinator actions>]
```

Every brief names absolute paths, disjoint write scope, role, dependency, interpreter, artifact path, exact acceptance command, budget, kill criterion, no-commit rule, no-background-process rule, evidence class, and “answer in at most 20–30 lines; put detail in the artifact.”

### 4.1 Roles

- **Captain/coordinator:** freezes identity, decomposes work, assigns scopes, integrates artifacts, runs gates, updates state, and dispatches the next action. The captain never treats child prose as proof.
- **Architect/planner:** answers the seven expert questions (problem, constraints, measurable goal, benefit, lesson, principles, kill criteria) and writes the wave plan before builders act.
- **Researcher/inspector:** reads both competitors read-only, cites exact paths/lines or raw probes, and separates observation, hypothesis, and confirmed cause.
- **Builder:** works only in its isolated worktree and assigned files; writes RED first, then smallest original GREEN implementation; never commits.
- **Auditor/reviewer:** independent of the builder and measurement operator; attacks correctness, scope, security, determinism, anti-copy boundary, holdout, negative controls, and regressions.
- **Measurement operator:** runs serial, same-window product cells and writes raw ledgers. It may not edit verdicts by hand.
- **Recovery owner:** handles one named failure classification and produces one recheck artifact; it does not repeat a successful sibling scope.

A substantive wave uses at least five disjoint subagents where available: architect, two or more scoped workers, auditor, and independent verifier. If provider capacity is lower, the captain records the exception and performs the missing roles sequentially; it never leaves the scope unowned.

### 4.2 Worktrees and file scope

Builders use one isolated worktree per attempt:

```text
/root/know-your-context/.worktrees/loop-v2/<run-id>/<finding-id>/<attempt>/
```

The coordinator worktree is read-only during child execution. No child commits, resets, stashes, rebases, deletes another scope, or backgrounds a process. A child may write only its declared paths. Shared files such as `__init__.py`, manifests, verdicts, and state are assigned to exactly one owner; all other agents submit append-only artifacts. The captain integrates only after inspecting `git diff --stat`, touched-file contents, line counts for documents, and scope violations.

A partial mutation is not harmless: inspect every touched file, quarantine or restore the attempt, compile/collect tests, and invalidate its artifact before continuing.

## 5. Wave sequence and level admission

### Wave 0 — discover and freeze

Read current competitor plans and evidence, inspect existing gap registers, verify repository state, and create the run manifest. Do not benchmark. Output: frozen manifest, signal list, blocker list, and initial semantic work items.

### Wave 1 — equal-level baseline

For the lowest admissible level, fan out identical bytes to KYC, Graphify, and CodeGraph. Run each product serially with the same workload, timeout, query count, and repetitions. Retain separate raw ledgers and stdout/stderr. Output: mechanically reconciled per-product cells, not a headline claim.

### Wave 2 — inspect both competitors and harvest weaknesses

For every KYC `KALAH`, inspect both competitor implementations and behavior separately. Record useful strengths, observed weaknesses, interface mismatches, failure modes, and security/resource risks. A competitor weakness becomes actionable only after a real reproduction and scope statement; it is never assumed from documentation alone.

### Wave 3 — research root cause and plan

For each actionable finding, run setup/data/interface/negative controls, inspect current KYC paths, and distinguish capability gap, correctness defect, performance/resource cause, or harness mismatch. Produce a falsifiable hypothesis and smallest original plan. No build begins with only “competitor is faster.”

### Wave 4 — build and review

Builder writes RED against the pre-fix KYC revision, records the failing exit code, implements the smallest general change, runs focused regression tests, and records rollback. Independent audit follows. Frozen contracts require an additive version/field, never semantic reuse.

### Wave 5 — same-level retest

Run KYC and the relevant competitor pair again from a fresh current-HEAD store and the same manifest. Use at least three clean repetitions for timing/RSS. Include representative, adversarial, holdout, and negative-control cases. Accept only if the target improves, errors/correctness/contract/security guardrails pass, and audit is signed.

### Wave 6 — higher-level admission

Only after the current matrix is complete, reconciled, and independently audited may the captain admit the next level. L5 follows closed L1–L4; L6 follows closed L5. A missing or contaminated lower cell blocks escalation. The same discover → inspect → diagnose → plan → build → audit → retest cycle repeats at every level.

### Level admission checklist

A level changes from `BLOCKED`/`BELUM_TERUKUR` to `ADMITTED` only when all are true:

- source revisions, licenses, file inventory, per-file hashes, and exact observed totals are present;
- global duplicate/empty/padding/truncation checks pass;
- lineage and ancestor exclusions pass;
- atomic publication and rollback evidence pass;
- independent rehash reproduces the manifest and corpus digest;
- all three product input trees match the canonical bytes;
- harness, workload, timeout, and scorer are frozen;
- no product cell has missing setup exit, stale store, contamination, or unexplained error;
- the captain and independent admission reviewer sign the manifest.

## 6. Artifact schemas

### 6.1 Raw measurement ledger row

```json
{
  "schema": "loop-v2.raw-cell.v1",
  "run_id": "...",
  "product": "kyc|graphify|codegraph",
  "product_identity": "git-or-binary-digest",
  "level": "L3",
  "corpus_id": "...",
  "corpus_sha256": "sha256:...",
  "workload_id": "...",
  "harness_sha256": "sha256:...",
  "host_window_id": "...",
  "repetition": 1,
  "exact_argv": ["..."],
  "environment_redacted": {},
  "started_at_utc": "...",
  "finished_at_utc": "...",
  "exit_code": 0,
  "timeout": false,
  "sigkill": false,
  "query_count": 50,
  "error_count": 0,
  "metrics": {"p50_ms": 0, "rss_mb": 0, "hit_count": 0},
  "stdout_path": "...",
  "stderr_path": "...",
  "artifact_sha256": ["..."],
  "admission": "ADMITTED",
  "validity": "VALID|INVALID|BELUM_TERUKUR",
  "invalidation_reason": null
}
```

A verdict generator requires all declared repetitions, equal successful-work counts, matching identity fields, and valid exit/error semantics. Failed cells are not zero. A falling p50 with rising errors is censoring, not an improvement.

### 6.2 Improvement finding

```yaml
schema: loop-v2.improvement-finding.v1
finding_id: F-<run>-<sequence>
status: OPEN | DIAGNOSING | PLANNED | BUILDING | IN_REVIEW | RETESTING | ACCEPTED | REJECTED | ROLLED_BACK | BELUM_TERUKUR
comparison: {run_id: <id>, level: <L>, competitor: graphify|codegraph, metric: <name>, direction: higher|lower}
observation: {statement: <bounded>, scope: <mode/workload>, evidence_refs: [<raw ids>]}
root_cause: {hypothesis: <falsifiable>, controls: [<controls>], diagnostics: [<commands>], status: PROPOSED|ACCEPTED|REJECTED}
plan: {expected_change: <behavior>, files: [<absolute paths>], protected_metrics: [<metrics>], budget: <budget>, copy_boundary: <text>}
red: {test_id: <id>, command: <argv>, pre_fix_exit: <n>, fixture_sha256: <digest>}
build: {worktree: <absolute>, attempt: <n>, changed_files: [<paths>], tests: [{command: <argv>, exit_code: <n>}]}
audit: {reviewers: [<ids>], quorum: <result>, findings: [<refs>]}
retest: {run_id: <fresh id>, same_level: true, same_manifest: true, repetitions: [<raw ids>], holdout: PASS|FAIL, negative_control: PASS|FAIL, result: IMPROVED|NO_CHANGE|REGRESSED|INVALID}
rollback: {trigger: <condition>, last_known_good: <digest>, procedure: <command>, executed: <bool>}
next_action: <exact action>
```

### 6.3 Evidence ledger entry

Every claim maps to an evidence ledger entry with `claim_id`, claim text, bounded scope, evidence class (`LE`, `PP`, `PS`), run ID, HEAD/binary, corpus/workload/harness digests, raw artifact paths, exact command, exit code, reviewer, and invalidation conditions. Derived verdicts contain source row IDs and formula version. No claim may cite only a plan, README, child prose, or a favorable screenshot.

## 7. Review quorum and acceptance

The default quorum for a build-driving finding is **three independent checks**:

1. **Maker check:** builder proves RED → GREEN and focused regression.
2. **Technical audit:** a non-builder reviews design, scope, correctness, security, determinism, frozen contracts, and anti-copy boundary.
3. **Measurement audit:** a non-builder recomputes raw metrics, repetitions, denominators, bands, errors, holdout, negative control, and same-window identity.

A release-level wave additionally requires five sign-offs: state/provenance, corpus/lineage, ledger/schema, arithmetic/scoring, and claim language. Any dissent blocks acceptance until resolved or explicitly recorded as `REJECTED`/`BELUM_TERUKUR`; quorum is not majority permission to ignore a failed invariant.

The auditor must verify:

- root cause is supported by controls rather than scoreboard inference;
- RED genuinely failed before the fix;
- implementation is original and not fixture/opponent-specific;
- current store and same-level manifest were used;
- no errors, timeouts, RSS, recovery, security, or frozen-contract regression occurred;
- holdout was not used for tuning and negative controls remain unchanged;
- rollback is executable;
- all arithmetic is generated from raw rows.

## 8. Improvement finding lifecycle

```text
OBSERVED
→ ADMISSIBILITY_CHECK
→ DIAGNOSING
→ ROOT_CAUSE_ACCEPTED
→ PLANNED
→ RED_RECORDED
→ BUILDING
→ AUDIT
→ SAME_LEVEL_RETEST
→ ACCEPTED | NO_CHANGE | REGRESSED | INVALID
→ ROLLED_BACK or NEXT_FINDING
```

Rules:

- Create one finding per competitor × level × metric × bounded weakness.
- Do not open a build finding from an inadmissible, mixed, stale, censored, or synthetic cell.
- Rejected hypotheses remain in history; they are not deleted to make the loop appear convergent.
- `NO_CHANGE` returns to diagnosis with a new hypothesis; it does not advance the level.
- `REGRESSED` triggers rollback and a protected-metric investigation.
- Two identical normalized failures trip the circuit breaker; the next action must be a new hypothesis, changed evidence context, or operator pause.
- Acceptance requires same-level improvement before higher-level escalation.

## 9. Review, scoring, and “500%” discipline

For higher-is-better metrics:

```text
((kyc - opponent) / opponent) * 100
```

For lower-is-better metrics:

```text
((opponent - kyc) / opponent) * 100
```

Compute Graphify and CodeGraph separately from unrounded raw medians. Show units, direction, denominator, repetitions, and observed band. If the opponent is zero/absent, emit `null` and `unbounded: true`; if both are zero, use `SETARA`. A positive 500% means six times as good under that metric's direction; it is not a blended product claim and does not justify changing workload, denominator, threshold, or repetition selection.

## 10. Budgets, retries, checkpoint, and resume

Budgets are ceilings:

| Work | Default ceiling | Required response at ceiling |
|---|---:|---|
| Discovery | 10 minutes / 50k tokens | Persist no-op or signal artifact; dispatch or pause explicitly. |
| Research child | 20 minutes / 30k tokens | Write artifact; captain verifies or recovers. |
| Build child | 60 minutes / 80k tokens | Checkpoint worktree and tests; no silent continuation. |
| Audit child | 30 minutes / 50k tokens | Record quorum decision and next action. |
| Substantive wave | 2 hours / 250k tokens | Stop at checkpoint; dispatch recovery or pause. |
| Daily loop | 8 hours / 2M tokens | Persist state and require operator resume. |
| Per finding retries | 3 attempts total | After repeated failure, `BLOCKED` and new hypothesis/operator decision. |

A checkpoint is written before pause, timeout, provider failure, budget exhaustion, or wave transition. It records the last verified artifact, active child IDs, exact scopes, consumed/remaining budgets, pending semantic items, invalidated artifacts, and one safe resume command. Resume validates all digests first; any drift forks a new run ID.

A child may not background work. If a child dies, retain verified siblings, inspect the tree, and dispatch only the missing scope. Heavy measurement is run foreground by the coordinator or relaunched by the coordinator after the child exits; never trust a child’s statement that a background job finished.

## 11. `loop-pause-all` and failure recovery

`loop-pause-all` is a mandatory kill switch at:

```text
/root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all
```

Presence means immediately:

1. stop dispatch, mutation, allocation, and measurement;
2. append `PAUSED_BY_OPERATOR` with active children and commands;
3. allow only safe cleanup and read-only verification;
4. preserve raw artifacts and never rewrite/delete evidence;
5. update `STATE.md` with the acknowledgement and exact resume condition;
6. require explicit operator acknowledgement before removing the file and resuming.

Recovery matrix:

| Failure | Coordinator action |
|---|---|
| Missing artifact | Mark scope `BLOCKED`; do not accept child prose; dispatch only the missing artifact. |
| Provider/child timeout | Keep completed siblings; verify tree; retry missing scope with a shorter brief or new provider context. |
| Partial mutation | Inspect all diffs, compile/collect, quarantine/restore attempt, then re-dispatch. |
| Changed HEAD/input digest | Invalidate dependent rows; create new run ID and refreeze. |
| Contaminated measurement | Invalidate the complete affected product/window; rerun all products in a clean serial window. |
| Arithmetic/schema mismatch | Stop scoring; preserve raw rows; repair generator in isolation; regenerate mechanically. |
| Failed audit | Record objections; return to diagnosis/build or mark blocked. Never relabel the result. |
| Two same normalized failures | Circuit-break; require new hypothesis or explicit operator decision. |
| Lost scratch evidence | Mark claims unverifiable; never reconstruct numbers from memory. |
| Budget/resource pressure | Checkpoint, dispatch a smaller next scope, or activate pause. |

## 12. Exact coordinator transition after every wave

The captain executes this sequence after **each** child batch, gate, verifier, measurement, audit, and retest—whether green, red, partial, or empty:

1. **Collect:** enumerate child IDs, exit statuses, artifacts, changed files, and process state.
2. **Freeze check:** read `loop-pause-all`; verify HEAD, worktree, run ID, corpus, harness, binaries, and manifest digests.
3. **Scope check:** inspect `git diff --stat`, exact touched files, line counts for docs, and worktree boundaries.
4. **Artifact check:** read every promised artifact; missing artifact is `BLOCKED` regardless of prose.
5. **Execution check:** run compile/collection or the named verifier; capture stdout, stderr, and exit code.
6. **Evidence check:** require raw values, denominator, command, input digests, timestamps, exit code, and invalidation semantics.
7. **Independent check:** assign or run the non-maker verifier; no self-approval.
8. **Ledger update:** append raw rows/findings, update status rows, recompute derived verdicts, assert arithmetic invariants.
9. **State update:** write `STATE.md`, append `run.log`, record budget deltas, completed artifacts, blockers, and invalidations.
10. **Branch immediately:**
    - if kill switch present → keep `PAUSED_BY_OPERATOR` and do not dispatch;
    - if verifier failed → dispatch the smallest `RECOVERY` packet;
    - if a finding is `NO_CHANGE`/`REGRESSED` → open the next diagnosis packet and rollback if required;
    - if same-level cells are incomplete → dispatch the next missing cell or admission verifier;
    - if equal-level gap exists → dispatch one root-cause packet per disjoint `KALAH` metric;
    - if build is audited but not retested → dispatch same-level retest now;
    - if level is accepted and next level is admissible → dispatch next-level admission packet;
    - if all required work is complete → dispatch final independent review, not a finish claim.
11. **Prove continuation:** confirm the next action is actually running, queued, or explicitly paused with a logged unblock condition.

The transition ends only in one of these states: `NEXT_DISPATCH_RUNNING`, `RECOVERY_RUNNING`, `PAUSED_BY_OPERATOR`, or `BLOCKED_WITH_EXACT_UNBLOCK_COMMAND`. `IDLE`, `WAITING`, and `MONITORING` are controller errors.

### Coordinator action table

| Completed wave result | Exact next coordinator action |
|---|---|
| Discovery finds no signal | Append no-op event, then dispatch the scheduled discovery/recheck or explicitly create `loop-pause-all` and log why. |
| Freeze passes | Dispatch equal-level admission/baseline packet; never stop at a frozen manifest. |
| Baseline has `KALAH` | Create one finding per metric and dispatch diagnosis packets in parallel with disjoint scopes. |
| Baseline has `BELUM_TERUKUR` | Dispatch the missing admission/fan-out/repetition verifier, not an improvement build. |
| Competitor inspection completes | Dispatch root-cause experiments for each accepted observation; preserve rejected hypotheses. |
| Plan passes | Dispatch RED/build packet in an isolated worktree; never end on a plan. |
| Build passes | Dispatch independent audit immediately; never declare the fix complete. |
| Audit passes | Dispatch fresh same-level retest of both relevant products. |
| Retest improves | Update evidence ledger, run regression/full applicable gates, then dispatch the next open finding or level admission. |
| Retest fails/regresses | Roll back or quarantine, record cause, and dispatch a new diagnosis packet. |
| Level gate passes | Freeze level verdict and dispatch next-level admission; L5/L6 are never automatic score extrapolations. |
| All matrix cells pass | Dispatch release-readiness quorum and claim-language audit; only then request operator decision. |
| Any provider outage | Preserve siblings, perform mechanical verification locally, and dispatch only missing long work when available; do not idle. |

## 13. Definition of operational done

Loop Engineering v2 is operationally complete only when every wave has a run log, budget record, artifact verification, updated status ledger, review quorum result, and a next dispatch or explicit pause. Product superiority is a separate claim requiring a complete admitted L1–L6 matrix, current same-window raw evidence, independent audit, visible residuals, and mechanically reconciled verdicts.

The parent must never end at a gate with no action running. If there is no safe next action, the coordinator must create/retain `loop-pause-all`, record the blocker and exact unblock command, and report the paused state—not silently end idle.
