# Next recovery wave 3 — stale-test repair, inventory revalidation, provenance closure, L4-first allocation

**Run state:** `RECOVERY_W3` / `BLOCKED_UNTIL_GATES_PASS`  
**Decision:** report-only recovery plan; no source, corpus, benchmark, or commit is authorized by this document.  
**Repository:** `/root/know-your-context`  
**Interpreter:** `.venv/bin/python`, `.venv/bin/pytest`  
**Kill switch:** `/root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all`  
**Working rule:** a green planning/control test is not admission, and admission is not benchmark authorization.

## Problem and measurable objective

The previous wave mixed three different facts: canonical source pins had passed, the
L4-first execution artifact was still blocked, and a blocker test asserted the old
missing-requirements diagnosis. That makes a red or green test ambiguous: it may be
protecting the historical refusal, or it may be stale relative to the current
inventory. Wave 3 separates those claims before any allocation attempt.

The objective is an auditable `ADMITTED` L4 generation, or an honest, durable
`BLOCKED` result with the exact residual deficit. The wave must prove, with raw
artifacts and exit codes:

1. the stale test is repaired without weakening the fail-closed contract;
2. the current inventory is revalidated twice against one frozen identity;
3. every selected file has accepted provenance, license scope, exclusion decision,
   and lineage/approval evidence;
4. global L4-first allocation satisfies the file, LOC, and byte minima without
   reuse, padding, truncation, or generated content; and
5. publication/rollback and independent admission checks pass before any L4-first
   benchmark dispatch.

### Expert-thinking record

| Question | Wave-3 answer |
|---|---|
| Problem | A historical blocker assertion and mutable/current inventory can disagree while both look authoritative. |
| Hard constraints | Fail closed on stale, contradictory, mixed-window, unlicensed, duplicate, or unverifiable evidence; do not alter frozen product contracts or benchmark inputs. |
| Measured objective | Two substantive-identical verifier reports, exit `0`; seven source rows `PASS`; zero missing required metadata; accepted ancestor digests; L4 minima of 5,137 files / 2,117,598 LOC / 76,800,000 bytes; atomic publication and rollback proof. |
| Benefit | The coordinator can distinguish a repaired control test from actual corpus admission and can resume without guessing. |
| Failure lesson | A `PASS/0` canonical pin check is only a prerequisite; a test that hardcodes an old blocker can hide current inventory drift. |
| Principles | One frozen run identity; maker/checker separation; evidence before transition; global uniqueness; no-idle durable state. |
| Kill criteria | Kill on identity drift, repeated normalized failure, missing license/provenance, unresolved overlap, insufficient unique capacity, publication/rollback failure, or exhausted retries. Preserve evidence and leave benchmark authorization false. |

## Wave order and ownership

The order is strict; later steps cannot start on a failed earlier gate.

```text
stale-test diagnosis and repair
  -> inventory freeze and revalidation (two runs)
  -> provenance/license approval closure (per source and per file)
  -> accepted L1-L3 lineage binding
  -> L4-first global allocation
  -> independent admission/publication/rollback audit
  -> only then: benchmark authorization review
```

The stale-test repair is documentation/control-plane work. It must not rewrite
historical `pass-1.json`/`pass-2.json` evidence or turn a temporary control fixture
into corpus evidence. The allocation operator may write only the new run's isolated
allocation area and reviewed manifest; the recovery coordinator independently checks
all outputs. No benchmark runner is in scope for this wave.

## Step 0 — stale test fix (first action)

The known suspect is `tests/competitive/test_l4_first_blocker_contract.py`, especially
its assertions tying the actual execution artifact to `requirements missing for L4`
and the historical deficit. First classify the assertion:

- **Historical-artifact assertion:** keep it, but label it as a frozen regression
  record for `.cache/competitive-acquisition/20261123-l4-first/pass-{1,2}.json`.
- **Current-inventory assertion:** do not copy the historical diagnosis into it;
  derive expectations from the current inventory and its `requirements_binding`.
- **Control-fixture assertion:** retain the synthetic missing-requirements case;
  it proves fail-closed behavior and is not a statement about the current corpus.

A repair is accepted only if the diff makes these three scopes explicit, preserves
the sentinel/publication refusal checks, and does not relax `WaveRunner` admission.
Run the focused test before and after the repair, record the real exit codes, and
record the exact changed assertion paths in the run packet. The test must continue
to prove that a blocked report cannot create an admitted directory or dispatch a
benchmark.

Required control evidence:

```bash
cd /root/know-your-context
.venv/bin/pytest tests/competitive/test_l4_first_blocker_contract.py -q
.venv/bin/pytest tests/competitive/test_canonical_pass_admission.py -q
.venv/bin/pytest tests/competitive/test_canonical_gate_contract.py -q
.venv/bin/ruff check tests/competitive/test_l4_first_blocker_contract.py \
  tests/competitive/test_canonical_pass_admission.py \
  tests/competitive/test_canonical_gate_contract.py
.venv/bin/pyright tests/competitive/test_l4_first_blocker_contract.py \
  tests/competitive/test_canonical_pass_admission.py \
  tests/competitive/test_canonical_gate_contract.py
```

**Gate T0:** all focused commands exit `0`; historical, current, and synthetic
claims are separately named; no benchmark callback occurs; the stale test no longer
makes a current readiness claim from an old blocker report. Any test failure routes
to `repair:stale-test`, not to allocation.

## Step 1 — freeze and revalidate the inventory

Create a fresh run ID if any HEAD, inventory byte, source commit/tree, verifier,
hash policy, requirements binding, or exclusion policy differs from the prior run.
Record in `manifest.json`:

- `git rev-parse HEAD` and clean/dirty status;
- canonical inventory path and SHA-256;
- each source's official remote, pinned commit, tree digest, and working-tree status;
- verifier revision/digest, hash algorithm, requirements-binding digest, and policy
  version;
- accepted and projected ancestor manifest digests separately;
- hardware/tool version and a clean-window declaration.

Run the current inventory verifier twice serially in the same clean window. Preserve
stdout, stderr, and process exit in separate files; do not select the last report by
filename or append reports from different windows. Normalize only run-wrapper fields,
then compare the substantive JSON byte-for-byte.

```bash
OUT=/root/.hermes/cache/loop-engineering-v2/runs/<run-id>
mkdir -p "$OUT"
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  bench/competitive/corpus/canonical-inventory.json --validate \
  > "$OUT/inventory-verify-1.json" 2> "$OUT/inventory-verify-1.stderr"; printf '%s\n' "$?" > "$OUT/inventory-verify-1.exit"
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  bench/competitive/corpus/canonical-inventory.json --validate \
  > "$OUT/inventory-verify-2.json" 2> "$OUT/inventory-verify-2.stderr"; printf '%s\n' "$?" > "$OUT/inventory-verify-2.exit"
```

**Gate T1:** both status fields are `PASS`, both exits are `0`, both stderr files are
empty, all seven source rows are `PASS`, normalized reports are byte-identical, and
the inventory/requirements digests match the frozen manifest. A diagnostic `PASS`
with non-zero exit, a diagnostic `FAIL` with exit `0`, missing output, or any source
row other than `PASS` is a failure. Inventory sync is never itself an admission.

## Step 2 — provenance and license approval closure

The prior review found the seven pinned trees and license paths but missing
source-level `url`, `license`, `rationale`, and `eligibility_policy`, with mixed
license scope still unresolved. Close this as a separate review/audit pair. For
each source and every selected file, bind:

- official remote URL, immutable commit and tree digest;
- license/NOTICE paths and the license applying to the selected subtree/file;
- redistribution obligations and treatment of vendored/generated/dependency files;
- source rationale, explicit exclusion policy/version, reviewer, timestamp, and
  `eligibility: ACCEPTED` or a typed rejection reason;
- canonical path, source ID, byte count, LOC, file SHA-256, and symlink/boundary
  decision.

RTK's `engine/` and `proxy/` license boundaries require separate decisions; a root
license is not evidence for those subtrees. Unknown or mixed scope is `BLOCKED`,
not inferred acceptance. The inventory metadata change must be separately reviewed
and digest-pinned; do not silently backfill fields in a report.

**Gate T2:** an independent checker signs a source/file eligibility ledger with
zero missing fields, zero `NOT_REVIEWED` rows, explicit exclusions, and no selected
file whose license scope is unknown. The ledger digest is bound to the candidate
manifest and owner approval. A proposal, review note, or existing license file
alone cannot satisfy this gate.

## Step 3 — accepted ancestor and global uniqueness closure

Before L4 allocation, establish immutable admitted L1, L2, and L3 manifests. Each
must contain per-file hashes, observed totals, source/provenance/license decisions,
manifest digest, admission signature, and a retained generation. Keep
`reserved_projection` distinct from `accepted_reserved`; if accepted ancestors do
not match the projection, invalidate the plan and start a new run.

Compute all candidate hashes globally, with byte comparison on hash collisions.
Classify every candidate exactly once as `new_stage`, `duplicate_baseline`,
`duplicate_reserved`, `duplicate_stage`, `collision_needs_byte_check`, or
`ineligible`. Renamed/cross-source copies never add capacity. Reject empty,
secret, binary/prohibited, generated, vendor, build/cache, symlink-escape,
padded, transformed, truncated, or synthetic files.

**Gate T3:** accepted L1–L3 digests exist and are independently verified; global
hash ledger is complete; no overlap remains unresolved; and the conservative
new-eligible totals pass file count, LOC, and bytes. If any minimum fails, record
exact deficits and remain `BLOCKED`/`BELUM TERUKUR`; do not consume the pool in L1
through L3 order.

## Step 4 — L4-first allocation and admission

Reserve L4 first from the globally new, eligible set using deterministic
`(source_id, relative_path)` order. Require, after all exclusions and ancestor
overlap:

| Metric | L4 minimum | Evidence required |
|---|---:|---|
| Unique whole files | 5,137 | per-file hash ledger and global duplicate proof |
| Newline LOC | 2,117,598 | recomputed from selected bytes; observed total recorded |
| Bytes | 76,800,000 | recomputed from selected bytes; observed total recorded |

Declare `exact: false` when whole-file selection overshoots a lower bound; never
call a lower-bound overshoot exact. The final manifest must bind requirements,
observed totals, every selected file, all exclusions, accepted ancestor digests,
source/license ledger digest, owner approval, and admission signature.

Publish atomically to a new generation while retaining the prior accepted
sentinel/generation. Exercise rollback and verify that a failed publication leaves
the prior generation byte-identical. Run the independent admission verifier twice
and preserve both reports, stderr, exits, and normalized comparison.

**Gate T4:** allocation and admission both pass with exit `0`; two substantive
reports are byte-identical; minima and global uniqueness pass; lineage, provenance,
license, security, owner approval, atomic publication, and rollback all pass. Only
then may `benchmark_authorized` become `true`. Until T4, benchmark status remains
`BELUM TERUKUR` and no workload may start.

## Retry budget, kill switch, and escalation

Budget is **three attempts per semantic recovery item**: initial attempt plus two
retries. The allocation itself has **one publication attempt per frozen run**;
a failed or changed allocation starts a new run rather than overwriting evidence.
A retry is valid only when it adds a reviewed fact, corrected metadata, fresh
inventory, independent audit, or materially new root-cause hypothesis. Repeating an
identical command after an identical normalized failure consumes no useful
progress and immediately pauses the item. Preserve raw artifacts before decrementing
any counter.

The kill switch is checked before every dispatch, mutation, publication, and
measurement. If it exists, stop immediately and record:

```text
state=PAUSED_BY_OPERATOR
next_action=resume-after-open-and-revalidate
reason=loop-pause-all present
```

Also kill/pause on HEAD or source drift, dirty or mixed-window inputs, verifier
disagreement, malformed/mismatched digests, missing provenance/license approval,
unresolved collision/overlap, insufficient unique capacity, rollback failure,
provider/tool output that cannot be independently verified, or exhausted retries.
Removing the switch is an explicit operator action; a green command never removes
it. On exhaustion, escalate L1 Observe → L2 Diagnose → L3 Isolate → L4 Re-plan →
L5 operator decision → L6 stop. L6 retains all evidence and leaves authorization
false.

## No-idle durable transition

Persist a run packet under
`/root/.hermes/cache/loop-engineering-v2/runs/<run-id>/` with `manifest.json`,
`state.json`, append-only `run.log`, all command stdout/stderr/exit artifacts,
normalized comparisons, ledger/manifest digests, retry counters, blocker, and
kill-switch path. After every command or child completion:

```text
collect raw artifacts
→ verify scope, exit, status, digests, and clean window
→ update state, retry budget, and run.log
→ if kill switch: PAUSED_BY_OPERATOR / resume-after-open-and-revalidate
→ elif T0 fails: dispatch repair:stale-test
→ elif T1 fails: dispatch inventory-revalidation:<named-drift>
→ elif T2 fails: dispatch provenance-license-review:<source-or-file>
→ elif T3 fails: dispatch lineage-or-capacity-recovery:<named-deficit>
→ elif T4 absent: dispatch l4-first-allocation-and-admission
→ else: dispatch independent benchmark-authorization review
```

`waiting`, `monitoring`, `benchmark later`, and an empty `next_action` are invalid
states. If blocked, the next action is the smallest named recovery item with its
owner, verifier command, retry remaining, and artifact path. A completed gate must
transition immediately to the next queued action or an explicit pause/block.

## Exact evidence gates and final boundary

| Gate | Required evidence | Required result |
|---|---|---|
| T0 stale-test repair | focused tests, ruff, pyright; separated historical/current/control claims; no dispatch | all exit `0` |
| T1 inventory | frozen manifest; two JSON reports; two exits; empty stderr; seven source rows; normalized digest comparison | `PASS`/`0` twice, identical |
| T2 provenance/license | per-source and per-file ledger, scope decisions, exclusions, rationale, reviewer/timestamp, digest | no missing/unknown/unreviewed selected row |
| T3 lineage/uniqueness | immutable L1–L3 manifests, accepted digests, global hash ledger, collision and anti-padding report | no unresolved overlap; minima remain feasible |
| T4 L4 admission | L4-first manifest, observed totals, signature, independent verifier twice, publication and rollback proof | `ADMITTED`, `benchmark_authorized=true`, all independent checks `PASS`/`0` |
| T5 benchmark authorization | frozen HEAD/corpus/harness window and completed T0–T4 bundle | explicit authorization record; otherwise `BELUM TERUKUR` |

No evidence may be substituted by a child report, a staged count, a license-file
existence check, a canonical pin `PASS`, or a passing synthetic fixture. Missing,
stale, contradictory, contaminated, or self-reported evidence keeps the wave
`BLOCKED`; it never advances by implication.
