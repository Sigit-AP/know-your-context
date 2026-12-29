# Next recovery-wave plan after canonical pin migration

**Purpose:** provide a durable, non-idling recovery path once the seven-source canonical pin migration is attempted.

**Repository:** `/root/know-your-context`  
**Scope:** recovery planning and admission control only. This document does not authorize source edits, corpus edits, benchmark execution, or commits.  
**Interpreter:** `.venv/bin/python`, `.venv/bin/pytest`  
**Kill switch:** `/root/.hermes/cache/scratch/admission-wave/loop-pause-all`

## Decision rule

The coordinator must classify the migration outcome from fresh verifier artifacts, never from the migration proposal or a child report:

- **All seven pins pass:** reserve and validate **L4 first**, then prove whether globally disjoint L1–L4 allocation is feasible. L4-first is a reservation order, not permission to reuse content or lower minima. If the allocator cannot satisfy the complete declared minima, record `INSUFFICIENT_UNIQUE_CAPACITY`; do not benchmark.
- **One or more pins fail:** keep the candidate non-admitted and dispatch the exact recovery task for each failure class below. Do not proceed to allocation or benchmark preflight while any pin is unresolved.
- **Any verifier disagreement, dirty source, changed commit, missing artifact, or mixed run identity:** invalidate the affected result, create a new run ID, and recover from the smallest failed gate.

A canonical pin pass is necessary but not sufficient for admission. The seven admission gates remain: canonical hash, candidate integrity, provenance/license, overlap/anti-padding, lineage, atomic publication/rollback, and owner authorization.

## Controller run-state

Persist the controller state outside chat at:

```text
/root/.hermes/cache/scratch/admission-wave/STATE.md
/root/.hermes/cache/scratch/admission-wave/runs/<run-id>/manifest.json
/root/.hermes/cache/scratch/admission-wave/runs/<run-id>/run.log
/root/.hermes/cache/scratch/admission-wave/runs/<run-id>/ledger.jsonl
/root/.hermes/cache/scratch/admission-wave/runs/<run-id>/verdict.json
```

`STATE.md` must contain these fields after every transition:

```text
run_id: <immutable run identifier>
state: MIGRATION_VERIFY | L4_FIRST_ALLOCATION | RECOVERY | PAUSED_BY_OPERATOR | ADMISSION_BLOCKED
frozen_head: <git rev-parse HEAD>
source_inventory: <path and sha256>
active_scopes: <owner -> exact report/artifact path>
pending_items: <stable item IDs>
retry_budget: <remaining attempts by item>
last_verifier: <command, exit code, artifact>
blockers: <classification and evidence path, or NONE>
kill_switch: ABSENT | PRESENT
next_action: <one exact command or dispatch>
```

Every ledger row must have `state` (`DONE`, `OPEN`, or `BLOCKED`), evidence class, owner, independent verifier, exact command, exit code, artifact/digest, root cause, `next_action`, and recheck condition. No `OPEN` or `BLOCKED` row may have an empty `next_action`.

## Run initialization and common verifier sequence

Create a fresh run after the migration is applied or whenever a source, HEAD, inventory, harness, or manifest digest changes:

```bash
cd /root/know-your-context
RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)-recovery-wave"
OUT="/root/.hermes/cache/scratch/admission-wave/runs/$RUN_ID"
mkdir -p "$OUT"
printf '%s\n' "$RUN_ID" > /root/.hermes/cache/scratch/admission-wave/CURRENT_RUN
printf '%s\n' 'PAUSED unless explicitly opened' > /root/.hermes/cache/scratch/admission-wave/loop-pause-all

git rev-parse HEAD | tee "$OUT/head.txt"
git status --short | tee "$OUT/status.txt"
sha256sum bench/competitive/corpus/source-selection.json | tee "$OUT/source-selection.sha256"
.venv/bin/python --version | tee "$OUT/python.txt"
```

The coordinator removes the kill switch only when the operator has explicitly opened the wave; its absence is not inferred from a green command. If it is present, stop dispatch, mutation, allocation, and measurement; log `PAUSED_BY_OPERATOR`, active children, and the exact resume condition.

Run the canonical recomputation from `canonical-hash-migration.md` twice against the frozen commits and retain both outputs:

```bash
.venv/bin/python "$OUT/canonical_check.py" > "$OUT/canonical-pass-1.jsonl"
.venv/bin/python "$OUT/canonical_check.py" > "$OUT/canonical-pass-2.jsonl"
cmp "$OUT/canonical-pass-1.jsonl" "$OUT/canonical-pass-2.jsonl"
```

The canonical check must verify commit identity, clean status, allowed Git blob modes, strict UTF-8 paths, Git-object bytes, canonical digest, expected pin, and allocator pin status. A zero exit from `cmp` proves only repeatability, not admission.

Then run the existing candidate checks twice, retaining raw outputs:

```bash
.venv/bin/python -m bench.competitive.corpus.verify_acquisition \
  .cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json \
  > "$OUT/l4-verifier.json"
.venv/bin/python .cache/competitive-acquisition/20261122-l4/verify.py \
  .cache/competitive-acquisition/20261122-l4/staging/L4 \
  --manifest .cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json \
  > "$OUT/tree-pass-1.json"
.venv/bin/python .cache/competitive-acquisition/20261122-l4/verify.py \
  .cache/competitive-acquisition/20261122-l4/staging/L4 \
  --manifest .cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json \
  > "$OUT/tree-pass-2.json"
cmp "$OUT/tree-pass-1.json" "$OUT/tree-pass-2.json"
.venv/bin/pytest tests/competitive/test_corpus_builder.py \
  tests/competitive/test_admission_diagnostics.py -q
```

The coordinator records a mechanically derived seven-row verdict in `verdict.json`. It must assert `pass_count + fail_count + unverified_count == 7`; `UNVERIFIED` is not a pass.

## Branch A: all seven pins pass — L4-first allocation

Set controller state to `L4_FIRST_ALLOCATION`. Dispatch disjoint read-only scopes:

1. **L4 reservation verifier:** build a fresh, digest-bound allocation ledger that reserves the admitted L4 candidate first, then allocates L1–L3 from the remaining globally unique hashes. It must report requested minima, exact observed totals, exclusions, and residual capacity.
2. **Lineage verifier:** confirm immutable accepted L1–L3 ancestors, or prove that the proposed allocation creates them without reusing any L4 hash. Missing ancestors remain a blocker.
3. **Admission reviewer:** independently verify provenance/license, anti-padding, overlap, security, and authorization evidence for the L4-first ledger.

The allocator must fail closed. It may not reuse L4 content for an ancestor, pad or truncate files, lower a minimum, substitute a duplicate source, or convert `lower_bound` into an exact claim. If the seven-source pool cannot satisfy all levels, write `INSUFFICIENT_UNIQUE_CAPACITY` with the shortfall and leave every benchmark cell `BELUM TERUKUR`.

After the three reports exist, the coordinator independently runs the allocation and manifest verifiers, compares all input digests with `manifest.json`, and records either `DONE` or `BLOCKED`. Only if all admission gates pass may a separately authorized wave perform atomic publication and rollback testing. Benchmark commands remain forbidden until that publication and owner-signature evidence is complete.

**Next action for this branch:** dispatch the L4 reservation verifier immediately with the exact output path `$OUT/l4-first-allocation.md`; if it is already complete, run the allocation verifier and write the verdict before dispatching any benchmark work.

## Branch B: failed or unresolved pins — exact recovery dispatch

For every non-PASS row, create one stable item ID and one disjoint recovery artifact. Do not dispatch a generic “fix pins” task. Preserve the old pin and migration evidence; never overwrite history.

| Failure classification | Recovery task | Required artifact and recheck |
|---|---|---|
| `tree hash mismatch` with clean, unchanged commit | Recompute from Git objects using the canonical algorithm; compare path-byte ordering, modes, symlinks, and blob bytes. If the proposed digest is confirmed, obtain explicit per-source approval before inventory migration. | `pin-recovery/<source>-canonical.md`; rerun `canonical_check.py` twice and `cmp`; then rerun `_pinned_files`. |
| Dirty source or commit differs from frozen commit | Restore/use a fresh checkout at the declared commit, or reject the source and record why. Do not hash the moving worktree. | `pin-recovery/<source>-checkout.md`; `git rev-parse`, `git status --porcelain`, and two canonical passes must agree. |
| Unsupported mode, gitlink, invalid UTF-8 path, or unreadable Git object | Investigate the exact tree entry and classify the source as inadmissible unless policy explicitly approves a new source mode. No hash substitution is allowed. | `pin-recovery/<source>-object-policy.md`; canonical checker must fail with the named entry, and admission review must record `BLOCKED`. |
| Pin has wrong length/format or transcription defect | Compare the approved recomputation record with the inventory field; correct only through the separately authorized migration change, never by hand-editing a digest to satisfy a gate. | `pin-recovery/<source>-pin-format.md`; JSON/schema check plus two canonical passes. |
| Repeated canonical outputs disagree | Quarantine the run; inspect source movement, Git object database, script version, and input manifest. Start a new run ID. | `pin-recovery/<source>-repeatability.md`; fresh checkout, two identical outputs, same HEAD and script digest. |
| Pin passes but provenance/license/security fails | Keep the pin; recover the admission evidence by source, license obligation, redistribution boundary, and security disposition. A pin is not a license approval. | `admission-recovery/<source>-provenance.md`; independent review marks each gate `PASS` or `BLOCKED`. |
| Pin passes but overlap/anti-padding fails | Recompute global content-hash overlap against all ancestors and candidate sources; remove/reject offending files or classify capacity failure. Never pad, transform, or reuse content. | `admission-recovery/overlap.md`; independent duplicate and anti-padding report with raw counts. |
| Pin passes but lineage is absent | Recover immutable L1–L3 ancestor manifests and digest links, or explicitly block L4. Do not manufacture ancestors from notes or staged selections. | `admission-recovery/lineage.md`; lineage verifier proves ancestor digests and exclusions. |
| Pin passes but publication/rollback is absent | Materialize a fresh generation outside the live path, verify twice, atomically switch, and test rollback while retaining the prior generation. | `admission-recovery/publication.md`; publication log, before/after digests, rollback result. |
| Pin passes but owner authorization is absent/mismatched | Obtain the authorized signature over the final manifest and corpus digests; null, placeholder, and self-asserted signatures remain blocked. | `admission-recovery/authorization.md`; signature verifier exits 0 and binds exact digests. |

**Next action for this branch:** dispatch one recovery owner per failed classification, each with a named artifact and recheck command; if provider/child failure leaves a scope missing, dispatch only that missing scope rather than repeating successful siblings.

## Retry budget and circuit breaker

The default budget is **three attempts per semantic item**: one original verification plus two retries. A retry must change the evidence context (fresh checkout, corrected command input, independent reviewer, or new hypothesis); repeating an identical failed command is not a retry plan.

- Attempt 1: reproduce and classify.
- Attempt 2: smallest evidence-preserving recovery.
- Attempt 3: independent recheck from a fresh run or checkout.
- After two identical normalized failures, set the item `BLOCKED`, stop that scope, preserve artifacts, and require a new hypothesis or operator decision. Do not consume the final attempt blindly.
- A changed HEAD, source commit, inventory, script, or manifest digest resets the run ID, not the retry count silently; record the invalidation in `run.log`.

The coordinator may never spend the retry budget on benchmarks. No benchmark is permitted until the admission verdict is complete.

## No-idle controller transition

After every child or verifier completes, execute this transition and append it to `run.log`:

```text
collect artifacts
→ verify scope, command, exit code, and digests
→ update ledger and STATE.md
→ if kill switch present: PAUSED_BY_OPERATOR
→ elif any failed/unverified pin: dispatch exact RECOVERY item
→ elif all pins pass and L4-first ledger absent: dispatch L4_FIRST_ALLOCATION
→ elif allocation/admission gate open: dispatch the smallest next admission task
→ else: record explicit BLOCKED condition and its unblock command
```

The coordinator must end with the next action running, queued, or explicitly paused. “Waiting,” “monitoring,” and “benchmark later” are not states. The only valid terminal state for this plan is an explicit operator pause or a logged admission blocker with a concrete recovery command.

## Definition of done

This recovery wave is complete only when the run contains: a frozen manifest, seven independently verified pin outcomes, a mechanically derived branch verdict, all recovery artifacts for failures (or a verified L4-first allocation path), updated `STATE.md`, append-only `run.log`, and an exact next dispatch. Product admission and benchmarking remain separate gates and must not be claimed here.
