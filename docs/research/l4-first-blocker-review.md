# L4-first blocker review

**Decision:** `BLOCKED`  
**Benchmark sentinel:** `BELUM TERUKUR`  
**Wave runner:** disabled; no benchmark workload may start.

This review records independent contract blockers for the allocation wave. The
contract tests exercise each failure class separately and assert that a blocked
allocation does not become benchmark input.

| Blocker | Actual evidence | Required resolution |
|---|---|---|
| Missing requirements | The frozen `canonical-inventory.json` lacks `requirements.L4`; both actual planning reports record `requirements missing for L4`. Proposal level requirements are also null, but are not the execution input. | Publish a reviewed inventory with exact non-null requirements and explicit `lower_bound`/`exact` semantics; rerun the allocator verifier. |
| Missing provenance | The proposal is not an admitted per-file manifest: source/tree pins and per-file provenance have not been independently accepted for this allocation. | Reverify every source commit/tree and produce per-file hashes, source identity, license/security decision, and an immutable allocation ledger. |
| Missing ancestors | Accepted immutable L1, L2, and L3 manifests are absent; the staged L4 artifact cannot establish lineage by itself. | Admit and digest-link immutable L1–L3 ancestor manifests, or record an explicit owner-approved blocked decision; rerun the lineage verifier. |
| Insufficient unique capacity | The observed inventory has **6,484 unique hashes**, while the L1–L4 minima require **11,237 files**. The prior sequential remainder is **384 files**, leaving an L4 deficit of **4,753 files**, **2,058,897 LOC**, and **74,055,574 bytes**. | Acquire and pin additional real sources, then recompute the global L4-first allocation with duplicate exclusion; do not reuse, pad, truncate, or synthesize files. |

## Contract outcome

Each blocker independently fails closed. The sentinel remains `BELUM TERUKUR`,
`benchmark_authorized` remains false, and `wave_runner` remains disabled. A
passing control fixture in another test is temporary verifier control only; it
is not benchmark data and does not clear this review.

```yaml
state: BLOCKED
blocker: l4-first-allocation-evidence-incomplete
normalized_failure: missing-requirements-provenance-ancestors-or-unique-capacity
recovery_action: recover:l4-first-blockers
owner: allocation operator
next_action: recover:l4-first-blockers
verifier: .venv/bin/pytest tests/competitive/test_l4_first_blocker_contract.py -q
```

The current machine-readable state still says `READY_FOR_DISPATCH` /
`L4_FIRST_ALLOCATION`; that authorizes planning only, not admission. Canonical
recovery has already passed seven source pins, so the runbook's earlier invalid-pin
and empty-file-rejection narrative is historical, not the current blocker. The
execution report excludes 20 empty files with provenance. Its 6,484-file capacity
is an **unfiltered upper bound**, not eligibility/license-approved capacity. The
4,753-file shortfall is global; the historical sequential LOC/byte deficits above
are not a fresh L4-first residual calculation (none was possible without L4 minima).

The canonical source records each lack `url`, `license`, `rationale`, and
`eligibility_policy` (28 missing provenance fields); owner approval, independent
review, and atomic publication/rollback evidence are also absent. Actual evidence:
`.cache/competitive-acquisition/20261123-l4-first/pass-{1,2}.json` contains identical
BLOCKED reports, `publication: REFUSED`, and equal before/after SENTINEL hashes.

## Exact next action

`recover:l4-first-blockers`: create the reviewed, pinned inventory and immutable
ancestor/lineage evidence, acquire enough additional unique content to satisfy
the global minima, then run the allocator verifier. Until that produces a
complete admitted manifest and independent PASS with exit 0, do not dispatch
`wave_runner` and do not run benchmarks.

After reviewed inputs exist, preserve new outputs (do not overwrite pass-1/2):

```bash
.venv/bin/python .cache/competitive-acquisition/20261123-l4-first/plan_and_verify.py
.venv/bin/pytest tests/competitive/test_l4_first_blocker_contract.py -q
```

The diagnostic currently hardcodes missing L4 requirements and `BLOCKED`; it must
be reviewed/updated by its owner when inputs change, not treated as a general
admission verifier. No production source was changed by this review. The source
provenance probes check required source identity/path/commit; the four additional
review fields are recorded from actual reports, not claimed to be enforced by the
native planner. Likewise the runner tests prove rejection of explicitly
non-admitted input, not independent lineage validation inside `WaveRunner`.

## Verification

Focused plus neighboring closure/runner tests: **18 passed**, exit 0. Ruff: PASS.
Pyright on the new test file: **0 errors, 0 warnings**, exit 0. Full suite and
benchmarks were not run in this independent scoped review.
