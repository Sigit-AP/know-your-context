# Live-loop execution postmortem

**Status:** `DONE` for the documentation of the execution failure; the operating loop remains `OPEN` until a coordinator run produces a durable ledger, verifier result, and recovery history.

**Scope:** coordinator/sub-agent execution only. This document does not claim a benchmark result, corpus admission, product fix, or final Finish #1/#2 verdict.

## Executive finding

The failure was a **control-loop termination error**, not an absence of a plan. A sub-agent wave could finish, report a result, and leave the coordinator at a gate. The coordinator then treated the gate as a conversational stopping point instead of a state transition. No mandatory post-wave transaction required:

`wave complete → artifact verification → ledger update → next dispatch or recovery`

Consequences:

- a child’s self-report could be mistaken for verified work;
- a green or partial gate could be mistaken for completion;
- `OPEN`, `BLOCKED`, and `DONE` states were not forced into the next action;
- a provider/child failure could leave completed sibling artifacts unused;
- an idle turn could occur while pending work and no kill switch were active;
- later prose could outpace the evidence and create a hallucinated completion claim.

The immediate root cause is therefore **missing mandatory continuation after a completed wave**. Contributing causes were weak artifact-to-ledger coupling, no enforced “next action” field, no evidence hierarchy in the coordinator’s claim path, and no hard invariant that an empty active-job set must trigger dispatch/recovery rather than waiting.

## Evidence for the finding

The existing operating artifacts already specify most safeguards—frozen inputs, raw ledgers, independent verifiers, `loop-pause-all`, recovery order, and bounded claim vocabulary—but they do not make the post-wave transition an unconditional coordinator action. The live contract below closes that gap.

An execution error is confirmed only when the run log contains the wave completion event and lacks the immediately following `artifact_verified`, `next_dispatch`, `recovery_started`, or `PAUSED_BY_OPERATOR` event. Do not infer this from chat prose.

## Root-cause classification

| Layer | Failure | Control required |
|---|---|---|
| Discovery | Pending work was not converted into an explicit queue of semantic cells. | Status ledger with owner, dependency, evidence, and next action. |
| Handoff | A completed wave had no required successor transition. | Post-wave transaction; no idle turn after a gate. |
| Verification | Child prose was accepted as evidence or verification was deferred. | Artifact-first hierarchy and independent verifier gate. |
| State | `OPEN`/`BLOCKED` did not force a recorded action. | Every status row has `next_action`, `owner`, and `recheck_condition`. |
| Safety | Pause/kill behavior was available but not checked at every transition. | Check `loop-pause-all` before dispatch, mutation, and measurement. |
| Claiming | Planned, historical, partial, or contaminated evidence could read as current completion. | Explicit `DONE/OPEN/BLOCKED`, provenance fields, and hallucination controls. |

## Corrective contract

1. A wave is not complete when a child says “done.” It is complete only after the coordinator has inspected the artifact, diff/scope, command, exit code, and required evidence.
2. The coordinator must perform the **exact checklist** in `live-loop-operating-contract.md` after every completed sub-agent wave, including a wave that produced no changes.
3. The checklist must end in exactly one of: `NEXT_DISPATCH`, `RECOVERY`, or `PAUSED_BY_OPERATOR`. `IDLE`, `WAITING`, and “continue later” are invalid outcomes unless the kill switch is active.
4. A verifier failure creates a recovery item with root cause, smallest next experiment, rollback/quarantine rule, and verifier command. It does not become a vague TODO.
5. A provider failure does not erase completed sibling artifacts. Verify the tree, retain valid artifacts, and dispatch only the missing disjoint scopes.
6. A changed HEAD, corpus, harness, binary, or manifest digest starts a new run ID and invalidates dependent verdicts.
7. The coordinator never upgrades a status from `OPEN` or `BLOCKED` to `DONE` by wording alone; only fresh evidence and an independent check can do that.

## Four framework roles (must be visible in each wave)

These are execution roles, not labels to mention after the fact. Each wave artifact names the person/agent fulfilling each role and points to its output.

1. **PM / decision role:** defines the problem, user/operational benefit, priority, denominator, acceptance threshold, owner, and kill criterion. It prevents scope drift and makes `OPEN` work selectable.
2. **Reverse-engineer-anything (REA) / evidence role:** inspects the real repository, command path, artifact, and failure trace; distinguishes observation, hypothesis, and confirmed root cause; cites file/line or raw output. It prevents plausible invented paths and source-free explanations.
3. **Superpowers / build-and-review role:** applies plan → RED → GREEN → verify → independent review when a build is authorized; keeps scopes isolated, forbids self-verification, and requires rollback/regression proof. Report-only waves use the same review gate without source mutation.
4. **Karpathy-style measure-first / falsification role:** freezes the question, records baseline, reproduces the failure, measures before/after with a holdout or control, and rejects a claim when errors, censoring, contamination, or denominator drift changes. It prevents scoreboard storytelling.

A wave may use separate agents for the four roles. One agent may not silently perform both maker and independent verifier roles.

## Evidence hierarchy

Use the strongest available evidence and never substitute a lower class for a higher one:

1. **Fresh executed artifact:** exact command, immutable inputs, exit code, stdout/stderr, raw row, digest, and independent reproduction.
2. **Independent verification:** a different checker confirms the artifact and recomputes the relevant result from raw evidence.
3. **Repository proof:** passing test/gate or source inspection with exact path/line, when execution is not the claimed metric.
4. **Durable plan/state:** defines intended work and boundaries; proves neither implementation nor measurement.
5. **Child/coordinator prose:** routing metadata only; never evidence by itself.

Classify evidence as `PS` (product stress), `PP` (product proof), `LE` (learning/reference), `HISTORICAL`, `BELUM TERUKUR`, or `N/A`. `LE` cannot satisfy `PS`; a passing unit test cannot satisfy a cross-product stress claim.

## Hallucination controls

- Require absolute paths, exact symbols, interpreter, command, exit code, and artifact path in every report.
- Reject a claimed change when `git diff --stat`, file contents, or the expected artifact contradicts it.
- Reject invented paths, missing modules, unexecuted commands, synthetic numbers, copied competitor behavior, and “likely” results presented as facts.
- Never select a ledger row by append position (`tail -1`); use semantic identity: run ID, HEAD, level, product, mode, metric, and canonical marker.
- A latency improvement with increased errors is censoring, not a win. A missing competitor or mode is `BELUM TERUKUR`, not zero.
- Require the seven expert answers (problem, constraints, measurable goal, benefit, lesson, principle, kill criteria) in the wave artifact.
- Keep generated verdicts mechanically derived from raw rows; hand-edited totals are invalid.

## Required final disposition

Every wave and every ledger row ends with one explicit state:

- **`DONE`** — named artifact exists; exact command exited 0; independent verification passed; no required evidence is missing.
- **`OPEN`** — action is defined but not yet verified; owner, dependency, and next command are recorded.
- **`BLOCKED`** — an external prerequisite, failed gate, missing comparable evidence, kill criterion, or operator pause prevents honest progress; unblock condition is recorded.

`HISTORICAL`, `BELUM TERUKUR`, and `N/A` qualify evidence inside those states; they are not permission to claim completion.

## Closure test

The postmortem is operationally closed only when a live run demonstrates at least one completed wave followed in the same run log by artifact verification and either a next dispatch, a concrete recovery, or an explicit operator pause. Until then, this remains a documented root cause and corrective contract, not proof that the loop is fixed.
