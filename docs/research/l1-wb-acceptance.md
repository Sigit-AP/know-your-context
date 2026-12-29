# W-B (w2_hit_rate) — Gate E Acceptance Record

**Date:** 2026-11-25
**Acceptance signer:** audit reviewer (Gate E, per ownership matrix §7 — independent from builder)
**Findings:** `F-run2-graphify-w2_hit_rate`, `F-run2-codegraph-w2_hit_rate`
**Ledgers:** `.cache/competitive-acquisition/benchmarks/L1/run2/improvement-ledger-{graphify,codegraph}.jsonl`
**Protocol:** `docs/research/competitor-improvement-finding-schema.md` Gate E; plan `docs/research/l1-improvement-wave-plan.md` §4, §5

## Verdict

**ACCEPTED — both findings.** W-B (w2_hit_rate) is closed. The fix generalizes, protected metrics hold, negative controls pass, and the anti-overfit rules are satisfied.

## Gate E checklist (all criteria verified against primary evidence)

| # | Criterion | Evidence | Result |
|---|---|---|---|
| 1 | **Measured acceptance met** | run3 `w2_hit_rate` 4/4 in all 3 reps (median 1.0 [1.0–1.0]); verdicts KALAH→SETARA vs both opponents. `l1-run3-report.md` headline table; `l1-run3-verification.md` check 2 recomputed from raw payloads (`adversarial_ccr_tests.py` nodes present in L1-W2-2 every rep). | **PASS** |
| 2 | **Holdout evidence (§5.2)** | H1–H5 **PASS 5/5** on fresh run3 stores rep1–rep3: H1–H4 expected-file hits (correct file + expected symbol in payload), H5 adversarial flood bounded (11 ≤ 16 results, 1021 ≤ 1024 tokens, 0 errors, exit 0). 15/15 executions exit 0, byte-identical result counts across reps (deterministic). `docs/research/l1-holdout-results.md`; payloads `scratch/holdout/H1.json`…`H5.json`. Both ledger entries carry `retest.holdout_result = "PASS — 5/5 …"`. | **PASS** |
| 3 | **Anti-overfit rule 1 — no query literals in fix** | Fix diff (`src/know_your_context/service.py`, `_rank_code_index_symbols`) replaces the global `if not ranked` substring skip with **per-token recall gating**: only a token with its own exact/CI hit skips its substring scan. Diff scan confirms **no per-query/per-token/per-file/per-corpus branch** — the literals `adversarial`, `cache`, `adversarial_ccr_tests`, `L1-W2` appear only in the docstring and the RED test (`tests/test_query_code_index_fallback.py`), never in executable logic. General ranking-policy change, exactly as §4.1 demands. Independently confirmed: `l1-run3-verification.md` check 11. | **PASS** |
| 4 | **Anti-overfit rules 2–4 (representative workload, adversarial case, holdout slice)** | §5.2 holdout set was frozen pre-build and withheld from builders; H1/H2 same-failure-family, H3 different-file mixed-token, H4 cross-file ranking, H5 all-common-identifier adversarial flood — all pass (row 2). Thresholds/limits not tuned against holdout. | **PASS** |
| 5 | **Negative controls (§5.3)** | All 6 `L1-W1-*` queries hit 6/6 in every rep (payload digests byte-identical to run2 in reps 1–2); W2-1/3/4 still hit in all reps; `solo_w1_p50_ms` 546 ≤ 723 ms. `l1-run3-report.md` §negative-control; `l1-run3-verification.md` check 10. Ledger `retest.negative_control_result = "PASS — W1 6/6 and W2-1/3/4 hit in all 3 reps"`. | **PASS** |
| 6 | **Protected metrics (§0.3)** | Recomputed from run3 raw rows: `w1_hit_rate` 1.0; `query_error_rate` 0; `query_sigkill` 0; `ingest_wall_s` median 2.65 s (band ≤3.29); `query_all_p50_ms` median 670 ms (band ≤685); `ingest_peak_rss_mb` 79.5 MB (band ≤81). Zero regressions. `l1-run3-report.md` guardrails table; `l1-run3-verification.md` check 3. | **PASS** |
| 7 | **Repetition discipline (§4.9)** | Acceptance reads the run3 median across 3 clean serial reps with band — 4/4 in every rep, not one favorable rep. Contamination-clean window (`clean=true`, snapshot verified). | **PASS** |
| 8 | **No opponent-specific conditions / scorer exceptions / fixture branches (§4.8)** | Fix is a general recall-eligibility change in KYC's own ranking lane; no opponent-specific condition, no scorer exception, no fixture-specific branch. Copy boundary honored (behavior observed, never competitor source). | **PASS** |

## Residual notes (non-blocking)

- **Stale-store probe (§5.3 third bullet):** not separately exercised — run3 stores are fresh current-HEAD by harness construction and the holdout probes queried those same stores with the current-HEAD binary (same schema). No pre-fix store was queried with the post-fix binary in this wave. Recorded for completeness; schema compatibility remains a contract question guarded by repo gates, not a W-B acceptance blocker.
- **Caveats C2/C3 from `l1-run3-verification.md`** (harness digest change run2→run3 for finding emission; `query_all_p50_ms` rep2 max 718.6 ms vs run2 observed max) are recorded, non-falsifying, and do not touch the W-B measurement path or verdict arithmetic (0 mismatches).
- **W-A (`ingest_artifact_mb`) and W-C (`query_peak_agg_rss_mb`)** remain open workstreams — out of scope for this acceptance; their ledger entries are untouched by this sign-off.

## Evidence pointer (recorded in both ledger entries)

`docs/research/l1-holdout-results.md` (H1–H5 PASS 5/5) + `docs/research/l1-run3-verification.md` (checks 2, 3, 10, 11) + `docs/research/l1-run3-report.md` (headline + guardrails) + fix diff `src/know_your_context/service.py::_rank_code_index_symbols` + RED test `tests/test_query_code_index_fallback.py` + holdout payloads `scratch/holdout/H1–H5.json`.

## Ledger action taken

Both run2 w2_hit_rate entries moved `status: RETESTED → ACCEPTED`, with
`acceptance.decision = "ACCEPTED"`, `acceptance.acceptance_reviewer = "audit-reviewer (Gate E)"`,
`acceptance.accepted_at_utc` set, `required_checks` = the 8 rows above, and the evidence pointer above.
No code changes, no benchmark re-run, no commit — docs/ledger acceptance only.
