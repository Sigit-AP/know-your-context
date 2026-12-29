# L1 run7 Independent Verification

**Date:** 2026-11-25
**Verifier:** independent subagent (not the run7 operator)
**Scope:** verify L1 run7 against `l1-run4-gate.md` §3 (pass criteria) and §4 (declaration rule). Docs-only; no code changes, no re-run. All numbers recomputed mechanically from `run7/ledger-{kyc,codegraph,graphify}.jsonl`.

## Verdict

**run7: VALID.**

**§4 equivalent-or-better (blanket) declaration: NOT MET** — T2 full closure fails (KYC artifact still nominally above graphify; finding `F-run7-graphify-ingest_artifact_mb` OPEN). **The §4 honest-partial declaration IS available:** "L1 equivalent-or-better on 9/10 pairwise metric cells, with `ingest_artifact_mb` vs graphify a recorded open finding" — see §5 for exact wording constraints.

## 1. Integrity checks (gate §3.4) — all PASS

| check | evidence | verdict |
|---|---|---|
| 9 cells (3 products × 3 reps), unique ledger keys | 9 rows, keys `(run7, product, rep)` unique | PASS |
| 9/9 ingest exits 0; all query exits 0; no timeouts/sigkills | recomputed from all rows (9 ingest, 90 queries, 18 solo-W1) | PASS |
| Fan-out matches manifest | `query-manifest-L1.json` = 10 queries; every cell ran 10 queries + 6 solo W1 | PASS |
| Corpus digest identical | `225a9f7a…19dc0` in manifest + all 9 rows; identical to run3/run6/run6-fixed | PASS |
| Workload digest unchanged | `2d61b086…b3a6e` (matches gate-pinned value) | PASS |
| Harness digest stable | `e9ae50b9…41a8`, unchanged since run3 | PASS |
| Contamination clean | manifest `contamination.clean=true`, empty contaminants, ps snapshot (182 lines) sha `ae28046e…e903` | PASS |
| Single serial window | row intervals 19:47:14Z→19:49:58Z, zero overlap (verified pairwise) | PASS |

## 2. Targeted findings (gate §3.1)

| # | criterion | threshold | run7 KYC median (recomputed) | verdict |
|---|---|---|---|---|
| T1 | `ingest_artifact_mb` vs codegraph | < 0.852 MB | **0.7852** [0.7734–0.7852] vs codegraph 0.8596 | **PASS** (not-KALAH; scorer verdict SETARA — artifact floor 1.0 MB, score schema §3) |
| T2 | stretch vs graphify | ≤ 0.74 MB | 0.7852 vs graphify 0.7375 | **NOT MET** — recorded honestly as OPEN finding `F-run7-graphify-ingest_artifact_mb` (the only entry in `improvement-ledger-graphify.jsonl`; scorer verdict SETARA within floor, KYC nominally behind → §7 intake rule fires) |
| T3 | `query_peak_agg_rss_mb` vs graphify (build path) | ≤ 47.0 MB, measured reduction | **39.12** [39.04–39.13] vs graphify 47.10 | **PASS — IMPROVED** (MENANG vs codegraph 140.83; SETARA vs graphify within 10 MB RSS floor) |
| T4 | accept path | — | N/A, build path taken | — |

Ledger-update check: run7 contains exactly one improvement-ledger file (`improvement-ledger-graphify.jsonl`, one OPEN finding). No codegraph improvement ledger exists — **correct** per the harness §7 intake rule (artifact vs codegraph is SETARA with KYC nominally ahead, so no finding is generated). Ledger updates match the mechanical verdicts.

## 3. Protected metrics (gate §3.2) — all in band

| # | metric | threshold | run7 KYC (3 reps) | verdict |
|---|---|---|---|---|
| P1 | `w1_hit_rate` | 1.0 | 6/6, 6/6, 6/6 | PASS |
| P2 | `w2_hit_rate` (W-B tripwire) | 1.0 | 4/4, 4/4, 4/4 | PASS |
| P3 | `query_error_rate` | 0 | 0/10 every rep | PASS |
| P4 | `query_sigkill` | 0 | 0 | PASS |
| P5 | `ingest_wall_s` | median ≤ 3.29 s | 2.25 / 2.98 / 2.90 → **2.90** | PASS (run6 regression 4.41 s fixed) |
| P6 | `query_all_p50_ms` | ≤ 685 ms | 638 / 647 / 661 → **647** | PASS |
| P7 | `solo_w1_p50_ms` | ≤ 723 ms | 751 / 553 / 610 → **610** | PASS |
| P8 | `ingest_peak_rss_mb` | ≤ 81 MB | 67.6 / 65.0 / 64.7 | PASS |
| P9 | contract pins, repo gates | green | not evidenced in run7 artifact tree (coordinator/report scope) | not evaluable here |

The run6 read-path break (`no such column: node_id`, w1 0/6, error 0.6) is fully resolved: run7 W1 hit 6/6, errors 0 on every rep.

## 4. Negative controls (gate §3.3)

| # | control | result | verdict |
|---|---|---|---|
| N1 | W1 6/6 hits, solo p50 ≤ 723 ms | 6/6 every rep; solo p50 median 610 ms | PASS |
| N2 | W2 4/4 every rep | 4/4 × 3 | PASS |
| N3 | stale-store probe | **no evidence in run7 tree or console log** (no probe file, no compatibility note) | **not evidenced** — gap to close in the run7 report (fail-closed per gate; store schema was changed by the v8 interning, so the compatibility answer is owed) |
| N4 | W-B holdout H1–H5 re-run (read path was touched by v8) | `run7/holdout/H1–H5.json` present; graded below: **5/5 PASS** | PASS |

H1–H5 grading against the frozen rubric (`l1-holdout-results.md`):

| probe | expectation | run7 actual | verdict |
|---|---|---|---|
| H1 | ≥3 nodes from `adversarial_ccr_tests.py`, symbol `test_hash_collision_attempt` | 5 results, 4 from expected file, symbol present, tokens 563/1024 | PASS |
| H2 | ≥3 nodes from expected file, symbol `test_unicode_and_emoji_handling` | 4 results, 3 from file, symbol present, 478/1024 | PASS |
| H3 | expected file + `benchmark_conversation_scaling` | 10 results, `agent_cost_benchmark.py` ×3, symbol present, 982/1024 | PASS |
| H4 | both `format_markdown_report` + `format_terminal_report` | 10 results, both symbols present, 977/1024 | PASS |
| H5 (adversarial) | bounded well-formed payload, ≤ cap | 11 results (≤16), well-formed, `stale=false`, 1021/1024 | PASS |

## 5. §4 declaration rule

- **(a)** W-B ACCEPTED — true (carried forward; N4 re-run PASS 5/5 post read-path change). ✓
- **(b)** artifact findings not-KALAH — T1 hard gate **PASS** (0.7852 < 0.852, SETARA vs codegraph). T2 full closure **NOT MET**: KYC 0.7852 still nominally above graphify 0.7375; open finding recorded. ✗ (partial)
- **(c)** W-C finding closed — **YES**, T3 IMPROVED by measured RSS (39.12 ≤ 47.0). ✓
- **(d)** zero protected regressions + negative controls — P1–P8 PASS, N1/N2/N4 PASS; N3 probe not evidenced (report-level gap, not a measured regression). ✓ with caveat

**Conclusion:** blanket "equivalent-or-better overall" is **not declarable** — an open artifact finding vs graphify remains, and per the standing rule a finish is never declared while a measured gap stands. The binding partial wording applies: **"L1 equivalent-or-better on 9/10 pairwise metric cells, with `ingest_artifact_mb` vs graphify a recorded open finding (SETARA within the score-schema artifact floor, KYC nominally behind at 0.785 vs 0.738 MB)."** No threshold was weakened; the W-C closure is a measured RSS reduction, not a proxy.

## 6. Classification

- **run7: VALID** — integrity §3.4 clean, T1/T3 pass, protected metrics in band, holdout 5/5.
- **§4 criteria: partial declaration available; full declaration NOT MET** (T2 open).
- Outstanding: (1) N3 stale-store probe evidence absent from the artifact tree — the run7 report must answer store compatibility explicitly; (2) P9 repo-gate evidence is outside the run dir; (3) `F-run7-graphify-ingest_artifact_mb` remains OPEN for the next wave.

## Scope compliance

Docs-only verification. No code changed, no benchmark executed, no commits made. Evidence: `.cache/competitive-acquisition/benchmarks/L1/run7/` (ledgers, manifest, holdout/, parsial-verdict-L1.json, console log), `docs/research/l1-run4-gate.md`, `l1-run6-report.md`, `l1-holdout-results.md`, `bench/competitive/runners/l1_baseline.py` (verdict/floor semantics, read-only).
