# Next recovery wave 4 — provenance/lineage T2 to no-idle L4 allocation

**Run state:** `RECOVERY_W4` / `T2_DECISION`  
**Decision:** report-only recovery plan; this document authorizes no source, corpus, benchmark, or commit.  
**Repository:** `/root/know-your-context`  
**Interpreter:** `.venv/bin/python`, `.venv/bin/pytest`  
**Kill switch:** `/root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all`

## Objective

Continue immediately after the provenance and lineage T2 review. Convert the
T2 ledger into one mechanically verified branch:

- when every candidate is `ELIGIBLE` and every required ancestor is valid,
  dispatch the **L4-first global allocation**;
- when any source or file is `REVIEW_REQUIRED`, dispatch only the targeted
  license/source-closure item(s) for those rows;
- never allocate, benchmark, or silently reinterpret `REVIEW_REQUIRED` as
  eligible.

The wave remains report-only until allocation, admission, publication, rollback,
and owner authorization independently pass.

## Frozen run packet and state

Use one immutable run ID. If HEAD, inventory, source revision, requirements,
T2 ledger, verifier, or policy digest changes, invalidate the run and create a
new one. Persist under:

```text
/root/.hermes/cache/loop-engineering-v2/runs/<run-id>/
```

Required artifacts:

```text
manifest.json                 # HEAD, source/inventory/T2 digests, policy versions
provenance-lineage-t2.json    # normalized T2 result and row-level decisions
provenance-lineage-t2.exit
allocation/                    # created only on the all-eligible branch
license-source-closure/        # one artifact per REVIEW_REQUIRED item
run.log                       # append-only transitions and exact next action
STATE.md                      # durable controller state
```

`STATE.md` must contain:

```text
run_id: <immutable id>
state: T2_DECISION | L4_FIRST_ALLOCATION | TARGETED_CLOSURE | PAUSED_BY_OPERATOR | BLOCKED
frozen_head: <git rev-parse HEAD>
t2_digest: <sha256>
active_scopes: <owner -> exact artifact>
pending_items: <stable source/file IDs>
retry_budget: 3 attempts per semantic item; remaining counts recorded
last_verifier: <command, exit, artifact>
blockers: <classification and evidence path, or NONE>
kill_switch: ABSENT | PRESENT
next_action: <one exact dispatch or command>
```

No `OPEN` or `BLOCKED` item may have an empty `next_action`. `DONE` requires an
artifact, exit `0`, and an independent verifier.

## T2 decision predicate

The coordinator must normalize the T2 result from the frozen artifact, not from
a child report or prose. The allocation predicate is:

```text
T2.status == PASS
AND T2.exit == 0
AND normalized T2 report is repeatable/consistent
AND every selected source/file decision == ELIGIBLE
AND every required L1/L2/L3 ancestor is VALID
AND ancestor manifests/digests are present and independently verified
AND no unresolved overlap, collision, license, provenance, or lineage row exists
```

`REVIEW_REQUIRED`, `UNKNOWN`, `MISSING`, `INVALID`, disagreement, missing output,
non-zero exit, dirty/mixed identity, or absent ancestor evidence fails the
allocation predicate. Preserve the exact row IDs and evidence paths.

## Branch A — all eligible and ancestors valid

Set `state=L4_FIRST_ALLOCATION` and dispatch one disjoint allocation scope:

```text
dispatch: l4-first-allocation:<run-id>
owner: allocation operator
write scope: <run-dir>/allocation/ only
inputs: manifest.json, provenance-lineage-t2.json, accepted ancestor manifests
verifier: independent recovery coordinator
command: .venv/bin/python <frozen-allocation-command> --run <run-id>
artifact: <run-dir>/allocation/l4-first.json
```

The allocator must reserve L4 before allocating any lower level, then account
for globally unique content against accepted ancestors. It must report requested
minima, exact observed totals, selected/rejected hashes, exclusions, residual
capacity, provenance/license digests, and lineage bindings. It must fail closed:
no reuse, padding, truncation, generated content, duplicate-source substitution,
minimum reduction, or conversion of a lower-bound overshoot into an exact claim.

After completion, independently verify command, exit, digests, global uniqueness,
ancestor exclusions, and arithmetic. If allocation is insufficient, record
`INSUFFICIENT_UNIQUE_CAPACITY` with exact deficits and keep all benchmark cells
`BELUM TERUKUR`; do not retry the identical allocation.

**Next action:** `dispatch l4-first-allocation:<run-id>` immediately, unless the
kill switch is present.

## Branch B — one or more `REVIEW_REQUIRED` rows

Set `state=TARGETED_CLOSURE`. Create one stable item per affected source/file;
do not dispatch a generic inventory repair or re-run successful siblings. Each
item must name the missing evidence and exact closure owner:

| Review row | Targeted closure | Required evidence |
|---|---|---|
| Missing/ambiguous license scope | `license-closure:<source-or-path>` | applicable license/NOTICE path, subtree boundary, obligations, reviewer, decision |
| Missing official source/provenance | `source-closure:<source-or-path>` | official URL, immutable commit/tree digest, path/blob evidence, rationale |
| Mixed/vendored/generated boundary | `eligibility-closure:<source-or-path>` | inclusion/exclusion rule, file-level disposition, anti-padding/security review |
| Missing ancestor binding | `lineage-closure:<level>` | accepted manifest digest, per-file hashes, generation, signature, exclusion proof |
| Conflicting evidence | `evidence-reconcile:<item-id>` | preserved reports, root-cause classification, independent recheck plan |

Each closure artifact must contain the stable item ID, old decision, missing
fields, exact evidence paths, proposed decision, reviewer, forbidden shortcuts,
and a fresh recheck command. A closure may change `REVIEW_REQUIRED` to
`ELIGIBLE` only with independent verification and a digest-bound T2 rerun.

**Next action:** dispatch all independent targeted closure items in parallel
(after checking the kill switch); after they finish, normalize T2 again before
considering allocation. Do not spend a retry on rows already `ELIGIBLE`.

## Retry budget and kill switch

Budget is **three attempts per semantic item**: initial attempt plus two retries.
A retry must add a reviewed fact (new source evidence, fresh immutable checkout,
independent license review, corrected metadata, or new root-cause hypothesis).
Preserve raw artifacts before decrementing the counter. Two identical normalized
failures pause that item and require a new hypothesis or operator decision;
exhaustion sets it `BLOCKED` and blocks allocation.

Check the kill switch before every dispatch, mutation, publication, and
measurement. If present, stop and append:

```text
state=PAUSED_BY_OPERATOR
next_action=resume-after-open-and-revalidate-t2
reason=loop-pause-all present
```

Also pause/kill on HEAD or source drift, mixed windows, verifier disagreement,
malformed digests, unresolved overlap/collision, missing ancestor proof, or
unverifiable provider output. Removing the switch is an explicit operator action.

## No-idle transition

After every verifier, closure, or child completion:

```text
collect artifacts
→ verify scope, command, exit, digests, and independent review
→ update T2 ledger, retry budget, STATE.md, and append run.log
→ if kill switch present: PAUSED_BY_OPERATOR
→ elif any REVIEW_REQUIRED: dispatch targeted closure:<item>
→ elif all eligible and ancestors valid and allocation absent: dispatch L4_FIRST_ALLOCATION
→ elif allocation/admission evidence incomplete: dispatch the smallest missing audit
→ else: record BLOCKED with exact unblock command
```

The coordinator must end with the next action running, queued, or explicitly
paused. `waiting`, `monitoring`, and `benchmark later` are invalid states.

## Definition of done

This wave is operationally complete only when the run has a frozen manifest,
independently verified T2 decision, either targeted closure artifacts for every
`REVIEW_REQUIRED` row or a verified L4-first allocation dispatch, updated
`STATE.md`, preserved retry/kill-switch state, append-only `run.log`, and one
explicit next action. Benchmark authorization remains separate and closed until
all admission and rollback gates pass.
