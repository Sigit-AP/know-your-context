# Live-loop operating contract

**Purpose:** enforce a resumable coordinator loop for sub-agent waves.  
**Repo:** `/root/know-your-context`  
**Default:** report-only, fail-closed, serial measurements; no source mutation or commit unless an explicitly opened wave authorizes it.  
**Interpreter:** `.venv/bin/python`, `.venv/bin/pytest`  
**Kill switch:** `loop-pause-all`

## Invariant: no idle turn after a gate

Every completed sub-agent wave triggers this atomic coordinator transition:

```text
collect children
→ verify artifacts and scope
→ update status ledger and run log
→ choose NEXT_DISPATCH, RECOVERY, or PAUSED_BY_OPERATOR
→ execute that action before ending the turn
```

A green gate is not a stopping point. An empty child list with pending `OPEN` work is a dispatch signal. “Waiting,” “monitoring,” and “continue later” are invalid coordinator states unless `loop-pause-all` exists and the pause is logged.

## Durable state

Persist outside chat memory:

```text
/root/.hermes/cache/scratch/finish-1-2-loop/STATE.md
/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/manifest.json
/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/run.log
/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/ledger.jsonl
/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/verdict.json
```

`STATE.md` records the current run, wave, frozen HEAD, active child IDs/scopes, pending work, budget, blockers, kill-switch state, last verified artifact, and exact next command. `run.log` is append-only. `ledger.jsonl` contains raw rows only; never rewrite it or choose evidence by append order.

## Status ledger schema

Each semantic work item has one row:

| Field | Required value |
|---|---|
| `item_id` | Stable key such as `L4/kyc/cli/storm_rss` |
| `state` | Exactly `DONE`, `OPEN`, or `BLOCKED` |
| `evidence_class` | `PS`, `PP`, `LE`, `HISTORICAL`, `BELUM TERUKUR`, or `N/A` |
| `owner` / `verifier` | Named agents; verifier differs from maker |
| `depends_on` | Item IDs or `NONE` |
| `artifact` / `digest` | Exact path and SHA-256 where applicable |
| `command` / `exit_code` | Reproducing command and observed exit code |
| `observed` / `denominator` | Raw value, units, and denominator; never prose-only |
| `failure_or_root_cause` | Confirmed cause, hypothesis, or `NONE`; distinguish them |
| `next_action` | Exact dispatch, recovery, or pause action |
| `recheck_condition` | What must become true to close the item |
| `updated_at` | UTC timestamp and run ID |

`DONE` requires artifact + exit 0 + independent verification. `OPEN` requires a defined action. `BLOCKED` requires a named blocker and unblock condition. No row may have an empty `next_action`.

## Exact coordinator checklist

Run this checklist **after every completed sub-agent wave**, including a wave with no source changes. Record each check and its result in `run.log`.

### A. Freeze and safety

- [ ] Read `loop-pause-all`. If present, stop dispatch/mutation/measurement, append `PAUSED_BY_OPERATOR`, record active children and commands, and choose no other action.
- [ ] Confirm repository path, branch, frozen `git rev-parse HEAD`, worktree status, and `git diff --stat`.
- [ ] Confirm the wave’s assigned scopes are disjoint and only those artifacts changed.
- [ ] Confirm all commands use `.venv/bin/python` or `.venv/bin/pytest`; reject system-interpreter claims.
- [ ] Compare HEAD, corpus, harness, binary, and manifest digests with the run manifest. Any drift starts a new run ID and invalidates dependent rows.

### B. Artifact verification

- [ ] For every child, locate the named artifact; missing artifact means `BLOCKED`, regardless of the child’s prose.
- [ ] Read the artifact and inspect the exact touched files; check `git diff --stat` and line counts for document work.
- [ ] Run compile/collection or the narrow verifier appropriate to the artifact; capture stdout, stderr, and exit code.
- [ ] Confirm raw evidence contains command, HEAD/run ID, input digests, timestamp, exit code, denominator, and failure semantics.
- [ ] Recompute derived totals/ratios from raw rows; assert per-level totals equal headline totals. Never hand-edit a verdict.
- [ ] Reject stale, mixed-window, contaminated, partial, synthetic, censored, or append-position-selected evidence; mark it `BELUM TERUKUR`.
- [ ] Require an independent checker to reproduce or inspect the claim. Self-report is not verification.

### C. Framework and hallucination gate

- [ ] PM role states problem, benefit, acceptance threshold, owner, budget, and kill criterion.
- [ ] REA role cites real paths/lines or raw traces and labels observation, hypothesis, and confirmed cause.
- [ ] Superpowers role records plan, RED/GREEN or report-only review, regression check, and rollback/quarantine rule.
- [ ] Measure-first role records baseline, controls, repetitions/band, denominator, and falsification result.
- [ ] Reject invented paths, unexecuted commands, unsupported capability claims, “100%” without a bounded rubric, and numbers without raw artifacts.
- [ ] Confirm no frozen contract, forbidden runtime dependency, competitor source, or benchmark-specific branch was introduced.

### D. Status and decision

- [ ] Update every affected ledger row to exactly `DONE`, `OPEN`, or `BLOCKED`; qualify evidence with `HISTORICAL`, `BELUM TERUKUR`, or `N/A` where needed.
- [ ] For `DONE`, record artifact, exit 0, independent verifier, and remaining exclusions.
- [ ] For `OPEN`, record the smallest next action, owner, dependency, and recheck command.
- [ ] For `BLOCKED`, record root cause/blocker, preserved evidence, unblock condition, and whether a new run ID is required.
- [ ] Append the wave result, verifier result, budget consumed, and invalidated artifacts to `run.log`; update `STATE.md` with the next safe command.

### E. Mandatory continuation

- [ ] If any `OPEN` item is dispatchable and the kill switch is absent, dispatch the next disjoint wave now; include absolute paths, interpreter, scope, budget, artifact path, and 20–30-line report limit.
- [ ] If an item is blocked by a failed verifier, start `RECOVERY`: preserve artifacts, write root cause + smallest experiment + rollback + verifier, and dispatch only that recovery scope.
- [ ] If a child/provider failed, retain completed sibling artifacts and dispatch only missing scopes; do not repeat an identical failed brief blindly.
- [ ] If no work is safely dispatchable, create/retain `loop-pause-all`, append `PAUSED_BY_OPERATOR`, and state the unblock condition. Do not end in idle.
- [ ] Confirm the next action is actually running, queued, or explicitly paused before the coordinator turn ends.

## Wave brief minimum

Every brief names: objective; exact absolute paths; disjoint write scope; role assignment; dependency; `.venv/bin/python`/`.venv/bin/pytest`; no commits; no background processes; evidence class; acceptance command; budget; kill criterion; artifact path; and “answer ≤20–30 lines; put detail in the artifact.”

## Recovery rules

- **Partial mutation:** inspect every touched file, quarantine/restore before continuing, and rerun the affected verifier.
- **Provider/child timeout:** keep verified sibling artifacts; dispatch only missing scope.
- **Contaminated benchmark:** invalidate the complete affected product/window, not only KYC; create a new run ID if an input changed.
- **Arithmetic/schema mismatch:** stop scoring; preserve raw rows; repair generator/scorer in isolation; regenerate mechanically.
- **Two identical normalized failures:** circuit-break the wave; require a new hypothesis or operator decision.
- **Lost artifacts:** mark claims unverifiable; never reconstruct numbers from memory or prose.

## Definition of done

The loop is operationally `DONE` only when the run contains a completed wave, post-wave artifact verification, a status-ledger update, and a logged next dispatch/recovery or explicit operator pause. Product or benchmark closure is a separate decision and remains `OPEN` or `BLOCKED` until its own evidence gates pass.
