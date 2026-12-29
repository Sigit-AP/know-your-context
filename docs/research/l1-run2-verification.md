# L1 run2 — independent verification

**Scope:** independent, read-only verification of the L1 run2 benchmark evidence at
`.cache/competitive-acquisition/benchmarks/L1/run2/`. Verifier did not author the run, the
harness, or the verdict. No benchmark commands were re-run for measurement; all checks below
are read-only recomputation (digests, JSON parsing, timestamp arithmetic) over the artifacts
as they exist on disk.

**Overall classification: VALID — with three recorded caveats (C1–C3, none falsifying).**

Every closure criterion that exists as an artifact checks out byte-for-byte. The caveats
concern artifacts that do not exist (`run-freeze.json`, `PARSIAL-verdict-L1.md`) and one
intake-rule mapping deviation; none of them undermine the measured evidence itself.

## Evidence table

| # | Criterion | Check performed | Result |
|---|---|---|---|
| 1 | Wave6 closure artifacts present | `product-identity.json`, `query-manifest-L1.json` (schema `competitive-quality-query-manifest.v1`, 10 queries = 6 W1 + 4 W2, budget 1024), `query-resolvability.json` (11 accepted targets, per-product probe exits 0), `fan-out-report.json` (300 checked files, 0 mismatches, `excluded_files: ["manifest.json"]`) all present under `benchmarks/L1/`. Harness = `bench/competitive/runners/l1_baseline.py` (not the planned `loop/l1_harness.py` name — see C3). | **PASS** |
| 2 | Freeze digest reproducible | Recomputed `git-blob-path-sha256-v1` over the corpus root (path bytes + NUL + sha256(content), byte-sorted, root `manifest.json` excluded): `225a9f7a9b0a494f73c3fae795b70b97fb1b6d9cee4fb035129d96ea04719dc0`, 100 files / 1,307,413 B / 16,860 LOC. Matches `run-manifest.json ctx.corpus_sha256` and `fan-out-report.json tree_digest` exactly. | **PASS** |
| 3 | `manifest.json` excluded | Absent from all three staged input trees (`inputs/{kyc,graphify,codegraph}`); each staged tree rehashes to the corpus digest over exactly 100 files. Fan-out report records the exclusion explicitly. | **PASS** |
| 4 | Graphify outputs outside input | Zero `graphify-out/` paths under `inputs/graphify/`; all three `graph.json` artifacts live under `run2/stores/graphify/rep{1,2,3}/graphify-out/`. Zero `.codegraph/` under `inputs/codegraph/`; CodeGraph artifacts live under `run2/stores/codegraph/rep<N>/input/.codegraph/` (per-rep copied input tree, artifact bytes 893,157 B = 0.851781 MB, matches ledger `artifact_mb`). | **PASS** |
| 5 | Budget limitation declared | `run-manifest.json budget_limitations.codegraph_w2`: "CodeGraph has no token-budget flag; --limit 10 (result count) used instead. Comparability limitation recorded." (Absent from run1's manifest — added in run2, closing blocker B4 of `l1-benchmark-review.md`.) | **PASS** |
| 6 | Intake ledger schema v1 | `improvement-ledger-{graphify,codegraph}.jsonl` present; every entry carries `schema: "competitor-improvement-finding.v1"` with the full block set (`comparison` incl. corpus/harness/workload digests, `metric_registration`, `raw_evidence`, `status`, lifecycle blocks). Counts: graphify 3, codegraph 4. Mapping deviation vs the §7 intake rule: see C2. | **PASS (schema)** |
| 7 | All cells exit 0 | All 9 cells (3 products × 3 reps): ingest `exit=0`, `timed_out=false`, `sigkill=false`; all 90 queries `exit=0`, no `sigkill`, `error_count=0` per rep; all 54 solo-W1 probes `exit=0`, `timed_out=false`. | **PASS** |
| 8 | Ledger row counts | `ledger-{kyc,graphify,codegraph}.jsonl`: exactly 3 rows each, reps {1,2,3}, zero duplicate `(run_id, level, corpus_sha256, workload_id, product, repetition)` join keys. | **PASS** |
| 9 | Corpus digest match | Every ledger row's `corpus_sha256` = `225a9f7a…19dc0` = manifest = recomputed digest. `workload_id` = `2d61b086…b3a6e` = sha256 of `query-manifest-L1.json` (recomputed) in all rows and manifest. `harness_sha256` = `e1a41f1e…7601` = sha256 of `bench/competitive/runners/l1_baseline.py` (recomputed). | **PASS** |
| 10 | Serial reps | Cell intervals from ledger timestamps: 12:47:52→12:50:40 UTC, order kyc1→graphify1→codegraph1→kyc2→…→codegraph3, zero overlaps across all 9 cells; `serial: true`, `concurrency: 1` in manifest. | **PASS** |
| 11 | Contamination clean | `ps-snapshot-pre-run.txt` sha256 = `ade82b82…97b3` matches manifest `contamination.snapshot_sha256`; `clean: true`, `contaminants: []`. Independent scan of the 191-line snapshot: no `pytest`, no `codegraph` daemons, no `graphify watch`; the only benchmark-related process is the harness itself (`python -m bench.competitive.runners.l1_baseline run --run-id run2`) plus its parent shell — expected, since the snapshot is taken by the runner at window open. | **PASS** |

## Additional independent recomputation (beyond the checklist)

- **Verdict arithmetic.** Recomputed median/min/max for all 10 metrics × 3 products from the
  raw ledger rows (including `solo_w1_p50_ms` from `solo_w1_stats`, error rate from
  `error_count/10`, hit rates from `w1.hits/n` and `w2.hits/n`). **0 mismatches** against
  `parsial-verdict-L1.json`.
- **Raw artifact integrity.** Verified all 198 referenced `stdout_path`/`stderr_path` files
  exist and match their recorded `*_sha256` (9 ingest + 90 query + 90 query-stderr + 9
  ingest-stderr). **0 mismatches, 0 missing.**
- **Verdict matrix sanity.** 10 metrics × 2 opponents = 20 pairwise verdicts, all present;
  KALAH cells: `ingest_artifact_mb` (×2), `w2_hit_rate` (×2, KYC 0.75 vs 1.0 both opponents);
  no combined/across-level figures; PARSIAL naming preserved in the filename.
- **Cross-run consistency.** run2 KYC `w2_hit_rate` = 0.75 (3/4 W2 hits in every rep),
  identical to run1 — stable, not a run2 regression. Harness digest changed run1→run2
  (`d78d67…` → `e1a41f…`), consistent with the added budget-limitation declaration; the
  harness file is untracked (`bench/competitive/` is `??` in git status), which is the known
  A1/G10 condition — see C1.

## Caveats (recorded, none falsifying)

**C1 — `run-freeze.json` (G10) does not exist anywhere in the repository.** The plan
(`next-benchmark-wave.md` §0.2) requires a content digest of the dirty tree plus a
coordinator ruling on ambiguity A1 before the timed window. Run2 proceeded without it. The
practical exposure is bounded: the harness is pinned per-run by `harness_sha256` in every
ledger row (recomputed: matches `l1_baseline.py` byte-for-byte), and the corpus/workload are
pinned by digest. What is *not* frozen is the rest of the dirty tree, so "exactly what else
was on disk during the window" is not independently reconstructable. This is a process-gap
against the plan's gate ordering, not evidence of contamination (criterion 11 is clean).

**C2 — Intake-ledger metric selection deviates from the §7 intake rule.** Rule: every KALAH
cell + every SETARA cell where KYC is nominally behind generates exactly one entry.
Recomputed expectation from the verdict matrix: graphify → {`ingest_artifact_mb` KALAH,
`query_peak_agg_rss_mb` SETARA-behind (51.66 vs 47.11), `w2_hit_rate` KALAH}; codegraph →
{`ingest_artifact_mb` KALAH, `w2_hit_rate` KALAH}. Actual ledgers: graphify has
`solo_w1_p50_ms` instead of `query_peak_agg_rss_mb`; codegraph additionally includes
`ingest_wall_s` and `solo_w1_p50_ms` (both SETARA with KYC nominally *ahead* on median:
2.97 s vs 4.64 s; 713 ms vs 745 ms). Net effect: one missed nominal-behind cell
(`query_peak_agg_rss_mb` vs graphify), two entries whose statements read "SETARA" where KYC
is not behind. Schema v1 conformance itself passes for all 7 entries. Impact: intake
completeness/fidelity issue for the improvement loop, not a measurement-validity issue.

**C3 — Plan-vs-implementation naming.** The plan names the harness `bench/competitive/loop/l1_harness.py`
and scorer `bench/competitive/score.py`; the actual runner is
`bench/competitive/runners/l1_baseline.py` with `parser_version`/`scorer_version`
`l1-baseline.v1`, and no `score.py` exists. The emitted row contract matches the §3 field
set (run/level/product/repetition, corpus + workload + harness digests, host id, ingest
wall/cpu/rss/artifact/exit, per-query wall/exit/hit/payload digests, aggregates, raw
paths + hashes), so this is a naming deviation, not a contract deviation. Also:
`PARSIAL-verdict-L1.md` (the human-readable sibling that run1 has) has not been emitted for
run2; only the JSON verdict exists.

## Verdict

**VALID.** The run2 evidence packet is internally consistent, byte-verifiable end-to-end
(corpus → fan-out → manifest → ledgers → raw logs → verdict), serially executed, free of
detectable contamination, and honest about its one comparability limitation. C1–C3 are
recorded for the owner: C1 is a gate-ordering gap inherited from the plan's known A1
condition, C2 should be corrected before the improvement loop consumes the ledgers, C3 is
documentation hygiene.
