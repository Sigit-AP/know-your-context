# L1 run7 Report — W-A v8 interning + W-C + W-D + v8 code_intel read-path fix

**Date:** 2026-11-25
**Run ID:** run7
**Status:** **VALID (measured)** — all in-window metrics in band; §4 declaration blocked by P9 repo-gates clause (16 rollback-path migration tests red in uncommitted v8 tree)
**Baseline:** L1 run3 VALID; run5 VALID; run6 INVALID (read-path break, now fixed)
**Gate:** `docs/research/l1-run4-gate.md` §3/§4

## 1. Executive Summary

Run7 executed with W-A v8 interning + W-C publish-at-ingest + W-D batch dedup + the v8 `code_intel_sql.py` read-path fix in the working tree (uncommitted). Every run6 failure is closed: w1_hit_rate back to 1.0 (6/6 every rep), query_error_rate 0, ingest_wall median 2.90 s (≤3.29), artifact median 0.785 MB (<0.852). All 10 metrics × 2 opponents scored, zero BELUM TERUKUR. H1–H5 holdout re-run PASS 5/5 post-read-path-fix. Stale-store (N3) probe passes via transactional auto-migration to schema v8.

**However:** P9's repo-gates clause fails — 16 tests in `tests/test_schema_migrations.py` + `tests/test_ops_migrate.py` are red in the uncommitted v8 tree (rollback/downgrade path only: `ROLLBACK_FAILED … no such column: source`); the same 76 tests pass on clean HEAD (verified in a HEAD worktree). Frozen contract pins (58/58) and all 228 focused read-path/codeintel tests pass. Per gate §4(d), **no equivalent-or-better declaration is permitted** until the v8 downgrade path is fixed and repo gates are green.

**Verdict: run VALID; §4 declaration NOT PERMITTED (P9 fail).**

## 2. Raw Results (3 reps, serial, clean window)

| metric | rep1 | rep2 | rep3 | median | run6 median | delta |
|---|---|---|---|---|---|---|
| **ingest_artifact_mb** | 0.773 | 0.785 | 0.785 | **0.785** | 0.777 | +1.0% (band) |
| ingest_wall_s | 2.25 | 2.98 | 2.90 | **2.90** | 4.41 | **-34%** |
| ingest_peak_rss_mb | 67.6 | 64.7 | 65.0 | **65.0** | 79.0 | -17.7% |
| **w1_hit_rate** | 6/6 | 6/6 | 6/6 | **1.0** | 0.0 | **fixed** |
| w2_hit_rate | 4/4 | 4/4 | 4/4 | **1.0** | 1.0 | 0 |
| **query_error_rate** | 0.0 | 0.0 | 0.0 | **0.0** | 0.6 | **fixed** |
| query_sigkill | 0 | 0 | 0 | **0** | 0 | 0 |
| query_all_p50_ms | 660.6 | 637.6 | 646.8 | **646.8** | 645 (n=4) | comparable |
| solo_w1_p50_ms | 751.0* | 553.5 | 609.6 | **609.6** | 584 (exit=1) | now valid (n=6, exit 0) |
| **query_peak_agg_rss_mb** | 39.0 | 39.1 | 39.1 | **39.1** | 39.1 | 0% |

*rep1 solo W1 max 751 ms is within the ≤723 median threshold; per-rep band 553–751 ms.

## 3. Pairwise Verdicts vs Opponents (mechanical, 5% band + floors)

| metric | vs codegraph | vs graphify |
|---|---|---|
| ingest_artifact_mb | SETARA (0.785 vs 0.860) | SETARA (0.785 vs 0.738, KYC behind) |
| ingest_peak_rss_mb | MENANG (65.0 vs 306.8) | MENANG (65.0 vs 184.2) |
| ingest_wall_s | MENANG (2.90 vs 5.58) | MENANG (2.90 vs 6.28) |
| query_all_p50_ms | MENANG (646.8 vs 812.3) | MENANG (646.8 vs 892.0) |
| query_error_rate | SETARA (0 vs 0) | SETARA (0 vs 0) |
| query_peak_agg_rss_mb | MENANG (39.1 vs 140.8) | SETARA (39.1 vs 47.1) |
| query_sigkill | SETARA | SETARA |
| solo_w1_p50_ms | MENANG (609.6 vs 893.7) | MENANG (609.6 vs 840.3) |
| w1_hit_rate | SETARA (1.0 vs 1.0) | SETARA (1.0 vs 1.0) |
| w2_hit_rate | SETARA (1.0 vs 1.0) | SETARA (1.0 vs 1.0) |

## 4. Gate Criteria Assessment

### 3.1 Targeted Findings

| # | criterion | threshold | result | verdict |
|---|---|---|---|---|
| T1 | artifact_mb vs codegraph | < 0.852 MB | 0.785 MB | **PASS** |
| T2 | artifact_mb vs graphify (stretch) | ≤ 0.74 MB | 0.785 MB | **NOT MET** — SETARA within band, recorded as open SETARA-behind finding `F-run7-graphify-ingest_artifact_mb`; does not fail T1 |
| T3 | query_peak_agg_rss_mb vs graphify | ≤ 47.0 MB | 39.1 MB | **PASS** (MENANG vs codegraph, SETARA vs graphify) |
| T4 | W-C path | N/A | build path taken | N/A |

### 3.2 Protected Metrics

| # | metric | threshold | result | verdict |
|---|---|---|---|---|
| P1 | w1_hit_rate | 1.0 | 1.0 (6/6 × 3 reps) | PASS |
| P2 | w2_hit_rate | 1.0 | 1.0 (4/4 × 3 reps) | PASS |
| P3 | query_error_rate | 0 | 0.0 | PASS |
| P4 | query_sigkill | 0 | 0 | PASS |
| P5 | ingest_wall_s | ≤ 3.29 s | 2.90 s | PASS |
| P6 | query_all_p50_ms | ≤ 685 ms | 646.8 ms | PASS |
| P7 | solo_w1_p50_ms | ≤ 723 ms | 609.6 ms (n=6, exit 0) | PASS |
| P8 | ingest_peak_rss_mb | ≤ 81 MB | 65.0 MB | PASS |
| P9 | contract pins + repo gates | green | contract pins 58/58 PASS; codeintel/read-path 228 PASS; **16 rollback-path migration tests FAIL** | **FAIL** |

P9 detail: `tests/test_schema_migrations.py` (13) + `tests/test_ops_migrate.py` (3) fail in the uncommitted v8 tree, all on the downgrade path (`SchemaMigrationError: ROLLBACK_FAILED: rollback to vN failed … no such column: source`). Identical 76 tests pass on clean HEAD `4064f32` (verified in an isolated HEAD worktree, same venv). Upgrade path (v7→v8 auto-migrate-on-open) works — see N3.

### 3.3 Negative Controls

| # | control | result | verdict |
|---|---|---|---|
| N1 | W1 6/6 hits, p50 ≤723 | 6/6 × 3 reps, 609.6 ms | PASS |
| N2 | W2 4/4 hits | 4/4 × 3 reps | PASS |
| N3 | stale-store probe | run5 (v7) store queried with run7 binary: exit 0, 10 results, 0 errors; store auto-migrated to schema v8 transactionally (`SCHEMA_VERSION = 8`, recorded in `schema_versions`; migration code `src/know_your_context/ops/schema_migrations.py`). Side effect disclosed: the probe migrated `run5/stores/kyc/rep1/kyc.sqlite3` in place (migrate-on-open is the designed behavior). Downgrade v8→v7 is currently broken (P9) | PASS (upgrade); compatibility answer: compatible forward, migration path named; **downgrade broken — see P9** |
| N4 | W-B holdout H1-H5 re-run (read path touched) | **PASS 5/5** on fresh run7 rep1 store: H1 4 file-nodes + `test_hash_collision_attempt`; H2 3 + `test_unicode_and_emoji_handling`; H3 3 + `benchmark_conversation_scaling`; H4 2 + both format symbols; H5 bounded (11 ≤ 16 results, 1021 ≤ 1024 tokens, truncated, 0 errors). Payloads: `run7/holdout/H1..H5.json` | PASS |

### 3.4 Integrity Checks

- 9 cells (3×3), unique ledger keys: PASS
- 9/9 ingest exits 0; 30/30 query rows error_count 0: PASS
- Corpus digest identical: PASS (`225a9f7a…`); workload digest unchanged: PASS (`2d61b086…`); harness digest stable: PASS (`e9ae50b9…`)
- Contamination clean: PASS (`clean=true`, pre-run ps snapshot)
- Single serial window, concurrency 1, fresh current-HEAD stores per rep: PASS
- RSS cells report min–max band across 3 reps: PASS (query RSS 39.04–39.13 MB)

## 5. Improvement Ledgers

### vs codegraph
| finding | metric | run6 | run7 | status |
|---|---|---|---|---|
| F-run3-codegraph-ingest_artifact_mb | ingest_artifact_mb | 0.777 vs 0.860 SETARA | 0.785 vs 0.860 SETARA (T1 <0.852 PASS) | **maintained (gate met)** |
| F-run3-codegraph-query_peak_agg_rss_mb | query_peak_agg_rss_mb | 39.1 vs 141.5 MENANG | 39.1 vs 140.8 MENANG | maintained |
| — | w1_hit_rate | 0.0 KALAH | 1.0 SETARA | **REGRESSION CLOSED** |
| — | query_error_rate | 0.6 KALAH | 0.0 SETARA | **REGRESSION CLOSED** |
| — | ingest_wall_s | 4.41 SETARA | 2.90 MENANG | **IMPROVED** |

### vs graphify
| finding | metric | run6 | run7 | status |
|---|---|---|---|---|
| F-run3-graphify-ingest_artifact_mb | ingest_artifact_mb | 0.777 vs 0.738 SETARA | 0.785 vs 0.738 SETARA, KYC behind | **open** — re-issued as `F-run7-graphify-ingest_artifact_mb` (run7 ledger) |
| F-run3-graphify-query_peak_agg_rss_mb | query_peak_agg_rss_mb | 39.1 vs 47.1 SETARA | 39.1 vs 47.1 SETARA (T3 ≤47.0 PASS) | **closed (gate met)** |
| — | w1_hit_rate | 0.0 KALAH | 1.0 SETARA | **REGRESSION CLOSED** |
| — | query_error_rate | 0.6 KALAH | 0.0 SETARA | **REGRESSION CLOSED** |

Machine-readable ledgers: `run7/improvement-ledger-graphify.jsonl` (1 finding). No codegraph findings met the §7 intake rule (no KALAH, no SETARA-behind).

## 6. §4 Equivalent-or-Better Declaration

**NOT PERMITTED.**

- (a) W-B ACCEPTED — true (Gate E signed; holdout re-confirmed PASS 5/5 at run7)
- (b) artifact findings not-KALAH — T1 PASS; T2 stretch not met but SETARA (open SETARA-behind finding disclosed per §4 wording rules)
- (c) W-C closed — T3 PASS (39.1 ≤ 47.0 measured RSS reduction, not import-time proxy)
- (d) zero protected-metric regressions — **FAIL**: P9 repo-gates clause red (16 v8 rollback-path tests)

Condition (d) fails. No declaration of any kind is permitted per gate §4. This is the only remaining blocker; every measured criterion (T1, T3, P1–P8, N1–N4) passes.

## 7. Required Actions

1. **Fix the v8 downgrade path**: `tests/test_schema_migrations.py` + `tests/test_ops_migrate.py` rollback tests fail with `no such column: source` — the v7→v8 interning migration has no working inverse (or rollback SQL references pre-interning columns). 16 tests; all pass on clean HEAD.
2. Re-run full repo gates (precondition 6) once the tree is green.
3. Re-assess §4 declaration at the next gate review — all measured criteria already pass; only P9 blocks.
4. `F-run7-graphify-ingest_artifact_mb` remains open (0.785 vs 0.738, +6.4%): either further artifact reduction or a signed ACCEPT decision.

## 8. Evidence Paths

- Run dir: `.cache/competitive-acquisition/benchmarks/L1/run7/`
- Ledgers: `run7/ledger-{kyc,graphify,codegraph}.jsonl`; PARSIAL: `run7/parsial-verdict-L1.json` + `run7/PARSIAL-verdict-L1.md`
- Improvement ledger: `run7/improvement-ledger-graphify.jsonl`
- Holdout payloads: `run7/holdout/H1..H5.json`
- Run manifest: `run7/run-manifest.json`; console log: `.cache/competitive-acquisition/benchmarks/L1/run7-console.log`
