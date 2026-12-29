# L1 run9 — official retest after v8 fixes

**Date:** 2026-11-26 · **Run:** run9 (3 serial reps × 3 products, fresh v8 stores, admitted/L1 100 files / 16860 loc / 1 307 413 B, tree `225a9f7a…`, harness `e9ae50b9…`, workload `2d61b086…`)
**Classification: INVALID — absolute-timing contamination.** No metric claim is made (§invariant 1); the v8 fixes are not regressed by this run, but the P5/P6/P7 misses are host-attributed and T1/T3 claims are withheld.
**Why:** every CPU-second and wall metric is inflated 1.60–1.81× run8 for **all three products**, including the two pinned third-party binaries that share no code with KYC; every deterministic metric is 1.000× run8. Ingest CPU-s: KYC 2.618→4.234 (×1.617), graphify 3.266→5.286 (×1.618), codegraph 5.578→9.473 (×1.698). Artifact mb 0.781→0.781 (×1.000), query RSS 39.027→39.004 (×0.999). 24 logged probes (`host-throughput-gate.jsonl`, `in_band=false` on every one) plus 12 unlogged throwaway probes bracket the swing; the gated retry never saw a run8-band interval.

| metric | kyc median [band] | vs codegraph | vs graphify |
|---|---|---|---|
| ingest_artifact_mb | 0.7812 [0.7812–0.7852] | SETARA (0.8635) | SETARA (0.7375, KYC behind) |
| ingest_peak_rss_mb | 65.08 [64.82–65.93] | MENANG (309.2) | MENANG (183.8) |
| ingest_wall_s | 4.631 [4.438–5.200] | MENANG (8.800) | MENANG (8.771) |
| query_all_p50_ms | 1021 [971.6–1030] | MENANG (1328) | MENANG (1421) |
| solo_w1_p50_ms | 994.2 [737.5–1047] | MENANG (1293) | SETARA (1159) |
| query_peak_agg_rss_mb | 39.00 [38.95–39.11] | MENANG (141.1) | SETARA (47.04) |
| w1_hit_rate / w2_hit_rate | 1.0 / 1.0 | SETARA | SETARA |
| query_error_rate / sigkill | 0 / 0 | SETARA | SETARA |

| DoD | threshold | measured | status |
|---|---|---|---|
| T1 artifact vs codegraph | < 0.852 MB | 0.7812 (×1.000 vs run8) | recorded, claim withheld (INVALID) |
| T3 query_peak_agg_rss vs graphify | ≤ 47.0 MB | 39.00 (×0.999) | recorded, claim withheld (INVALID) |
| P5 ingest_wall_s | ≤ 3.29 s | 4.631 | FAIL (host: ×1.61 on all three products) |
| P6 query_all_p50_ms | ≤ 685 ms | 1021 | FAIL (host: opponents also ×1.67–1.81) |
| P7 solo_w1_p50_ms | ≤ 723 ms | 994.2 | FAIL (host; run8 537.6) |
| P1–P4, P8 | 1.0 / 1.0 / 0 / 0 / ≤81 MB | 1.0 / 1.0 / 0 / 0 / 65.08 | PASS |
| P9 repo gates | green | 17 240 passed / 3 failed / 1 skipped (recorded); 3 reproduced by name at run9 | FAIL (3 non-v8, below) |

**Holdout (fresh run9 stores):** H1–H5 × 3 reps = 15/15 PASS, deterministic (result counts 5/4/10/10/11 identical across reps; H5 1021/1024 tokens).
**Read-path gates (run8's §4 blocker):** `tests/test_webview.py` + `test_retrieval_v2_fts.py` + `test_retrieval_v2_lookup.py` + `test_ops_migrate.py` → **292 passed**; run8's FTS/webview regression (456 failed / 162 errors) is gone.
**Ledgers:** codegraph — 0 qualifying findings (§7 intake: no KALAH, no SETARA-behind) → `improvement-ledger-codegraph.jsonl` 0 rows. graphify — 1 open finding `F-run9-graphify-ingest_artifact_mb` (0.7812 vs 0.7375, +5.9%, SETARA-behind, unchanged from run8's F-run8-…).
**P9 detail (3 failures, none a v8 regression):** ① `test_verify_materialized.py::test_real_l1_corpus_if_present` — untracked host artifact `.superpowers/finish-loop/wave5/corpus-L1/L1`, verifier imports zero `know_your_context`, 100/100 hash-match but plan totals 16860 loc/1 307 413 B vs materialized 15448/677 295. ② `test_acceptance_e2e.py::TestNoHermesSourceModification::test_hermes_source_tree_is_unmodified` — `/root/.hermes/hermes-agent` HEAD `9b203a66…` ≠ tag v0.22.5 `bf0203a7…` (user-requested provider wizard), external to this tree. ③ `test_hardware_stress.py::…test_scaling_up_1_to_10_agents` — 10534.3/s vs 10731.7/s (needs ×1.1), 2-core GIL-bound, fails identically at HEAD.
**§4 equivalent-or-better: NOT PERMITTED.** (a) W-B holdout PASS ✅; (b) T1 recorded but claim withheld ⛔; (c) T3 recorded but claim withheld ⛔; (d) protected metrics red — P5/P6/P7 out of band (host-confounded) **and** P9 red on 3 pre-existing, non-v8 gate failures ⛔. No declaration of any kind.
**Retry precondition (next window):** pre-window probe must show kyc ≤3.00 s / ≤2.95 CPU-s, graphify ≤5.80 s, codegraph ≤5.60 s; probes that bracket the window must stay in band, else the window is void before it starts.

## Paths
- Run dir: `.cache/competitive-acquisition/benchmarks/L1/run9/` — `run-manifest.json`, `ledger-{kyc,graphify,codegraph}.jsonl`, `parsial-verdict-L1.json`, `PARSIAL-verdict-L1.md`, `improvement-ledger-graphify.jsonl`, `improvement-ledger-codegraph.jsonl`, `classification.json`, `holdout/` (H1–H5 + `holdout-summary.json`), `evidence.json` (digests, corpus rehash, seriality, store schemas), `host-throughput-gate.jsonl` (24 probes), `console.log`, `ps-snapshot-pre-run.txt`
- Voided attempts preserved inside the run dir: `attempt1-contaminated/` (ingest 4.10–6.01 s, window opened while the host was busy), `attempt2-invalid-drift/`
- Report: `docs/research/l1-run9-report.md` · Gate ref: `docs/research/l1-run4-gate.md` §3/§4 · Prior: `docs/research/l1-run8-report.md`
- **Stale sibling doc:** `docs/research/l1-run9-verification.md` was written at `2026-11-26T06:05:53Z` — **before** this window (06:41–06:46) — and records "no run9 evidence exists". Its evidence-absence table is obsolete; its verdict (INVALID, §4 not permitted) coincides with the measured verdict above. Re-verification against the artifacts here is required; that file was left untouched (out of scope).
- No commit. Working tree left as found (only `run9/` and this report added).