# Next no-idle recovery wave 6 — license synthesis → owner gate → ancestors → L4-first

**Run state:** `RECOVERY_W6` / `LICENSE_SYNTHESIS`
**Decision mode:** report-only until an owner decision is recorded. This document authorizes no source, inventory, corpus, manifest, benchmark, or production mutation by itself.
**Repository:** `/root/know-your-context`
**Interpreter:** `.venv/bin/python`, `.venv/bin/pytest`
**Kill switch:** `/root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all`
**Retry budget:** three attempts per semantic item (initial + two retries); provider retries do not create new evidence.
**Owner:** admission operator; an owner decision is valid only when bound to the evidence packet below.

## 1. Current decision and strict order

Current evidence remains `STAGED_NOT_ADMITTED / BELUM_TERUKUR`: licenses are `REVIEW_REQUIRED`, accepted L1–L3 ancestors are absent, and L4 is not authorized. The current source pool is not proof of sufficient eligible unique capacity. Do not infer eligibility from a root license, staged totals, a prior plan, or a verifier that did not emit `PASS`.

Wave 6 runs in this order:

1. Synthesize license/provenance facts without changing their decision status.
2. Present each unresolved scope to an explicit owner decision gate; record `ELIGIBLE`, `EXCLUDED`, or `BLOCKED` with evidence, never invent a license or permission.
3. Construct and independently verify immutable L1, L2, and L3 ancestor prerequisites.
4. Compute global unique capacity and reserve L4 minima **before** allocating residual L1–L3.
5. Admit L4 only after independent verification, owner signature, atomic publication, and rollback proof.

No benchmark, product fan-out, staged-tree promotion, or `benchmark_authorized=true` is allowed before step 5.

## 2. Freeze one evidence packet

Create a fresh run only after checking the kill switch. A changed HEAD, inventory, source revision, requirements, policy, or verifier starts a new run; never repair an old run in place.

```bash
cd /root/know-your-context
if test -e /root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all; then
  printf 'PAUSED_BY_OPERATOR\n' >&2; exit 75
fi
RUN_ID="20261123-w6-$(date -u +%Y%m%dT%H%M%SZ)"
RUN_DIR="/root/.hermes/cache/loop-engineering-v2/runs/${RUN_ID}"
mkdir -p "$RUN_DIR"/{license-synthesis,owner-gate,lineage,allocation,admission,logs}
git rev-parse HEAD | tee "$RUN_DIR/frozen-head"
sha256sum \
  bench/competitive/corpus/source-selection.json \
  .cache/competitive-acquisition/20261122-admission/inventory.json \
  bench/competitive/corpus/admitted-schema.json \
  > "$RUN_DIR/input-digests.sha256"
printf 'run_id=%s\nutc=%s\noperator=%s\n' "$RUN_ID" "$(date -u +%FT%TZ)" "${USER:-unknown}" \
  > "$RUN_DIR/manifest.txt"
```

Persist `STATE.md` and an append-only `run.log` with: `run_id`, state, frozen HEAD, input digests, stable item IDs, retry counts, last command/exit/artifact, blockers, kill-switch status, and one exact `next_action`. A child response is not evidence.

## 3. Gate A — license synthesis (facts, not invented decisions)

Synthesis is a normalized evidence ledger. For every selected source and every license boundary, capture the pinned revision, exact path, committed license/NOTICE text hash, detected identifier, file inclusion scope, third-party/vendor/generated/cache/empty-file classification, and the command that produced the fact. Preserve raw output before normalization.

The synthesis must distinguish:

- `detected_license` — what the pinned files actually say;
- `policy_question` — whether the intended corpus use is permitted;
- `owner_decision` — absent until the owner records it;
- `eligibility` — derived only after the owner decision and independent recheck.

Required boundary review includes nested grammar/vendor material in CodeGraph, `plugins/headroom-oauth2`, selected-file and third-party scope in `pm-skills`, `skills`, and `superpowers`, and the separate BSL 1.1 boundaries in RTK `engine/` and `proxy/`. Root Apache/MIT text is not blanket approval for a subtree.

Each item writes only an evidence artifact, for example:

```json
{
  "schema": "license-synthesis.v1",
  "item_id": "source-or-subtree-stable-id",
  "source_revision": "commit-or-archive-digest",
  "paths": [{"path": "...", "license_text_sha256": "...", "detected": "..."}],
  "raw_evidence": ["..."],
  "policy_question": "...",
  "owner_decision": null,
  "eligibility": "REVIEW_REQUIRED",
  "fresh_recheck_command": "..."
}
```

A missing license text, ambiguous boundary, malformed pin, or conflicting evidence stays `REVIEW_REQUIRED`; it is not converted to `ELIGIBLE` by editing a summary field.

Exact baseline evidence commands:

```bash
cd /root/know-your-context
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > "$RUN_DIR/license-synthesis/canonical-validate-1.json" 2> "$RUN_DIR/license-synthesis/canonical-validate-1.err"
printf '%s\n' "$?" > "$RUN_DIR/license-synthesis/canonical-validate-1.exit"
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > "$RUN_DIR/license-synthesis/canonical-validate-2.json" 2> "$RUN_DIR/license-synthesis/canonical-validate-2.err"
printf '%s\n' "$?" > "$RUN_DIR/license-synthesis/canonical-validate-2.exit"
sha256sum "$RUN_DIR"/license-synthesis/canonical-validate-{1,2}.json
.venv/bin/pytest tests/competitive/test_provenance_license_closure.py \
  tests/competitive/test_external_acquisition_contract.py -q \
  > "$RUN_DIR/license-synthesis/tests.stdout" 2> "$RUN_DIR/license-synthesis/tests.stderr"
printf '%s\n' "$?" > "$RUN_DIR/license-synthesis/tests.exit"
```

Require byte-identical validator reports, exit `0`, and machine-readable `PASS` for every source. If any source remains unresolved, set `next_action=owner-gate:<item-id>` and do not begin lineage or allocation.

## 4. Gate B — explicit owner decision (no invention)

The owner must decide each stable item from the synthesis packet, not from an assistant assertion. The decision artifact is append-only and must contain:

```yaml
item_id: <stable id>
owner: <human/operator identity>
reviewer: <independent reviewer or null>
input_digests: [<synthesis/artifact digests>]
decision: ELIGIBLE | EXCLUDED | BLOCKED
allowed_paths: [<exact paths>]
excluded_paths: [{path: <path>, reason: <reason>}]
policy_basis: <named policy or owner rationale>
signature: <actual configured signing mechanism and signature>
utc: <timestamp>
recheck_command: <exact argv>
```

`ELIGIBLE` requires path-level scope and a positive policy basis. `EXCLUDED` requires exact paths and reason; its capacity impact must be recomputed. `BLOCKED` is mandatory when the owner cannot establish permission, provenance, or scope. A blank signature, invented owner, guessed license, or prose-only approval is invalid. The agent may prepare questions and facts, but may not choose on the owner’s behalf.

After decisions, rerun the license tests and validator twice, preserving exits and hashes:

```bash
cd /root/know-your-context
.venv/bin/pytest tests/competitive/test_provenance_license_closure.py \
  tests/competitive/test_external_acquisition_contract.py -q
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > "$RUN_DIR/owner-gate/verify-1.json"
printf '%s\n' "$?" > "$RUN_DIR/owner-gate/verify-1.exit"
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > "$RUN_DIR/owner-gate/verify-2.json"
printf '%s\n' "$?" > "$RUN_DIR/owner-gate/verify-2.exit"
sha256sum "$RUN_DIR"/owner-gate/verify-{1,2}.json
```

Any unresolved item, status/exit mismatch, or non-identical report leaves the run `BLOCKED`; dispatch only that owner item. Do not consume it in an ancestor or allocation candidate.

## 5. Gate C — ancestor construction prerequisites

Only after every selected row is explicitly `ELIGIBLE` (and exclusions are capacity-accounted) may L1–L3 candidates be constructed. Each immutable candidate must include requested minima, exact observed totals (`exact: false` when whole-file overshoot occurs), per-file SHA-256, source revision/path, license-decision digest, empty/generated/padding exclusions, global uniqueness membership, corpus/manifest digest, and owner/reviewer evidence.

Prerequisites are all mandatory:

- valid source/tree identity and pinned revisions;
- accepted license decisions for every selected file;
- no empty, generated, cache, secret, vendored-prohibited, padded, truncated, or duplicate content;
- L1, L2, and L3 manifests are separate and immutable;
- each level records ancestor exclusions and the previous accepted manifest digest;
- independent verifier emits `PASS` and exits `0` for every level;
- no staged or proposal manifest is treated as admitted.

Exact focused evidence command:

```bash
cd /root/know-your-context
.venv/bin/pytest tests/competitive/test_verify_acquisition.py \
  tests/competitive/test_l4_admission_closure.py -q \
  > "$RUN_DIR/lineage/tests.stdout" 2> "$RUN_DIR/lineage/tests.stderr"
printf '%s\n' "$?" > "$RUN_DIR/lineage/tests.exit"
sha256sum "$RUN_DIR"/lineage/L{1,2,3}/manifest.json \
  > "$RUN_DIR/lineage/ancestor-manifest-digests.sha256"
```

The owner must record the repository’s actual materializer/verifier command after checking `--help`; do not invent an `--l4-first` or admission option. A missing, mutable, unsigned, duplicate, or unverifiable ancestor is `BLOCKED`, and the next action is `lineage-closure:<level>`.

## 6. Gate D — L4-first global allocation

Freeze one eligible source pool. Reserve L4’s exact file/LOC/byte minima first, excluding every L1–L3 ancestor hash. Allocate residual L1–L3 only from the remaining globally unique content. Record every selected and rejected hash, overlap/duplicate exclusion, source and license digest, exact totals, and residual deficits. Never pad, truncate, synthesize, reuse, lower a requirement, or use append order as a tie-breaker.

First inspect the available command; the current executable historically exposes validation and a legacy allocator, not necessarily L4-first allocation:

```bash
cd /root/know-your-context
.venv/bin/python -m bench.competitive.corpus.allocate_admitted --help \
  > "$RUN_DIR/allocation/allocator-help.stdout" 2> "$RUN_DIR/allocation/allocator-help.stderr"
printf '%s\n' "$?" > "$RUN_DIR/allocation/allocator-help.exit"
```

If `--help` does not prove L4 reservation before lower-level selection, record `unsupported-l4-first-command`, do not invoke the legacy allocator, and set `next_action=owner-gate:l4-first-allocator`. A new allocator command requires owner review, a frozen implementation digest, help output, and a verifier test before use.

A shortfall is a valid result, not permission to weaken the minima. Record `INSUFFICIENT_UNIQUE_CAPACITY` with exact per-level file/LOC/byte deficits and retain L4 as unauthorized. Recompute after real pinned source acquisition only; do not retry identical inputs.

## 7. Admission and rollback gate

L4 may become `ADMITTED` only when the same frozen run has: clean eligible license ledger; accepted L1–L3 ancestor digests; L4-first allocation exit `0` with no overlap/shortfall; independent anti-padding/security review; owner signature over final manifest and corpus digests; atomic publication; and injected-failure rollback proving the prior generation remains byte-identical.

```bash
cd /root/know-your-context
if test -e /root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all; then exit 75; fi
.venv/bin/python -m bench.competitive.corpus.verify_acquisition \
  "$RUN_DIR/admission/L4" > "$RUN_DIR/admission/verifier.json"
printf '%s\n' "$?" > "$RUN_DIR/admission/verifier.exit"
sha256sum "$RUN_DIR/admission/verifier.json"
```

Require `status=ADMITTED` **and** exit `0`, plus independently matching owner and rollback evidence. Any mismatch leaves `STAGED_NOT_ADMITTED / BELUM_TERUKUR`.

## 8. Failure handling, fallback, and no-idle transitions

**Provider failure:** preserve completed sibling artifacts and request/error IDs; mark only the missing semantic scope `PROVIDER_FAILED`; do not claim completion or silently substitute an unapproved model. Retry the missing scope at most twice, with a shorter brief or approved fallback. If provider capacity remains unavailable, perform the direct mechanical fallback below and leave only judgment-dependent items for the owner.

**Direct mechanical fallback:** the coordinator may locally run read-only inventory validation, `--help`, SHA-256, JSON/schema checks, pytest, diff/scope inspection, line counts, and artifact reconciliation using `.venv/bin/python`/`.venv/bin/pytest`. It may not invent license decisions, signatures, source permissions, ancestor admission, or benchmark results. Each fallback command gets stdout, stderr, exit, timestamp, and digest in `run.log`.

**Retry budget:** three attempts per item total. A retry must add a new fact or changed evidence context; identical normalized failures trip the circuit breaker and set `BLOCKED`. Provider transport retries are not semantic attempts. At exhaustion, record the exact unblock command and owner decision required.

**Kill switch:** before every dispatch, mutation, allocation, publication, and measurement:

```bash
test ! -e /root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all || {
  printf 'PAUSED_BY_OPERATOR: loop-pause-all\n' >&2; exit 75;
}
```

If present, stop immediately, preserve evidence, append `PAUSED_BY_OPERATOR`, and set `next_action=resume-after-open-and-revalidate`. Never delete the switch or clean up evidence.

After every result: collect artifacts → verify scope/command/exit/digests/owner → update `STATE.md` and `run.log` → check kill switch → dispatch exactly one next action: unresolved owner item, ancestor closure, L4-first capacity, independent admission verifier, or explicit `BLOCKED_WITH_EXACT_UNBLOCK_COMMAND`. `WAITING` and idle are invalid states.

## Definition of done

Wave 6 is complete only when either (a) all license items have owner-bound decisions, fresh repeatable `PASS/0` evidence, and the next ancestor action is queued, or (b) all gates pass and L4 is admitted with owner signature, immutable lineage, L4-first proof, atomic publication, and rollback evidence, with independent benchmark dispatch queued. Until then the honest status is `BLOCKED / STAGED_NOT_ADMITTED / BELUM_TERUKUR`.
