# L1 run4 — retest report (W-A index diet + W-C publish-at-ingest)

**Run date:** 2026-11-25 (16:12:11 → 16:15:00 UTC)
**Run dir:** `.cache/competitive-acquisition/benchmarks/L1/run4/`
**Harness:** `bench/competitive/runners/l1_baseline.py` (uncommitted, harness_sha256 `e9ae50b9…`)
**Plan:** `docs/research/l1-run4-gate.md`
**Classification: INVALID** — protected-metric regression (P5 ingest_wall_s) and T1 hard-gate failure.

## Headline gate results

| criterion | target | observed | status |
|---|---|---|---|
| T1 `ingest_artifact_mb` vs codegraph | median < 0.852 MB | **1.852 MB** | **FAIL** |
| T2 `ingest_artifact_mb` vs graphify | stretch ≤ 0.74 MB | **1.852 MB** | **FAIL** |
| T3 `query_peak_agg_rss_mb` vs graphify | median ≤ 47.0 MB | **39.16 MB** | **PASS** |
| P1 `w1_hit_rate` | 1.0 | 1.0 | PASS |
| P2 `w2_hit_rate` | 1.0 | 1.0 | PASS |
| P3 `query_error_rate` | 0 | 0 | PASS |
| P4 `query_sigkill` | 0 | 0 | PASS |
| P5 `ingest_wall_s` | median ≤ 3.29 s | **3.41 s** [2.98–3.57] | **FAIL** |
| P6 `query_all_p50_ms` | median ≤ 685 ms | 667.2 ms [665–687] | PASS |
| P7 `solo_w1_p50_ms` | median ≤ 723 ms | 593.0 ms [583–778] | PASS |
| P8 `ingest_peak_rss_mb` | ≤ 81 MB | 80.05 MB [80.05–80.12] | PASS |

## PARSIAL verdict table (median [min–max], 3 reps)

| metric | kyc | graphify | codegraph | vs graphify | vs codegraph |
|---|---|---|---|---|---|
| ingest_artifact_mb | 1.852 [1.852–1.852] | 0.738 [0.738–0.738] | 0.860 [0.860–0.860] | KALAH | KALAH |
| ingest_peak_rss_mb | 80.05 [80.05–80.12] | 184.0 [184.0–184.1] | 302.0 [298.8–303.9] | MENANG | MENANG |
| ingest_wall_s | 3.41 [2.98–3.57] | 6.58 [6.19–6.75] | 5.57 [5.52–5.82] | MENANG | MENANG |
| query_all_p50_ms | 667.2 [665.0–687.1] | 887.4 [870.4–988.3] | 862.6 [859.5–916.3] | MENANG | MENANG |
| query_error_rate | 0 [0–0] | 0 [0–0] | 0 [0–0] | SETARA | SETARA |
| query_peak_agg_rss_mb | 39.16 [39.11–39.17] | 47.09 [47.03–47.11] | 141.9 [140.0–141.9] | MENANG | MENANG |
| query_sigkill | 0 [0–0] | 0 [0–0] | 0 [0–0] | SETARA | SETARA |
| solo_w1_p50_ms | 593.0 [583.4–778.3] | 835.2 [809.2–835.3] | 969.5 [841.1–996.2] | MENANG | MENANG |
| w1_hit_rate | 1.0 [1.0–1.0] | 1.0 [1.0–1.0] | 1.0 [1.0–1.0] | SETARA | SETARA |
| w2_hit_rate | 1.0 [1.0–1.0] | 1.0 [1.0–1.0] | 1.0 [1.0–1.0] | SETARA | SETARA |

## Integrity evidence

| check | observed | status |
|---|---|---|
| Cells | 9 (3 products × 3 reps), unique ledger keys | OK |
| Ingest exits | 9/9 exit 0, no timeout/sigkill | OK |
| Query exits | 90/90 + 54/54 solo-W1 exit 0 | OK |
| Query errors / sigkill | `error_count=0`, `sigkill=0` all rows | OK |
| Fan-out | 300 files, 0 mismatches | OK |
| Corpus digest | `225a9f7a…` identical in manifest + all 9 rows | OK |
| Workload digest | `2d61b086…` (unchanged from run1–run3) | OK |
| Harness digest | `e9ae50b9…` recorded | OK |
| Contamination | `clean=true`, snapshot `run4/ps-snapshot-pre-run.txt` | OK |
| Serial window | 16:12:11→16:15:00 UTC, no overlap | OK |

## Delta vs run3

- `ingest_artifact_mb`: 2.246 → **1.852 MB** (−17.5%). W-A index diet (schema v7: dropped `idx_graph_edges_identity`, `idx_symbols_name`, `idx_unresolved_failed_tail`) reduced artifact but **missed the <0.852 MB hard gate** by 1.0 MB. Still KALAH vs both opponents.
- `query_peak_agg_rss_mb`: 51.6 → **39.16 MB** (−24.1%). W-C publish-at-ingest closed the gap; now MENANG vs graphify (47.09) and codegraph (141.9). T3 PASS.
- `ingest_wall_s`: 2.65 → **3.41 s** (+28.7%). **Regression** — median exceeds 3.29 s threshold. Likely cost of additional index-diet DDL + validation at ingest time.
- `query_all_p50_ms`: 670 → 667.2 ms (flat, within noise).
- `solo_w1_p50_ms`: 546 → 593.0 ms (median inside 723 ms band; rep3 max 778 ms is host noise).
- `w1_hit_rate`, `w2_hit_rate`: unchanged 1.0.
- `ingest_peak_rss_mb`: 79.5 → 80.05 MB (inside 81 MB band).

## Improvement-ledger updates

- `run4/improvement-ledger-graphify.jsonl`: `ingest_artifact_mb` → RETESTED/**NO_CHANGE** (still KALAH); `query_peak_agg_rss_mb` → RETESTED/**IMPROVED** (SETARA → MENANG).
- `run4/improvement-ledger-codegraph.jsonl`: `ingest_artifact_mb` → RETESTED/**NO_CHANGE** (still KALAH).

## Negative controls

- N1: all 6 `L1-W1-*` hit 6/6 every rep; `solo_w1_p50_ms` median 593 ≤ 723 ms. PASS.
- N2: all 4 W2 queries hit 4/4 every rep. PASS.
- N3: stale-store probe not run (coordinator-gated, outside delegated scope).
- N4: W-B holdout H1–H5 not re-run — read path was touched by W-C (publish-at-ingest), but holdout re-run is coordinator-owned post-freeze. Recorded as `NOT_RUN`.

## Classification

**INVALID** — two gate failures:
1. **T1 FAIL**: `ingest_artifact_mb` 1.852 MB ≥ 0.852 MB threshold. W-A build did not achieve the required size reduction.
2. **P5 FAIL**: `ingest_wall_s` median 3.41 s > 3.29 s threshold. Protected-metric regression.

Per §4 declaration rule: **no declaration of any kind** — a protected-metric regression blocks all claims. The implicated findings (`F-run3-codegraph-ingest_artifact_mb`, `F-run3-graphify-ingest_artifact_mb`) are **REGRESSED**; rollback per plan §6 is indicated.

## Rollback recommendation

- **W-A (index diet)**: `git revert` the schema-v7 commit; re-run RED test (must go RED); re-run focused regression files (`test_store_v*.py`, `test_schema_migrations.py`, `test_ops_migrate.py`).
- **W-C (publish-at-ingest)**: `git revert` the service.py change; re-run RED test (import-time proxy must go RED); re-run `test_query_code_index_fallback.py`.
- Last known good: run3 HEAD (W-B fix, verified VALID).

## Files

- `run4/PARSIAL-verdict-L1.md` — machine-readable verdict table
- `run4/parsial-verdict-L1.json` — raw medians + bands
- `run4/ledger-{kyc,graphify,codegraph}.jsonl` — 9 raw cells
- `run4/improvement-ledger-{graphify,codegraph}.jsonl` — finding updates
- `run4/run-manifest.json` — integrity metadata
- `run4/ps-snapshot-pre-run.txt` — contamination evidence
