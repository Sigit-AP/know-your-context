# L1 run4 — independent verification

**Date:** 2026-11-25 · **Rewritten:** 2026-11-28 (UTC)
**Verifier scope:** read-only inspection of `.cache/competitive-acquisition/benchmarks/L1/run4/`
and the gate criteria in `docs/research/l1-run4-gate.md`. No benchmark commands were
executed by this verifier; no files under `run4/` were modified.

## Corrections — why this file was rewritten

The original version (written 2026-11-25T16:13:34Z) classified run4 as **"CANNOT BE
VERIFIED — RUN INCOMPLETE / IN FLIGHT"**, reporting that only KYC rep1 had completed and
that graphify rep1 was mid-flight.

That snapshot was taken **83 seconds into the window** (`started_utc`
`2026-11-25T16:12:11.767547Z`); the window closed at `16:15:00.652583Z`. run4 then finished
9/9 cells with 9 stores, 90/90 query exits 0, ledgers, a manifest and
`parsial-verdict-L1.json`. The "in flight" classification described the instant of
inspection, not the run, and is withdrawn.

run4 is **complete and classifiable — INVALID**, for the measured reason stated in
`l1-run4-report.md`: P5 `ingest_wall_s` 3.4098 s > 3.29 s, and the T1 artifact hard gate
fails at 1.8516 MB against a 0.852 MB threshold. The earlier "do not classify" advice is
replaced by the classification the evidence supports.

## 0. Verdict

**run4: INVALID (measured).** 9/9 cells executed, 9/9 ingest exits 0, 90/90 query exits 0,
but P5 `ingest_wall_s` median 3.4098 s exceeds the 3.29 s threshold and T1
`ingest_artifact_mb` median 1.8516 MB misses the 0.852 MB hard gate.

**§4 equivalent-or-better declaration: NOT PERMITTED.** Condition (d) fails on P5; (b)
fails because the artifact is KALAH vs graphify and above codegraph's size.
Rollback per gate §5 is the pre-declared path.

## 1. Window and identity

| item | value (from `run4/run-manifest.json` and every ledger row) |
|---|---|
| window (UTC) | `2026-11-25T16:12:11.767547Z` → `16:15:00.652583Z` (168.9 s) |
| cells / stores | 9 (3 products × 3 reps), 9 stores |
| serial / concurrency | `true` / `1` |
| corpus | `225a9f7a9b0a…19dc0` (admitted L1, 100 files / 1,307,413 B) |
| workload / harness | `2d61b086…b3a6e` / `e9ae50b9…41a8` |
| contamination | `clean: true`, snapshot sha256 `67c463a23658…` |
| raw artifacts | 306 files under `run4/raw/` |
| products | codegraph 1.6.2, graphify 0.9.95, kyc 0.3.0 |

The manifest pre-conditions recorded in the original file (corpus, workload and harness
digests matching run3; `serial: true`) all reproduce and are retained.

## 2. The nine cells — raw values

| cell | ingest exit | artifact (MiB / B) | ingest_wall_s | peak RSS MB | query err/10 | w1 | w2 |
|---|---:|---:|---:|---:|---:|---|---|
| kyc r1 | 0 | 1.8515625 / 1,941,504 | 3.4098 | 80.0508 | 0 | 6/6 | 4/4 |
| kyc r2 | 0 | 1.8515625 / 1,941,504 | 3.5717 | 80.0469 | 0 | 6/6 | 4/4 |
| kyc r3 | 0 | 1.8515625 / 1,941,504 | 2.9767 | 80.1211 | 0 | 6/6 | 4/4 |
| graphify r1 | 0 | 0.7375364 / 773,363 | 6.1895 | 184.0391 | 0 | 6/6 | 4/4 |
| graphify r2 | 0 | 0.7375364 / 773,363 | 6.5756 | 184.0078 | 0 | 6/6 | 4/4 |
| graphify r3 | 0 | 0.7375364 / 773,363 | 6.7528 | 184.1445 | 0 | 6/6 | 4/4 |
| codegraph r1 | 0 | 0.8595934 / 901,349 | 5.8210 | 301.9727 | 0 | 6/6 | 4/4 |
| codegraph r2 | 0 | 0.8595934 / 901,349 | 5.5176 | 303.9336 | 0 | 6/6 | 4/4 |
| codegraph r3 | 0 | 0.8595934 / 901,349 | 5.5718 | 298.8125 | 0 | 6/6 | 4/4 |

## 3. Derived metrics — median [min–max] of 3 reps (`parsial-verdict-L1.json`)

| metric | kyc | graphify | codegraph |
|---|---|---|---|
| `ingest_artifact_mb` | 1.8516 [1.8516–1.8516] | 0.7375 [0.7375–0.7375] | 0.8596 [0.8596–0.8596] |
| `ingest_wall_s` | 3.4098 [2.9767–3.5717] | 6.5756 [6.1895–6.7528] | 5.5718 [5.5176–5.8210] |
| `ingest_peak_rss_mb` | 80.0508 [80.0469–80.1211] | 184.0391 [184.0078–184.1445] | 301.9727 [298.8125–303.9336] |
| `query_all_p50_ms` | 667.1537 [664.9842–687.1295] | 887.3637 [870.4247–988.3044] | 862.6478 [859.5415–916.3185] |
| `solo_w1_p50_ms` | 593.0001 [583.3747–778.2763] | 835.1668 [809.1818–835.3045] | 969.4929 [841.0961–996.1993] |
| `query_peak_agg_rss_mb` | 39.1562 [39.1133–39.1680] | 47.0859 [47.0273–47.1055] | 141.9297 [140.0352–141.9453] |
| `query_error_rate` | 0.0 | 0.0 | 0.0 |
| `w1_hit_rate` | 1.0 | 1.0 | 1.0 |
| `w2_hit_rate` | 1.0 | 1.0 | 1.0 |

## 4. Gate §3.1 — targeted findings

| # | criterion | threshold | observed | result |
|---|---|---|---|---|
| T1 | `ingest_artifact_mb` vs codegraph | median < 0.852 MB | **1.8516 MB** | **FAIL** (twice codegraph's 0.8596 MB) |
| T2 | `ingest_artifact_mb` vs graphify (stretch) | ≤ 0.74 MB | **1.8516 MB** | **FAIL** (KALAH vs 0.7375 MB) |
| T3 | `query_peak_agg_rss_mb` vs graphify | ≤ 47.0 MB | 39.1562 MB | **PASS** |
| T4 | W-C accept path | — | build path taken | N/A |

## 5. Gate §3.2 — protected metrics

| # | metric | threshold | observed | result |
|---|---|---|---|---|
| P1 | `w1_hit_rate` | 1.0 every rep | 1.0 (6/6 ×3) | PASS |
| P2 | `w2_hit_rate` | 1.0 every rep | 1.0 (4/4 ×3) | PASS |
| P3 | `query_error_rate` | 0 | 0 | PASS |
| P4 | `query_sigkill` | 0 | 0 | PASS |
| P5 | `ingest_wall_s` | median ≤ 3.29 s | **3.4098 s** | **FAIL** |
| P6 | `query_all_p50_ms` | median ≤ 685 ms | 667.15 ms | PASS |
| P7 | `solo_w1_p50_ms` | median ≤ 723 ms | 593.00 ms | PASS |
| P8 | `ingest_peak_rss_mb` | ≤ 81 MB | 80.05 MB | PASS |
| P9 | contract pins / repo gates | green | not captured in `run4/` | **UNSOURCED** |

## 6. Gate §3.4 — integrity

| check | observed | verdict |
|---|---|---|
| 9 cells, unique ledger keys | 9 rows, 3 per product | PASS |
| 9/9 ingest exits 0 | 9/9 exit 0, no timeout, no sigkill | PASS |
| all query exits 0 | 90/90 exit 0 | PASS |
| corpus / workload / harness digests | `225a9f7a…` / `2d61b086…` / `e9ae50b9…` in all rows | PASS |
| contamination `clean=true` + snapshot | true, `67c463a23658…` | PASS |
| single serial window | `serial: true`, `concurrency: 1` | PASS |

## 7. §4 declaration rule

- **(a)** W-B ACCEPTED — true.
- **(b)** both artifact findings not-KALAH — **FAIL** (KALAH vs graphify; above codegraph).
- **(c)** W-C closed — T3 passes.
- **(d)** zero protected regressions — **FAIL** (P5).

**§4 NOT PERMITTED.** run4 exists to retest the artifact findings; it reduced neither far
enough and cost ingest wall time. Gate §5 rollback applies.

## 8. Contamination note

The original verifier flagged its own read-only footprint during the window. That remains
true of the original inspection but did not affect any measurement: the pre-run `ps`
snapshot is digest-pinned in the manifest (`clean: true`, 0 contaminants), and no
measurement process was spawned by the verifier.

## 9. Corrections applied (2026-11-28)

| # | original text | corrected to | evidence |
|---|---|---|---|
| 1 | "CANNOT BE VERIFIED — RUN INCOMPLETE / IN FLIGHT" (L6) | "INVALID (measured)" — 9/9 cells completed | 9 rows, 9 stores, window closed 16:15:00Z |
| 2 | "only KYC rep1 has completed; graphify rep1 mid-flight" | withdrawn; 3 products × 3 reps all present | `ledger-*.jsonl`, `stores/` |
| 3 | "Missing: raw/graphify, raw/codegraph, ledgers, parsial verdict" | withdrawn; all present | `run4/` contains all of them |
| 4 | "1 of 9 cells; none of §3 evaluable" | T1 FAIL / T2 FAIL / T3 PASS; P1–P4, P6–P8 PASS; P5 FAIL | `parsial-verdict-L1.json` |
| 5 | "Do not classify run4 as VALID or INVALID" | classified INVALID (P5 3.4098 s > 3.29 s) | run4 report + ledger |
| 6 | header timing not stated | file written 83 s into the window | mtime 16:13:34Z vs `started_utc` 16:12:11Z |