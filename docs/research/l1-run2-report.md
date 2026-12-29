# L1 run2 — official verdict report

**Run date:** 2026-11-25 (12:47:52 → 12:50:40 UTC)
**Run dir:** `.cache/competitive-acquisition/benchmarks/L1/run2/`
**Harness:** `bench/competitive/runners/l1_baseline.py` (sha256 `e1a41f1e…`, 21/21 l1_baseline tests green)
**Verdict: VALID_WITH_LIMITATIONS** — official L1 baseline (supersedes run1).

## Integrity evidence (all hard checks pass)

| Check | Expected | Observed | Status |
|---|---|---|---|
| Cells | 9 (3 products × 3 reps) | 9, unique ledger keys, no duplicates | OK |
| Ingest exits | 0, no timeout/sigkill | 9/9 exit 0 | OK |
| Query exits | 0 | 90/90 exit 0 + 54/54 solo-W1 exit 0 | OK |
| Queries per cell | 10 (6 W1 + 4 W2) | 10 in every row | OK |
| Query errors | 0 | `error_count=0` all rows | OK |
| Fan-out | 300 files, 0 mismatch | `checked_files=300, mismatches=0` | OK |
| Corpus digest | identical everywhere | `225a9f7a…19dc0` in manifest, fan-out, all 9 rows | OK |
| Workload digest | frozen manifest | `2d61b086…` (unchanged from run1) | OK |
| Pre-run contamination | clean | `contamination.clean=true`, snapshot saved | OK |
| Serial execution | no overlap | verified from started/ended_utc, 12:47:52→12:50:40 | OK |
| Wave6 closure artifacts | present | `L1/wave6/`: product-identity, fan-out-report, run-freeze, query-resolvability, tree-content-manifest | OK |

## Median + band (3 clean reps, PARSIAL)

| metric | kyc | graphify | codegraph | vs graphify | vs codegraph |
|---|---|---|---|---|---|
| ingest_wall_s | 2.97 [2.59–3.29] | 6.22 [5.83–7.26] | 4.64 [4.34–8.59] | MENANG | SETARA |
| ingest_peak_rss_mb | 80 [79.8–80.1] | 184 [184–185] | 302 [301–308] | MENANG | MENANG |
| ingest_artifact_mb | 2.25 [2.25–2.25] | 0.74 [0.74–0.74] | 0.85 [0.85–0.85] | KALAH | KALAH |
| query_all_p50_ms | 622 [534–685] | 937 [760–1030] | 839 [780–1050] | MENANG | MENANG |
| solo_w1_p50_ms | 713 [676–723] | 845 [707–1080] | 745 [734–973] | SETARA | SETARA |
| query_peak_agg_rss_mb | 51.7 [51.7–51.7] | 47.1 [47.1–47.1] | 141 [139–141] | SETARA | MENANG |
| w1_hit_rate | 1.0 | 1.0 | 1.0 | SETARA | SETARA |
| w2_hit_rate | 0.75 | 1.0 | 1.0 | KALAH | KALAH |
| query_error_rate | 0 | 0 | 0 | SETARA | SETARA |
| query_sigkill | 0 | 0 | 0 | SETARA | SETARA |

## Improvement-finding ledgers (KALAH + SETARA-behind cells)

- `run2/improvement-ledger-graphify.jsonl` — 3 entries: `ingest_artifact_mb`, `solo_w1_p50_ms`, `w2_hit_rate`
- `run2/improvement-ledger-codegraph.jsonl` — 4 entries: `ingest_wall_s`, `ingest_artifact_mb`, `solo_w1_p50_ms`, `w2_hit_rate`

## Limitations (carried from run1, unchanged)

(a) L2 host-inadmissible (RAM floor 4 GiB > 3.8 GiB MemTotal); (b) L3/L4 host-inadmissible (2 cores < 4); L4 corpus-insufficient; (c) L1 corpus documentation-heavy (4 `.py`, 0 `.ts`) — W1 target scarcity is corpus composition; (d) `query_peak_agg_rss_mb` degenerate at concurrency 1; (e) codegraph on node v24.16.0 behind shim (host node v26.12.1 unsupported); (f) KYC ingests 45/101 files (declared media-type filter: 41 `.md` + 4 `.py`); cross-product ingest metrics are per-product supported subsets; (g) CodeGraph W2 has no token-budget flag (`--limit 10` used — comparability limitation declared in run manifest).

## Stability note (§4.6)

5 opponent latency bands exceed the 5%-or-floor stability rule (`codegraph.ingest_wall_s`, `codegraph.query_all_p50_ms`, `codegraph.solo_w1_p50_ms`, `graphify.query_all_p50_ms`, `graphify.solo_w1_p50_ms`). Run1 had 4 comparable violations (`kyc.query_all_p50_ms`, `kyc.solo_w1_p50_ms`, `graphify.ingest_wall_s`, `codegraph.query_all_p50_ms`) — this is a **host noise property** (2-core shared box), not a run2 defect. Affected verdicts are reported with bands visible; the pairwise verdict function already folds `observed_noise_half_band` into tolerance, so wide opponent bands push toward SETARA (this is why `ingest_wall_s` vs codegraph moved MENANG→SETARA vs run1 despite KYC's median being faster). No rep was discarded: no contamination events occurred.

## Delta vs run1

Verdict changes: `ingest_wall_s` vs codegraph MENANG→SETARA; `solo_w1_p50_ms` vs graphify and vs codegraph MENANG→SETARA. All three are band-driven (opponent bands widened), not median regressions — KYC medians are stable or faster in run2. All other 17 cells identical to run1.

## Classification

**VALID_WITH_LIMITATIONS.** All hard integrity checks pass; every limitation above is disclosed beside the table per §6. Run2 is the official L1 baseline. Publication remains PARSIAL-only: no L1 headline, no cross-level aggregate, no Finish #2 acceptance claim.
