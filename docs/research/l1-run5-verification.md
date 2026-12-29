# L1 run5 Independent Verification

**Date:** 2026-11-25 · **Rewritten:** 2026-11-28 (UTC)
**Verifier role:** Independent audit (no code changes, no re-run)
**Gate reference:** `docs/research/l1-run4-gate.md` §3 pass criteria, §4 declaration rule
**Evidence root:** `.cache/competitive-acquisition/benchmarks/L1/run5/`

## Corrections — why this file was rewritten

The original version of this file (written 2026-11-25T17:32:03Z) declared
**"run5: CANNOT BE CLASSIFIED — NO EVIDENCE EXISTS"** and listed `ls` output showing
no `run5/` directory, no files, and no process. That verdict was false.

The file was written **27 seconds before the run5 window opened**
(`run-manifest.json` `started_utc` = `2026-11-25T17:32:30.749716Z`). run5 then ran to
completion at `17:35:18.026803Z` and left a full evidence tree: 9 ledger rows (3 products
× 3 reps), 9 stores, 306 raw files, a manifest, a pre-run `ps` snapshot, the two
per-opponent improvement ledgers and `parsial-verdict-L1.json`. The original §1 "evidence of absence"
is withdrawn: the directory exists, and a verifier that runs before the window measures
nothing but its own timing.

Every number below is recomputed from `run5/` on disk (`run-manifest.json`,
`ledger-{kyc,graphify,codegraph}.jsonl`, `parsial-verdict-L1.json`); nothing is carried
over from the withdrawn text. Blanket absence claims are replaced row-by-row.

## 0. Verdict

**run5: VALID.** 3 serial reps, contamination-clean, 9/9 ingest exits 0, 90/90 query
exits 0, 0 errors, 0 sigkill, w1 6/6 and w2 4/4 in every rep, corpus/workload/harness
digests identical across all rows.

**§4 equivalent-or-better declaration: NOT PERMITTED** — the targeted artifact gate (T1)
fails and one open KALAH finding remains (T2, artifact vs graphify). Per §3.1 that is a
partial declaration at most; per §4 a KALAH cell blocks "equivalent-or-better overall".

## 1. Window and identity

| item | value (from `run5/run-manifest.json` and every ledger row) |
|---|---|
| window (UTC) | `2026-11-25T17:32:30.749716Z` → `17:35:18.026803Z` (167.3 s) |
| cells | 9 (3 products × 3 reps), unique `(run_id, product, repetition)` keys |
| serial / concurrency | `true` / `1` |
| corpus digests | `corpus_sha256` `225a9f7a9b0a…19dc0`, `corpus_id` `…L1:0383d3c698ee…` |
| workload digest | `2d61b086c047…b3a6e` (unchanged from run2/run3/run4) |
| harness digest | `e9ae50b9de55…41a8` |
| contamination | `clean: true`, 0 contaminants, `ps-snapshot-pre-run.txt` sha256 `5629bbc14b6b…` |
| raw artifacts | 306 files under `run5/raw/` (9 cells × 34) |
| products | kyc `0.3.0` (`033e3ee1…`), graphify `0.9.95` (`abd1f618…`), codegraph `1.6.2` (`80419260…`) |

Corpus is the admitted L1 corpus (`225a9f7a…`, 100 files / 1,307,413 B), the same corpus
as run2–run4 — not the 677,295 B staging tree.

## 2. The nine cells — raw values

| cell | ingest exit | artifact (MiB / B) | ingest_wall_s | peak RSS MB | query err/10 | w1 | w2 |
|---|---:|---:|---:|---:|---:|---|---|
| kyc r1 | 0 | 1.8515625 / 1,941,504 | 2.7283 | 80.1680 | 0 | 6/6 | 4/4 |
| kyc r2 | 0 | 1.8515625 / 1,941,504 | 2.6877 | 80.2891 | 0 | 6/6 | 4/4 |
| kyc r3 | 0 | 1.8515625 / 1,941,504 | 2.6629 | 80.2305 | 0 | 6/6 | 4/4 |
| graphify r1 | 0 | 0.7375364 / 773,363 | 6.1805 | 183.9531 | 0 | 6/6 | 4/4 |
| graphify r2 | 0 | 0.7375364 / 773,363 | 5.4905 | 184.0742 | 0 | 6/6 | 4/4 |
| graphify r3 | 0 | 0.7375364 / 773,363 | 6.3989 | 184.0859 | 0 | 6/6 | 4/4 |
| codegraph r1 | 0 | 0.8595934 / 901,349 | 8.2715 | 304.7969 | 0 | 6/6 | 4/4 |
| codegraph r2 | 0 | 0.8595934 / 901,349 | 6.1674 | 305.8125 | 0 | 6/6 | 4/4 |
| codegraph r3 | 0 | 0.8595934 / 901,349 | 5.7092 | 301.9609 | 0 | 6/6 | 4/4 |

## 3. Derived metrics — median [min–max] of 3 reps (`parsial-verdict-L1.json`)

| metric | kyc | graphify | codegraph |
|---|---|---|---|
| `ingest_artifact_mb` | 1.8516 [1.8516–1.8516] | 0.7375 [0.7375–0.7375] | 0.8596 [0.8596–0.8596] |
| `ingest_wall_s` | 2.6877 [2.6629–2.7283] | 6.1805 [5.4905–6.3989] | 6.1674 [5.7092–8.2715] |
| `ingest_peak_rss_mb` | 80.2305 [80.1680–80.2891] | 184.0742 [183.9531–184.0859] | 304.7969 [301.9609–305.8125] |
| `query_all_p50_ms` | 660.9731 [641.1860–667.1707] | 892.9395 [885.1399–897.4231] | 842.8642 [839.1519–917.6027] |
| `solo_w1_p50_ms` | 611.2085 [590.0865–616.8414] | 949.0941 [787.6444–967.6932] | 931.2135 [868.8624–976.7235] |
| `query_peak_agg_rss_mb` | 39.1172 [38.9961–39.1484] | 47.1289 [47.0781–47.1445] | 140.6094 [140.5508–141.2109] |
| `query_error_rate` | 0.0 | 0.0 | 0.0 |
| `w1_hit_rate` | 1.0 | 1.0 | 1.0 |
| `w2_hit_rate` | 1.0 | 1.0 | 1.0 |

`solo_w1_p50_ms` is the median of each rep's `query.solo_w1_stats.p50_ms` (the six
serial solo-W1 probes taken after the mixed query set), not the mixed-set W1 latencies.

## 4. Gate §3.1 — targeted findings

| # | criterion | threshold | observed | result |
|---|---|---|---|---|
| T1 | `ingest_artifact_mb` vs codegraph | median < 0.852 MB | **1.8516 MB** | **FAIL gate** (scorer verdict vs codegraph: `SETARA`, 0.992 MB gap inside the then-current max(1.0 MB floor, 5 %) tolerance) |
| T2 | `ingest_artifact_mb` vs graphify (stretch) | ≤ 0.74 MB | **1.8516 MB** | **FAIL** — scorer verdict `KALAH` vs graphify (gap 1.114 MB > 1.0 MB tolerance) |
| T3 | `query_peak_agg_rss_mb` vs graphify | ≤ 47.0 MB | **39.1172 MB** | **PASS** (SETARA behind graphify 47.13; MENANG vs codegraph 140.61) |

T1 fails the gate threshold while the pairwise scorer records SETARA: the gate asks for
a smaller artifact than codegraph's, the tie band only asks that KYC not be materially
worse. Both statements are reported; neither is substituted for the other.

## 5. Gate §3.2 — protected metrics

| # | metric | threshold | observed | result |
|---|---|---|---|---|
| P1 | `w1_hit_rate` | 1.0 every rep | 1.0 (6/6 ×3) | PASS |
| P2 | `w2_hit_rate` | 1.0 every rep | 1.0 (4/4 ×3) | PASS |
| P3 | `query_error_rate` | 0 | 0 | PASS |
| P4 | `query_sigkill` | 0 | 0 | PASS |
| P5 | `ingest_wall_s` | median ≤ 3.29 s | 2.6877 s | PASS |
| P6 | `query_all_p50_ms` | median ≤ 685 ms | 660.97 ms | PASS |
| P7 | `solo_w1_p50_ms` | median ≤ 723 ms | 611.21 ms | PASS |
| P8 | `ingest_peak_rss_mb` | ≤ 81 MB | 80.23 MB | PASS |
| P9 | contract pins / repo gates | green | not captured in `run5/` | **UNSOURCED** — no pin log retained for this window |

## 6. Gate §3.4 — integrity

| check | observed | verdict |
|---|---|---|
| 9 cells, unique ledger keys | 9 rows, 3 per product, repetitions 1–3 | PASS |
| 9/9 ingest exits 0 | 9/9 exit 0, no timeout, no sigkill | PASS |
| all query exits 0 | 90/90 exit 0 | PASS |
| corpus digest identical across manifest and rows | `225a9f7a…` in all 9 rows | PASS |
| workload digest unchanged | `2d61b086…` | PASS |
| harness digest recorded and stable | `e9ae50b9…` | PASS |
| contamination `clean=true` | true, snapshot sha `5629bbc14b6b…` | PASS |
| single serial window | `serial: true`, `concurrency: 1`, no overlapping cell intervals | PASS |

## 7. §4 declaration rule

- **(a)** W-B ACCEPTED — true (Gate E signed).
- **(b)** both artifact findings retest not-KALAH — **FAIL**: T1 fails its threshold and
  T2 is KALAH vs graphify.
- **(c)** W-C finding closed — true by measurement (T3 39.12 MB ≤ 47.0 MB).
- **(d)** zero protected regressions + negative controls — P1–P8 pass; N1 (6/6 hits)
  and N2 (4/4) pass by the same rows. P9 unverifiable for this window (no retained log).

**§4 NOT PERMITTED.** The honest statement is the partial one the gate prescribes:
L1 is non-KALAH on 19 of the 20 pairwise metric cells, with `ingest_artifact_mb` a
recorded open KALAH finding vs graphify (and a gate-threshold failure vs codegraph).
The earlier `8/10` wording is withdrawn: there is one KALAH cell out of 20.

## 8. Run3 → run5 deltas (context, not verdicts)

| metric | run3 | run5 | delta |
|---|---|---|---|
| `ingest_artifact_mb` (kyc) | 2.2461 MB | 1.8516 MB | −17.57 % |
| `query_peak_agg_rss_mb` (kyc) | 51.60 MB | 39.12 MB | −24.24 % |
| `ingest_wall_s` (kyc) | run4 median 3.4098 s | 2.6877 s | −21.18 % |

The `−18.3 %` figure formerly quoted here used 3.29 s — the P5 pass threshold — as if it
were run4's measurement. run4's measured median is 3.4098 s, so the delta is −21.18 %.

## 9. Scope compliance

- No code changed.
- No benchmark re-run.
- No commits.
- Recomputed read-only from `run5/` (`run-manifest.json`, three ledgers,
  `parsial-verdict-L1.json`, `raw/`, `stores/`).

## 10. Corrections applied (2026-11-28)

| # | original text | corrected to | evidence |
|---|---|---|---|
| 1 | "run5: CANNOT BE CLASSIFIED — NO EVIDENCE EXISTS" (L10) | "run5: VALID" | 9 ledger rows, manifest window 17:32:30–17:35:18Z |
| 2 | §1 `ls` output showing no `run5/` | withdrawn; directory listing replaced by the 9-cell table | `run5/` exists with 306 raw files |
| 3 | §2 "no data" on every gate row | T1 FAIL / T2 FAIL / T3 PASS, P1–P8 PASS | `parsial-verdict-L1.json` |
| 4 | §4 "blocked, not failed" | §4 NOT PERMITTED, with the two artifact cells named | T1/T2 rows |
| 5 | L14 "FAIL — still KALAH" (in the run5 report) | gate FAIL / scorer SETARA vs codegraph | `parsial-verdict-L1.json` |
| 6 | "8/10 pairwise metric cells" | 19/20 non-KALAH (one KALAH) | 20 verdict cells, 1 KALAH |
| 7 | "ingest_wall 3.29 → 2.688 (−18.3 %)" | 3.4098 → 2.6877 (−21.18 %) | run4/run5 ledgers |
| 8 | header timing not stated | file written 27 s before the window opened | file mtime 17:32:03Z vs `started_utc` 17:32:30Z |