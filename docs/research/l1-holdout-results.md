# L1 Holdout Probe Results — run3 (post W2 retrieval fix)

**Date:** 2026-11-25
**Executor:** coordinator (holdout probes are coordinator-gated post-freeze, wave plan §5.2)
**Target:** post-fix KYC at HEAD `4064f32` (W-B retrieval fix landed; run3 `VALID`, `w2_hit_rate` 1.0)
**Stores:** `.cache/competitive-acquisition/benchmarks/L1/run3/stores/kyc/rep{1,2,3}/kyc.sqlite3` — fresh current-HEAD stores ingested by the run3 harness window on the admitted L1 corpus (`competitive-acquisition/admitted/L1:0383d3c6…`)
**Interface:** `.venv/bin/know-your-context --store <store> query '{"purpose":<q>,"token_budget":1024}'` (same `query` verb and budget as the manifest W2 queries)
**Probe definitions:** `docs/research/l1-improvement-wave-plan.md` §5.2 (frozen, withheld from builders)

## Results (rep1 primary; rep2/rep3 identical — see cross-rep table)

| id | query | expected | actual (rep1) | exit | wall_s | results | errors | tokens/1024 | hit |
|---|---|---|---|---|---|---|---|---|---|
| H1 | `hash collision attempt boundary` | `headroom/benchmarks/adversarial_ccr_tests.py` (`test_hash_collision_attempt`) | 5 nodes, 3 from expected file (`#L23`, `#L462`, `#L503`); symbol `test_hash_collision_attempt` present in payload | 0 | 0.815 | 5 | 0 | 563 | **PASS** |
| H2 | `unicode emoji handling strings` | `headroom/benchmarks/adversarial_ccr_tests.py` (`test_unicode_and_emoji_handling`) | 4 nodes, 3 from expected file (`#L1468`, `#L629`, `#L671`); symbol `test_unicode_and_emoji_handling` present | 0 | 0.795 | 4 | 0 | 478 | **PASS** |
| H3 | `conversation scaling quality preservation` | `headroom/benchmarks/agent_cost_benchmark.py` (`benchmark_conversation_scaling` / `benchmark_quality_preservation`) | 10 nodes incl. expected file (`#L38`, `#L394`, `#L467`); symbol `benchmark_conversation_scaling` present | 0 | 0.872 | 10 | 0 | 982 | **PASS** |
| H4 | `markdown report terminal format` | `headroom/benchmarks/bench_latency.py` (`format_markdown_report` / `format_terminal_report`) | 10 nodes incl. expected file; both symbols `format_markdown_report` and `format_terminal_report` present | 0 | 0.834 | 10 | 0 | 977 | **PASS** |
| H5 (adversarial) | `import main run test` | bounded well-formed payload, `error_count` 0, results ≤ cap, no timeout | well-formed JSON payload, 11 results (≤ 16 cap), 0 errors, exit 0, 0.662 s — no recall firehose | 0 | 0.662 | 11 | 0 | 1021 | **PASS** |

## Cross-repetition determinism

| probe | rep1 | rep2 | rep3 |
|---|---|---|---|
| H1 | PASS (0.82 s) | PASS (0.87 s) | PASS (0.71 s) |
| H2 | PASS (0.80 s) | PASS (0.78 s) | PASS (0.73 s) |
| H3 | PASS (0.87 s) | PASS (0.76 s) | PASS (0.76 s) |
| H4 | PASS (0.83 s) | PASS (0.63 s) | PASS (0.64 s) |
| H5 | PASS (0.66 s) | PASS (0.77 s) | PASS (0.72 s) |

15/15 probe executions: exit 0, 0 errors, no timeouts; H1–H4 expected-file hit in every rep; H5 bounded (11 ≤ 16 results, 1021 ≤ 1024 tokens) in every rep. Result counts and token estimates are byte-identical across reps (deterministic retrieval).

## Verdict

**HOLDOUT: PASS (5/5).** The W2 retrieval fix generalizes beyond the 4 manifest queries: two same-failure-family probes (H1, H2), one different-file mixed-token probe (H3), one cross-file ranking probe (H4), and the all-common-identifier adversarial flood probe (H5) all satisfy the wave plan §5.2 criteria. Anti-overfit rules §4.2 (representative workload) and §4.3 (adversarial case) are satisfied.

**Ledger action:** `retest.holdout_result` set to `PASS` on `F-run2-graphify-w2_hit_rate` and `F-run2-codegraph-w2_hit_rate` (run2 improvement ledgers). W-B is unblocked for Gate E acceptance (acceptance signer: audit reviewer, per ownership matrix §7 — not this document).

## Evidence artifacts

- Full rep1 payloads: `scratch/holdout/H1.json` … `scratch/holdout/H5.json`
- Stores queried: `run3/stores/kyc/rep{1,2,3}/kyc.sqlite3` (harness-ingested, untouched)
- No code changes, no commits, no benchmark re-run — probes are read-only queries against existing run3 stores.
