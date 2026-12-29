# Next no-idle recovery wave 7 — owner decision → bounded capacity → ancestors → L4-first

**Run state:** `RECOVERY_W7 / OWNER_DECISION_PACKET`
**Mode:** report-only until the owner records an explicit, digest-bound decision. This document authorizes no source use, copying, allocation, admission, publication, or benchmark by itself.
**Repository:** `/root/know-your-context`  
**Interpreter:** `.venv/bin/python`, `.venv/bin/pytest`  
**Kill switch:** `/root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all`  
**Retry budget:** three semantic attempts per item (initial + two retries); transport retries do not add evidence.  
**Current status:** `BLOCKED / REVIEW_REQUIRED / STAGED_NOT_ADMITTED / BELUM TERUKUR`.

## 1. Decision tree and strict order

Wave 7 turns the license synthesis into an attributable owner decision, then follows exactly one branch:

1. Freeze an evidence packet and present every unresolved source/subtree as a stable owner item.
2. **If any item is unresolved, rejected, unsigned, or not path-scoped:** keep the run `BLOCKED`; do not allocate or construct ancestors. Run only source-capacity discovery that is read-only and does not admit, copy, or consume the unresolved source.
3. **If the owner explicitly approves a path-scoped item:** run license-bounded allocation using only the approved paths and their pinned evidence. Excluded/unresolved paths remain outside the pool.
4. After approved allocation is independently verified, construct immutable L1, L2, and L3 ancestors.
5. Reserve and allocate L4 first from the remaining globally unique approved pool; allocate lower levels only from residual content.
6. Admit or benchmark nothing until the final evidence gates, owner signature, atomic publication, and rollback proof pass.

A root license, a synthesis label, a populated staging tree, a verifier `PASS`, or a prose approval never advances a row by implication.

## 2. Freeze the owner decision packet

Check the kill switch before creating the packet. A changed HEAD, source revision, inventory, policy, requirement, or verifier starts a new run; never repair a frozen run in place.

```bash
cd /root/know-your-context
if test -e /root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all; then
  printf 'PAUSED_BY_OPERATOR\n' >&2; exit 75
fi
RUN_ID="20261123-w7-$(date -u +%Y%m%dT%H%M%SZ)"
RUN_DIR="/root/.hermes/cache/loop-engineering-v2/runs/${RUN_ID}"
mkdir -p "$RUN_DIR"/{owner-decision,capacity,ancestors,allocation,admission,logs}
git rev-parse HEAD > "$RUN_DIR/frozen-head"
sha256sum \
  .cache/competitive-acquisition/20261122-admission/inventory.json \
  bench/competitive/corpus/source-selection.json \
  bench/competitive/corpus/admitted-schema.json \
  docs/research/license-review-synthesis.md \
  > "$RUN_DIR/input-digests.sha256"
printf 'run_id=%s\nutc=%s\noperator=%s\n' "$RUN_ID" "$(date -u +%FT%TZ)" "${USER:-unknown}" \
  > "$RUN_DIR/manifest.txt"
```

Persist `STATE.md` and append-only `run.log` with `run_id`, state, frozen HEAD, all input digests, stable item IDs, retry counts, last command/exit/artifact, blockers, owner decision status, kill-switch status, and exactly one `next_action`. Child or provider prose is not evidence.

Each decision item must contain:

```yaml
item_id: <stable source-or-subtree id>
source_revision: <commit/archive digest>
input_digests: [<license and inventory digests>]
exact_included_paths: [<regular files or subtrees>]
exact_excluded_paths: [{path: <path>, reason: <reason>}]
detected_license_text_sha256: [<hashes>]
policy_question: <specific use/redistribution question>
decision: APPROVED | EXCLUDED | UNRESOLVED
owner: <actual identity>
reviewer: <independent identity or null>
policy_basis: <named policy and rationale>
signature: <actual configured signing mechanism and signature>
utc: <timestamp>
recheck_command: <exact argv>
```

`APPROVED` is valid only when the exact paths, pinned revision, policy basis, owner, reviewer (where required), signature, and input digests are present. `EXCLUDED` must list the excluded paths and reason. `UNRESOLVED` includes missing, ambiguous, conflicting, or unsigned evidence and is a hard block. The agent may prepare facts and questions, never decide for the owner.

## 3. Gate A — repeatable evidence before branching

Run the canonical validator twice against the same frozen input and preserve raw output, stderr, exit, and hashes:

```bash
cd /root/know-your-context
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > "$RUN_DIR/owner-decision/validate-1.json" 2> "$RUN_DIR/owner-decision/validate-1.err"; printf '%s\n' "$?" > "$RUN_DIR/owner-decision/validate-1.exit"
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > "$RUN_DIR/owner-decision/validate-2.json" 2> "$RUN_DIR/owner-decision/validate-2.err"; printf '%s\n' "$?" > "$RUN_DIR/owner-decision/validate-2.exit"
sha256sum "$RUN_DIR"/owner-decision/validate-{1,2}.json > "$RUN_DIR/owner-decision/validate.sha256"
.venv/bin/pytest tests/competitive/test_provenance_license_closure.py \
  tests/competitive/test_external_acquisition_contract.py -q \
  > "$RUN_DIR/owner-decision/tests.stdout" 2> "$RUN_DIR/owner-decision/tests.stderr"; printf '%s\n' "$?" > "$RUN_DIR/owner-decision/tests.exit"
```

**Gate A passes only when:** both JSON reports are byte-identical; both exits are `0`; each report has machine-readable `PASS`; tests exit `0`; every selected source row has path-level evidence; and the packet is bound to the frozen digests. A JSON `FAIL` with exit `0`, malformed output, status/exit mismatch, or changed digest is a failure and blocks downstream work.

## 4. Branch B — unresolved owner decision: remain blocked, discover capacity only

If **any** item is `UNRESOLVED`, unsigned, not path-scoped, or has conflicting evidence:

- Set `STATE.md` to `BLOCKED_OWNER_DECISION`; retain `STAGED_NOT_ADMITTED / BELUM TERUKUR`.
- Do not copy, extract, ingest, allocate, construct ancestors, alter manifests, or benchmark that source.
- Do not invoke a legacy allocator that may consume unapproved material.
- Run source-capacity discovery only against independently eligible, already-approved sources or public metadata; discovery is not admission.
- Record candidate source ID/revision, license evidence, file counts, bytes, LOC, unique content hashes, empty/generated/cache/vendor exclusions, and exact shortfall. Do not download or stage a source whose permission is unresolved.

Capacity discovery must be read-only and produce two identical reports with exit `0` and `PASS`:

```bash
cd /root/know-your-context
# Use the reviewed repository capacity-discovery command after recording its --help output.
# If no command proves read-only behavior, record unsupported-capacity-discovery and stop.
.venv/bin/python -m bench.competitive.corpus.allocate_admitted --help \
  > "$RUN_DIR/capacity/discovery-help.stdout" 2> "$RUN_DIR/capacity/discovery-help.stderr"; printf '%s\n' "$?" > "$RUN_DIR/capacity/discovery-help.exit"
```

The capacity report must distinguish `eligible_capacity`, `unresolved_capacity`, `excluded_capacity`, and `unknown_capacity`; unknown/unresolved bytes or hashes cannot satisfy a minimum. It must calculate global unique capacity against the declared L1–L4 minima and report exact file/LOC/byte deficits. A shortfall is an evidence result, not permission to lower requirements, duplicate content, pad, truncate, or use generated files.

`next_action=owner-decision:<stable-item-id>` for unresolved items. If capacity is insufficient even after approved sources are counted, use `next_action=source-capacity-discovery:<missing-minimum>` and keep admission blocked. Do not retry identical inputs.

## 5. Branch C — explicitly approved: license-bounded allocation

Only approved paths from signed decision artifacts may enter the allocation pool. Recompute inventory and capacity from the pinned revisions; exclude every `EXCLUDED` and `UNRESOLVED` path. Preserve per-file source revision/path, license-decision digest, content SHA-256, bytes, LOC, rejection reason, and allocation generation.

Before allocation, independently verify:

- every selected row is `APPROVED` and digest-bound;
- no selected file is outside `exact_included_paths`;
- no empty, generated, cache, secret, prohibited vendor, symlink-policy violation, padding, or truncation is present;
- content hashes are globally deduplicated;
- requested minima and observed totals use explicit `exact` or `lower_bound` semantics;
- source revisions and license evidence recheck identically twice.

The allocator command must be selected by inspecting `--help`, recorded verbatim, and prove that its input is the approved-path ledger. If it cannot prove license-bounded selection, record `unsupported-license-bounded-allocator` and remain blocked; never use the legacy allocator as a substitute.

## 6. Gate C — ancestor construction (L1 → L2 → L3)

After Branch C passes, build separate immutable candidate manifests for L1, L2, and L3. A candidate is not admitted merely because it exists. Each manifest must include generation ID, level, parent manifest digests, approved source/revision/path, license-decision digest, per-file hash/bytes/LOC, global hash set, requested minima, observed totals, allocation/reservation IDs, corpus and manifest digests, exclusions, owner/reviewer evidence, and `status=CANDIDATE` until independently accepted.

For each level, require an independent verifier with `PASS` and exit `0`, byte-identical output on two runs, and no overlap with previously accepted global hashes:

```bash
cd /root/know-your-context
.venv/bin/pytest tests/competitive/test_verify_acquisition.py \
  tests/competitive/test_l4_admission_closure.py -q \
  > "$RUN_DIR/ancestors/tests.stdout" 2> "$RUN_DIR/ancestors/tests.stderr"; printf '%s\n' "$?" > "$RUN_DIR/ancestors/tests.exit"
sha256sum "$RUN_DIR"/ancestors/L{1,2,3}/manifest.json \
  > "$RUN_DIR/ancestors/manifest-digests.sha256"
```

An accepted ancestor requires a real materializer/verifier command, immutable generation, exact digest, approved lineage, anti-padding review, and atomic publication. L4 must later reference exactly one accepted digest for each of L1, L2, and L3. Missing, mutable, staged-only, unsigned, duplicate, or unverifiable ancestors keep the run blocked.

## 7. Gate D — L4-first global allocation

Freeze one approved source pool and reserve L4’s exact minima **before** selecting any L1–L3 residual. Exclude every accepted ancestor hash and every L4-reserved hash from all other levels. Record selected and rejected hashes, overlaps, license/source digests, reservation ID, exact totals, and residual deficits. Never select by append order, mutable directory order, or `tail -1`.

Inspect and record the allocator help first:

```bash
cd /root/know-your-context
.venv/bin/python -m bench.competitive.corpus.allocate_admitted --help \
  > "$RUN_DIR/allocation/allocator-help.stdout" 2> "$RUN_DIR/allocation/allocator-help.stderr"; printf '%s\n' "$?" > "$RUN_DIR/allocation/allocator-help.exit"
```

If help and a verifier test do not prove L4 reservation precedes lower-level selection, record `unsupported-l4-first-command`, do not invoke it, and set `next_action=l4-first-allocator-review`. A valid L4-first result requires exit `0`, machine-readable `PASS`, no overlap/shortfall, two byte-identical verifier reports, and license-bounded rows only. `INSUFFICIENT_UNIQUE_CAPACITY` is a valid terminal result and leaves all affected levels `BELUM TERUKUR`.

## 8. Final admission and rollback evidence

L4 can become `ADMITTED` only when the same frozen run has:

1. signed, path-scoped owner decisions and clean license recheck;
2. accepted immutable L1–L3 ancestor digests;
3. license-bounded L4-first allocation with no overlap or shortfall;
4. independent anti-padding/security/provenance review;
5. final manifest and corpus digests signed by the owner;
6. atomic publication into a new generation; and
7. injected-failure rollback proving the prior generation remains byte-identical (or first publication remains absent).

Run the unchanged final candidate twice through the repository’s actual verifier, preserving command and exit:

```bash
cd /root/know-your-context
if test -e /root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all; then exit 75; fi
.venv/bin/python -m bench.competitive.corpus.verify_acquisition \
  "$RUN_DIR/admission/L4" > "$RUN_DIR/admission/verifier-1.json"; printf '%s\n' "$?" > "$RUN_DIR/admission/verifier-1.exit"
.venv/bin/python -m bench.competitive.corpus.verify_acquisition \
  "$RUN_DIR/admission/L4" > "$RUN_DIR/admission/verifier-2.json"; printf '%s\n' "$?" > "$RUN_DIR/admission/verifier-2.exit"
sha256sum "$RUN_DIR"/admission/verifier-{1,2}.json > "$RUN_DIR/admission/verifier.sha256"
```

Admission requires `status=ADMITTED` **and** exit `0` for both, byte-identical reports, matching owner signature/digests, and rollback evidence. Any mismatch leaves `STAGED_NOT_ADMITTED / BELUM TERUKUR`; benchmark authorization remains false.

## 9. Provider failure, retry budget, and kill switch

**Provider failure is a routing event, not a task verdict.** Preserve completed sibling artifacts and provider request/error IDs. Mark only the missing semantic item `PROVIDER_FAILED`; do not replay an identical brief, claim the repository is impossible, or silently substitute an unapproved model. Retry the item at most twice, each retry adding a new fact or reducing the scope. If provider capacity remains unavailable, run the direct mechanical fallback locally and leave judgment-dependent decisions for the owner.

The coordinator may perform read-only hashing, schema checks, `--help`, inventory validation, exit/status comparison, pytest, diff/scope inspection, and artifact reconciliation with `.venv/bin/python`/`.venv/bin/pytest`. It may not invent licenses, approvals, signatures, provenance, ancestor admission, allocation, or benchmark results. Log stdout, stderr, exit, timestamp, and digest for every fallback command.

Three identical normalized failures trip the circuit breaker: set the item `BLOCKED`, preserve all evidence, and record the exact owner/unblock command. Transport retries do not reset the semantic budget.

Before **every** dispatch, mutation, source acquisition, allocation, publication, and measurement:

```bash
test ! -e /root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all || {
  printf 'PAUSED_BY_OPERATOR: loop-pause-all\n' >&2; exit 75;
}
```

If present, stop immediately, preserve artifacts, append `PAUSED_BY_OPERATOR` to `run.log`, set `next_action=resume-after-open-and-revalidate`, and never delete the switch or clean evidence.

After every result: collect artifacts → verify scope, command, exit, digests, and owner evidence → update `STATE.md`/`run.log` → check the kill switch → dispatch exactly one next action: unresolved owner item, read-only capacity discovery, license-bounded allocation, ancestor closure, L4-first allocator review, independent admission verifier, or `BLOCKED_WITH_EXACT_UNBLOCK_COMMAND`. `WAITING` and idle are invalid states.

## Definition of done

Wave 7 is complete only when either:

- unresolved decisions remain explicitly `BLOCKED`, with source-capacity discovery evidence and an exact owner/unblock action; or
- every selected path is explicitly approved, allocation is license-bounded, L1–L3 are independently accepted immutable ancestors, L4-first allocation passes, and final admission/atomic publication/rollback evidence is complete with benchmark dispatch queued.

Until the second condition is proven, the honest status remains `BLOCKED / STAGED_NOT_ADMITTED / BELUM TERUKUR`.
