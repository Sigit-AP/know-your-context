# L1 run9 Independent Verification

**Date:** 2026-11-26
**Verifier:** independent subagent (not the run9 operator); read-only — no benchmark executed, no code changed, no commit
**Scope:** verify L1 run9 from the raw rows and files under `.cache/competitive-acquisition/benchmarks/L1/run9/`, against `docs/research/l1-run4-gate.md` §3 (pass criteria) and §4 (declaration rule), per `AGENTS.md` invariant 1 (benchmark honesty, fail-closed).
**Output:** this file only.

**Supersedes:** the 06:05:53Z version of this file, which recorded "INVALID — evidence absent". That version was written **before** the window opened (run9 ran 06:42:26–06:46:34Z) and is **retracted**: its evidence-absence table is factually obsolete. Its verdict (INVALID, §4 not permitted) happens to coincide with the measured verdict below, but for entirely different reasons — absence versus measured host contamination. Everything below is recomputed from raw rows.

## Verdict

**run9: INVALID — evidence present and structurally complete, but no claim may be made.** The §3.4 integrity checks pass (9 cells, unique keys, 9/9 exits 0, digests pinned, serial window, contamination block recorded). The invalidation is *measurement*, not paperwork: every wall, CPU-second and latency cell was produced on a host running 1.60–1.85× slower than run8 (pre-window probe legs: 1.49–1.52×), and the same inflation hit both third-party products. Per `AGENTS.md` invariant 1 an INVALID run supports no metric claim, so T1/T3 are recorded and withheld.

**§4 equivalent-or-better: NOT PERMITTED — neither blanket nor honest-partial.** Three independent blocks: (b) the artifact-vs-graphify cell is still behind even on the recorded numbers; (c) T3 comes from an INVALID window; (d) P5/P6/P7 are out of band as measured and P9 is red on three pre-existing, non-v8 gate failures.

---

## 1. Evidence root: what exists

| artifact (gate §3.4 shape) | present | check performed |
|---|---|---|
| `run-manifest.json` | yes | digests, `serial`, `concurrency: 1`, contamination block, product hashes |
| `ledger-{kyc,graphify,codegraph}.jsonl` | yes | 3 rows each, 9 total; recomputed in-code |
| `raw/` | yes | **306 files** = 9 cells × 34 (2 ingest + 10 queries × 2 + 6 solo × 2) — exact match to the declared fan-out |
| `stores/` | yes | per-rep `kyc.sqlite3` + `codegraph/`, `graphify/` trees; schema v8 in all reps; created in-window (`codeintel-cache.json` 06:42:43), re-touched by holdout afterwards (`kyc.sqlite3` 06:48:19) |
| `ps-snapshot-pre-run.txt` | yes | 181 process rows; sha256 matches the manifest |
| `console.log` | yes | 9 cell lines, monotonic, no interleave |
| `holdout/` (H1–H5 + summary) | yes | 15 executions, all on run9 stores |
| `host-throughput-gate.jsonl` | yes | 24 probe rows + `WINDOW_START`/`WINDOW_END` marks |
| `classification.json`, `evidence.json`, `PARSIAL-verdict-L1.md`/`.json`, `product-identity.json` | yes | cross-read against ledgers |
| `improvement-ledger-{graphify,codegraph}.jsonl` | yes | 1 open finding / 0 rows |
| `attempt1-contaminated/`, `attempt2-invalid-drift/` | yes | archived with their own ledgers; excluded from the main ledgers (see §4) |

**19/19 file digests in `evidence.json` match bytes and sha256 on disk.** Command: recomputed `sha256` + `stat` for every entry in `evidence.json["digests"]` — 19 ok, 0 mismatched, 0 missing.

## 2. Every claim, recomputed from raw rows

Medians are `statistics.median` of the 3 reps; bands are min–max. All values recomputed from `ledger-*.jsonl`, not copied from prose.

| claim (builder/report) | recomputed | status |
|---|---|---|
| kyc `ingest_artifact_mb` 0.7812 [0.7812–0.7852] | **0.78125** [0.78125, 0.78515625] | reproduces |
| codegraph artifact 0.8635 | **0.8634996** (three reps bit-identical) | reproduces |
| graphify artifact 0.7375 | **0.7375364** (three reps bit-identical) | reproduces |
| kyc `query_peak_agg_rss_mb` 39.00 [38.95–39.11] | **39.0039** [38.9531, 39.1094] | reproduces |
| kyc `ingest_wall_s` 4.631 [4.438–5.200] | **4.6311** [4.4382, 5.1998]; vs P5 ≤ 3.29 → **FAIL, +40.8%** | reproduces |
| `w1` 1.0 / `w2` 1.0 | 6/6 and 4/4 in all 9 cells, recomputed from `per_query` | reproduces |
| `error` 0 / `sigkill` 0 | 0/0 across 90 queries and 9 ingests; 0 timeouts | reproduces |
| `query_all_p50` 1021 ms | **1021.28** [971.6, 1030.2]; vs P6 ≤ 685 → **FAIL, +49.1%** | reproduces |
| `solo_w1_p50` 994.2 ms | **994.18** [737.5, 1046.6]; vs P7 ≤ 723 → **FAIL, +37.5%** | reproduces |
| CPU inflation x1.617 / x1.618 / x1.698 (kyc/graphify/codegraph vs run8) | **1.6171 / 1.6187 / 1.6983** | reproduces |
| "artifact bytes x1.000 and RSS x0.999 vs run8" (all products) | kyc artifact 1.000, **codegraph artifact 1.0045**; RSS: kyc 0.9994, **graphify 1.0007, codegraph 1.0032, kyc ingest peak 1.0055** | **overstated — see §3.1** |
| 24 logged probes, all `in_band=false` | 24 probe rows, 24/24 `in_band=false` | reproduces (but see §3.2) |
| holdout H1–H5 × 3 reps = 15/15 PASS | **15/15**, 0 non-zero exits, result counts 5/4/10/10/11 identical across reps | reproduces |
| codegraph improvement ledger 0 rows | file is 0 bytes, sha256 `e3b0c442…` (empty) | reproduces |
| graphify ledger 1 open finding `F-run9-graphify-ingest_artifact_mb` | 1 row, `status: OPEN`, medians 0.78125 vs 0.7375364 (+5.93%) | reproduces |

Independent recomputation checks that do not exist in the builder's prose:

- **Per-query p50 reproduced 9/9** — nearest-rank `ceil(n/2)` over each cell's 10 `wall_ms` values matches the stored `query.all.p50_ms` to <1e-6; solo-W1 p50 reproduced 9/9 the same way over 6 values.
- **`w1`/`w2` counters reproduced 9/9** from `per_query` workload tags; no cell claims a hit it does not have.
- **Per-rep spread is wide on the latency cells** — kyc `solo_w1_p50` ranges 737.5 → 1046.6 ms (a 31% span) across reps, so P7's median is a weak statistic here; all three reps are still above 723 ms, so the FAIL does not depend on the median.

## 3. Discrepancy register (both values stated, nothing reconciled)

### 3.1 "Every deterministic metric is ×1.000" is median-only, and wrong for codegraph

| metric | run8 | run9 | ratio |
|---|---|---|---|
| kyc artifact (median) | 0.78125 | 0.78125 | 1.0000 |
| graphify artifact | 0.7375364 | 0.7375364 | 1.0000 |
| **codegraph artifact** | **0.8595934** | **0.8634996** | **1.0045** (+0.45%) |
| kyc query peak agg RSS | 39.0273 | 39.0039 | 0.9994 |
| graphify query peak agg RSS | 47.0078 | 47.0430 | 1.0007 |
| codegraph query peak agg RSS | 140.6445 | 141.1016 | 1.0032 |
| kyc ingest peak RSS | 64.7227 | 65.0781 | 1.0055 |

Additionally, **kyc's `artifact_mb` is not byte-reproducible**, only page-quantised: across run7/run8/run9/attempt1/attempt2 the observed values are 0.7734375, 0.77734375, 0.78125, 0.78515625, 0.7890625 (4 KiB steps, ±1%). The kyc *median* matching run8 at 0.78125 is a coincidence of two medians landing on the same page count, not proof of determinism; run7's median was 0.78515625. The opponents' artifacts are genuinely bit-identical (single composite file).

This does not change the conclusion — a ≤0.5% deterministic drift against a +60–70% timing drift is two orders of magnitude apart — but the report's phrase "every deterministic metric (artifact bytes, peak RSS, hit rates, error counts) is 1.000x run8" is not what the rows say, and `classification.json` itself records `ingest_artifact_mb_codegraph: 1.003`.

### 3.2 The 24 probes corroborate the kyc leg only; the codegraph legs never left their band

`/tmp/gate_probe.py` (still on disk) defines `in_band` as the AND of four absolute thresholds measured on a fresh stage of the same 100-file corpus: `kyc_cpu ≤ 3.05`, `kyc_wall ≤ 3.30`, `cg_cpu ≤ 6.3`, `cg_wall ≤ 5.9` — i.e. roughly run8 + 12–17% headroom.

| probe leg | range over 24 probes | threshold | rows over |
|---|---|---|---|
| `kyc_cpu` | 3.28 – 4.22 (median 3.68) | ≤ 3.05 | **24/24** |
| `kyc_wall` | 3.39 – 4.35 (median 3.85) | ≤ 3.30 | **24/24** |
| `cg_cpu` | 4.30 – 6.07 (median 4.99) | ≤ 6.30 | **0/24** |
| `cg_wall` | 3.49 – 5.07 (median 4.03) | ≤ 5.90 | **0/24** |

So "`in_band=false` on every one" is true but is driven entirely by the kyc legs. The codegraph probe legs were *inside* their thresholds on every row — including the `postwindow` probe taken right after `WINDOW_END` at 06:46:34Z, following a codegraph cell that measured 9.47 CPU-s / 8.80 s. The probe's codegraph stage is also not work-equivalent to the harness's codegraph cell: probe `cg/kyc` CPU ratio is 1.34, while the harness measures 2.13 (run8) and 2.24 (run9). **Both values stand**: probe codegraph 3.49–5.07 s vs harness codegraph cells 7.00–10.59 s. The probes are a valid control for kyc and an uncalibrated one for codegraph — the report's "probes bracket the swing" overstates their coverage. Probe rows also carry no timestamps; their position before/after the window is established only by file order and the two mark lines.

### 3.3 "Identical across products" is a 5% spread

The CPU ratios reproduce exactly (1.6171 / 1.6187 / 1.6983) but are not identical: codegraph sits 5.0% above kyc. That is still consistent with one common factor, and well inside the between-run noise of these cells, but the register should say "1.62–1.70×" rather than "identical".

### 3.4 `contamination.clean = true` is a three-string blocklist, not a quiet-host proof

`contamination_snapshot()` (`bench/competitive/runners/l1_baseline.py:985`) greps `ps -eo pid,ppid,comm,args` for exactly `pytest`, `graphify watch`, `codegraph daemon`. The captured snapshot is written at `cmd_run` entry, so it **contains the harness's own launcher** (PID 2299765, `l1_baseline run --run-id run9`) and the bash wrapper that ran the pre-window probe — a "pre-run" snapshot taken with the run already alive. No pytest or competitor daemon appears beyond that, and nothing else in the 181-row snapshot is a measuring process; but `clean=true` here means "blocklist did not hit", which is materially weaker than gate §2's "nothing else measures on this 2-core host". The two archived attempts also carry `clean=true, contaminants=[]` — including `attempt1-contaminated/`, which the operator voided as contaminated — which demonstrates the flag cannot discriminate.

## 4. Integrity checks (all recomputed)

| check (gate §3.4) | result |
|---|---|
| 9 cells, unique keys | 9 rows; 9 unique `(product, repetition)`; 3 per product |
| 9/9 ingest exits 0, all query exits 0 | 9/9 and 90/90 = 0 |
| errors / timeouts / sigkill | 0 / 0 / 0 across all rows |
| serial, not interleaved | order kyc→graphify→codegraph × 3; **min inter-cell gap 0.0614 s, overlaps 0** |
| fan-out matches manifest | 100 files staged per product (300 total); 10 queries/cell, 6 W1 + 4 W2 |
| corpus / workload / harness digests | `225a9f7a9b0a…`, `2d61b086c047…`, `e9ae50b9de55…` — equal to the run7 and run8 pins and to all 9 rows |
| contamination block | `clean=true`, `contaminants=[]`, snapshot sha256 `4908d764…` **matches the file on disk** (with §3.4 caveat) |
| fresh stores | schema v8 in all three reps; 20 tables / 45 files / 2 607 symbols / 2 750 edges identical per rep |
| archived attempts excluded | main ledgers: 3 rows each, all `started_utc` 06:42:26–06:46:04, all raw paths under `run9/raw/`, **zero** references to `attempt1`/`attempt2`; each attempt keeps its own ledger copy; attempt windows (06:09–06:14, 06:17–06:22) precede run9 by 20+ minutes |
| holdout on fresh stores | 15/15 PASS; every `store` field points at `run9/stores/kyc/rep{1,2,3}/kyc.sqlite3`, mtimes 06:48:19–06:48:28Z (**after** the window closed at 06:46:34Z) |

**One non-determinism worth recording:** the 4 W2 `payload_sha256` values differ from run8 in all three reps even though `payload_bytes` and `result_count` are identical (3 784 / 3 828 / 3 917 / 4 020). Diff cause is a fresh `audit_event_id` UUID per response; the rest of the payload is byte-identical. W2 payload digests are therefore not run-stable, and "deterministic metrics" must not be read as byte-identical query output.

## 5. Is the host attribution supported?

**Yes, for the conclusion that no claim may be made; yes, with one stated limit, for "host, not a KYC code regression".**

Evidence for the attribution:

1. **Two products with no shared code inflate by the same factor.** graphify 0.9.95 (Python) ×1.6187 CPU and codegraph 1.6.2 (Node) ×1.6983 CPU over run8, in the same window. No KYC change can slow either.
2. **KYC shows no excess over the opponents.** ×1.6171 — the *lowest* of the three. A kyc-specific regression would have to sit on top of the host factor and push kyc's ratio above the opponents'; it does not.
3. **KYC's share of total CPU is unchanged**: kyc 0.2284 of the three-product CPU sum in run8 → 0.2229 in run9; kyc/graphify CPU ratio 0.8017 → 0.8009; kyc/codegraph 0.4694 → 0.4470 (kyc relatively *faster*, not slower).
4. **Deterministic outputs are unchanged** (§3.1, ≤0.5%), so the same work was performed, just slower.
5. **The harness is byte-identical** to run7/run8 (`e9ae50b9…`), so the measurement code did not change. The kyc `executable_sha256` is also identical across run7/8/9, but that hashes only the console-script entry point (editable install), so it is **not** evidence the Python code was frozen — `src/know_your_context/store.py` mtime is 2026-11-26 04:23Z and `service.py` 2026-11-25 22:41Z, both *after* run8's window. The argument rests on (1)–(4), not on a binary hash.
6. **The degradation predates the window.** The `prewindow` probe at 06:41:07Z measured kyc 3.97 CPU-s / 4.30 s against run8's in-window 2.618 / 2.885 (×1.52 / ×1.49), and run9's cells landed at 4.23 / 4.63. The two voided attempts (06:09–06:22) were already 1.4–2.1× run8. The host was slow for at least 37 minutes across three attempts, not just inside run9.

The limit: the probe evidence is kyc-only (§3.2). The cross-product symmetry in (1)–(3) is what carries the codegraph/graphify side, and it is strong, but the probe file alone would not have established it. Applying the kyc probe factor (×1.52 CPU) to run8's codegraph cell predicts 8.46 CPU-s against 9.47 observed — the right order, not a tight fit.

**Consequence for the verdict:** the classification in `classification.json` (INVALID, claim withheld) is the correct fail-closed outcome. The alternative reading — VALID with P5/P6/P7 FAIL → finding `REGRESSED` → rollback — would attribute a host artifact to KYC and revert working code.

**Governance defect found while verifying:** the gated window was never gated. The launcher chain (visible in the ps snapshot) is `gate_probe.py prewindow | tee -a host-throughput-gate.jsonl && echo WINDOW_START && l1_baseline run`, with no check of `in_band` anywhere — the run started unconditionally after a probe that already reported `in_band=false`, and the "window is void before it starts" rule in the report exists only on paper. A retry precondition that cannot stop the window is not a precondition; the next window needs the probe result to exit non-zero before `WINDOW_START` is written.

## 6. Gate criteria (gate §3.1–§3.2), on the recorded numbers

| # | metric | threshold | run9 | as measured |
|---|---|---|---|---|
| T1 | kyc `ingest_artifact_mb` vs codegraph | < 0.852 MB | 0.78125 | PASS as measured — **claim withheld (INVALID)** |
| T2 | kyc `ingest_artifact_mb` vs graphify (stretch) | ≤ 0.74 MB | 0.78125 (+5.93% vs 0.73754) | **FAIL — recorded open cell** |
| T3 | kyc `query_peak_agg_rss_mb` vs graphify | ≤ 47.0 MB | 39.0039 | PASS as measured — **claim withheld (INVALID)** |
| P1 | `w1_hit_rate` | 1.0 (6/6) | 1.0 every rep | PASS |
| P2 | `w2_hit_rate` | 1.0 (4/4) | 1.0 every rep | PASS |
| P3 | `query_error_rate` | 0 | 0 | PASS |
| P4 | `query_sigkill` | 0 | 0 | PASS |
| P5 | `ingest_wall_s` | ≤ 3.29 s | 4.631 | **FAIL, +40.8%** |
| P6 | `query_all_p50_ms` | ≤ 685 ms | 1 021.3 | **FAIL, +49.1%** |
| P7 | `solo_w1_p50_ms` | ≤ 723 ms | 994.2 | **FAIL, +37.5%** |
| P8 | `ingest_peak_rss_mb` | ≤ 81 MB | 65.08 (80.3% of limit) | PASS |
| P9 | frozen pins + repo gates | green | 3 non-v8 failures (§7) | **FAIL** |

Note on the verdict table: `PARSIAL-verdict-L1.md` / `parsial-verdict-L1.json` score artifact-vs-graphify as `SETARA`. That is the runner's mechanical band — `METRICS["ingest_artifact_mb"]["floor"] = 1.0` (`l1_baseline.py:71`) makes the tolerance 1.0 MB, so two sub-1 MB artifacts are always "equal". Gate §3.1 T2 says the opposite in words: *"Below 0.852 but above graphify's run4 median → still KALAH vs graphify, recorded honestly as a remaining open cell."* The improvement ledger is the honest record here (open finding, KYC behind); the PARSIAL cell should be read as `SETARA (behind)` and not as a measured tie.

## 7. §4 declaration rule — explicit answer

| clause | required | run9 state |
|---|---|---|
| (a) | W-B ACCEPTED | **true** — holdout 15/15 PASS on fresh run9 stores (§4) |
| (b) | both artifact findings retest not-KALAH | **not established** — T2 still behind (0.78125 vs 0.73754); T1 is withheld because the run is INVALID |
| (c) | W-C finding closed (T3 or T4) | **not established** — T3 measured 39.00 ≤ 47.0, but from an INVALID window, so unclaimable |
| (d) | zero protected regressions + N1–N4 | **red** — P5/P6/P7 out of band as measured (host-confounded), P9 red on three non-v8 failures |

**§4 equivalent-or-better is NOT permitted — blanket and honest-partial both.** The decisive clause is (b): even if the 2-core host had been in band and every number above were claimable, KYC at 0.78125 MB is still 5.93% larger than graphify at 0.73754 MB, so T2 remains an open behind-cell and §4's own arithmetic ("a KALAH cell blocks equivalent-or-better overall") forbids the blanket claim. (d) independently forbids any declaration at all, because a failed protected metric or gate means no declaration of any kind. Thresholds were not weakened anywhere in the run9 artifacts; the only softness found is the PARSIAL floor noted in §6, which argues *for* a worse verdict, not a better one.

## 8. The three known non-v8 gate failures — do they still stand?

Yes, same three, none of them a v8/L1 regression. Verified today, by execution where cheap:

| # | test id | state now | how checked |
|---|---|---|---|
| ① | `tests/competitive/test_verify_materialized.py::test_real_l1_corpus_if_present` | **FAIL** | re-executed: fails. Independent recomputation: the untracked host artifact `.superpowers/finish-loop/wave5/corpus-L1/L1` holds 100 manifest files = **677 295 B / 15 448 loc**, against the admitted plan's **1 307 413 B / 16 860 loc**. The verifier imports zero `know_your_context`; the files hash-match each other but they are a different, smaller corpus |
| ② | `tests/test_acceptance_e2e.py::TestNoHermesSourceModification::test_hermes_source_tree_is_unmodified` | **FAIL** | re-executed: `install-tree HEAD 9b203a66c0a02ea63f5982647d31a08155afadd2 is not the pinned release v0.22.5 (bf0203a794a07aac3ff764972ab9087baa4e4f4e)`; `git describe` = `v0.22.5-1-g9b203a66c0` — one local provider-wizard commit on top of the tag, in an external tree |
| ③ | `tests/test_hardware_stress.py::Test…::test_scaling_up_1_to_10_agents` | **FAIL (recorded)** | name confirmed at `tests/test_hardware_stress.py:249`; assertion is `medium_throughput ≥ low_throughput × 1.1` for 10 agents vs 1 on a 2-core box (manifests record `cpu_count: 2`), i.e. structurally GIL-bound. **Not re-executed by me** — its fixture builds 10 MB/500 MB/2 GB stores and would add load to the host under test |

The operator's full-suite figure for run9 (17 240 passed / 3 failed / 1 skipped) is **recorded, not independently reproduced** here: re-running the full 17k-test suite was out of scope. Two of the three failures are independently re-confirmed above; the third is confirmed by name and mechanism only.

Positive signal worth recording for the next window: the four read-path files that carried run8's §4 block were re-run at this HEAD — `tests/test_webview.py`, `tests/test_retrieval_v2_fts.py`, `tests/test_retrieval_v2_lookup.py`, `tests/test_ops_migrate.py` → **292 passed, exit 0** (41.8 s). run8's FTS/webview regression (456 failed / 162 errors) does not reproduce at this tree.

## 9. What a claimable run10 needs

1. **A gate that stops.** `gate_probe.py` result must abort before `WINDOW_START` (non-zero exit on `in_band=false`), with a minimum of two consecutive in-band probes bracketing the window; otherwise the run is void by construction.
2. **A per-product probe.** The current probe under-measures codegraph by ~1.6× relative to the harness (probe `cg/kyc` 1.34 vs harness 2.13–2.24), so it cannot certify codegraph. Calibrate a codegraph probe against a run8-band window before trusting it.
3. **A real quiet-host check.** Extend `contamination_snapshot()` beyond three substrings (any `pytest`/`node`/`python` process that is not the harness lineage, plus load average), and capture the snapshot *before* the launcher is exec'd or explicitly exclude its own PID tree.
4. **Same numbers, same corpus** — corpus `225a9f7a…`, workload `2d61b086…`, harness `e9ae50b9…` are pinned and matched here; nothing in run9 needs re-pinning.
5. **Honest PARSIAL labelling** — artifact cells below the 1.0 MB floor should carry `SETARA (behind)` when KYC is nominally behind, matching the improvement ledger.

Until then: run9 makes no claim, and the §4 prohibition stands on the run9 numbers as measured and on three pre-existing gate failures.

## Scope compliance

Docs-only verification. No benchmark executed, no source changed, no commit. Commands that ran: `sha256sum`/`stat` over `evidence.json` digests, in-code recomputation over `ledger-*.jsonl` for run7/run8/run9, `ps` snapshot and `host-throughput-gate.jsonl` analysis, `git rev-parse`/`git status`, and two read-only pytest invocations (4 read-path files → 292 passed; 2 named gate tests → 2 failed, both in §8; the hardware-stress test was not run). Sources read: `AGENTS.md`, `l1-run4-gate.md` §3/§4, `l1-run9-report.md`, `l1-run8-verification.md` (also stale on its face — run8's evidence root now exists with 9 rows; out of scope here), `run{7,8,9}/run-manifest.json`, all nine `ledger-*.jsonl`, `evidence.json`, `classification.json`, `parsial-verdict-L1.{json,md}`, `PARSIAL-verdict-L1.md`, `host-throughput-gate.jsonl`, `console.log`, `ps-snapshot-pre-run.txt`, `holdout/holdout-summary.json`, `improvement-ledger-*.jsonl`, `attempt*/`, `/tmp/gate_probe.py`, `bench/competitive/runners/l1_baseline.py` (`contamination_snapshot`, `pairwise_verdict`, `METRICS`).