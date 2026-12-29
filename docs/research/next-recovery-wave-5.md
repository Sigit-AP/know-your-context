# Next no-idle recovery wave 5 — license scope → lineage → capacity → L4 admission

**Run state:** `RECOVERY_W5` / `LICENSE_SCOPE_DECISIONS`
**Decision:** report-only orchestration plan. This document authorizes no source, corpus, benchmark, inventory, or manifest mutation by itself.
**Repository:** `/root/know-your-context`
**Interpreter:** `.venv/bin/python`, `.venv/bin/pytest`
**Kill switch:** `/root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all`
**Owner:** admission operator; every decision requires attributable evidence and independent re-verification.

## Objective and ordering

Wave 5 closes the current `STAGED_NOT_ADMITTED / BELUM TERUKUR` state without idle gaps. The order is strict:

1. Decide license scope for every selected source/file or explicitly exclude it.
2. Prepare and independently verify immutable L1, L2, and L3 ancestor manifests.
3. Reallocate globally unique capacity **L4-first**, reserving L4 before residual L1–L3.
4. Admit L4 only after every closure gate, owner evidence, atomic publication, and rollback proof passes.

No benchmark, product fan-out, staged-tree promotion, or `benchmark_authorized=true` change is allowed before step 4. Numeric sufficiency, a verifier `PASS`, a populated staging tree, or a child/owner assertion is not admission evidence.

The current evidence says all seven canonical sources are `REVIEW_REQUIRED` for unresolved license scope; L1–L3 accepted ancestors are absent; the staged L4 candidate is unauthorized; and the historical pool is short of the combined no-reuse minima. This wave must resolve those facts, not reinterpret them.

## Frozen run packet and owner evidence

Create one immutable run ID after checking the kill switch and clean identity. Do not reuse a run after HEAD, inventory, source revision, requirements, policy, or verifier changes.

```bash
cd /root/know-your-context
RUN_ID="20261123-w5-$(date -u +%Y%m%dT%H%M%SZ)"
RUN_DIR="/root/.hermes/cache/loop-engineering-v2/runs/${RUN_ID}"
test ! -e /root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all
mkdir -p "$RUN_DIR"/{license-scope,lineage,allocation,admission,logs}
git rev-parse HEAD | tee "$RUN_DIR/frozen-head"
sha256sum bench/competitive/corpus/canonical-inventory.json \
  bench/competitive/corpus/source-selection.json \
  docs/research/provenance-license-closure-wave.md \
  bench/competitive/corpus/admitted-schema.json \
  > "$RUN_DIR/input-digests.sha256"
printf 'run_id=%s\n' "$RUN_ID" | tee "$RUN_DIR/manifest.json"
printf 'operator=%s\nutc=%s\n' "${USER:-unknown}" "$(date -u +%FT%TZ)" > "$RUN_DIR/owner-evidence.txt"
```

The owner evidence packet must bind: operator identity, UTC timestamp, frozen HEAD, canonical inventory digest, source commit/tree digests, policy/verifier version, requirements/minima, every review decision, final manifest digest, corpus digest, and the exact approving signature mechanism. A prose approval without those bindings is invalid. Preserve raw reports before normalizing them.

`STATE.md` must always contain `run_id`, `state`, `frozen_head`, input digests, active owner scopes, pending stable IDs, retry counts, last verifier command/exit/artifact, blockers, kill-switch status, and one exact `next_action`. `run.log` is append-only and records each transition, command, exit code, artifact, and owner.

## Gate 0 — pause, freeze, and canonical identity

Before every dispatch, mutation, publication, or measurement:

```bash
cd /root/know-your-context
if test -e /root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all; then
  printf 'PAUSED_BY_OPERATOR: loop-pause-all present\n' >&2; exit 75
fi
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > "$RUN_DIR/logs/canonical-validate.json" 2> "$RUN_DIR/logs/canonical-validate.err"
printf '%s\n' "$?" > "$RUN_DIR/logs/canonical-validate.exit"
```

The validator must be run twice against the same frozen input and produce byte-identical reports, with exit `0` and top-level `PASS` for all sources. If any source identity is not `PASS`, stop capacity work and dispatch only the targeted inventory/pin correction. Do not silently repair pins or use a partial inventory.

## Branch A — license scope decisions

The license owner creates one stable closure item per source and, where licenses differ, per subtree. Scope is based on committed regular files at the pinned revision, not on a root `LICENSE` alone. The decision must cover redistribution/use policy, selected paths, exclusions, vendored/generated/cache/build/empty files, NOTICE obligations, third-party boundaries, reviewer, UTC timestamp, and evidence paths.

Required targeted reviews include:

| Stable item | Required decision |
|---|---|
| `graphify` | Map Apache-2.0 vs MIT files and NOTICE obligations per selected path. |
| `codegraph` | Resolve each nested grammar license; do not inherit root MIT across grammar/vendor boundaries. |
| `headroom` | Resolve `plugins/headroom-oauth2` and NOTICE scope separately. |
| `pm-skills`, `skills`, `superpowers` | Confirm selected-file scope, third-party material, and exclusions; root MIT is not blanket approval. |
| `rtk` | Keep root Apache-2.0 separate from `engine/` and `proxy/` BSL 1.1; record whether the intended corpus use is permitted or exclude those subtrees. |

Each item must produce `<RUN_DIR>/license-scope/<item-id>.json` with `old_decision=REVIEW_REQUIRED`, exact paths, license identifiers/text hashes, inclusion/exclusion rule, decision (`ELIGIBLE` or `EXCLUDED`), reviewer, owner evidence, and a fresh recheck command. Never change `REVIEW_REQUIRED` to `ELIGIBLE` by editing only a summary field.

Recheck each closed item from the pinned checkout and write the normalized T2 ledger:

```bash
cd /root/know-your-context
.venv/bin/python -m pytest tests/competitive/test_provenance_license_closure.py \
  tests/competitive/test_external_acquisition_contract.py -q \
  > "$RUN_DIR/license-scope/tests.stdout" 2> "$RUN_DIR/license-scope/tests.stderr"
printf '%s\n' "$?" > "$RUN_DIR/license-scope/tests.exit"
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > "$RUN_DIR/license-scope/t2-rerun-1.json"
printf '%s\n' "$?" > "$RUN_DIR/license-scope/t2-rerun-1.exit"
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > "$RUN_DIR/license-scope/t2-rerun-2.json"
printf '%s\n' "$?" > "$RUN_DIR/license-scope/t2-rerun-2.exit"
sha256sum "$RUN_DIR"/license-scope/t2-rerun-*.json > "$RUN_DIR/license-scope/t2-digests"
```

Both commands above are fresh verifier invocations; preserve both raw outputs and exits and require byte-identical reports. If any source/file remains `REVIEW_REQUIRED`, `UNKNOWN`, `MISSING`, or has conflicting evidence, take **Branch B** below immediately. No ancestor preparation or allocation may consume that item.

## Branch B — any `REVIEW_REQUIRED` remains

Set `STATE.md` to `TARGETED_LICENSE_CLOSURE`; dispatch only the unresolved stable items in parallel, with disjoint artifact paths. Do not rerun successful siblings and do not start lineage or L4 allocation. For each item:

```text
next_action=dispatch license-closure:<stable-item-id>
retry_budget=3 attempts total (initial + 2 retries)
verifier=<fresh pinned-checkout license-scope command>
blocker=REVIEW_REQUIRED with evidence path
```

A retry must add a new fact: a committed license/NOTICE path, path-level mapping, independent legal/policy review, corrected metadata, or a documented exclusion. Two identical normalized failures pause the item for an owner decision; exhaustion sets it `BLOCKED`. If an item cannot be shown eligible under the project redistribution policy, record it `EXCLUDED` with hashes and continue only if the remaining pool can satisfy all exact minima. If capacity then fails, proceed to Branch C's shortfall outcome, never lower requirements or reuse content.

After every closure completion: collect artifacts, verify owner/path/digest/exit, rerun T2 twice, update `STATE.md` and `run.log`, then dispatch the next unresolved item. The wave never ends in `waiting`.

## Gate 1 — ancestor lineage preparation

Only when the normalized T2 ledger has no unresolved review and all selected rows are `ELIGIBLE` may lineage work begin. Prepare L1, L2, and L3 as immutable candidate manifests containing declared minima, exact observed totals, per-file SHA-256, source ID/revision/path, license decision digest, global uniqueness membership, corpus/manifest digest, and owner/reviewer evidence.

Use a separate scope per level and do not call candidates admitted. For each candidate, independently verify:

```bash
cd /root/know-your-context
.venv/bin/python -m pytest tests/competitive/test_verify_acquisition.py \
  tests/competitive/test_l4_admission_closure.py -q \
  > "$RUN_DIR/lineage/tests.stdout" 2> "$RUN_DIR/lineage/tests.stderr"
printf '%s\n' "$?" > "$RUN_DIR/lineage/tests.exit"
sha256sum "$RUN_DIR"/lineage/L{1,2,3}/manifest.json \
  > "$RUN_DIR/lineage/ancestor-manifest-digests.sha256"
```

The exact lineage verifier must be the repository's pinned allocator/materializer command selected by the owner after inspecting its `--help`; record that command verbatim in `run.log`. It must exit `0` and emit a machine-readable `PASS` for each ancestor. A missing, mutable, staged-only, unsigned, duplicate, or unverifiable manifest is not an ancestor. L4 must later reference the three accepted manifest digests exactly; `null`, a path, or a research-note reference is insufficient.

## Gate 2 — global capacity reallocation (L4 first)

With eligible license scope and independently accepted L1–L3 ancestors, compute global capacity from one frozen source pool. Reserve L4's exact minima first, then allocate residual L1–L3 while excluding every reserved and ancestor hash. Record selected/rejected hashes, duplicate/overlap exclusions, source/license digests, exact totals, and residual deficits. Never use padding, truncation, generated files, duplicate content, mutable append order, or requirement reduction.

```bash
cd /root/know-your-context
if test -e /root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all; then exit 75; fi
.venv/bin/python -m bench.competitive.corpus.allocate_admitted --help \
  > "$RUN_DIR/allocation/allocator-help.stdout" 2> "$RUN_DIR/allocation/allocator-help.stderr"
printf '%s\n' "$?" > "$RUN_DIR/allocation/allocator-help.exit"
```

The current executable exposes only `--validate inventory` and the legacy
`inventory destination` allocator; it does **not** expose an L4-first option.
Therefore the exact safe action in this repository state is to record
`unsupported-l4-first-command` and stop allocation—never invoke the legacy
allocator, because it can select L1–L3 before an L4 reservation. An owner may
implement or provide the separately reviewed L4-first allocator, but that is a
new, frozen command and must be recorded verbatim with its `--help` output
before use. The verifier must prove L4 reservation before lower-level
selection. If any minimum is short, record `INSUFFICIENT_UNIQUE_CAPACITY` with
exact file/LOC/byte deficits, retain all raw evidence, keep L4 unauthorized,
and dispatch the smallest source-closure/capacity recovery item. Do not retry
an identical allocation.

## Gate 3 — L4 admission only after all gates

L4 may enter `ADMITTED` only when all conditions below are true in the same frozen run:

- T2 license/provenance ledger: exit `0`, repeatable, every selected row `ELIGIBLE`, all exclusions explicit.
- Accepted immutable L1/L2/L3 manifests: all independently verified, digest-bound, globally no-reuse proven.
- L4 reservation/allocation: exit `0`, exact totals and hashes verified, no shortfall or overlap.
- Independent anti-padding/security review: real files only; no generated, vendored, cache, secret, empty, or prohibited content.
- Owner admission evidence: reviewer and operator identities, timestamps, policy decision, final manifest digest and corpus digest, and real signature over both digests.
- Atomic publication: new generation built in a temporary sibling, required files/directories fsynced, pointer/install switched atomically, prior generation retained.
- Rollback proof: injected publication failure restores the prior generation byte-for-byte (or leaves first publication absent), with exit-coded evidence.

Run the final verifier against the final unchanged candidate and preserve its exact exit:

```bash
cd /root/know-your-context
if test -e /root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all; then exit 75; fi
.venv/bin/python -m bench.competitive.corpus.verify_acquisition \
  "$RUN_DIR/admission/L4" > "$RUN_DIR/admission/verifier.json"
printf '%s\n' "$?" > "$RUN_DIR/admission/verifier.exit"
```

Only `status=ADMITTED` **and** exit `0`, plus an independently matching owner approval and rollback artifact, can authorize benchmark dispatch. Any status/exit mismatch is failure. `STAGED_NOT_ADMITTED`, `REVIEW_REQUIRED`, missing ancestors, missing signature, shortfall, or rollback failure leaves L4 `BELUM TERUKUR`.

## Retry, kill switch, and no-idle transition

Use three attempts per semantic item (initial + two retries). Preserve raw output before decrementing. Check the kill switch before each dispatch, mutation, publication, and measurement. If present, append `state=PAUSED_BY_OPERATOR`, `next_action=resume-after-open-and-revalidate`, and stop without cleanup. Also pause on HEAD/source drift, mixed windows, malformed digests, verifier disagreement, unresolved overlap, missing owner evidence, or unverifiable provider output.

After every result, the controller must execute:

```text
collect artifact → verify scope/command/exit/digests/owner
→ append run.log and update STATE.md
→ if kill switch: PAUSED_BY_OPERATOR
→ elif any REVIEW_REQUIRED: dispatch license-closure:<item>
→ elif ancestors missing/invalid: dispatch lineage-closure:<level>
→ elif capacity/allocation absent or short: dispatch l4-first-capacity:<run-id>
→ elif all admission gates pass: dispatch independent-L4-admission-verifier
→ elif admission passes: dispatch benchmark only from admitted generation
→ else: BLOCKED with exact unblock command and evidence path
```

The wave is complete only with a durable state, append-only log, frozen run packet, independent evidence, and one next action running/queued or an explicit kill-switch pause. “Benchmark later” and “waiting” are invalid states.

## Definition of done

Wave 5 closes only when either:

1. every unresolved license item has a targeted closure artifact and a fresh T2 result is `PASS/0`, after which lineage/capacity work is queued; or
2. all gates pass, L4 is atomically admitted with owner signature and rollback proof, and the independent benchmark dispatch is explicitly queued.

If any source remains `REVIEW_REQUIRED`, the mandatory result is Branch B targeted closure—not allocation, not admission, and not a benchmark claim.
