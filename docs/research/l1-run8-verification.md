# L1 run8 Independent Verification

**Date:** 2026-11-25 · **Rewritten:** 2026-11-28 (UTC)
**Verifier:** independent subagent (not the run8 operator)
**Scope:** verify L1 run8 against `l1-run4-gate.md` §3 (pass criteria) and §4 (declaration
rule). Docs-only; no code changes, no re-run.

## Corrections — why this file was rewritten

The original version (written 2026-11-25T21:00:00Z) declared **"run8: INVALID —
fail-closed, evidence absent"**, listed `run8/` as ABSENT, listed
`docs/research/l1-run8-report.md` as ABSENT, reported zero `run8` hits in `docs/`, and
closed with "Latest verifiable run is run7".

Every one of those assertions is false. The file was written **64 minutes before the run8
window opened** (`run-manifest.json` `started_utc` = `2026-11-25T22:04:21.204832Z`). run8
then completed at `22:06:47.433228Z` with 9 ledger rows, 9 stores, 306 raw files, a
`holdout/H1..H5.json` set, and `docs/research/l1-run8-report.md` (published 22:09:58Z).

run8 is **VALID (measured)**: all nine cells exit 0, P1–P8 all pass, w1 6/6 and w2 4/4 in
every rep, holdout 5/5. The §4 declaration is blocked by P9 (repo gates) — and the
full-suite counts the run8 report quotes for that failure have no retained log, so they are
recorded here as UNSOURCED rather than verified.

## 0. Verdict

**run8: VALID (measured).** 3 serial reps, 9/9 ingest exits 0, 90/90 query exits 0,
0 errors, 0 sigkill, P1–P8 all in band, H1–H5 holdout 5/5 on the fresh run8 store.

**§4 equivalent-or-better declaration: NOT PERMITTED.** Condition (d) fails: the P9
repo-gates clause is reported red for the v8 FTS/retrieval_v2/webview read path. The
specific counts in `l1-run8-report.md` (`456 failed / 16 617 passed / 162 errors`) could
not be re-derived — no run8 full-suite log is retained on disk — so P9 is carried as
"reported FAIL, figures unverified" and the declaration stays blocked on it either way.

## 1. Window and identity

| item | value (from `run8/run-manifest.json` and every ledger row) |
|---|---|
| window (UTC) | `2026-11-25T22:04:21.204832Z` → `22:06:47.433228Z` (146.2 s) |
| cells | 9 (3 products × 3 reps) |
| serial / concurrency | `true` / `1` |
| corpus | `225a9f7a9b0a…19dc0` (admitted L1, 100 files / 1,307,413 B) |
| workload / harness | `2d61b086…b3a6e` / `e9ae50b9…41a8` |
| contamination | `clean: true`, snapshot sha256 `df3891fce8ea…` |
| raw artifacts | 306 files under `run8/raw/` |
| holdout | `run8/holdout/H1.json … H5.json` present |
| run report | `docs/research/l1-run8-report.md` (exists, 22:09:58Z) |

## 2. The nine cells — raw values

| cell | ingest exit | artifact (MiB / B) | ingest_wall_s | peak RSS MB | query err/10 | w1 | w2 |
|---|---:|---:|---:|---:|---:|---|---|
| kyc r1 | 0 | 0.7734375 / 811,008 | 2.8966 | 64.2656 | 0 | 6/6 | 4/4 |
| kyc r2 | 0 | 0.7851563 / 823,296 | 2.8851 | 64.8086 | 0 | 6/6 | 4/4 |
| kyc r3 | 0 | 0.7812500 / 819,200 | 2.7322 | 64.7227 | 0 | 6/6 | 4/4 |
| graphify r1 | 0 | 0.7375364 / 773,363 | 4.8624 | 183.6406 | 0 | 6/6 | 4/4 |
| graphify r2 | 0 | 0.7375364 / 773,363 | 5.4598 | 183.7266 | 0 | 6/6 | 4/4 |
| graphify r3 | 0 | 0.7375364 / 773,363 | 5.7267 | 184.0742 | 0 | 6/6 | 4/4 |
| codegraph r1 | 0 | 0.8595934 / 901,349 | 5.2665 | 310.9375 | 0 | 6/6 | 4/4 |
| codegraph r2 | 0 | 0.8595934 / 901,349 | 5.0859 | 306.9102 | 0 | 6/6 | 4/4 |
| codegraph r3 | 0 | 0.8595934 / 901,349 | 5.5253 | 305.5195 | 0 | 6/6 | 4/4 |

KYC artifact is **not** byte-stable across reps: three distinct sizes 811,008 / 823,296 /
819,200 B (median 819,200 B). Only the median is a published metric.

## 3. Derived metrics — median [min–max] of 3 reps (`parsial-verdict-L1.json`)

| metric | kyc | graphify | codegraph |
|---|---|---|---|
| `ingest_artifact_mb` | 0.78125 [0.7734–0.7852] | 0.7375 [0.7375–0.7375] | 0.8596 [0.8596–0.8596] |
| `ingest_wall_s` | 2.8851 [2.7322–2.8966] | 5.4598 [4.8624–5.7267] | 5.2665 [5.0859–5.5253] |
| `ingest_peak_rss_mb` | 64.7227 [64.2656–64.8086] | 183.7266 [183.6406–184.0742] | 306.9102 [305.5195–310.9375] |
| `query_all_p50_ms` | 582.8083 [529.8797–613.3342] | 785.4233 [783.8462–794.1934] | 794.4554 [740.7313–841.4463] |
| `solo_w1_p50_ms` | 537.5920 [507.3643–543.5534] | 733.9686 [733.0912–785.7451] | 782.9874 [781.4006–806.4170] |
| `query_peak_agg_rss_mb` | 39.0273 [38.8438–39.0391] | 47.0078 [47.0078–47.0234] | 140.6445 [140.3125–141.2656] |
| `query_error_rate` | 0.0 | 0.0 | 0.0 |
| `w1_hit_rate` | 1.0 | 1.0 | 1.0 |
| `w2_hit_rate` | 1.0 | 1.0 | 1.0 |

Pairwise verdicts (scorer output): artifact `SETARA` vs both (KYC 5.9 % behind graphify);
ingest RSS `MENANG` vs both; wall `MENANG` vs both; `query_all_p50` `MENANG` vs both;
`query_peak_agg_rss` `MENANG` vs codegraph / `SETARA` vs graphify; `solo_w1` `MENANG` vs
both; error/sigkill/w1/w2 `SETARA`.

## 4. Gate §3.1 — targeted findings

| # | criterion | threshold | observed | result |
|---|---|---|---|---|
| T1 | `ingest_artifact_mb` vs codegraph | median < 0.852 MB | 0.7813 MB | **PASS** |
| T2 | `ingest_artifact_mb` vs graphify (stretch) | ≤ 0.74 MB | 0.7813 MB | **NOT MET** — SETARA within band, open finding `F-run8-graphify-ingest_artifact_mb` |
| T3 | `query_peak_agg_rss_mb` vs graphify | ≤ 47.0 MB | 39.0273 MB | **PASS** (measured RSS, not an import-time proxy) |

## 5. Gate §3.2 — protected metrics

| # | metric | threshold | observed | result |
|---|---|---|---|---|
| P1 | `w1_hit_rate` | 1.0 every rep | 1.0 (6/6 ×3) | PASS |
| P2 | `w2_hit_rate` | 1.0 every rep | 1.0 (4/4 ×3) | PASS |
| P3 | `query_error_rate` | 0 | 0.0 | PASS |
| P4 | `query_sigkill` | 0 | 0 | PASS |
| P5 | `ingest_wall_s` | median ≤ 3.29 s | 2.8851 s | PASS |
| P6 | `query_all_p50_ms` | median ≤ 685 ms | 582.81 ms | PASS |
| P7 | `solo_w1_p50_ms` | median ≤ 723 ms | 537.59 ms | PASS |
| P8 | `ingest_peak_rss_mb` | ≤ 81 MB | 64.72 MB | PASS |
| P9 | contract pins / repo gates | green | **reported FAIL** (v8 FTS/retrieval_v2/webview); the quoted `456 failed / 16 617 passed / 162 errors` has **no retained log** | **UNSOURCED — figures withdrawn, FAIL stands as reported** |

P9 is the only blocker, and it is the one item in this file that cannot be verified from
run8's own evidence root. It is not softened into a pass; the counts are simply not quoted
as if they had been reproduced.

## 6. Gate §3.4 — integrity

| check | observed | verdict |
|---|---|---|
| 9 cells, unique ledger keys | 9 rows, 3 per product | PASS |
| 9/9 ingest exits 0 | 9/9 exit 0 | PASS |
| all query exits 0 | 90/90 exit 0, `error_count` 0 | PASS |
| corpus / workload / harness digests | `225a9f7a…` / `2d61b086…` / `e9ae50b9…` in all rows | PASS |
| contamination `clean=true` + snapshot | true, `df3891fce8ea…` | PASS |
| single serial window | `serial: true`, `concurrency: 1`, no overlapping cells | PASS |
| RSS band across reps | query RSS 38.84–39.04 MB | PASS |

## 7. Negative controls

| # | control | observed | verdict |
|---|---|---|---|
| N1 | W1 6/6 hits, solo p50 ≤ 723 ms | 6/6 ×3, 537.59 ms | PASS |
| N2 | W2 4/4 hits | 4/4 ×3 | PASS |
| N3 | stale-store probe | reported PASS in `l1-run8-report.md`; no probe capture retained in `run8/` | **UNSOURCED** |
| N4 | W-B holdout H1–H5 re-run | 5/5 payloads present (`run8/holdout/H1..H5.json`), result counts 5 / 4 / 10 / 10 / 11 | PASS |

## 8. §4 declaration rule

- **(a)** W-B ACCEPTED — true, re-confirmed by the run8 holdout.
- **(b)** artifact findings not-KALAH — T1 passes; T2 stretch not met but SETARA.
- **(c)** W-C closed — T3 passes on measured RSS.
- **(d)** zero protected regressions — **FAIL**: P9 repo gates reported red.

**§4 NOT PERMITTED.** The measured in-window criteria all pass; only P9 blocks, and its
supporting counts are not retained.

## 9. Current standing (corrected)

The latest verifiable run at the time of writing is **not** run7. run8, run9, run10 and
run11 all exist on disk with 9 cells each; run11 is the current L1 position because it is
the only one that measures the admitted corpus with a `window_id` and declared coverage
(see `docs/research/l1-run11-report.md`). run8's own contribution is: VALID on measurement,
§4 blocked by P9.

## 10. Scope compliance

Docs-only verification. No code changed, no benchmark executed, no commits made.
Recomputed read-only from `run8/` (`run-manifest.json`, three ledgers,
`parsial-verdict-L1.json`, `raw/`, `stores/`, `holdout/`).

## 11. Corrections applied (2026-11-28)

| # | original text | corrected to | evidence |
|---|---|---|---|
| 1 | "run8: INVALID — fail-closed, evidence absent" (L10) | "VALID (measured)"; §4 blocked by P9 | 9 rows, 90/90 exits 0, P1–P8 pass |
| 2 | `run8/` listed ABSENT | withdrawn; 9 rows / 9 stores / 306 raw files / 5 holdout payloads | directory on disk |
| 3 | `l1-run8-report.md` listed ABSENT; "zero run8 hits in docs/" | withdrawn; report exists (22:09:58Z) | file present |
| 4 | "Latest verifiable run is run7" (L44) | withdrawn; run8–run11 exist; run11 is current | run dirs on disk |
| 5 | "§3 criteria: NOT VERIFIABLE → FAIL (absent)" for every row | T1 PASS, T2 NOT MET, T3 PASS, P1–P8 PASS | `parsial-verdict-L1.json` |
| 6 | §4 "cannot be established" (absence) | §4 NOT PERMITTED for the measured P9 failure | P9 row |
| 7 | run8 report `456 failed / 16 617 passed / 162 errors` | marked UNSOURCED — no retained log; P9 FAIL stands as reported | audit-numeric, L5 row |
| 8 | header timing not stated | file written 64 min before the window opened | mtime 21:00:00Z vs `started_utc` 22:04:21Z |