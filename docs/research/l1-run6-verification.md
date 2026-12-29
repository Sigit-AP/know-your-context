# L1 run6 Independent Verification

**Date:** 2026-11-25 · **Rewritten:** 2026-11-28 (UTC)
**Verifier:** independent subagent (not the run6 operator)
**Scope:** verify L1 run6 against `l1-run4-gate.md` §3 (pass criteria) and §4 (declaration
rule). Docs-only; no code changes, no re-run.

## Corrections — why this file was rewritten

The original version (written 2026-11-25T18:49:14Z) declared **"run6: INVALID — the run
does not exist"**, asserted there was no `run6/` directory, and asserted
`ls docs/research/ | grep run6` returned nothing.

Both assertions were false. The file was written **84 seconds before the run6 window
opened** (`run-manifest.json` `started_utc` = `2026-11-25T18:50:38.227844Z`). run6 ran to
completion at `18:53:17.716431Z` with 9 ledger rows, 9 stores and 306 raw files, and
`docs/research/l1-run6-report.md` was published at 18:56:16Z.

run6 is **INVALID — but for a measured reason, not for absence**: the v8 interning change
removed `symbols.node_id` while `analytics/code_intel_sql.py` still selected it, so all six
W1 `callers-of` queries per rep died with `sqlite3.OperationalError: no such column:
node_id`. w1_hit_rate 0/6, query_error_rate 0.6, and P5 ingest wall regressed past its
threshold. That is what the evidence says; "the run does not exist" is withdrawn.

## 0. Verdict

**run6: INVALID (measured).** 9 cells executed, 9/9 ingest exits 0, but 18 of 90 query
exits are non-zero (6 W1 queries × 3 reps), w1_hit_rate 0/6 in every rep, query_error_rate
0.6, and P5 `ingest_wall_s` 4.4139 s > 3.29 s.

**§4 equivalent-or-better declaration: NOT PERMITTED.** Condition (d) fails (P1, P3, P5
regressed). Per §4, a protected-metric regression permits no declaration of any kind.
Rollback of the W-A v8 interning is the pre-declared path (gate §5).

## 1. Window and identity

| item | value (from `run6/run-manifest.json` and every ledger row) |
|---|---|
| window (UTC) | `2026-11-25T18:50:38.227844Z` → `18:53:17.716431Z` (159.5 s) |
| cells | 9 (3 products × 3 reps) |
| serial / concurrency | `true` / `1` |
| corpus | `225a9f7a9b0a…19dc0` (admitted L1, 100 files / 1,307,413 B) |
| workload / harness | `2d61b086…b3a6e` / `e9ae50b9…41a8` |
| contamination | `clean: true`, snapshot sha256 `bce5c91ae5e7…` |
| raw artifacts | 306 files under `run6/raw/` |
| run report | `docs/research/l1-run6-report.md` (exists, 18:56:16Z) |

## 2. The nine cells — raw values

| cell | ingest exit | artifact (MiB / B) | ingest_wall_s | peak RSS MB | query err/10 | w1 | w2 |
|---|---:|---:|---:|---:|---:|---|---|
| kyc r1 | 0 | 0.7773438 / 815,104 | 4.5822 | 78.9727 | 6 | 0/6 | 4/4 |
| kyc r2 | 0 | 0.7773438 / 815,104 | 4.4139 | 78.9766 | 6 | 0/6 | 4/4 |
| kyc r3 | 0 | 0.7773438 / 815,104 | 4.0855 | 80.4844 | 6 | 0/6 | 4/4 |
| graphify r1 | 0 | 0.7375364 / 773,363 | 5.4420 | 184.3516 | 0 | 6/6 | 4/4 |
| graphify r2 | 0 | 0.7375364 / 773,363 | 5.6791 | 184.0156 | 0 | 6/6 | 4/4 |
| graphify r3 | 0 | 0.7375364 / 773,363 | 5.1703 | 183.9766 | 0 | 6/6 | 4/4 |
| codegraph r1 | 0 | 0.8595934 / 901,349 | 6.0573 | 306.9688 | 0 | 6/6 | 4/4 |
| codegraph r2 | 0 | 0.8595934 / 901,349 | 5.1567 | 300.8398 | 0 | 6/6 | 4/4 |
| codegraph r3 | 0 | 0.8595934 / 901,349 | 5.2510 | 299.5820 | 0 | 6/6 | 4/4 |

Rep order matters for KYC: the wall series is **4.5822 / 4.4139 / 4.0855** (rep1→rep3),
i.e. falling, not the ascending `4.09 / 4.41 / 4.58` printed as "rep1/rep2/rep3" in the
run6 report. The median is 4.4139 either way; the labels were wrong. Same for
`query_all_p50_ms` (671.03 / 644.72 / 560.47) and `solo_w1_p50_ms`
(599.61 / 584.22 / 488.54).

## 3. Derived metrics — median [min–max] of 3 reps (`parsial-verdict-L1.json`)

| metric | kyc | graphify | codegraph |
|---|---|---|---|
| `ingest_artifact_mb` | 0.7773 [0.7773–0.7773] | 0.7375 [0.7375–0.7375] | 0.8596 [0.8596–0.8596] |
| `ingest_wall_s` | 4.4139 [4.0855–4.5822] | 5.4420 [5.1703–5.6791] | 5.2510 [5.1567–6.0573] |
| `ingest_peak_rss_mb` | 78.9766 [78.9727–80.4844] | 184.0156 [183.9766–184.3516] | 300.8398 [299.5820–306.9688] |
| `query_all_p50_ms` | **null** (n=0) | 837.4089 [784.5163–905.2758] | 865.4543 [835.4862–962.5260] |
| `solo_w1_p50_ms` | **null** (n=0) | 781.3788 [713.8895–872.9649] | 834.3508 [818.0662–892.0485] |
| `query_peak_agg_rss_mb` | 39.1211 [39.0742–39.1523] | 47.0859 [46.9570–47.1562] | 141.4727 [141.1602–142.0781] |
| `query_error_rate` | **0.6** | 0.0 | 0.0 |
| `w1_hit_rate` | **0.0** | 1.0 | 1.0 |
| `w2_hit_rate` | 1.0 | 1.0 | 1.0 |

`query_all_p50_ms` and `solo_w1_p50_ms` are `null` because the scorer refuses a p50 when
`error_count > 0` (6 of 10 queries failed in each KYC rep). The run6 report's `645 ms` and
`584 ms` are computed from the four surviving queries and are not comparable to run5;
they are `BELUM TERUKUR` as verdicts.

## 4. Gate §3.1 — targeted findings

| # | criterion | threshold | observed | result |
|---|---|---|---|---|
| T1 | `ingest_artifact_mb` vs codegraph | median < 0.852 MB | 0.7773 MB | **PASS** (scorer SETARA) |
| T2 | `ingest_artifact_mb` vs graphify (stretch) | ≤ 0.74 MB | 0.7773 MB | **NOT MET** (scorer SETARA, +5.4 %) |
| T3 | `query_peak_agg_rss_mb` vs graphify | ≤ 47.0 MB | 39.1211 MB | **PASS** (SETARA vs graphify, MENANG vs codegraph) |
| T4 | W-C accept path | — | build path taken | N/A |

## 5. Gate §3.2 — protected metrics

| # | metric | threshold | observed | result |
|---|---|---|---|---|
| P1 | `w1_hit_rate` | 1.0 every rep | **0.0 (0/6 ×3)** | **FAIL** |
| P2 | `w2_hit_rate` | 1.0 every rep | 1.0 (4/4 ×3) | PASS |
| P3 | `query_error_rate` | 0 | **0.6** | **FAIL** |
| P4 | `query_sigkill` | 0 | 0 | PASS |
| P5 | `ingest_wall_s` | median ≤ 3.29 s | **4.4139 s** | **FAIL** |
| P6 | `query_all_p50_ms` | median ≤ 685 ms | **null** (all W1 errored) | **INDETERMINATE** |
| P7 | `solo_w1_p50_ms` | median ≤ 723 ms | **null** | **INDETERMINATE** |
| P8 | `ingest_peak_rss_mb` | ≤ 81 MB | 78.98 MB | PASS |
| P9 | contract pins / repo gates | green | not captured in `run6/` | **UNSOURCED** |

## 6. Gate §3.4 — integrity

| check | observed | verdict |
|---|---|---|
| 9 cells, unique ledger keys | 9 rows, 3 per product | PASS |
| 9/9 ingest exits 0 | 9/9 exit 0 | PASS |
| all query exits 0 | **72/90 exit 0; 18/90 non-zero** (KYC W1 × 6 × 3) | **FAIL** |
| corpus / workload / harness digests | `225a9f7a…` / `2d61b086…` / `e9ae50b9…` in all rows | PASS |
| contamination `clean=true` + snapshot | true, `bce5c91ae5e7…` | PASS |
| single serial window | `serial: true`, `concurrency: 1` | PASS |

The failure text is retained per rep: `run6/raw/kyc/rep{1,2,3}/L1-W1-{1..6}.stderr` →
`sqlite3.OperationalError: no such column: node_id`.

## 7. §4 declaration rule

- **(a)** W-B ACCEPTED — true.
- **(b)** both artifact findings not-KALAH — T1 passes, T2 not met but SETARA.
- **(c)** W-C closed — T3 passes.
- **(d)** zero protected regressions — **FAIL** (P1, P3, P5; P6/P7 unmeasurable).

**§4 NOT PERMITTED.** Root cause is a build-integration failure: the v8 schema interned
`symbols.node_id` into `node_pk` + `kind_id`/`path_id`, and `analytics/code_intel_sql.py`
(zero diff at the time) still selected `node_id`.

## 8. Scope compliance

Docs-only verification. No code changed, no benchmark executed, no commits made.
Recomputed read-only from `run6/` (`run-manifest.json`, three ledgers,
`parsial-verdict-L1.json`, `raw/`, `stores/`).

## 9. Corrections applied (2026-11-28)

| # | original text | corrected to | evidence |
|---|---|---|---|
| 1 | "run6: INVALID — the run does not exist" (L9) | "INVALID (measured)": w1 0/6, err 0.6, P5 4.4139 s | 9 ledger rows; window 18:50:38–18:53:17Z |
| 2 | "no `run6/` directory" (L20) | withdrawn; directory has 9 rows / 9 stores / 306 raw files | `run6/` on disk |
| 3 | "`ls docs/research \| grep run6` returns nothing" (L27) | withdrawn; `l1-run6-report.md` exists (18:56:16Z) | file present |
| 4 | "§3 criteria — none evaluable" | T1 PASS, T2 NOT MET, T3 PASS, P1/P3/P5 FAIL, P6/P7 INDETERMINATE | `parsial-verdict-L1.json` |
| 5 | "§4: not evaluable" | §4 NOT PERMITTED for the measured reason (d) | P1/P3/P5 rows |
| 6 | run6 report rep columns 4.09/4.41/4.58 etc. | rep order 4.5822/4.4139/4.0855 (and p50, solo likewise) | ledger `repetition` order |
| 7 | header timing not stated | file written 84 s before the window opened | mtime 18:49:14Z vs `started_utc` 18:50:38Z |