# L1–L3 allocator diagnosis after empty-file handling

**Date:** 2026-11-22 UTC  
**Repository:** `/root/know-your-context`  
**Observed project HEAD:** `4064f32e9e79abe3ca0e9195f4373511894faf60`  
**Scope:** read-only diagnosis and commands; no source, corpus, manifest, or benchmark changes.

## No-false-claim status

**L1–L3 are not admitted, not materialized, and not benchmark-ready.** The only
successful allocator run recorded in the existing log is contradicted by the
follow-up traceback and has no `admitted/manifest.json`; the destination still
contains only the preservation sentinel. Do not report a corpus, totals, or
benchmark result from that run.

The checks below are independent of the first empty-file failure and identify
additional blockers that remain after empty-file handling is changed. Some are
observed now; others are deterministic consequences of the current contracts.

## Findings

| Issue | Evidence | Effect on the next allocator run | Status |
|---|---|---|---|
| Empty tracked files | `graphify` has 3 empty tracked files: `tests/__init__.py`, `tools/__init__.py`, and `tools/skillgen/__init__.py`. `headroom` has 15, `rtk` 1, and `superpowers` 1. | `_pinned_files()` rejects the first empty file before candidate selection. Removing/repairing only the first one exposes the next empty file in source order; silently skipping it would violate the current whole-tree policy and change the pinned tree. | **Observed blocker** |
| Duplicate hashes | Current inventory contains 6,791 listed files but 6,484 unique hashes (307 duplicate occurrences; 49 duplicate-hash groups in the prior audit). The allocator's `used` set excludes a hash globally as levels are assigned. | Duplicates do not necessarily raise an immediate exception, but they reduce usable global capacity. A duplicate cannot be used again in L2/L3 or another level under the policy. | **Observed capacity blocker** |
| Source-tree mismatch | Recomputed tree hashes match only `graphify` and `pm-skills`. Mismatches: `codegraph` expected `ea01726c…171876`, actual `fe5f1c91…bbabe6`; `headroom` expected `08d0bfcb…f8f93`, actual `ca626a2…11686`; `rtk` expected `6dd36414…59cb`, actual `e9bc5cf7…9da084`; `skills` expected `ba52ef95…5d410`, actual `459b8bc8…74af11`; `superpowers` expected `263eec65…f156a`, actual `51ba2f36…f3e6b`. All seven checked-out HEADs match their pinned commits and all are clean. | Once empty files no longer stop the run, the allocator will fail closed at the first mismatching `tree_sha256` (source order: `codegraph`). Updating the inventory hash without proving why the tree changed would be an unverified source substitution. | **Observed blocker** |
| Insufficient global totals | The recorded global allocation assigns L1=100, L2=1,000, L3=5,000 files, leaving only 384 unique files for L4. L4 needs 5,137 files, 2,117,598 LOC, and 76,800,000 bytes; remainder is 384 files, 58,701 LOC, 2,744,426 bytes. The unique pool is only 6,484 while L1–L4 minima sum to 11,237. | An L1–L3-only allocator can meet its own lower bounds, but that consumes the pool needed by L4. A global admission must fail closed; independent L1–L3 admission would be an invalid capacity claim. | **Observed/proven capacity blocker** |
| Exact vs lower-bound contract | `allocate_admitted.py` intentionally emits `admission_mode: lower_bound` and accepts totals `>=` requirements. `levels.admission_check()` also treats corpus dimensions as minimums, while concurrency and query count are exact. By contrast, `corpus_builder.materialize_corpus()` defaults to `admission_mode="exact"` and rejects totals that differ from requirements. Whole-file candidates overshoot L1–L3 substantially: L1 `(100, 72,096, 11,867,202)`, L2 `(1,000, 1,128,056, 40,643,440)`, L3 `(5,000, 3,572,391, 233,315,763)` versus their minima. | Even after allocator success, passing those lower-bound selections into materialization with exact mode would fail. The next run must use an explicitly admitted lower-bound contract and record observed totals, or prove an exact whole-file subset; it must not relabel overshoot as exact. | **Observed contract blocker** |

## Commands and expected next-run results

Run from `/root/know-your-context`. These commands are diagnostic; they do not
repair sources or publish a corpus.

```bash
# Existing failed-run evidence
sed -n '1,140p' .cache/competitive-acquisition/20261122-admission/run.log
# Expected: traceback at allocate_admitted.py:91 for
# graphify/tests/__init__.py, then no admitted/manifest.json and sentinel preserved.

# Re-run the current allocator without changing inputs
.venv/bin/python bench/competitive/corpus/allocate_admitted.py \
  .cache/competitive-acquisition/20261122-admission/inventory.json \
  .cache/competitive-acquisition/20261122-admission/admitted
# Expected now: first empty-file failure (currently graphify/tests/__init__.py).
# If all empty files are handled in the source policy, expected next failure is
# "tree hash mismatch for codegraph" (then the other five mismatched trees).

# Verify pins, cleanliness, and recorded tree hashes independently
.venv/bin/python - <<'PY'
# Enumerate each pinned git tree, hash every non-generated tracked file using
# the allocator's path/NUL/per-file-sha256 algorithm, and compare tree_sha256.
# Expected current result: HEAD matches and status is clean for all seven;
# tree hash matches graphify and pm-skills only; five sources mismatch.
PY

# Reproduce the recorded global capacity arithmetic
.venv/bin/python - <<'PY'
# Recompute globally unique SHA-256 content hashes and sequentially consume
# whole files for L1, L2, L3, then report the unused remainder for L4.
# Expected: unique pool 6,484; L1/L2/L3 consume 6,100; L4 remainder 384,
# below its 5,137-file minimum. No materialization or benchmark follows.
PY

# Verify the contract distinction before any materialization attempt
.venv/bin/pytest -q \
  tests/competitive/test_corpus_builder.py \
  tests/competitive/test_levels.py \
  tests/competitive/test_materialize_levels.py
# Expected: unit-level lower_bound behavior can pass, but this does not admit
# the real sources. A real materialization in exact mode is expected to reject
# whole-file overshoot; lower_bound must be explicit and must record actual totals.
```

The two `python - <<'PY'` blocks above are command records for the next run,
not claims that a new repair or admission was performed in this diagnostic.
The already executed independent recomputation produced the source-specific
hash results in the table above.

## Required closure before any truthful admission claim

1. Resolve every empty tracked file under an explicit source policy; do not
   skip, pad, rewrite, or fabricate bytes while retaining the old tree pin.
2. Re-materialize or re-verify every source from its pinned commit and update
   provenance only when the resulting tree is intentionally re-pinned and
   independently reviewed. A clean Git status and matching `HEAD` are not
   sufficient; the recorded tree hash must match.
3. Recompute global duplicate exclusion and all level totals from the accepted
   bytes. Do not infer unique capacity from listed-file totals.
4. Decide the contract explicitly: `lower_bound` records requested minimums
   **and** observed totals with `exact: false`; `exact` requires exact observed
   totals. Whole-file overshoot is not exact sizing.
5. Allocate L1–L4 together if global no-reuse remains the policy. With the
   currently observed pool, L1–L3 plus L4 cannot be admitted; keep the status
   `BELUM TERUKUR`/admission-pending rather than filling the gap with duplicate
   repositories, truncation, generated padding, or synthetic files.
6. Publish atomically only after per-file hashes, source revisions, duplicate
   audit, and independent manifest verification succeed. Then—and only then—run
   product preflight and benchmarks on the identical accepted corpus.
