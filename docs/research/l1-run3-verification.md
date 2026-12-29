# L1 run3 — independent verification

**Scope:** independent, read-only verification of the L1 run3 benchmark evidence at
`.cache/competitive-acquisition/benchmarks/L1/run3/`, against the pass criteria of
`docs/research/l1-improvement-wave-plan.md` §5. Verifier did not author the run, the
harness, the fix, or the verdict. No benchmark commands were re-run for measurement; all
checks below are read-only recomputation (digests, JSON parsing, timestamp arithmetic,
raw-payload inspection) over artifacts as they exist on disk. run2 baseline taken from
`run2/ledger-kyc.jsonl` and the run2 verification (`l1-run2-verification.md`).

**Overall classification: VALID — with three recorded caveats (C1–C3, none falsifying the
measurement). W-B (w2_hit_rate) CANNOT be fully closed yet: the measured acceptance
criteria pass, but the mandatory §5.2 holdout probes (H1–H5) were not executed in this
window.**

## Evidence table

| # | Criterion (plan §5.1) | Check performed | Result |
|---|---|---|---|
| 1 | All cells exit 0 | Parsed all 9 ledger rows (3 products × 3 reps): ingest `exit=0`, `timed_out=false`, `sigkill=false`; all 90 query rows `exit=0`, `error=null`, no sigkill/timeout; `error_count=0` in every rep of every product. | **PASS** |
| 2 | w2_hit_rate change vs run2 | run2 KYC: 3/4 every rep (L1-W2-2 MISS, rc=1), median 0.75. run3 KYC: **4/4 in all 3 reps** (L1-W2-2 HIT, rc=10), median 1.0. Payload of run3 `raw/kyc/rep1/L1-W2-2.stdout` contains `AdversarialResult — class in headroom/benchmarks/adversarial_ccr_tests.py:50` plus 4 more nodes from that file; the decoy `cache` import from `agent_cost_benchmark.py` is still present but no longer alone. Verdict vs both opponents: KALAH (0.75 vs 1.0) → **SETARA (1.0 vs 1.0)**. | **PASS (measured)** |
| 3 | Protected metrics within band | Recomputed from run3 raw rows vs §0.3 bands: `w1_hit_rate` 1.0/1.0/1.0 (floor 1.0); `query_error_rate` 0; `query_sigkill` 0; `ingest_wall_s` median 2.646 s, max 3.271 s (band ≤3.29); `query_all_p50_ms` median 670.3 ms (band ≤685; rep2 max 718.6 ms exceeds run2's observed max 684.6 but the band is defined on the median — see C3); `ingest_peak_rss_mb` median 79.48, max 79.78 (band ≤81). | **PASS** |
| 4 | Corpus/harness digests | Every ledger row: `corpus_sha256` = `225a9f7a…19dc0` (identical to run2, matches fan-out/manifest), `workload_id` = `2d61b086…b3a6e` = sha256(`query-manifest-L1.json`) recomputed. `harness_sha256` = `e9ae50b9…41a8` = sha256 of current `bench/competitive/runners/l1_baseline.py` recomputed byte-for-byte; note this **differs from run2's** `e1a41f1e…7601` — the harness file was modified at 13:07 (pre-window) to add run3 finding emission; query-row schema unchanged, verdict arithmetic unaffected (check 9). | **PASS (with noted harness-version change)** |
| 5 | Serial reps | Cell intervals from ledger timestamps: 13:23:31→13:26:02 UTC, order kyc1→graphify1→codegraph1→kyc2→…→codegraph3, zero overlaps across all 9 cells; manifest `serial: true`, `concurrency: 1`. | **PASS** |
| 6 | Contamination clean | `ps-snapshot-pre-run.txt` sha256 = `27f251f3…76bf` matches manifest `contamination.snapshot_sha256`; `clean: true`, `contaminants: []`. Independent scan of the 187-line snapshot: no pytest, no codegraph daemons, no graphify watch, no benchmark processes other than the harness; the only resident processes are the hermes gateway daemon (platform infrastructure, same class accepted in run2 verification criterion 11). | **PASS** |
| 7 | Findings ledger growth | run3 emitted 3 new schema-v1 entries: `F-run3-graphify-ingest_artifact_mb`, `F-run3-graphify-query_peak_agg_rss_mb` (the C2-corrected W-C cell, now correctly intaken: KYC 51.60 vs graphify 47.00 SETARA-behind), `F-run3-codegraph-ingest_artifact_mb`. No run3 w2_hit_rate entries — correct, since the cell is no longer KALAH. run2 ledgers updated post-window (13:28): both w2 entries `RETESTED`/`IMPROVED` with `hits_per_rep: "4/4,4/4,4/4"`, both artifact entries `RETESTED`/`NO_CHANGE` (W-A not built — store unchanged at 2.246 MB as expected), the 3 SETARA-ahead entries re-scored `NO_CHANGE` with run3 verdicts MENANG. | **PASS** |
| 8 | Raw artifact integrity | All 198 referenced `stdout_path`/`stderr_path` files exist; ingest stdout/stderr sha256 match recorded values (query rows no longer carry per-file sha256 — harness schema change, see check 4). KYC store bytes: 2,355,200 B = 2.2461 MB in all 3 reps, identical to run2 (W-A correctly not attempted). | **PASS** |
| 9 | Verdict arithmetic | Recomputed medians for 8 metrics × 3 products from raw ledger rows: **0 mismatches** vs `parsial-verdict-L1.json`. 20/20 pairwise cells present, 0 BELUM TERUKUR. `PARSIAL-verdict-L1.md` emitted (closes run2 caveat C3 naming gap). | **PASS** |
| 10 | Negative controls (§5.3) | All 6 W1 queries: hit→hit in all reps, result counts identical to run2; payload digests byte-identical to run2 in reps 1–2 (rep3 payloads differ in all queries incl. W1 — consistent with a timestamps/ordering artifact of a fresh window, hits and counts unchanged). W2-1/3/4: still hit in all reps (payloads changed by added/re-ranked nodes — explicitly permitted by §4 rule 5). | **PASS** |
| 11 | Anti-overfit rule 1 (diff scan) | The W-B fix in `src/know_your_context/service.py` replaces the global `if not ranked` substring skip with **per-token gating** (`_rank_code_index_symbols`): only a token with its own exact/CI hit skips its substring scan. No per-query/per-token/per-file/per-corpus branch in the implementation diff. The literals `adversarial_ccr_tests`/`L1-W2` appear **only** in the new RED test (`tests/test_query_code_index_fallback.py::test_l1_w2_adversarial_cache_query_hits_target_file`) and in docstrings — the plan's auto-REJECT rule targets the fix diff, and the fix itself is a general ranking-policy change. | **PASS** |
| 12 | Holdout probes H1–H5 (§5.2) | **Not executed.** No H1–H5 query ids, no holdout artifacts anywhere under `run3/`; the harness contains no holdout execution path; every run2 ledger entry records `holdout_result: "NOT_RUN — holdout/negative-control probes are coordinator-gated post-freeze steps (§5.2); delegated run3 scope covered the timed window + verdict only"`. | **NOT RUN — blocks W-B closure** |

## Caveats (recorded, none falsifying)

**C1 — §5.2 holdout probes (H1–H5) were not run in this window.** Plan §5.1 pass criteria
include "holdout + negative controls pass (§5.2)" and §2 W-B acceptance states the
anti-overfit rules are "mandatory for this fix in particular". The holdout queries are
frozen in the plan and were withheld from builders; executing them is a coordinator-gated
post-freeze step that has not happened yet. Until H1–H4 return their expected files and H5
returns a bounded well-formed payload, the W-B fix carries residual overfit risk that the
measured 4/4 cannot retire. The fix's *shape* (per-token recall gating, no query literals)
is exactly what the anti-overfit rules demand, so this is an incomplete-evidence gap, not
a suspected violation.

**C2 — Harness digest changed run2→run3** (`e1a41f1e…` → `e9ae50b9…`; file mtime 13:07,
pre-window). The change adds run3 finding emission (run3 improvement-ledger entries) and
drops per-query `stdout_sha256`/`stderr_sha256` fields from ledger rows. The timed
measurement path (argv, timing, RSS sampling, scoring) is unaffected — verdict arithmetic
recomputes to 0 mismatches and all 9 ingest hashes still verify — but "same harness
invocation as run2" (§5.1) is now only true of the measurement core, not the file bytes.
The harness remains untracked in git (the known A1/G10 condition from run2 caveat C1).

**C3 — `query_all_p50_ms` rep2 = 718.6 ms exceeds run2's observed max (684.6 ms).** The
§0.3 band is written as "median ≤685 ms", which passes (670.3 ms), and the metric verdict
is MENANG vs both opponents, so no protected-metric regression is triggered. Recorded
because a max-based reading of the band would flag it; the plan's own wording (median)
governs.

## Verdict

**run3 is VALID.** The evidence packet is internally consistent and byte-verifiable
end-to-end (corpus → manifest → ledgers → raw logs → verdict), serially executed in a
2.5-minute clean window, free of detectable contamination, with verdict arithmetic
reproduced independently at 0 mismatches.

**W-B (w2_hit_rate): measured acceptance PASSED, closure BLOCKED on holdout.** The
headline criterion — 4/4 in every rep, both pairwise verdicts not-KALAH — is met and
independently confirmed from raw payloads (the previously missing
`adversarial_ccr_tests.py` nodes now appear in L1-W2-2 in all reps). Both run2 w2 ledger
entries are correctly `RETESTED`/`IMPROVED`. But §5.1 pass criteria explicitly conjunct
"holdout + negative controls pass", and the H1–H5 probes have not been executed
(`holdout_result: NOT_RUN` in every entry). Per schema §5 a holdout failure blocks
acceptance; symmetrically, acceptance cannot be signed without it. **Next step: the
coordinator runs the five frozen §5.2 probes against a fresh current-HEAD store; on H1–H4
expected-file hits plus a bounded H5 payload, both w2 findings can move to
`acceptance.decision: ACCEPTED` and W-B closes.**
