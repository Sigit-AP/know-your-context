# Next recovery wave 2 — inventory sync and fail-closed allocation

**Run state:** `RECOVERY_W2`; implementation is not authorized.  
**Repository:** `/root/know-your-context`  
**Scope:** inventory synchronization, repeated canonical verification, and the allocation gate only. This document does not authorize source edits, benchmark execution, corpus publication, or commits.  
**Interpreter:** `.venv/bin/python`, `.venv/bin/pytest`  
**Kill switch:** `/root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all`

## Exact branch

The coordinator must execute this sequence against one frozen run identity:

```text
inventory sync
  → verifier run 1
  → verifier run 2
  → compare normalized reports
  → if PASS and process exit 0 on both: allocation
  → otherwise: pin repair audit
```

The allocation branch is exclusive. **Allocation may start only when both verifier
runs have process exit `0`, both top-level results are `PASS`, every required
source row is `PASS`, stderr is empty, and the normalized reports are byte-
identical.** A diagnostic `FAIL` with exit `0` is still a failure. `PASS` with a
non-zero exit, missing output, `BLOCKED`, `UNVERIFIED`, disagreement, or a dirty
/moved source is not eligible for allocation.

The current canonical status remains `STAGED_NOT_ADMITTED`: source-tree pins,
capacity, lineage, authorization, and admission evidence are not yet sufficient.
No implementation wave may infer readiness from staged totals or a child report.

## Durable run packet

Create a fresh run ID whenever HEAD, a source commit/tree, inventory, hash
algorithm, verifier, or manifest changes. Persist the packet under:

```text
/root/.hermes/cache/loop-engineering-v2/runs/<run-id>/
```

Required files:

```text
manifest.json              # frozen HEAD, source revisions, inventory/verifier digests
inventory-sync.json        # before/after inventory digests and sync decision
verifier-1.json
verifier-1.stderr
verifier-1.exit
verifier-2.json
verifier-2.stderr
verifier-2.exit
normalized-compare.json    # mechanically derived equality and seven-row verdict
allocation/                 # created only on the PASS/0 branch
pin-repair-audit/           # created on any non-PASS branch
run.log                    # append-only transitions and exact next action
```

The durable controller state must include `run_id`, frozen `HEAD`, inventory
digest, active scope, retry budget, last verifier command/exit/artifact,
blockers, `kill_switch`, and one non-empty `next_action`. The canonical
acceptance predicate is:

```text
verifier_1.status == PASS AND verifier_1.exit == 0
AND verifier_2.status == PASS AND verifier_2.exit == 0
AND normalized(verifier_1) == normalized(verifier_2)
AND every required source row == PASS
```

## Step 1 — inventory sync

1. Freeze and record `git rev-parse HEAD`, `git status --porcelain`, source
   revisions, inventory SHA-256, verifier SHA-256, and the hash policy.
2. Compare the current inventory with the approved migration evidence. Sync only
   the explicitly reviewed inventory fields; preserve the prior inventory and
   raw migration reports. Never modify source repositories, dereference symlinks,
   change hash algorithms, or allocate files during sync.
3. Record each changed pin with source, old value, new value, Git-object evidence,
   reviewer, and reason. A missing/extra source, unexpected tree change, malformed
   digest, or unexplained difference blocks the wave and routes to pin repair.
4. Recompute the inventory digest after sync and seal it into `manifest.json`.

Sync is not a pass. It only supplies the exact input to both verifier runs.

## Step 2 — run the verifier twice

Run serially, in the same clean window, with no concurrent allocation or
benchmark process:

```bash
cd /root/know-your-context
OUT=/root/.hermes/cache/loop-engineering-v2/runs/<run-id>
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > "$OUT/verifier-1.json" 2> "$OUT/verifier-1.stderr"
printf '%s\n' "$?" > "$OUT/verifier-1.exit"

.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > "$OUT/verifier-2.json" 2> "$OUT/verifier-2.stderr"
printf '%s\n' "$?" > "$OUT/verifier-2.exit"
```

Use the actual frozen inventory path recorded in `manifest.json`; the command
above illustrates the required invocation and artifact contract. Normalize only
run-specific wrapper fields, then compare the complete JSON payloads. Record the
seven source-row outcomes and assert mechanically that
`pass_count + fail_count + unverified_count == 7`.

The contract boundary must also be checked before allocation:

```bash
.venv/bin/pytest tests/competitive/test_canonical_gate_contract.py -q
.venv/bin/pytest tests/competitive/test_controller.py -q
.venv/bin/ruff check bench/competitive/loop/controller.py \
  tests/competitive/test_controller.py \
  tests/competitive/test_canonical_gate_contract.py
.venv/bin/pyright bench/competitive/loop/controller.py \
  tests/competitive/test_controller.py \
  tests/competitive/test_canonical_gate_contract.py
```

These checks validate the gate contract; they do not turn a failed inventory
into a pass.

## Branch A — allocation, only after PASS/0 twice

When and only when the predicate above is true, record the two verifier digests
and independent contract-check results, then dispatch **one** allocation task:

```text
Owner: allocation operator
Independent verifier: recovery coordinator
Write scope: bench/competitive/corpus/ and its focused tests only
Inputs: frozen inventory, verifier-1/2, normalized-compare, manifest
Required evidence: requirements/capacity, global uniqueness, overlap/anti-padding,
  provenance/license/security, lineage, and atomic publication/rollback reports
Acceptance: every allocation/admission check PASS; exact observed totals and
  exclusions are recorded; no benchmark or implementation claim is made early
```

Allocation must fail closed on insufficient unique capacity. It may not reuse
content, pad, truncate, lower minima, or manufacture ancestors. Before any
implementation wave opens, the coordinator must independently verify the
allocation ledger, all input digests, and the complete admission evidence.

## Branch B — any failure: pin repair audit

For any non-PASS result, non-zero exit, disagreement, missing artifact, dirty
source, or unexpected digest, do **not** allocate. Create one stable repair item
per failed source/pin under `pin-repair-audit/`. Preserve both verifier outputs
and perform a read-only audit of Git-object path ordering, modes, symlinks, blob
bytes, commit identity, and the recorded hash policy. Correct only a reviewed
inventory pin; never rewrite source trees or weaken the verifier.

Each repair item must contain: failure classification, exact evidence paths and
lines, old pin, proposed value (if any), root-cause hypothesis, reviewer,
forbidden actions, and the exact two-run recheck command. After repair, start a
new run ID if any input digest changed and return to **inventory sync**, not
straight to allocation.

## Retry budget and kill switch

Budget: **3 attempts per semantic repair item** — initial verification plus two
retries. A retry must add a new reviewed fact (fresh checkout, corrected
inventory field, independent audit, or new hypothesis); repeating an identical
failed command is not progress. Preserve raw artifacts before decrementing the
budget. Two identical normalized failures block that item pending a new
hypothesis; exhaustion blocks the wave.

Create/retain the kill switch at the start of recovery. If
`/root/.hermes/cache/loop-engineering-v2/loop-pause-all` exists, stop dispatch,
mutation, allocation, and measurement. Kill the wave for source/HEAD drift,
mixed or contaminated runs, missing evidence, malformed digests, verifier
 disagreement, repeated identical failure, or exhausted retries. Log
`PAUSED_BY_OPERATOR` (or `BLOCKED`), the blocker, unblock condition, artifacts,
and next safe command. Never delete the switch implicitly because a command is
green; removal requires explicit operator opening.

## No-idle transition

After every sync, verifier, repair audit, or child completion, append a
transition to `run.log` and update the durable state:

```text
collect artifacts
→ verify scope, command, exit code, digests, and clean window
→ update verdict, retry budget, and STATE.md
→ if kill switch exists: PAUSED_BY_OPERATOR; next_action=resume-after-open
→ elif verifier predicate is false: dispatch pin-repair-audit:<item>
→ elif verifier predicate is true and allocation evidence is absent:
     dispatch allocation
→ elif allocation/admission evidence is incomplete:
     dispatch the smallest missing admission check
→ else: record explicit BLOCKED with its unblock command
```

The turn must end with the next action running, queued, or explicitly paused.
`waiting`, `monitoring`, and `benchmark later` are invalid states.

## Evidence required before implementation wave

Implementation remains closed until the run contains all of the following:

- frozen `HEAD`, clean source status, source revisions, inventory/verifier
  digests, hash policy, and one run ID;
- inventory-sync record with reviewed changes and preserved pre-sync evidence;
- two complete verifier stdout/stderr/exit artifacts, both `PASS`/`0`, empty
  stderr, all required source rows `PASS`, and byte-identical normalized reports;
- independent canonical-gate and controller checks with exit `0`;
- allocation ledger proving exact requested minima, observed totals, global
  unique-content accounting, ancestor exclusions, and no padding/truncation;
- independent provenance/license/security, lineage, overlap/anti-padding, and
  atomic-publication/rollback reports;
- owner authorization bound to the final manifest and corpus digests;
- a clean implementation-wave worktree, explicit write scope, acceptance
  commands, retry budget, kill criteria, artifact path, and next dispatch in
  durable state.

Missing, stale, contradictory, or self-reported evidence keeps the wave
`BLOCKED`/`BELUM_TERUKUR`; it never authorizes implementation.
