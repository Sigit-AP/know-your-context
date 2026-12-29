# Exact whole-file corpus admission audit

**Date:** 2026-11-22  
**Repository:** `/root/know-your-context` at `4064f32e9e79abe3ca0e9195f4373511894faf60`  
**Scope:** L1–L4 source selection only; no corpus was generated or materialized.

## Verdict

Under the pinned seven-source inventory and the global provenance rule (a file
content hash may be assigned at most once across levels), the deterministic
whole-file candidates can meet the **minimum** corpus dimensions for L1, L2,
and L3. L4 cannot meet its minimums after the earlier levels are assigned.
No level's deterministic candidate has the contract's exact `(file_count, LOC,
bytes)` tuple: whole-file boundaries overshoot the LOC and byte minima for
L1–L3, while L4 is short. Therefore no L1–L4 level is ready for materialization
under the current builder's exact-total requirements.

This is not a pool-total claim: the figures below were recomputed from the
actual files at the pinned commits, with file hashes removed globally as each
level was selected.

## Rules and measurement

- Sources and pins come from `bench/competitive/corpus/source-selection.json`.
- Every declared Git source was present and its checked-out `HEAD` matched the
  manifest pin.
- Candidate files were enumerated with `git ls-files`, sorted by
  `(source_id, relative_path)`, and read from disk.
- LOC is the repository selection manifest's exact newline-byte count
  (`data.count(b"\\n")`); bytes are exact byte lengths.
- Selection is whole-file only. No truncation, rewriting, concatenation,
  generated padding, duplication, or row multiplication was used.
- A SHA-256 content hash was excluded once assigned to an earlier level.

The raw inventory contains **6,791 listed files** but only **6,484 unique
content hashes** (307 cross-source/content duplicates). The contract minimum
file counts for L1–L4 sum to **11,237**, already exceeding the globally unique
pool before LOC/byte constraints are considered.

## Deterministic sequential candidates

The candidate order follows the selection proposal: L1 uses `graphify`; L2
uses `codegraph`; L3 uses `codegraph, graphify, headroom, pm-skills, rtk,
skills, superpowers`; L4 uses `codegraph, headroom, graphify, pm-skills, rtk,
skills, superpowers`. L1 and L2 take their declared file counts. L3 takes
whole files until all three minima are met. L4 receives the remaining globally
unused files in order.

| Level | Required minimum `(files, LOC, bytes)` | Deterministic candidate `(files, LOC, bytes)` | Status | Difference from minimum |
|---|---:|---:|---|---:|
| L1 | `(100, 5,843, 400,000)` | `(100, 72,096, 11,867,202)` | Meets minima | `(0, +66,253, +11,467,202)` |
| L2 | `(1,000, 58,295, 4,000,000)` | `(1,000, 1,128,056, 40,643,440)` | Meets minima | `(0, +1,069,761, +36,643,440)` |
| L3 | `(5,000, 294,082, 20,000,000)` | `(5,000, 3,572,391, 233,315,763)` | Meets minima | `(0, +3,278,309, +213,315,763)` |
| L4 | `(5,137, 2,117,598, 76,800,000)` | `(384, 58,701, 2,744,426)` | **Fails** | `(-4,753, -2,058,897, -74,055,574)` |

The L4 row is the result of the same global no-reuse rule, not an attempt to
pad it. After L1–L3's 6,100 files are assigned, only 384 globally unused
files remain in the seven-source inventory; they cannot satisfy L4's 5,137-file
minimum.

## Exact totals versus lower bounds

There are two different contracts in the current implementation:

1. `bench/competitive/levels.py` and `admission_check()` treat corpus
   `file_count`, `loc`, and `bytes` as **lower bounds**. An observed value may
   be greater than the contract value. Concurrency and query count are exact;
   the corpus dimensions are not.
2. `bench/competitive/corpus_builder.py::materialize_corpus()` treats the
   supplied `requirements` as **exact totals** and rejects any candidate whose
   totals differ (`requirements not met`).

Consequently, L1–L3 pass the admission minima but fail exact materialization if
the requirements are the listed contract tuple: each whole-file candidate
overshoots substantially, and the builder cannot trim those excess bytes/LOC
without violating whole-file provenance. L4 fails both the minima and exact
totals because the globally remaining candidate is short.

The source-selection manifest correctly records these levels as
`selected_not_materialized` with `exact_selected_totals: null`; that is not
admission evidence. A future admission record must either (a) define corpus
requirements as lower bounds and change the materializer/manifest contract to
record observed totals, or (b) provide a proven exact whole-file subset for
 each level. Under the current pinned inventory and global no-reuse rule, the
latter is impossible for L4 by file-count capacity alone.

## What this audit does not claim

- It does not claim that L1–L3 are materialized or admitted.
- It does not generate a corpus or alter source files.
- It does not infer feasibility from aggregate pool totals.
- It does not relax duplicate/provenance rules to make L4 fit.
