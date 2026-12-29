# L1 run8 Report — final verdict (W-A v8 + W-C + W-D + v8 code_intel + P9 migration fix)

**Date:** 2026-11-25
**Run ID:** run8
**Status:** **VALID (measured)** — all in-window metrics in band; §4 declaration blocked by P9 repo-gates clause (v8 FTS/retrieval_v2/webview read-path regression: 456 failed / 162 errors in full suite)
**Baseline:** L1 run3 VALID; run5 VALID; run6 INVALID (read-path break, fixed); run7 VALID (P9 blocked)
**Gate:** `docs/research/l1-run4-gate.md` §3/§4

## 1. Executive Summary

Run8 executed on the same uncommitted v8 tree as run7 (W-A v8 interning + W-C publish-at-ingest + W-D batch dedup + v8 `code_intel_sql.py` read-path fix + the P9 migration fix: v8 downgrade registered, 80/80 migration tests pass, stale v3/v6 store tests made v8-aware). Every measured criterion passes: w1_hit_rate 1.0 (6/6 × 3), w2_hit_rate 1.0 (4/4 × 3), query_error_rate 0, ingest_wall median 2.885 s (≤3.29), artifact median 0.781 MB (<0.852), query_peak_agg_rss 39.03 MB (≤47.0). H1–H5 holdout PASS 5/5 on the fresh run8 store. N3 stale-store probe PASS (v7 store auto-migrated to v8, exit 0).

**However:** P9 repo-gates clause fails harder than run7. The full suite (17,236 tests) is **456 failed / 16617 passed / 162 errors**. Root cause is a v8 read-path regression outside the codeintel surface run7 checked: `retrieval_v2/fts.py` builds an FTS5 external-content index over `symbols(name, kind, path)`, but v8 interned `symbols.kind`→`kind_id` and `symbols.path`→`path_id`, and dropped `symbols_watch`. Every webview search/refs endpoint returns HTTP 500 (`no such column: T.kind`); `test_webview.py` fails 13/168 (passes 168/168 on clean HEAD `4064f32`, verified in an isolated worktree); `test_retrieval_v2_fts.py`/`test_retrieval_v2_lookup.py` fail 59. The run7 "228 focused read-path/codeintel tests" did not cover the FTS/webview surface.

**Verdict: run VALID; §4 declaration NOT PERMITTED (P9 fail — v8 FTS/webview regression).**

## 2. Raw Results (3 reps, serial, clean window)

| metric | rep1 | rep2 | rep3 | median | run7 median | delta |
|---|---|---|---|---|---|---|
| **ingest_artifact_mb** | 0.773 | 0.785 | 0.781 | **0.781** | 0.785 | -0.5% (band) |
| ingest_wall_s | 2.90 | 2.89 | 2.73 | **2.885** | 2.90 | -0.5% |
| ingest_peak_rss_mb | 64.8 | 64.3 | 64.7 | **64.7** | 65.0 | -0.5% |
| **w1_hit_rate** | 6/6 | 6/6 | 6/6 | **1.0** | 1.0 | 0 |
| w2_hit_rate | 4/4 | 4/4 | 4/4 | **1.0** | 1.0 | 0 |
| **query_error_rate** | 0.0 | 0.0 | 0.0 | **0.0** | 0.0 | 0 |
| query_sigkill | 0 | 0 | 0 | **0** | 0 | 0 |
| query_all_p50_ms | 613.3 | 582.8 | 529.9 | **582.8** | 646.8 | -9.9% |
| solo_w1_p50_ms | 543.6 | 537.6 | 507.4 | **537.6** | 609.6 | -11.8% |
| **query_peak_agg_rss_mb** | 39.0 | 38.8 | 39.0 | **39.03** | 39.1 | -0.2% |

## 3. Pairwise Verdicts vs Opponents (mechanical, 5% band + floors)

| metric | vs codegraph | vs graphify |
|---|---|---|
| ingest_artifact_mb | SETARA (0.781 vs 0.860) | SETARA (0.781 vs 0.738, KYC behind) |
| ingest_peak_rss_mb | MENANG (64.7 vs 306.9) | MENANG (64.7 vs 183.7) |
| ingest_wall_s | MENANG (2.885 vs 5.266) | MENANG (2.885 vs 5.46) |
| query_all_p50_ms | MENANG (582.8 vs 794.5) | MENANG (582.8 vs 785.4) |
| query_error_rate | SETARA (0 vs 0) | SETARA (0 vs 0) |
| query_peak_agg_rss_mb | MENANG (39.03 vs 140.6) | SETARA (39.03 vs 47.01) |
| query_sigkill | SETARA | SETARA |
| solo_w1_p50_ms | MENANG (537.6 vs 783.0) | MENANG (537.6 vs 734.0) |
| w1_hit_rate | SETARA (1.0 vs 1.0) | SETARA (1.0 vs 1.0) |
| w2_hit_rate | SETARA (1.0 vs 1.0) | SETARA (1.0 vs 1.0) |

## 4. Gate Criteria Assessment

### 3.1 Targeted Findings

| # | criterion | threshold | result | verdict |
|---|---|---|---|---|
| T1 | artifact_mb vs codegraph | < 0.852 MB | 0.781 MB | **PASS** |
| T2 | artifact_mb vs graphify (stretch) | ≤ 0.74 MB | 0.781 MB | **NOT MET** — SETARA within band, open finding `F-run8-graphify-ingest_artifact_mb`; does not fail T1 |
| T3 | query_peak_agg_rss_mb vs graphify | ≤ 47.0 MB | 39.03 MB | **PASS** (MENANG vs codegraph, SETARA vs graphify) |
| T4 | W-C path | N/A | build path taken | N/A |

### 3.2 Protected Metrics

| # | metric | threshold | result | verdict |
|---|---|---|---|---|
| P1 | w1_hit_rate | 1.0 | 1.0 (6/6 × 3 reps) | PASS |
| P2 | w2_hit_rate | 1.0 | 1.0 (4/4 × 3 reps) | PASS |
| P3 | query_error_rate | 0 | 0.0 | PASS |
| P4 | query_sigkill | 0 | 0 | PASS |
| P5 | ingest_wall_s | ≤ 3.29 s | 2.885 s | PASS |
| P6 | query_all_p50_ms | ≤ 685 ms | 582.8 ms | PASS |
| P7 | solo_w1_p50_ms | ≤ 723 ms | 537.6 ms | PASS |
| P8 | ingest_peak_rss_mb | ≤ 81 MB | 64.7 MB | PASS |
| P9 | contract pins + repo gates | green | contract pins PASS; migration tests 80/80 PASS; **full suite 456 failed / 162 errors** (v8 FTS/webview read-path regression) | **FAIL** |

P9 detail: `retrieval_v2/fts.py` `rebuild_fts_index` creates `fts5(name, kind, path, content='symbols')`; v8 interned `symbols.kind`→`kind_id`, `symbols.path`→`path_id`, dropped `symbols_watch`. FTS rebuild dies `no such column: T.kind`; every webview `/api/search` + `/api/refs` returns HTTP 500. `test_webview.py` 13/168 fail (168/168 on clean HEAD); `test_retrieval_v2_fts.py`/`test_retrieval_v2_lookup.py` 59 fail. The migration-fix (v8 downgrade, 80/80) and stale-test v8-awareness (190 store tests) landed and pass — the remaining red is the FTS/retrieval_v2 surface the run7 focused set did not cover.

### 3.3 Negative Controls

| # | control | result | verdict |
|---|---|---|---|
| N1 | W1 6/6 hits, p50 ≤723 | 6/6 × 3 reps, 537.6 ms | PASS |
| N2 | W2 4/4 hits | 4/4 × 3 reps | PASS |
| N3 | stale-store probe | run5 (v7) store queried with run8 binary: exit 0, 11 results, 0 errors; store auto-migrated to schema v8 transactionally (`max(schema_versions)=8`). Probe ran on a scratch copy; run5 store untouched | PASS (upgrade); downgrade v8→v7 now registered (80/80 migration tests) |
| N4 | W-B holdout H1–H5 re-run (read path touched) | **PASS 5/5** on fresh run8 rep1 store: H1 4 file-nodes + `test_hash_collision_attempt`; H2 3 + `test_unicode_and_emoji_handling`; H3 3 + `benchmark_conversation_scaling`; H4 both `format_markdown_report` + `format_terminal_report`; H5 bounded (11 ≤ 16 results, 1021 ≤ 1024 tokens, 0 errors). Payloads: `run8/holdout/H1..H5.json` | PASS |

### 3.4 Integrity Checks

- 9 cells (3×3), unique ledger keys: PASS
- 9/9 ingest exits 0; 30/30 query rows error_count 0: PASS
- Corpus digest identical: PASS (`225a9f7a…`); workload digest unchanged: PASS (`2d61b086…`); harness digest stable: PASS (`e9ae50b9…`)
- Contamination clean: PASS (`clean=true`, pre-run ps snapshot)
- Single serial window, concurrency 1, fresh current-HEAD stores per rep: PASS (no overlapping cell intervals)
- RSS cells report min–max band across 3 reps: PASS (query RSS 38.84–39.04 MB)

## 5. Improvement Ledgers

### vs codegraph
| finding | metric | run7 | run8 | status |
|---|---|---|---|---|
| F-run3-codegraph-ingest_artifact_mb | ingest_artifact_mb | 0.785 vs 0.860 SETARA | 0.781 vs 0.860 SETARA (T1 <0.852 PASS) | **maintained (gate met)** |
| F-run3-codegraph-query_peak_agg_rss_mb | query_peak_agg_rss_mb | 39.1 vs 140.8 MENANG | 39.03 vs 140.6 MENANG | maintained |
| — | w1_hit_rate | 1.0 SETARA | 1.0 SETARA | maintained |
| — | query_error_rate | 0.0 SETARA | 0.0 SETARA | maintained |
| — | ingest_wall_s | 2.90 MENANG | 2.885 MENANG | maintained |

No codegraph findings met the §7 intake rule (no KALAH, no SETARA-behind). No `improvement-ledger-codegraph.jsonl` emitted — correct.

### vs graphify
| finding | metric | run7 | run8 | status |
|---|---|---|---|---|
| F-run3-graphify-ingest_artifact_mb | ingest_artifact_mb | 0.785 vs 0.738 SETARA, KYC behind | 0.781 vs 0.738 SETARA, KYC behind | **open** — re-issued as `F-run8-graphify-ingest_artifact_mb` (run8 ledger) |
| F-run3-graphify-query_peak_agg_rss_mb | query_peak_agg_rss_mb | 39.1 vs 47.1 SETARA (T3 PASS) | 39.03 vs 47.01 SETARA (T3 PASS) | **closed (gate met)** |
| — | w1_hit_rate | 1.0 SETARA | 1.0 SETARA | maintained |
| — | query_error_rate | 0.0 SETARA | 0.0 SETARA | maintained |

Machine-readable ledger: `run8/improvement-ledger-graphify.jsonl` (1 OPEN finding).

## 6. §4 Equivalent-or-Better Declaration

**NOT PERMITTED.**

- (a) W-B ACCEPTED — true (Gate E signed; holdout re-confirmed PASS 5/5 at run8)
- (b) artifact findings not-KALAH — T1 PASS; T2 stretch not met but SETARA (open SETARA-behind finding disclosed per §4 wording rules)
- (c) W-C closed — T3 PASS (39.03 ≤ 47.0 measured RSS reduction, not import-time proxy)
- (d) zero protected-metric regressions — **FAIL**: P9 repo-gates clause red (456 failed / 162 errors; v8 FTS/retrieval_v2/webview read-path regression)

Condition (d) fails. No declaration of any kind is permitted per gate §4. The migration-fix and stale-test work landed and pass (80/80 migration, 190 store tests); the remaining blocker is the FTS/retrieval_v2/webview surface, which the run7 focused test set did not cover.

## 7. Required Actions

1. **Fix the v8 FTS/retrieval_v2 read path**: `retrieval_v2/fts.py` external-content FTS5 index references `symbols.kind`/`path` (now `kind_id`/`path_id`) and `symbols_watch` (dropped in v8). Rebuild the FTS schema against the interned v8 surface (join `kinds`/`paths`, or denormalize the FTS content table) and restore a freshness token. This unblocks `test_webview.py` (13), `test_retrieval_v2_fts.py`/`test_retrieval_v2_lookup.py` (59), and the broader 456-failure surface.
2. Re-run full repo gates (precondition 6) once the tree is green.
3. Re-assess §4 declaration at the next gate review — all measured criteria (T1, T3, P1–P8, N1–N4) pass; only P9 blocks.
4. `F-run8-graphify-ingest_artifact_mb` remains open (0.781 vs 0.738, +5.9%): either further artifact reduction or a signed ACCEPT decision.

## 8. Evidence Paths

- Run dir: `.cache/competitive-acquisition/benchmarks/L1/run8/`
- Ledgers: `run8/ledger-{kyc,graphify,codegraph}.jsonl`; PARSIAL: `run8/parsial-verdict-L1.json` + `run8/PARSIAL-verdict-L1.md`
- Improvement ledger: `run8/improvement-ledger-graphify.jsonl`
- Holdout payloads: `run8/holdout/H1..H5.json`
- Run manifest: `run8/run-manifest.json`; console log: `.cache/competitive-acquisition/benchmarks/L1/run8-console.log`
- Full-suite failure evidence: `.venv/bin/python -m pytest -q` → `456 failed, 16617 passed, 162 errors in 2743.74s`; HEAD-worktree control `test_webview.py` 168/168 PASS
