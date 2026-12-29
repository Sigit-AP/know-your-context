# L1 run6 Report — W-A v8 + W-C + W-D Retest

**Date:** 2026-11-25
**Run ID:** run6
**Status:** **INVALID** — protected-metric regression (P1 w1_hit_rate, P3 query_error_rate, P6/P7 latency unmeasurable)
**Baseline:** L1 run3 VALID; run5 VALID (pre-W-A-phase-2)
**Gate:** `docs/research/l1-run4-gate.md` §3/§4

## 1. Executive Summary

Run6 executed with W-A v8 interning + W-C publish-at-ingest + W-D batch dedup in the working tree. The artifact size target was met (0.777 MB < 0.852 codegraph, ≤0.74 stretch vs graphify not met but SETARA within band), and query RSS improved to 39.1 MB (MENANG vs codegraph, SETARA vs graphify). However, **all 6 W1 `callers-of` queries fail with `sqlite3.OperationalError: no such column: node_id`** — the v8 schema interning replaced `symbols.node_id` (TEXT) with `node_pk` (INTEGER) + `kind_id`/`path_id` foreign keys, but `src/know_your_context/analytics/code_intel_sql.py` was never updated to match. This is a read-path break: w1_hit_rate 0/6, query_error_rate 0.6, and latency cells unmeasurable (n=0 for p50 stats because errored queries are excluded).

**Verdict: INVALID. Rollback required per gate §5.**

## 2. Raw Results (3 reps, serial, clean window)

| metric | rep1 | rep2 | rep3 | median | run5 median | delta |
|---|---|---|---|---|---|---|
| **ingest_artifact_mb** | 0.777 | 0.777 | 0.777 | **0.777** | 1.852 | **-58.0%** |
| ingest_wall_s | 4.58 | 4.41 | 4.09 | **4.41** | 2.69 | **+64%** |
| ingest_peak_rss_mb | 79.0 | 79.0 | 80.5 | **79.0** | 80.2 | -1.5% |
| **w1_hit_rate** | 0/6 | 0/6 | 0/6 | **0.0** | 1.0 | **-100%** |
| w2_hit_rate | 4/4 | 4/4 | 4/4 | **1.0** | 1.0 | 0 |
| **query_error_rate** | 0.6 | 0.6 | 0.6 | **0.6** | 0.0 | **+0.6** |
| query_sigkill | 0 | 0 | 0 | **0** | 0 | 0 |
| query_all_p50_ms | 671 | 645 | 560 | **645** | 661 | -2.4% (n=4 valid only) |
| solo_w1_p50_ms | 600 | 584 | 489 | **584** | 611 | -4.4% (n=6, all exit=1) |
| **query_peak_agg_rss_mb** | 39.1 | 39.2 | 39.1 | **39.1** | 39.1 | 0% |

## 3. Pairwise Verdicts vs Opponents

| metric | vs codegraph | vs graphify |
|---|---|---|
| ingest_artifact_mb | SETARA (0.777 vs 0.860) | SETARA (0.777 vs 0.738) |
| ingest_peak_rss_mb | MENANG (79.0 vs 300.8) | MENANG (79.0 vs 184.0) |
| ingest_wall_s | SETARA (4.41 vs 5.25) | MENANG (4.41 vs 5.44) |
| query_all_p50_ms | BELUM TERUKUR | BELUM TERUKUR |
| query_error_rate | **KALAH** (0.6 vs 0.0) | **KALAH** (0.6 vs 0.0) |
| query_peak_agg_rss_mb | MENANG (39.1 vs 141.5) | SETARA (39.1 vs 47.1) |
| query_sigkill | SETARA | SETARA |
| solo_w1_p50_ms | BELUM TERUKUR | BELUM TERUKUR |
| w1_hit_rate | **KALAH** (0.0 vs 1.0) | **KALAH** (0.0 vs 1.0) |
| w2_hit_rate | SETARA (1.0 vs 1.0) | SETARA (1.0 vs 1.0) |

## 4. Gate Criteria Assessment

### 3.1 Targeted Findings

| # | criterion | threshold | result | verdict |
|---|---|---|---|---|
| T1 | artifact_mb vs codegraph | < 0.852 MB | 0.777 MB | **PASS** |
| T2 | artifact_mb vs graphify (stretch) | ≤ 0.74 MB | 0.777 MB | **NOT MET** (but SETARA within 5% band) |
| T3 | query_peak_agg_rss_mb vs graphify | ≤ 47.0 MB | 39.1 MB | **PASS** (MENANG vs codegraph, SETARA vs graphify) |
| T4 | W-C accept path | N/A | build path taken | N/A |

### 3.2 Protected Metrics

| # | metric | threshold | result | verdict |
|---|---|---|---|---|
| P1 | w1_hit_rate | 1.0 | **0.0** | **FAIL** |
| P2 | w2_hit_rate | 1.0 | 1.0 | PASS |
| P3 | query_error_rate | 0 | **0.6** | **FAIL** |
| P4 | query_sigkill | 0 | 0 | PASS |
| P5 | ingest_wall_s | ≤ 3.29 s | **4.41 s** | **FAIL** |
| P6 | query_all_p50_ms | ≤ 685 ms | 645 ms (n=4) | PASS* |
| P7 | solo_w1_p50_ms | ≤ 723 ms | 584 ms (all exit=1) | PASS* |
| P8 | ingest_peak_rss_mb | ≤ 81 MB | 79.0 MB | PASS |
| P9 | contract pins | green | not run | — |

*P6/P7 computed only from successful queries; all W1 queries errored, so these are not comparable to run5.

### 3.3 Negative Controls

| # | control | result | verdict |
|---|---|---|---|
| N1 | W1 6/6 hits, p50 ≤723 | 0/6 hits, all `no_root` | **FAIL** |
| N2 | W2 4/4 hits | 4/4 | PASS |
| N3 | stale-store probe | not run | — |
| N4 | W-B holdout H1-H5 | not re-run (read path broken) | — |

### 3.4 Integrity Checks

- 9 cells (3×3), unique ledger keys: PASS
- 9/9 ingest exits 0: PASS
- Query exits: 6/10 fail per rep (W1 only): **FAIL**
- Corpus digest identical: PASS (`225a9f7a...`)
- Workload digest unchanged: PASS (`2d61b086...`)
- Harness digest stable: PASS (`e9ae50b9...`)
- Contamination clean: PASS
- Single serial window: PASS

## 5. Root Cause

**`sqlite3.OperationalError: no such column: node_id`**

The W-A v8 schema interning (uncommitted changes in `src/know_your_context/store.py`) restructured the `symbols` table:

- **v7 and prior:** `node_id TEXT PRIMARY KEY, name TEXT, kind TEXT, path TEXT, line INTEGER, col INTEGER`
- **v8 (current tree):** `node_pk INTEGER PRIMARY KEY, name TEXT, kind_id INTEGER, path_id INTEGER, line INTEGER, col INTEGER`

`src/know_your_context/analytics/code_intel_sql.py` still queries `SELECT node_id, name, kind, path, line, col FROM symbols WHERE node_id = ?` — the column no longer exists. The file has **zero diff** against HEAD; it was never updated for v8.

This is a build-integration failure: the schema migration landed without updating all read-path consumers.

## 6. Improvement Ledgers

### vs codegraph

| finding | metric | run5 | run6 | status |
|---|---|---|---|---|
| F-run3-codegraph-ingest_artifact_mb | ingest_artifact_mb | 1.852 vs 0.860 KALAH | 0.777 vs 0.860 SETARA | **IMPROVED** |
| F-run3-codegraph-query_peak_agg_rss_mb | query_peak_agg_rss_mb | 39.1 vs 140.6 MENANG | 39.1 vs 141.5 MENANG | maintained |
| — | w1_hit_rate | 1.0 vs 1.0 SETARA | 0.0 vs 1.0 KALAH | **REGRESSED** |
| — | query_error_rate | 0.0 vs 0.0 SETARA | 0.6 vs 0.0 KALAH | **REGRESSED** |
| — | ingest_wall_s | 2.69 vs 6.17 MENANG | 4.41 vs 5.25 SETARA | **REGRESSED** |

### vs graphify

| finding | metric | run5 | run6 | status |
|---|---|---|---|---|
| F-run3-graphify-ingest_artifact_mb | ingest_artifact_mb | 1.852 vs 0.738 KALAH | 0.777 vs 0.738 SETARA | **IMPROVED** |
| F-run3-graphify-query_peak_agg_rss_mb | query_peak_agg_rss_mb | 39.1 vs 47.1 SETARA | 39.1 vs 47.1 SETARA | maintained |
| — | w1_hit_rate | 1.0 vs 1.0 SETARA | 0.0 vs 1.0 KALAH | **REGRESSED** |
| — | query_error_rate | 0.0 vs 0.0 SETARA | 0.6 vs 0.0 KALAH | **REGRESSED** |

## 7. §4 Equivalent-or-Better Declaration

**NOT PERMITTED.**

Declaration requires all four:
- (a) W-B ACCEPTED — true
- (b) artifact findings not-KALAH — T1 PASS, T2 not met but SETARA
- (c) W-C closed — T3 PASS (39.1 ≤ 47.0)
- (d) zero protected-metric regressions — **FAIL** (P1, P3, P5 regressed)

Condition (d) fails. No declaration of any kind is permitted per gate §4.

## 8. Required Actions

1. **Rollback W-A v8 interning** (or fix forward): either `git revert` the store.py changes, or update `code_intel_sql.py` + all read-path consumers to use the v8 schema (`node_pk`, `kind_id`, `path_id` joins through `kinds`/`paths` tables).
2. **Re-run RED tests** for the read path to confirm they catch this class of failure.
3. **Re-run run6** after the fix, with full gates green.
4. **W-B holdout H1-H5** must be re-run after any read-path fix.

## 9. Evidence Paths

- Run dir: `.cache/competitive-acquisition/benchmarks/L1/run6/`
- KYC ledger: `.cache/competitive-acquisition/benchmarks/L1/run6/ledger-kyc.jsonl`
- Graphify ledger: `.cache/competitive-acquisition/benchmarks/L1/run6/ledger-graphify.jsonl`
- CodeGraph ledger: `.cache/competitive-acquisition/benchmarks/L1/run6/ledger-codegraph.jsonl`
- W1 error stderr: `.cache/competitive-acquisition/benchmarks/L1/run6/raw/kyc/rep1/L1-W1-1.stderr`
- Run manifest: `.cache/competitive-acquisition/benchmarks/L1/run6/run-manifest.json`
- PARSIAL verdict JSON: `.cache/competitive-acquisition/benchmarks/L1/run6/parsial-verdict-L1.json`
