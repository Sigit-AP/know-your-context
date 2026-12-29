# L1–L3 admission decision under `lower_bound`

**Date:** 2026-11-22 UTC  
**Repository HEAD observed:** `4064f32e9e79abe3ca0e9195f4373511894faf60`  
**Scope:** deterministic whole-file selection and admission decision for L1–L3. No corpus was generated, materialized, or benchmarked by this document.

## Decision

**Do not admit or materialize L1–L3 independently. Reserve one global allocation across L1–L4 first.**

Under `lower_bound`, the measured whole-file candidates for L1, L2, and L3 meet their respective minimum file/LOC/byte requirements. The same measured allocation assigns 6,100 files to L1–L3 and leaves only 384 globally unused files for L4. L4 requires at least 5,137 files. Therefore independent L1–L3 materialization would consume the pool needed by the L4 contract and leave L4 short by 4,753 files. Lower-bound semantics resolve the L1–L3 *overshoot* issue; they do not resolve the global capacity conflict.

This is a capacity/admission decision, not a benchmark result. L1–L3 remain **admission-pending / not materialized**.

## Contract and implementation evidence

The level contract in `bench/competitive/levels.py` defines corpus dimensions as minimums for `admission_check()`; concurrency and query count remain exact. The relevant minima are:

| Level | Minimum files | Minimum LOC | Minimum bytes |
|---|---:|---:|---:|
| L1 | 100 | 5,843 | 400,000 |
| L2 | 1,000 | 58,295 | 4,000,000 |
| L3 | 5,000 | 294,082 | 20,000,000 |
| L4 | 5,137 | 2,117,598 | 76,800,000 |

`bench/competitive/corpus_builder.py::materialize_corpus()` accepts `admission_mode="lower_bound"`. In that mode it records the requested minimums separately from observed totals and rejects only when an observed total is below a minimum; it does not claim exact target equality. The unit test `tests/competitive/test_corpus_builder.py::test_lower_bound_admission_records_actual_totals_without_exact_claim` verifies this behavior on a temporary two-file source, not on these levels.

`bench/competitive/corpus/materialize_levels.py` still requires an admitted source-selection record before writing and materializes the selected levels as one publication. The current selection record is `admission_pending`, has no admitted levels, and has no per-level exact selected totals. No real L1–L3 output tree or manifest exists in this checkout.

## Measured deterministic allocation

The figures below are the recorded whole-file audit totals from `docs/research/corpus-exact-admission-audit.md`. Selection order is deterministic, candidates are sorted by source and relative path, and a content hash is removed globally once assigned to an earlier level.

| Level | Minimum `(files, LOC, bytes)` | Measured whole-file candidate `(files, LOC, bytes)` | Lower-bound result | Difference from minimum |
|---|---:|---:|---|---:|
| L1 | `(100, 5,843, 400,000)` | `(100, 72,096, 11,867,202)` | Meets all minima | `(0, +66,253, +11,467,202)` |
| L2 | `(1,000, 58,295, 4,000,000)` | `(1,000, 1,128,056, 40,643,440)` | Meets all minima | `(0, +1,069,761, +36,643,440)` |
| L3 | `(5,000, 294,082, 20,000,000)` | `(5,000, 3,572,391, 233,315,763)` | Meets all minima | `(0, +3,278,309, +213,315,763)` |
| **L1–L3 total** | **`(6,100, 358,220, 24,400,000)`** | **`(6,100, 4,772,543, 285,826,405)`** | **Lower-bound minima met** | **`(0, +4,414,323, +261,426,405)`** |
| L4 remainder | `(5,137, 2,117,598, 76,800,000)` | `(384, 58,701, 2,744,426)` | **Fails all minima** | **`(-4,753, -2,058,897, -74,055,574)`** |

The L1–L3 total is the arithmetic sum of the three measured rows; it is not a separate materialized corpus total. The L4 row is the globally unused remainder after the measured L1–L3 assignment.

## Provenance and inventory

The source-selection manifest is `bench/competitive/corpus/source-selection.json` (`competitive-corpus-source-selection.v2`). Its seven pinned Git sources and recorded inventory totals are:

| Source | Pinned commit | Tracked files | Unique hashes | LOC | Bytes |
|---|---|---:|---:|---:|---:|
| `graphify` | `10130e79ed9caf8f60d998073e097531eaa1a395` | 1,068 | 806 | 406,049 | 28,728,585 |
| `codegraph` | `c30696703dcc01814d2531e24481fcbdd33572f7` | 1,695 | 1,686 | 3,100,044 | 170,882,899 |
| `headroom` | `df11f2749862a0090db11f7fca3e7dc42a75b612` | 2,641 | 2,625 | 1,020,215 | 72,947,813 |
| `pm-skills` | `07b34f64ee828df08953f505b7f747aef85ae7c6` | 161 | 161 | 36,481 | 6,298,622 |
| `rtk` | `f16becacd2f40616839333b3e0e281e40a0bc823` | 798 | 782 | 255,085 | 9,337,838 |
| `skills` | `49dd158d1076134a641b33efb035946536778336` | 190 | 189 | 10,155 | 739,146 |
| `superpowers` | `bb92a77741419a4ab5f06e711a283343f1ada0c3` | 238 | 238 | 49,445 | 2,068,598 |
| **Inventory total** | — | **6,791** | **6,484** | **4,877,474** | **291,003,501** |

The measured inventory has **307 duplicate file occurrences** across **49 duplicate-hash groups**. The contract minimum file counts for L1–L4 sum to **11,237**, exceeding the 6,484 globally unique content hashes before LOC or byte constraints are considered.

## Duplicate and whole-file policy

- Content identity is exact file bytes, keyed by SHA-256; byte comparison is required on a hash collision.
- A content hash may be assigned to at most one level across L1–L6.
- Selection uses whole files only. No truncation, rewriting, concatenation, generated padding, renamed copies, copied snapshots, or row multiplication is allowed.
- Candidates are ordered deterministically by `(source_id, relative_path)` and remeasured after hashes assigned to earlier levels are removed.
- Empty files, duplicate content, and the builder's simple repeated-line padding heuristic are rejected by the builder. The broader real-corpus anti-padding, source-exclusion, manifest, and independent rehash checks remain unverified because no level was materialized.

## Why L1–L3 are not admitted despite meeting lower bounds

`lower_bound` makes the observed L1–L3 overshoot acceptable **if considered in isolation**: whole-file selection cannot trim excess LOC or bytes, and the measured rows are above all three minima. It does not authorize treating each level as an independent pool. Under the stated global no-reuse policy, L1–L3 must be selected together with L4 in one allocation decision, or the later-level capacity is silently spent.

The present evidence therefore supports only this bounded statement:

> The measured deterministic L1–L3 candidates satisfy their lower-bound dimensions, but no L1–L3 admission is valid while the same allocation leaves L4 below its minimum. The current inventory cannot satisfy all four levels under global unique-content allocation.

No conclusion is made that another source inventory, a changed contract, or a revised allocation could not alter this result.

## Why benchmark parity across all levels remains blocked

Benchmark parity requires a real, accepted, shared corpus for each level, not only source-selection totals. The following evidence is missing:

1. An admitted per-level selection with explicit file entries and source provenance.
2. Materialized `corpus/L1`–`corpus/L4` trees and canonical manifests.
3. Fresh-process verification of per-file hashes, exact observed totals, path/type safety, duplicate policy, and anti-padding checks.
4. Independent rehash/inventory results matching each manifest.
5. Proof that KYC, Graphify, and CodeGraph consumed byte-identical copies of the same accepted corpus.
6. A valid L4 corpus meeting its minimums; the measured post-L1–L3 remainder is only 384 files.

Historical benchmark rows do not close these gaps because they do not provide the missing current canonical manifests and materialization proof. Consequently, all-level benchmark parity remains **blocked / `BELUM TERUKUR`**. No benchmark number is inferred from the lower-bound candidate totals.

## Evidence boundaries

- **Measured:** pinned-source inventory, duplicate counts, deterministic candidate totals, and arithmetic shortfall shown above.
- **Verified at unit level only:** `lower_bound` builder behavior and selected duplicate/empty/padding checks.
- **Not measured here:** corpus generation, materialization, product fan-out, benchmark execution, or parity.
- **Decision:** reserve global allocation for L4; do not independently admit L1–L3 from the current pool.
