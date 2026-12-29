# L1 run5 Report — W-A+W-C+W-D Retest

**Date:** 2026-11-25 | **Run dir:** `.cache/competitive-acquisition/benchmarks/L1/run5/` | **Status:** PARSIAL

## Window integrity
3 serial reps, contamination-clean, fresh HEAD stores, both opponents. Corpus `225a9f7a…`, workload `2d61b086…`, harness `e9ae50b9…`. 9/9 ingest exits 0, 0 query errors, 0 sigkill, w2_hit 1.0.

## Protected metrics (P1–P8) — all PASS
P5 ingest_wall_s **2.688s** [2.663–2.728] ≤3.29 (recovered from run4 3.41). P6 661ms ≤685. P7 611ms ≤723. P8 80.23MB ≤81.

## Targeted findings
| # | finding | KYC | opp | gate | result |
|---|---|---|---|---|---|
| T1 | artifact vs codegraph | 1.852 | 0.860 | <0.852 | **FAIL** — still KALAH |
| T2 | artifact vs graphify | 1.852 | 0.738 | ≤0.74 | **FAIL** — still KALAH |
| T3 | query RSS vs graphify | **39.12** | 47.13 | ≤47.0 | **PASS** — IMPROVED, MENANG vs codegraph (140.6) |

## Improvement ledgers (run3→run5)
- artifact_mb: 2.246→1.852 (−17.5%), still KALAH vs both
- query RSS: 51.60→39.12 (−24.2%), IMPROVED
- ingest_wall: 3.29→2.688 (−18.3%), recovered
- w2_hit: 1.0 held

## Classification: **VALID**

## §4 Declaration
(a) W-B ACCEPTED ✓ | (b) artifact not-KALAH ✗ (T1+T2 fail) | (c) W-C closed ✓ | (d) no regressions ✓

**Blanket "equivalent-or-better" BLOCKED.** Honest declaration: **"L1 equivalent-or-better on 8/10 pairwise metric cells, with `ingest_artifact_mb` a recorded open KALAH finding vs both opponents."**

## Files
- `.cache/competitive-acquisition/benchmarks/L1/run5/` (raw, ledgers, manifest, PARSIAL)
- `docs/research/l1-run5-report.md` (this file)
