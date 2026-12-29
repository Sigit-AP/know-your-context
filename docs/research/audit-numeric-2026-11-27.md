# Numeric audit — every quantitative claim in `docs/research/` and the finish-loop state

**Date:** 2026-11-27 · **Auditor:** independent sub-agent · **HEAD:** `4064f32e9e79abe3ca0e9195f4373511894faf60` (working tree dirty, 20+ tracked files modified)
**Method:** read every document; for each quantitative claim locate the raw artifact on disk (ledger `.jsonl`, `run-manifest.json`, `parsial-verdict-L1.json`, `dbstat`/sqlite, `stat`, corpus manifest) and recompute. Nothing was taken from prose. No report was edited.

**Status vocabulary**

| status | meaning |
|---|---|
| `MATCH` | recomputed from the raw source and equal at the quoted precision |
| `MISMATCH` | recomputed value differs, or the claim contradicts its own source/another claim in the same file. Stale claims (written before their artifact existed, or superseded) are counted here and marked *stale* in the recomputed column |
| `UNSOURCED` | no raw artifact on disk can support the number; the claim is a transcription with no recomputable origin |

**Totals:** 220 claims audited — **140 MATCH**, **51 MISMATCH**, **29 UNSOURCED**.

---

## 0. Ground truth used for recomputation

### 0.1 L1 runs on the admitted corpus (`225a9f7a…`, 100 files / 1,307,413 B / 16,860 LOC)

Medians of 3 reps, recomputed with `statistics.median` from `ledger-*.jsonl` (KYC; opponents in the same rows).

| run | manifest window (UTC) | artifact MiB | wall s [min–max] | peak RSS MB | p50 ms | solo p50 ms | err/rep | w1 |
|---|---|---|---|---|---|---|---|---|
| `run2` | 12:47:52–12:50:40 | 2.24609375 | 2.9730 [2.5910–3.2910] | 80.047 | 622.09 | 713.17 | 0 | 6/6 |
| `run3` | 13:23:31–13:26:02 | 2.24609375 | 2.6457 [2.3477–3.2708] | 79.4805 | 670.30 | 545.95 | 0 | 6/6 |
| `run4` | 16:12:11–16:15:00 | 1.8515625 | 3.4098 [2.9767–3.5717] | 80.0508 | 667.15 | 593.00 | 0 | 6/6 |
| `run5` | 17:32:30–17:35:18 | 1.8515625 | 2.6877 [2.6629–2.7283] | 80.2305 | 660.97 | 611.21 | 0 | 6/6 |
| `run6` | 18:50:38–18:53:17 | 0.77734375 | 4.4139 [4.0855–4.5822] | 78.9766 | 644.72 | 584.22 | 6 (0.6) | 0/6 |
| `run6-fixed` | 19:29:46–19:32:42 | 0.78515625 | 3.0047 [2.6464–3.1967] | 64.8125 | 682.87 | 539.24 | 0 | 6/6 |
| `run7` | 19:47:14–19:49:58 | 0.78515625 | 2.8974 [2.2460–2.9750] | 64.9883 | 646.75 | 609.59 | 0 | 6/6 |
| `run8` | 22:04:21–22:06:47 | 0.78125 | 2.8851 [2.7322–2.8966] | 64.7227 | 582.81 | 537.59 | 0 | 6/6 |
| `run9` | 06:42:26–06:46:34 | 0.78125 | 4.6311 [4.4382–5.1998] | 65.0781 | 1021.28 | 994.18 | 0 | 6/6 |
| `run10` | 12:44:11–12:48:36 | 0.6953125 | 2.8397 [2.8001–3.1108] | 64.7930 | 583.20 | 545.42 | 0 | 6/6 |
| `run11` | 08:42:41–08:47:05 | 0.6953125 | 2.5408 [2.3396–3.1375] | 64.8633 | 540.19 | 528.10 | 0 | 6/6 |

Opponent artifacts are constant across runs: graphify 0.7375364 MiB (773,363 B), codegraph 0.8595934 MiB (901,349 B, run3–run8) / 0.8634996 MiB (905,445 B, run9–run11). Every run: 9 cells, 90 queries, 54 solo-W1, 9/9 ingest exit 0.

### 0.2 The four corpus digests, recomputed from disk

| digest | what it actually is | bytes / files |
|---|---|---|
| `225a9f7a…` | canonical `git-blob-path-sha256-v1` digest of `.cache/competitive-acquisition/admitted/L1` (manifest excluded) | 1,307,413 B / 100 |
| `24ee7fa9…` | canonical digest of both `.superpowers/finish-loop/wave5/corpus-L1/L1` and `wave8/fanout/kyc` (identical 100 files) | 677,295 B / 100 |
| `2c6702d0…` | sha256 over the concatenation of the 100 per-file sha256 **hex** digests of that same 677,295 B tree (a different algorithm, not a different corpus) | 677,295 B / 100 |
| `8a31fb71…` | the harness-method digest every wave12/20/22 ledger row records; **not reproducible** from the tree by the canonical algorithm or by any variant tried (hex-concat, raw-concat, path-prefixed, blob-prefixed) | 677,295 B / 100 |

**Consequence:** `2c6702d0` and `8a31fb71` are two hashing methods over one tree, so the "EXPECTED_CORPUS_SHA256 mismatch" reported in `STATE.md` is a method mismatch, not two corpora — but neither string is the repo's canonical tree digest (`24ee7fa9`). And "canonical" is used in this repository for two different corpora: `225a9f7a` (1.31 MB, 16,860 LOC — every `docs/research/l1-run*` ledger) and `8a31fb71` (0.68 MB, 15,448 LOC — every wave12/20/22 number).

### 0.3 Which documents say which corpus

Suspect #2 of the brief: numbers copied without their corpus. Checked document by document.

| document | names a corpus digest? | verdict |
|---|---|---|
| `l1-run2-report.md` … `l1-run11-report.md`, `l1-run*-verification.md` | yes — `225a9f7a…` in the integrity tables | OK |
| `l2-run1-report.md`, `l2-run2-report.md` | yes — tree digest `9bd370ca…` / `232e1dba…` | OK |
| `docs/frameworks/records/decision-next-step.json` L260 | yes — explicitly contrasts 8a31fb71 vs 225a9f7a | OK (the only doc that labels the divergence correctly) |
| `.superpowers/finish-loop/STATE.md` wave19–22 | partially — `8a31fb71` appears, but the artifact numbers sit in "L1" sentences beside `225a9f7a` results; L54 inverts the labels | **flag** |
| `.superpowers/finish-loop/wave22/wave22-report.md` | no — says "wave8 fanout, tree sha 2c6702d0" and "per-cell corpus rehash passed in every row"; the rows record `corpus_sha256 8a31fb71` vs `corpus_expected_sha256 2c6702d0`, i.e. a mismatch, not a pass | **flag** |
| `l1-throughput-calibration.md` L80 | no — attributes wave22 to `2c6702d0` (the pin), not the harness digest in the rows | **flag** |
| `final-head-to-head.md` | no — no corpus, size, digest or window anywhere in the file | **flag** |
| `canonical-matrix-2026-11-20.md` | no — "HEAD 939d186; host …" only, no corpus | **flag** |
| `finish1-gap-register.md` | no — quotes L1–L4 mins/medians with no corpus | **flag** |
| `cluster-a/b/c-verdict.md`, `task1-push200*.md` | dataset named by path, not digest | **flag (low)** |

---

## `l1-run5-report.md` — 9 MATCH / 3 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L9 | P5 ingest_wall_s 2.688 [2.663-2.728] | run5/ledger-kyc.jsonl | 2.687704 [2.662897, 2.728328] | `MATCH` |
| L9 | P6 query_all_p50 661 ms | same | 660.973 ms | `MATCH` |
| L9 | P7 solo_w1_p50 611 ms | same | 611.209 ms | `MATCH` |
| L9 | P8 ingest_peak_rss 80.23 MB | same | 80.2305 MB | `MATCH` |
| L14 | T1 artifact 1.852 vs codegraph 0.860; gate <0.852 => FAIL | ledger + run4-gate L63 | 1.8515625 vs 0.8595934; gate FAIL correct | `MATCH` |
| L14 | T1 labelled 'still KALAH' | run5/parsial-verdict-L1.json | verdict SETARA (tolerance max(floor 1.0 MB, 5%) = 1.0 MB > 0.9919 MB gap) | `MISMATCH` |
| L15 | T2 artifact 1.852 vs graphify 0.738, <=0.74 FAIL, KALAH | ledger | 1.8515625 vs 0.7375364; 1.114 MB gap > 1.0 MB tolerance => KALAH | `MATCH` |
| L16 | T3 query RSS 39.12 vs graphify 47.13 | ledger | 39.1172 vs 47.1289 | `MATCH` |
| L19 | artifact 2.246 -> 1.852 (-17.5%) | run3 vs run5 | -17.57% | `MATCH` |
| L20 | query RSS 51.60 -> 39.12 (-24.2%) | run3 vs run5 | -24.24% | `MATCH` |
| L21 | ingest_wall 3.29 -> 2.688 (-18.3%) | run4 vs run5 | run4 median 3.4098 => -21.2%; 3.29 is the gate threshold, not a measurement | `MISMATCH` |
| L29 | 'equivalent-or-better on 8/10 pairwise metric cells' | run5/parsial-verdict-L1.json | 20 cells, 1 KALAH => 19/20; gate L110-111 wording prescribes 9/10 | `MISMATCH` |

## `l1-run6-report.md` — 7 MATCH / 3 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L19 | artifact 0.777 in all 3 reps | ledger | 0.77734375 x3 | `MATCH` |
| L19 | artifact -58.0% vs run5 1.852 | run5/run6 | -58.02% | `MATCH` |
| L20 | wall 4.58 / 4.41 / 4.09, median 4.41 | ledger | reps are 4.0855 / 4.4139 / 4.5822 - printed columns are ascending sort, not rep order; median 4.4139 | `MISMATCH` |
| L21 | peak RSS 79.0 / 79.0 / 80.5, median 79.0 | ledger | 78.973 / 78.977 / 80.484 -> median 78.9766 | `MATCH` |
| L22 | w1_hit_rate 0/6 every rep | ledger | (0,6) x3 | `MATCH` |
| L24 | query_error_rate 0.6 | ledger | error_count 6 of 10 = 0.6 | `MATCH` |
| L26 | query_all_p50 671 / 645 / 560, median 645 | ledger | 560.5 / 644.7 / 671.0 - printed columns are ascending sort; median 644.72 | `MISMATCH` |
| L27 | solo_w1_p50 600 / 584 / 489, median 584 | ledger | 488.5 / 584.2 / 599.6 - ascending sort; median 584.22 | `MISMATCH` |
| L28 | query_peak_agg_rss 39.1 | ledger | 39.1211 | `MATCH` |
| L36 | wall vs codegraph SETARA (4.41 vs 5.25) | run6/PARSIAL-verdict-L1.md | SETARA | `MATCH` |

## `l1-run7-report.md` — 5 MATCH / 1 MISMATCH / 2 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L21 | artifact reps 0.773 / 0.785 / 0.785, median 0.785 | ledger | 0.7734 / 0.7852 / 0.7852 -> 0.78515625 | `MATCH` |
| L22 | wall 2.25 / 2.98 / 2.90, median 2.90 | ledger | 2.246 / 2.975 / 2.897 -> 2.8974 | `MATCH` |
| L23 | peak RSS 67.6 / 64.7 / 65.0, median 65.0 | ledger | 67.633 / 64.988 / 64.715 -> 64.988 | `MATCH` |
| L28 | query_all_p50 660.6 / 637.6 / 646.8, median 646.8 | ledger | reps are 637.6 / 646.8 / 660.6 - columns permuted; median correct | `MISMATCH` |
| L29 | solo_w1_p50 751.0 / 553.5 / 609.6, median 609.6 | ledger | 751.0 / 553.5 / 609.6 -> 609.587 | `MATCH` |
| L38 | F-run7 gap +6.4% (0.785 vs 0.738) | ledger | +6.46% | `MATCH` |
| L13 | '58/58 contract pins PASS' | no artifact retained | no pin log on disk | `UNSOURCED` |
| L72 | '16 rollback-path migration tests FAIL' (13+3) | no pytest log retained | no capture of that run on disk | `UNSOURCED` |

## `l1-run8-report.md` — 6 MATCH / 2 MISMATCH / 2 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L21 | artifact 0.773 / 0.785 / 0.781, median 0.781 | ledger | 0.7734 / 0.7852 / 0.78125 | `MATCH` |
| L22 | wall 2.90 / 2.89 / 2.73, median 2.885 | ledger | 2.8966 / 2.8851 / 2.7322 | `MATCH` |
| L23 | peak RSS 64.8 / 64.3 / 64.7, median 64.7 | ledger | 64.809 / 64.266 / 64.723 -> 64.723 | `MATCH` |
| L28 | query_all_p50 613.3 / 582.8 / 529.9, median 582.8 | ledger | reps are 529.9 / 582.8 / 613.3 - columns reversed | `MISMATCH` |
| L29 | solo_w1_p50 543.6 / 537.6 / 507.4, median 537.6 | ledger | reps are 507.4 / 543.6 / 537.6 - columns permuted | `MISMATCH` |
| L30 | query_peak_agg_rss 39.03 | ledger | 39.0273 | `MATCH` |
| L90 | query RSS band 38.84-39.04 | ledger | 38.84375-39.03906 | `MATCH` |
| L131 | F-run8 gap +5.9% | ledger | +5.93% | `MATCH` |
| L5 | full suite '456 failed / 16617 passed / 162 errors' (17,236 tests) | no log retained | no run8 full-suite log on disk (the retained logs are a 4-failed/17,315 run and run9's 3-failed/17,240 run); totals are self-consistent only if 1 test was skipped | `UNSOURCED` |
| L72 | 'test_webview.py 13/168 fail; retrieval_v2 59 fail' | no artifact | no capture retained | `UNSOURCED` |

## `l1-run9-report.md` — 8 MATCH / 2 MISMATCH / 4 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L5 | 'every deterministic metric is 1.000x run8' | run8/run9 ledgers | codegraph artifact x1.0045, kyc ingest peak RSS x1.0055, codegraph query RSS x1.0032 | `MISMATCH` |
| L5 | 'inflated 1.60-1.81x' for CPU-second and wall | run8/run9 ledgers | CPU 1.617-1.698, wall 1.605-1.671; 1.81 is a p50 ratio (graphify 1421/785) | `MISMATCH` |
| L5 | CPU-s 2.618->4.234 (x1.617) / 3.266->5.286 (x1.618) / 5.578->9.473 (x1.698) | ledgers | 1.6171 / 1.6187 / 1.6983 | `MATCH` |
| L5 | artifact x1.000, query RSS x0.999 | ledgers | 1.000 / 0.9994 | `MATCH` |
| L9 | artifact 0.7812 [0.7812-0.7852] | ledger | 0.78125 [0.78125,0.78515625] | `MATCH` |
| L11 | wall 4.631 [4.438-5.200] | ledger | 4.6311 [4.4382,5.1998] | `MATCH` |
| L12 | query p50 1021 [971.6-1030] | ledger | 1021.28 [971.6,1030.2] | `MATCH` |
| L13 | solo_w1 994.2 [737.5-1047] | ledger | 994.18 [737.5,1046.6] | `MATCH` |
| L14 | query RSS 39.00 [38.95-39.11] | ledger | 39.0039 [38.9531,39.1094] | `MATCH` |
| L5 | '24 logged probes plus 12 unlogged throwaway probes bracket the swing' | run9/host-throughput-gate.jsonl | 24 rows, 0 in band; no artifact for any '12 unlogged' probes; probe log covers the kyc leg only (cg_cpu 0/24 over its threshold) | `UNSOURCED` |
| L26 | full suite 17,240 passed / 3 failed / 1 skipped | /root/.hermes/cache/scratch/fullsuite2.log | '3 failed, 17240 passed, 1 skipped' - identical | `MATCH` |
| L29 | read-path gates 292 passed | no log retained | no capture on disk | `UNSOURCED` |
| L31 | hardware stress 10534.3/s vs 10731.7/s | no artifact | no capture on disk | `UNSOURCED` |
| L33 | retry precondition kyc <=3.00 s / <=2.95 CPU-s, graphify <=5.80 s, codegraph <=5.60 s | no producer | no artifact records these numbers (run9-verification L84-85) | `UNSOURCED` |

## `l1-run10-report.md` — 9 MATCH / 4 MISMATCH / 2 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L31 | f 1.2107 / f_lo 1.2017 / f_hi 1.2764 / n 9 / spread 1.1594 | run10/run-manifest.json | 1.2106942 / 1.2016786 / 1.2763745 / 9 / 1.1594085 | `MATCH` |
| L34 | 'Samples in execution order (CPU-s): 7.493/7.457/7.120/6.831/6.753/6.718/6.703/6.667/6.463' | manifest calibration.samples[] | execution order is 7.493/6.703/6.753/7.120/6.667/6.718/7.457/6.831/6.463; the printed series is sorted descending | `MISMATCH` |
| L36-39 | block medians 6.7533 -> 6.8313, block_ratio 1.0116, slope -0.0455, first-of-block 1.1137/1.0639/1.1219 | manifest | 6.753252 -> 6.831307, 1.01156, -0.0455, 1.1137/1.0639/1.1219 | `MATCH` |
| L47 | KYC wall/p50/solo/RSS medians and bands | ledger | 2.8397/583.20/545.42/64.79/38.86 all reproduce | `MATCH` |
| L51 | artifact 0.6953125 (729 088 B) / 0.7375364 (773 363 B) / 0.8634996 (905 445 B) | ledger | 729 088 / 773 363 / 905 445 B | `MATCH` |
| L52-54 | normalised wall, p50, solo (+/-f, f_lo) for all three products | protected block | every quotient reproduces to the printed precision | `MATCH` |
| L60-61 | 44 275 B (5.72%) below graphify; 176 357 B (19.48%) below codegraph | ledger | 44 275 / 5.7250%; 176 357 / 19.4774% | `MATCH` |
| L63 | 'its three codegraph reps were byte-identical at 905 445 B' | run10 stores + verification D1 | three distinct sha256 (4eff7fdf/32909847/8a9c0cb2); only size is identical - the residual of the claim this section retracts 30 lines later | `MISMATCH` |
| L84-86 | P5/P6/P7 INDETERMINATE (window) | run10/parsial-verdict-L1.json protected block | INDETERMINATE, publishable=false, max/min 1.1594 | `MATCH` |
| L113-115 | finding 06: 'nine samples drifted 6.463 -> 7.493 (+16%), which is why the stability rule fired' | same document L36-39 and manifest | block medians flat (6.7533->6.8313, ratio 1.0116); no trend; contradicts the corrected section 2 of this same file | `MISMATCH` |
| L97-98 | probe f 0.672 vs window f 1.211 = 1.80x | prewindow-gate.json | 1.80231 | `MATCH` |
| L95-97 | in-repo cell '6.578 CPU-s / 905 445 B' | probe-location-check.json | artifact half reproducible (905 445 B); 6.578 CPU-s has no raw row (verification D7) | `UNSOURCED` |
| L104-106 | '1.67x CPU and +12 288 B artifact' | probe-location-check.json | +12 288 B reproduced (905 445-893 157); 1.67x depends on the unsourced 6.578 | `UNSOURCED` |
| L7 | corpus id 'competitive-acquisition/admitted/L1:225a9f7a9b0a...' | ledger corpus_id | ledger records ...L1:0383d3c698eeea08...; 225a9f7a is the tree_digest | `MISMATCH` |
| L117 | F-run9 RETESTED_CLOSED, KYC 44 275 B smaller, 'three reps identical' | improvement-ledger-graphify.jsonl | byte delta correct; 'identical' must mean size only (D1) | `MATCH` |

## `l1-run10-verification.md` — 3 MATCH / 2 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L18 | D11 value A: report says 'pre 6.463/6.667/6.703 ... drifted monotonically upward by 16%' | current l1-run10-report.md L34-39 | that text no longer exists (report rewritten 13:58Z, 31 min after this file's 13:27Z); D11 describes a superseded revision | `MISMATCH` |
| L120 | '20 cells, 9 MENANG, 11 SETARA' | run10/parsial-verdict-L1.json | 9 MENANG / 11 SETARA / 0 BELUM TERUKUR | `MATCH` |
| L14 | 'zero numeric discrepancies' | this document's own D1 and D2 | D2 (corpus_id misquoted) and D1 (byte-identity) are numeric/identity discrepancies | `MISMATCH` |
| L102-116 | calibration table (9 samples, f/f_lo/f_hi/spread) | manifest | every row reproduces | `MATCH` |
| L34 | launcher 033e3ee1..., 'pins no code' | ledger executable_sha256 | 033e3ee128560fa9... matches | `MATCH` |

## `l1-run11-report.md` — 12 MATCH / 0 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L7-10 | corpus 100 files / 1,307,413 B / 16,860 LOC / tree 225a9f7a; manifest.json 41,778 B excluded | admitted/L1 manifest + disk | 1,307,413 B and 16,860 LOC over 100 files; manifest 41,778 B | `MATCH` |
| L12 | instrument 1ca409cf (30 modules / 538,568 B archived) | run11/wave6/instrument + freeze | 30 files, 538,568 B, sha 1ca409cf... | `MATCH` |
| L16-18 | wave5 corpus 696,083 B (677,295 content + 18,788 manifest), tree 24ee7fa9 | disk + canonical digest | 696,083 B total; 24ee7fa9 is the canonical git-blob-path digest of the 100 content files | `MATCH` |
| L52 | coverage 45/100, 82/100, 26/100 | parsial-verdict-L1.json coverage | 45 / 82 / 26 | `MATCH` |
| L53 | artifact 729 088 / 773 363 / 905 445 B, MENANG / MENANG | parsial verdicts | MENANG / MENANG under rel 2% / cap 2% tolerance | `MATCH` |
| L70-72 | 44 275 B (5.72%), 176 357 B (19.48%), graphify 132 082 B (14.59%) below codegraph | ledger | all three exact | `MATCH` |
| L37 | f 1.1745 / f_lo 1.1515 / f_hi 1.2082 / spread 1.1981 | protected block | 1.1745475 / 1.1514580 / 1.2082035 / 1.1981164 | `MATCH` |
| L83-85 | P5/P6/P7 INDETERMINATE | protected block | INDETERMINATE, WINDOW_UNSTABLE | `MATCH` |
| L93-102 | host 2 cores / 4,101,312,512 B / 90,515,689,472 B; L2/L3/L6 shortfalls | host + levels.py | 4,101,312,512 B = 3,911.3 MiB; 84.30 GiB free; -193,654,784 / -4,488,622,080 / -13,078,556,672 B all correct | `MATCH` |
| L99 | L3 tree 5,000 files / 2,120,254 LOC / 193,197,047 B | disk | exact match | `MATCH` |
| L100 | L4 staging 12,939 files / 4,698,899 LOC / 219,223,954 B | disk (manifest excluded) | exact match once the 5,690,719 B manifest.json is excluded | `MATCH` |
| L98 | L2 corpus 1,000 files / 230,681 LOC / 10,186,372 B, digest 232e1dba | fair-share/L2 manifest | exact match; tree_digest 232e1dba | `MATCH` |

## `l1-run2-report.md` — 5 MATCH / 1 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L28 | ingest_wall 2.97 [2.59-3.29] / 6.22 [5.83-7.26] / 4.64 [4.34-8.59] | run2 ledgers | 2.973 [2.591,3.291] / 6.215 [5.832,7.261] / 4.643 [4.341,8.589] | `MATCH` |
| L30 | artifact 2.25 / 0.74 / 0.85 | ledger | 2.2461 / 0.7375 / 0.8518 | `MATCH` |
| L31 | query_all_p50 622 [534-685] / 937 [760-1030] / 839 [780-1050] | ledger | 622.09 / 936.74 [760.1,1033.9] / 838.55 [780.3,1053.5] - codegraph max is 1053, not 1050 | `MISMATCH` |
| L32 | solo_w1 713 [676-723] / 845 [707-1080] / 745 [734-973] | ledger | 713.17 / 844.95 / 745.16 - bands reproduce | `MATCH` |
| L33 | query_peak_agg_rss 51.7 / 47.1 / 141 | ledger | 51.66 / 47.11 / 140.62 | `MATCH` |
| L35 | w2_hit_rate 0.75 vs 1.0 => KALAH both | ledger | 3/4 every rep | `MATCH` |

## `l1-run3-report.md` — 5 MATCH / 0 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L36 | ingest_wall 2.65 [2.35-3.27]; graphify 5.70; codegraph 5.34 | run3 ledgers | 2.6457 [2.3477,3.2708]; 5.695; 5.337 | `MATCH` |
| L37 | ingest_peak_rss 79.5 [79.4-79.8]; 183.8; 304 | ledger | 79.4805 [79.414,79.777]; 183.777; 303.992 | `MATCH` |
| L38 | artifact 2.246; 0.74; 0.85 - KALAH both | ledger | 2.24609375; 0.7375364; 0.8517809 | `MATCH` |
| L39 | query_all_p50 670 [497-719]; 817; 911 | ledger | 670.30 [496.95,718.6]; 817.4; 910.8 | `MATCH` |
| L40 | solo_w1 546 [431-546]; 741; 839 | ledger | 545.95 [431.3,546.3]; 741.45; 839.19 | `MATCH` |

## `l1-run4-report.md` — 6 MATCH / 0 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L20 | P5 3.41 [2.98-3.57] FAIL | run4 ledger | 3.4098 [2.9767,3.5717] | `MATCH` |
| L21 | P6 667.2 [665-687] | ledger | 667.15 [665.0,687.1] | `MATCH` |
| L22 | P7 593.0 [583-778] | ledger | 593.0 [583.4,778.3] | `MATCH` |
| L23 | P8 80.05 [80.05-80.12] | ledger | 80.0508 [80.047,80.121] | `MATCH` |
| L15 | T3 query RSS 39.16 | ledger | 39.15625 | `MATCH` |
| L29 | artifact 1.852 / 0.738 / 0.860 | ledger | 1.8516 / 0.7375 / 0.8596 | `MATCH` |

## `l1-run3-verification.md` — 2 MATCH / 1 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L22 | wall median 2.646 s, max 3.271 s; p50 670.3 ms; peak RSS 79.48/79.78 | run3 ledger | 2.6457 / 3.2708 / 670.30 / 79.48 / 79.78 | `MATCH` |
| L27 | '198 referenced stdout/stderr files exist' | run3 ledger schema | 9 ingest x2 + 90 query x2 = 198 (query rows carry no paths) - consistent | `MATCH` |
| L31 | 'Holdout H1-H5 NOT RUN ... blocks W-B closure' | docs/research/l1-holdout-results.md (13:38Z, 5 min later) | holdout DID run against run3 stores (scratch/holdout/H1-H5.json, 5/5) | `MISMATCH` |

## `l1-run4-verification.md` — 0 MATCH / 1 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L8 | 'run4 not finished ... only KYC rep1 has completed' | run4 dir | run4 is complete: 9 ledger rows, 3 per product, 9 stores | `MISMATCH` |

## `l1-run5-verification.md` — 1 MATCH / 1 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L10-12 | 'run5: CANNOT BE CLASSIFIED - NO EVIDENCE EXISTS' | run5/ (mtime 17:35:18Z) | run5 has 9 ledger rows, 3 per product, full manifest. Document written 17:32:03Z - 27 s BEFORE the window opened (17:32:30Z) | `MISMATCH` |
| L58-59 | run3 artifact 2.246 MB; query RSS 51.60 MB | run3 ledger | 2.2461 / 51.60 | `MATCH` |

## `l1-run6-verification.md` — 0 MATCH / 3 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L9-10 | 'run6: INVALID - the run does not exist' | run6/ (mtime 18:53:17Z) | run6 has 9 rows. Document written 18:49:14Z, 84 s BEFORE the window opened (18:50:38Z) | `MISMATCH` |
| L20 | 'no run6/ directory; latest is run5' | disk | run5, run6, run6-fixed, run7 all present | `MISMATCH` |
| L27 | 'ls docs/research \| grep run6 returns nothing' | disk | docs/research/l1-run6-report.md exists | `MISMATCH` |

## `l1-run7-verification.md` — 4 MATCH / 1 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L18 | '9 ingest, 90 queries, 18 solo-W1' | run7 ledgers | 9 ingest / 90 queries / 54 solo-W1 (6 per cell x 9 cells) | `MISMATCH` |
| L30 | T1 0.7852 [0.7734-0.7852] vs codegraph 0.8596 | ledger | 0.78515625 [0.7734375,0.78515625] vs 0.8595934 | `MATCH` |
| L32 | T3 39.12 [39.04-39.13] vs graphify 47.10 | ledger | 39.1211 [39.0430,39.1289] vs 47.0977 | `MATCH` |
| L45-48 | P5 2.25/2.98/2.90; P6 638/647/661; P7 751/553/610; P8 67.6/65.0/64.7 | ledger | 2.246/2.975/2.897; 637.6/646.8/660.6; 751.0/553.5/609.6; 67.633/64.988/64.715 | `MATCH` |
| L60-70 | holdout H1-H5 grading (5/4/10/10/11 results; 563/478/982/977/1021 tokens) | run7/holdout/H*.json | matches | `MATCH` |

## `l1-run8-verification.md` — 0 MATCH / 2 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L10 | 'run8: INVALID - fail-closed, evidence absent' | run8/ (mtime 22:06:47Z) | run8 has 9 rows, 306 raw files, holdout 5/5. Document written 21:00:00Z, 64 min BEFORE the window (22:04:21Z) | `MISMATCH` |
| L44 | 'Latest verifiable run is run7' | disk | run8, run9, run10, run11 all exist | `MISMATCH` |

## `l1-run9-verification.md` — 7 MATCH / 0 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L8 | Supersedes the 06:05:53Z version; run9 window 06:42-06:46 | disk mtimes | run9 manifest 06:46:34Z - sequencing statement correct | `MATCH` |
| L24 | '306 files = 9 cells x 34' | run9/raw/ | exactly 306 files | `MATCH` |
| L34 | '19/19 file digests match bytes and sha256' | run9/evidence.json | 19/19 ok, 0 bad, 0 missing (recomputed) | `MATCH` |
| L42-56 | artifact/RSS/wall/p50/solo/CPU ratios | ledgers | every row reproduces (0.78125; 39.0039; 4.6311; 1021.28; 994.18; 1.6171/1.6187/1.6983) | `MATCH` |
| L52 | 'artifact bytes x1.000 ... is overstated - codegraph 1.0045' | ledgers | codegraph artifact 0.8595934->0.8634996 = 1.0045; RSS ratios 0.9994/1.0007/1.0032/1.0055 | `MATCH` |
| L88-91 | probe ranges kyc_cpu 3.28-4.22 (med 3.68), cg_cpu 4.30-6.07 (med 4.99), 24/24 and 0/24 over threshold | host-throughput-gate.jsonl | exact (median 3.68 / 4.985); 24 rows, 0 in band | `MATCH` |
| L156 | run5-adjacent claim: PARSIAL artifact SETARA is a 1.0 MB-floor artefact | verifier.METRICS | floor was 1.0 MB at run9; changed to rel 2%/cap 2% after run10 finding 04 | `MATCH` |

## `l2-run2-report.md` — 14 MATCH / 2 MISMATCH / 1 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L8-9 | fair-share/L2 1,000 files / 230,681 LOC / 10,186,372 B, digest 232e1dba | fair-share/L2 manifest | exact; tree_digest 232e1dba7289... | `MATCH` |
| L9 | max peak RSS 482.4 MiB | run2/coverage.json | 482.4 (codegraph rep3) | `MATCH` |
| L17-25 | 9-cell table (wall, CPU, peak RSS, artifact B/MiB, coverage) | run2/coverage.json + summary.json | every cell reproduces | `MATCH` |
| L29-32 | rejects 155 / 519 / 589 with extension splits | coverage.json | 155 = 41+34+33+31+13+3; 519 and 589 both exact | `MATCH` |
| L34-36 | R1 28.94 s / 52.26 / 387.6 / 32 errors; R2 23.56/43.33/386.2/32; R3 21.24/37.71/385.0/32 | run2/summary.json | 28.936/52.264/387.6/32; 23.561/43.334/386.2/32; 21.238/37.706/385.0/32 | `MATCH` |
| L38 | 'only 23/160 candidates resolve, 8 of the frozen 40' | run2/w1-resolvability-fair-share.json | resolved 23 of 160; frozen_w1_that_resolve_here 8 | `MATCH` |
| L70 | run3 pool re-derived: 160 probed / 111 resolved / 49 unresolved | run3/w1-resolution-table.json | 160 / 111 / 49 | `MATCH` |
| L70 vs L38 | both rows say '160' but are different sets (frozen 160 vs re-derived 160) | ledger probes | not a numeric contradiction, but the document never says the sets differ - 23 and 111 read as contradictory | `MATCH` |
| L116 | 'errors / rep 32,32,32 -> 0,0,0' | run2/run3 summary | 32/32/32 and 0/0/0 | `MATCH` |
| L129 | store counts 33,489 nodes / 32,646 symbols / 39,625 edges / 845 files | run2/rep1/kyc/kyc.sqlite3 | 33,489 / 32,646 / 39,625 / 845 (sqlite count) | `MATCH` |
| L146 | 'codegraph index is 7.1x kyc's (81.7 vs 11.5 KiB)' | run3/artifact-per-file.json | ratio 7.11 correct, but 81,671 B = 79.8 KiB and 11,488 B = 11.2 KiB - the values are bytes mislabelled KiB | `MISMATCH` |
| L148 | 'codegraph also accepted 57% of the files kyc did' | coverage 411/845 | 48.6% (57% is graphify's 481/845) | `MISMATCH` |
| L150 | graphify whole-state 19,055,688 / 19,055,669 / 19,055,659 B (29 B drift) | run2 summary | 19,055,688 total; 29 B spread reproduced | `MATCH` |
| L233 | 'wall 1.7-5.3 s higher than run3's 20.93/21.07/21.98' | run3/run4 summary | 23.681-21.975 = 1.706 and 27.295-21.975 = 5.320 (vs run3's max) | `MATCH` |
| L244 | 'W2 exit 0 20,20,20; non-empty 20,20,20; source doc 0,0,0 -> 2,2,2' | run3/run4 summary | 20/20/20 and 2/2/2 | `MATCH` |
| L260 | '204 results; 142 (69.6%) are name-token coincidences' | run4/w2-retrieval-observation.json | 204 / 142 / 0.6961 | `MATCH` |
| L128 | 'event_log/invocation_journal 21 -> 41 rows, +53,248...57,344 B' | run3 stores | row counts not re-derivable without the pre-run copy; not independently checked | `UNSOURCED` |

**Body vs the two appended addenda (suspect #4).** No contradiction found in the numbers: the body's `32 errors/rep` and `W2 20/20 exit 0` describe run2; Addendum 1's `0/rep` describes the run3 re-run with a re-bound W1 manifest; Addendum 2's `0/20 -> 20/20` describes **phrase presence**, not query success. The only body text the addenda supersede is L36-39's framing ("a manifest/corpus binding gap"), which Addendum 1 replaces with the sharper `ABSENT_FROM_CORPUS 32 / SYMBOL_NOT_EXTRACTED 49` classification — consistent, not contradictory. Two clarity defects: the body's `23/160` and Addendum 1's `111/160` are different 160-element pools and neither section says so; and the body's "(33,491 nodes / 32,646 edges)" mislabels symbols as edges (the store holds 33,489 nodes / 39,625 edges / 32,646 symbols — disclosed in the addendum's §4).

## `l2-run1-report.md` — 2 MATCH / 0 MISMATCH / 1 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L5 | MemTotal 4,101,312,512 B (3.820 GiB); 90,515,689,472 B free | host | 4,101,312,512 B = 3.820 GiB; 90,515,689,472 B = 84.30 GiB | `MATCH` |
| L57-60 | L2 materialized 1,000 files / 2,629,946 LOC / 91,130,432 B; tree 9bd370ca | benchmarks/L2/admitted/L2 on disk | exact (1,000 / 2,629,946 / 91,130,432) | `MATCH` |
| L18 | 7 sources, 6,100 unique files consumed, 20 empty files rejected | allocate_admitted output | not re-derivable without the inventory run; consistent with admitted/L1-L3 (6,100 files) | `UNSOURCED` |

## `l1-equivalence-assessment.md` — 5 MATCH / 3 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L18 | T3 'IMPROVED to MENANG vs graphify' | run5/parsial-verdict-L1.json | SETARA vs graphify (MENANG is vs codegraph only) | `MISMATCH` |
| L18 | T3 39.12 MB <= 47.0 MB | run5 ledger | 39.1172 | `MATCH` |
| L31-33 | codegraph 0.860 (KALAH +115.4%); graphify 0.738 (KALAH +151.0%) | run5 ledger | +115.4% / +151.1% | `MATCH` |
| L42 | 'Reclaimed 413,696 B' from three dropped indexes of 335,872 + 65,536 + 20,480 B | same document L41 / run5 ledger | the three indexes sum to 421,888 B (103 pages), not 413,696 B (101 pages) | `MISMATCH` |
| L42 | 2.246 -> 1.852 MB, -17.5% | run3/run5 | 413,696 B reclaimed; -17.57% | `MATCH` |
| L44 | 'missed T1 by 1.0 MB (1.852 vs 0.852)' | gate | 1.0 MB | `MATCH` |
| L46 | 'further 54% reduction (1.0 MB)' / '60% reduction (1.11 MB)' | arithmetic | 54.0% / 60.0% / 1.112 MB | `MATCH` |
| L23 | '9/10 pairwise metric cells ... KALAH vs both opponents' | run5 parsial | 1 KALAH (graphify only); artifact vs codegraph is SETARA | `MISMATCH` |

## `l1-holdout-results.md` — 4 MATCH / 1 MISMATCH / 1 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L14 | H1: 5 nodes, '3 from expected file (#L23,#L462,#L503)', symbol present, 563/1024 | scratch/holdout/H1.json | 5 results; provenance has FOUR refs to adversarial_ccr_tests.py (#L23,#L462,#L503,#L590) plus 1 rtk ref; 563 tokens | `MISMATCH` |
| L15 | H2: 4 nodes, 3 from expected file, 478/1024 | scratch/holdout/H2.json | 4 results / 478 tokens | `MATCH` |
| L16 | H3: 10 nodes, 982/1024 | H3.json | 10 results / 982 tokens | `MATCH` |
| L17 | H4: 10 nodes, 977/1024 | H4.json | 10 results / 977 tokens | `MATCH` |
| L18 | H5: 11 results (<=16), 1021/1024 | H5.json | 11 results / 1021 tokens | `MATCH` |
| L30 | '15/15 probe executions ... result counts and token estimates byte-identical across reps' | run3 stores (3 reps) | only rep1 payloads are retained (scratch/holdout/H*.json = one rep); the 15/15 claim cannot be re-derived | `UNSOURCED` |

## `final-head-to-head.md` — 0 MATCH / 6 MISMATCH / 1 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L6 | header total 29 MENANG / 12 SETARA / 3 KALAH | the document's own four tables | tables give L1 4/5/1, L2 5/5/0, L3 7/1/2, L4 4/4/2 = 20/15/5 over 40 cells; 29/12/3 sums to 44 | `MISMATCH` |
| L240 | 'Skor L4: 6 MENANG / 4 SETARA / 2 KALAH' | L229-238 rows | the ten rows are 4 MENANG / 4 SETARA / 2 KALAH | `MISMATCH` |
| L206 | 'Skor L2: 6 MENANG / 4 SETARA / 0 KALAH' | L195-204 rows | the ten rows are 5 MENANG / 5 SETARA / 0 KALAH | `MISMATCH` |
| L248 | '23 MENANG / 14 SETARA / 5 KALAH' = L1 4/5/1, L2 6/4/0, L3 7/1/2, L4 6/4/2 | per-level subtotals as printed | 4+6+7+6=23 and 5+4+1+4=14 and 1+0+2+2=5 sum to 42 verdicts over 40 cells - the arithmetic is impossible independently of the tables | `MISMATCH` |
| L21 | L4 storm_rss 2268,4 MB, 'below both competitors' (=> MENANG) | L237 of the same table | table records 2621,7 MB vs graphify 2458,1 MB, KALAH +6,7%; commit 0b4ba98 corrected this to KALAH at 2556-2630 MB and never reached this paragraph | `MISMATCH` |
| L229-238 | all 12 L1-L4 cell values | /root/.hermes/cache/scratch/stress3/results_final.jsonl | the ledger directory does not exist on this host; no raw row survives | `UNSOURCED` |
| L54 | 'target: above the average of both competitors on all main metrics' | L128-131 rule text | the rule as written (MENANG = strictly best of both) contradicts L2/L4 subtotals; verdicts are not reproducible from the stated rule | `MISMATCH` |

## `canonical-matrix-2026-11-20.md` — 2 MATCH / 2 MISMATCH / 1 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L8-19 | 12 cells, L1-L4 x 3 products | /root/.hermes/cache/scratch/stress3/canonical-20261120T054627Z/ | directory absent; no raw stdout survives | `UNSOURCED` |
| L26 | L4 9 MENANG / 0 SETARA / 1 KALAH | L17-19 rows | recount: 8 MENANG / 1 SETARA (w2 50/50 tied with codegraph) / 1 KALAH | `MISMATCH` |
| L28 | total 27 MENANG / 11 SETARA / 2 KALAH (40 cells) | L23-26 per-level totals | per-level recount gives 26 / 12 / 2 | `MISMATCH` |
| L23-25 | L1 5/5/0, L2 6/4/0, L3 7/2/1 | L8-16 rows | recount agrees | `MATCH` |
| L32-33 | L3 wall 178.1 vs 138.4 (+28.7%); L4 storm 2563.2 vs 2298.5 (+11.5%) | L14 and L17 | 178.1/138.4 = +28.7%; 2563.2/2298.5 = +11.5% | `MATCH` |

## `task1-push200-verdict.md` — 5 MATCH / 0 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L9 | algorithm level l2 = 1019.48% vs codegraph, 3736.31% vs graphify | bench/verdict/results/ledger-20261109T192827Z.json | l2 means 1019.48 / 3736.31 | `MATCH` |
| L12 | professionalism l1 = 78.35% (from 76.04) vs codegraph, 118.36% (from 117.61) vs graphify | same ledger + 20261108T214406Z | 78.35 (prev 76.04) / 118.36 (prev 117.61) | `MATCH` |
| L13 | performance l4 455.34% / l7 685.97%; 2145.85% / 1144.95% | same ledger | 455.34 / 685.97 / 2145.85 / 1144.95 | `MATCH` |
| L15 | composite 404.56 -> 405.88 vs codegraph; 1361.04 -> 1362.92 vs graphify | ledger pair | 404.5559 -> 405.8807; 1361.0438 -> 1362.9227 | `MATCH` |
| L15 | '405.88 / 1362.92' as the current composite | bench/verdict/results/ledger-20261109T195827Z.json (later, same day) | a later official ledger records 406.0997 / 1363.0488 with l1 = 79.88 / 119.25; the document is correct against its declared ledger but superseded | `MATCH` |

## `l1-throughput-calibration.md` — 5 MATCH / 2 MISMATCH / 0 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L69-72 | 24-probe stats (kyc_cpu 3.28/3.68/4.22, sd 0.239; cg_cpu 4.30/4.99/6.07, sd 0.392) | run9/host-throughput-gate.jsonl | min/median/max exact; sd figures are population sd (0.240 / 0.401) - consistent | `MATCH` |
| L70 | Pearson r(kyc_cpu, cg_cpu) = 0.836 | same jsonl | 0.836 | `MATCH` |
| L78 | best probe is '1.25x above run8's actual cell' (3.39 s / 3.28 CPU-s vs 2.885 / 2.618) | run8 ledger | CPU 3.28/2.618 = 1.253 (holds); wall 3.39/2.885 = 1.175 (does not) - the multiplier is CPU-only | `MISMATCH` |
| L100-107 | five-window table (wall medians, CPU medians, x-run8, vs 3.29) | run8/run9/attempt ledgers + live probe | 2.885 / 5.653 / 4.818 / 4.631 / 3.992; 2.618 / 5.105 / 4.442 / 4.234 / 3.828; ratios 1.00/1.95/1.70/1.62/1.46 | `MATCH` |
| L109 | run8->run9 table: CPU x1.617/1.619/1.698, wall x1.605/1.606/1.671, artifact 1.000/1.000/1.005, RSS 1.005/1.000/1.007 | ledgers | all reproduce | `MATCH` |
| L113 | 'between-window CV 19.8% (sd of means 0.862 on mean 4.35)' | five per-window means | mean 4.351, population sd 0.862, CV 19.8% | `MATCH` |
| L80 | wave22 'different corpus digest (2c6702d0..., artifact 757 760 B)' | wave22 ledger rows | rows record corpus_sha256 = 8a31fb71; 2c6702d0 is the harness's expected pin. The canonical git-blob-path digest of that tree is 24ee7fa9 | `MISMATCH` |

## `.superpowers/finish-loop/STATE.md` — 7 MATCH / 5 MISMATCH / 2 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L9 | kyc wall 2.819785 s (band 2.7959-2.8218; baseline 3.098721 -> -0.279 s) | wave22/g11 + wave13/g12-run | 2.819785 [2.795886,2.821845]; 3.098721 - 2.819785 = 0.278936 | `MATCH` |
| L9 | peak RSS 64.957 MB (64.41-65.45; baseline 80.16 -> -15.20 MB) | same | 64.95703125 [64.40625,65.453125]; 80.16015625-64.95703125 = 15.203125 | `MATCH` |
| L9 | artifact 757,760 B (0.723 MiB; 880,640 -> -122,880 B) | same + wave19/f2-verify.md | 757,760 B = 0.7227 MiB; 880,640-757,760 = 122,880 | `MATCH` |
| L10 | graphify wall 7.142645 (6.3323-8.2804; 7.113120 -> +0.030); RSS 69.809 (+0.43); artifact 718,185 | same | 7.142645 [6.332252,8.280394]; +0.029525; 69.8086-69.3828 = 0.4258; 718,185 | `MATCH` |
| L11 | 'artifact SETARA (757,760 <= 1,488,978 gate)' | verifier.pair_tolerance (rel 2%, cap 2%) | 0.7227 vs 0.6849 MiB = 5.5% apart vs 1.45% tolerance => KALAH. 1,488,978 is the F2 budget, not a verdict boundary. decision-next-step.json already records this cell as KALAH on 8a31fb71 | `MISMATCH` |
| L11 | w1_hit_rate MENANG (5/6 vs 4/6) | wave22 scored json | 0.8333 vs 0.6667 => MENANG | `MATCH` |
| L11 | query p50 BELUM TERUKUR both (kyc 1 err/10, graphify 2/10) | wave22 scored json | error_rate 0.1 / 0.2 => p50 null | `MATCH` |
| L15 | 'EXPECTED_CORPUS_SHA256 mismatch (2c6702d0 vs computed 8a31fb71)' | wave22 ledger + recomputation | both strings name the same 677,295 B / 100-file tree: 2c6702d0 = sha256 over concatenated per-file sha256 hex; 8a31fb71 is not reproducible by any algorithm tried. The repo's canonical git-blob-path digest for that tree is 24ee7fa9 - neither string | `MISMATCH` |
| L92 | 'recomputed all 6 corpus digests ... (pin 2c6702d0..., harness 8a31fb71...)' | wave22/freeze + ledger | 8a31fb71 is a CORPUS digest, not the harness; harness is c890c361. Internally contradicts L15/L34/L54 | `MISMATCH` |
| L50 | 'F2 VERIFIED CLOSED on OUR canonical corpus ... ingested canonical corpus 8a31fb71 (wave8/fanout/kyc, 100 files)' | admitted/L1 manifest vs wave8 fanout | 8a31fb71 tree is 677,295 B / 15,448 loc; the admitted canonical L1 corpus is 225a9f7a, 1,307,413 B / 16,860 loc (run11 L7-10). Two different corpora both called canonical | `MISMATCH` |
| L54 | 'ours 8a31fb71 canonical / theirs 225a9f7a M3-defective' | run9/run10/run11 reports | runs 9-11 treat 225a9f7a as the admitted canonical corpus and never call it defective; the label is inverted relative to docs/research | `MISMATCH` |
| L50 | F2: 880,640 vs gate 1,488,978 => 608,338 B (41%) headroom; -48.6% vs 1,712,128 | wave19/f2-verify.md | 608,338 / 40.86%; 831,488 / 48.56% | `MATCH` |
| L34 | F1 median 64.81 MB (80.16 -> -15.35 MB, -19.2%) | wave20/ | wave20 directory holds only before/after single-report JSON; no 3-rep rows for f1-w20-r1..r3 | `UNSOURCED` |
| L30 | wave20 artifact '0.727 MB (was 1.633 MB at wave13)' | no artifact | 0.727 MB appears in no retained file | `UNSOURCED` |

## `docs/frameworks/LEDGER.md` — 1 MATCH / 2 MISMATCH / 4 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L220 | L-014: 'Archive cost at run11's freeze: 30 modules / 536,624 B (524 KiB)' | run11/wave6/run-freeze.json instrument_archive | 30 files / 538,568 B (525.9 KiB), sha 1ca409cf... | `MISMATCH` |
| L227-228 | L-015: 100-file corpus, KYC 45, graphify 82, codegraph 26 | run11 coverage | 45 / 82 / 26 | `MATCH` |
| L61-65 | L-004: probe reported 'stats.proposed=45, failed=56' | run10 coverage + all L1 runs | every ledger records scanned 100 / proposed 45 / failed 55; 45+56 = 101 files on a 100-file corpus | `MISMATCH` |
| L115-116 | L-008: launcher 033e3eee (327 B) vs module tree fb998c93 (162 files) | launcher + run10/run11 run-freeze.json | launcher 327 B confirmed; no retained manifest records 162 files - run10 and run11 both record 164, so the count is either from an unrecorded HEAD or wrong | `UNSOURCED` |
| L171-172 | L-012: fixed artifact '729,088 B identical across five builds and seeds 0,1,12345,0,7' | run10 ledger | 729,088 B reproduces in run10/run11; the five-seed build series is not retained | `UNSOURCED` |
| L163-165 | L-012: 765,952 B vs 774,144 B across hash seeds | wave22 ledger | 765,952 B is exactly wave22 kyc rep2; 774,144 B appears nowhere on disk | `UNSOURCED` |
| L129-135 | L-009: pre-v8 HEAD ingest 2.79-3.32 s against 3.29 s | no artifact | no retained row | `UNSOURCED` |

## `finish-execution-state.md` — 2 MATCH / 1 MISMATCH / 1 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L26 | 'All 18 current cells remain BELUM TERUKUR; no admitted L1-L6 tree, manifest ... exists' | admitted/L1 + run11 | admitted/L1 exists with a 100-file manifest (225a9f7a) and run11 measured 10 L1 cells x 3 products; the statement is stale | `MISMATCH` |
| L28 | L4 staged 12,939 / 4,698,899 / 219,223,954 | staging/L4 on disk | exact once manifest.json (5,690,719 B) is excluded | `MATCH` |
| L30 | L5/L6 short by at least 3,483 / 13,757 files | 6,791 inventory vs 10,274 / 20,548 contract | 3,483 / 13,757 | `MATCH` |
| L27 | source inventory 6,791 files, 6,484 unique after 307 duplicates | corpus-exact-admission-audit.md | 6,791-6,484 = 307 - internally consistent, source document not re-run | `UNSOURCED` |

## `finish1-gap-register.md` — 4 MATCH / 0 MISMATCH / 2 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L120 | 'detailed tables give 23/14/5 ... a later update claims L3 10/1/0, L4 11/0/0, yet keeps total 29/12/3' | final-head-to-head.md L6/L240/L248 | the description is accurate; the underlying document is inconsistent (see its row) | `MATCH` |
| L129 | storm stability 2556.4 / 2583.6 / 2630.3 MB vs graphify 2413 MB; favourable 2268.4 MB sample | no artifact | no retained stress3 ledger | `UNSOURCED` |
| L19 | algorithm l2 1019.48% vs codegraph / 3736.31% vs graphify | bench/verdict ledger | exact | `MATCH` |
| L28 | performance l4 455.34% / l7 685.97%; 2145.85% / 1144.95% | same | exact | `MATCH` |
| L37 | professionalism 78.35% / 118.36% | same | exact | `MATCH` |
| L46 | 150-write daemon A/B: 36.84 -> 34.85 ms (-1.99 ms), p95 -10.8% | no artifact | no retained A/B row | `UNSOURCED` |

## `cluster-a-verdict.md` — 0 MATCH / 0 MISMATCH / 1 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L11 | headline rubric scores and measured latencies (store, superpower, serve) | measurement scripts on the host at HEAD 5952097 | no scratch directory or ledger for this research survives on disk | `UNSOURCED` |

## `cluster-b-verdict.md` — 0 MATCH / 0 MISMATCH / 3 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L5 | all numbers; explicitly sourced to /root/.hermes/cache/scratch/cluster-b/ | that path | directory does not exist | `UNSOURCED` |
| L118 | recall hit@10 15/15, top-1 15/15, hierarchy 7/7 | bench/codebase ledger 20261102T011633Z | bench/verdict/results/* ledger exists but no codebase ledger named 20261102T011633Z | `UNSOURCED` |
| L120 | analytics vs networkx: pagerank 13.3x slower, WCC 1.19x, BC 2.05x | bench/institutional institutional-latest.json | no such file under bench/ | `UNSOURCED` |

## `cluster-c-verdict.md` — 0 MATCH / 0 MISMATCH / 1 UNSOURCED

| line | claim | source | recomputed | status |
|---|---|---|---|---|
| L13 | '353/0 tests green (49.0 s)', complexity 94.2% (146/155), optimality 93.8% (15/16) | cx_scan.py + pytest at HEAD 5952097 | neither the scan output nor the pytest log is retained | `UNSOURCED` |

---

## Corrections required

Ordered by blast radius. Each item names the file, the line, and the replacement that the raw artifacts actually support. **Nothing here has been applied** — the reports are untouched.

### C1 — Stale verification documents (four files; each verdict is false as written)

| file | line | current text | must become |
|---|---|---|---|
| `l1-run5-verification.md` | L10-12, L38-51, L77 | "run5: CANNOT BE CLASSIFIED — NO EVIDENCE EXISTS … all unverifiable … no data" | run5 is **VALID**: 9 rows, 3 per product, 9/9 exits 0, err 0, w1 6/6, w2 4/4. P1–P8 PASS (P5 2.6877, P6 660.97 ms, P7 611.21 ms, P8 80.23 MB). T1 gate FAIL (1.8516 > 0.852), T2 FAIL, T3 PASS (39.12 ≤ 47.0). §4 blanket NOT PERMITTED. Note in the header that the file was written 17:32:03Z, **27 s before the window opened at 17:32:30Z**. |
| `l1-run6-verification.md` | L9-10, L20, L27 | "run6: INVALID — the run does not exist"; "no `run6/` directory"; "`ls docs/research/ \| grep run6` returns nothing" | run6 exists (9 rows, window 18:50:38–18:53:17Z). It is INVALID for the **measured** reason: w1_hit_rate 0/6, query_error_rate 0.6 (`no such column: node_id`), P5 4.4139 s. Report `l1-run6-report.md` exists. Header: written 84 s before the window. |
| `l1-run8-verification.md` | L10, L44 | "INVALID — fail-closed, evidence absent"; "Latest verifiable run is run7" | run8 exists (9 rows, 306 raw files, holdout 5/5, window 22:04:21–22:06:47Z). It is **VALID (measured)**: P1–P8 PASS; P9 FAIL (full-suite red). §4 NOT PERMITTED. Header: written 21:00:00Z, 64 min before the window. |
| `l1-run4-verification.md` | L6-8 | "CANNOT BE VERIFIED — RUN INCOMPLETE / IN FLIGHT … only KYC rep1 has completed" | run4 completed at 16:15:00Z: 9 rows, 9 stores. Verdict per `l1-run4-report.md`: INVALID (P5 3.4098 s > 3.29). |

`l1-run3-verification.md` L31 and caveat C1 additionally need "holdout NOT RUN / blocks W-B closure" replaced: `l1-holdout-results.md` (written 13:38:20Z, five minutes after this file) records the run against run3 stores, 5/5 PASS.

### C2 — `l1-run10-report.md` (its corrections are incomplete and internally contradictory)

| line | current | must become |
|---|---|---|
| L34 | "Samples in **execution order** (CPU-s): 7.493 / 7.457 / 7.120 / 6.831 / 6.753 / 6.718 / 6.703 / 6.667 / 6.463" | that list is sorted **descending**. `run-manifest.json` `calibration.samples[]` order is 7.493 / 6.703 / 6.753 / 7.120 / 6.667 / 6.718 / 7.457 / 6.831 / 6.463. Publish that, with the pre/mid/post block boundaries. |
| L63 | "its three codegraph reps were **byte-identical** at 905 445 B" | three distinct sha256 (`4eff7fdf…`, `32909847…`, `8a9c0cb2…`); only the **size** (221 pages, 905 216 B db + 229 B `.gitignore`) is identical. This is the exact claim L-012 forbids, 30 lines above the paragraph that retracts it. |
| L113-115 (finding 06) | "Nine samples … **drifted 6.463 → 7.493 CPU-s (+16 %), which is why the stability rule fired**" | withdraw. §2 of the same file establishes block medians 6.7533 → 6.8313 (ratio 1.0116) and slope −0.0455: no drift. Restate finding 06 as "max/min 1.1594 > 1.15 is driven by the first cell of each block (+11 %)" and delete "either shorten the window or state the trend". |
| L7 | corpus id `competitive-acquisition/admitted/L1:225a9f7a9b0a…` | `…L1:0383d3c6…` (what the ledger records); keep `225a9f7a…` as the tree digest. |

`.cache/competitive-acquisition/benchmarks/L1/run10/improvement-ledger-graphify.jsonl` (carried finding `F-run9-graphify-ingest_artifact_mb`, `note`) still says "the artifact is byte-identical across all three reps". Same correction; this file was not touched when the report was.

### C3 — `l1-run10-verification.md` (stale against the corrected report)

| line | issue | fix |
|---|---|---|
| L18 (D11) | quotes text ("pre 6.463 / 6.667 / 6.703 … drifted monotonically upward by 16 %") that no longer exists in the report | re-quote the current L34 series and re-state D11 as "sorted series mislabelled execution order", not "sorted values re-chunked". Note that this file (13:27:07Z) predates the report rewrite (13:58:56Z). |
| L14 | "**Zero numeric discrepancies**" | zero **arithmetic** discrepancies; D1 (byte-identity) and D2 (`corpus_id` misquoted) are identity discrepancies that the same section headlines. |

### C4 — `l1-run5-report.md` and `l1-equivalence-assessment.md` (verdict and baseline errors)

| file:line | current | must become |
|---|---|---|
| `l1-run5-report.md` L14 | "FAIL — still **KALAH**" for artifact vs codegraph | gate threshold FAIL, but the scorer's verdict is **SETARA** (`parsial-verdict-L1.json`, tolerance `max(floor 1.0 MB, 5 %) = 1.0 MB > 0.992 MB gap`). Say "FAIL gate / SETARA verdict". |
| `l1-run5-report.md` L21 | "ingest_wall: **3.29** → 2.688 (−18.3 %)" | baseline is run4's measured median **3.4098 s** → −21.2 %. 3.29 is the P5 pass threshold, not a measurement. |
| `l1-run5-report.md` L29 | "8/10 pairwise metric cells" | 19 of 20 cells are non-KALAH (one KALAH, artifact vs graphify); the gate's §4 wording (L110-111) prescribes "9/10". |
| `l1-equivalence-assessment.md` L18 | "T3 PASS … IMPROVED to **MENANG vs graphify**" | **SETARA** vs graphify (39.12 vs 47.13 inside the 10 MB floor); MENANG is vs codegraph only. |
| `l1-equivalence-assessment.md` L23 | "9/10 … `ingest_artifact_mb` a recorded open KALAH finding **vs both opponents**" | KALAH vs graphify; vs codegraph the verdict is SETARA (only the gate threshold fails). |
| `l1-equivalence-assessment.md` L42 | "Reclaimed **413,696 B**" from indexes of 335,872 + 65,536 + 20,480 B | the three listed indexes sum to **421,888 B** (103 pages); 413,696 B (101 pages) is the net file delta. State both or drop the itemisation. |

### C5 — `final-head-to-head.md` (arithmetic and a retracted number)

| line | current | must become |
|---|---|---|
| L6 | total **29 MENANG / 12 SETARA / 3 KALAH** | the file's own four tables give **20 / 15 / 5** over 40 cells. 29/12/3 sums to 44 verdicts and cannot describe 40 cells. |
| L206 | "Skor L2: **6** MENANG / **4** SETARA / 0 KALAH" | the ten L2 rows are **5** MENANG / **5** SETARA / 0 KALAH (`ingest_wall_s` is SETARA). |
| L240 | "Skor L4: **6** MENANG / 4 SETARA / 2 KALAH" (= 12 verdicts) | the ten L4 rows are **4** MENANG / 4 SETARA / 2 KALAH. |
| L248 | "**23** MENANG / **14** SETARA / **5** KALAH" | **20 / 15 / 5**; per-level **L1 4/5/1, L2 5/5/0, L3 7/1/2, L4 4/4/2**. |
| L21, L102, L292 | L4 storm RSS **2268,4 MB**, "below both competitors", counted as a win | the table at L237 records **2621,7 MB** vs graphify 2458,1 MB = **KALAH +6,7 %**. The 2268,4 MB sample was corrected by commit `0b4ba98` ("3-run stability 2556-2630MB, KALAH +7% … not MENANG") and the correction never reached these three lines. |

### C6 — `canonical-matrix-2026-11-20.md`

| line | current | must become |
|---|---|---|
| L26 | "L4: **9** MENANG / 0 SETARA / 1 KALAH" | **8** MENANG / **1** SETARA (w2 50/50 ties codegraph) / 1 KALAH. |
| L28 | "Total: **27** MENANG / 11 SETARA / 2 KALAH" | **26 / 12 / 2** (per-level recount 5/5/0, 6/4/0, 7/2/1, 8/1/1). |
| L1-4 | raw-stdout path `/root/.hermes/cache/scratch/stress3/canonical-20261120T054627Z/` | path does not exist; add "raw output not retained — HISTORICAL, not reproducible" to the header. |

### C7 — `.superpowers/finish-loop/STATE.md` (corpus labels and one verdict)

| line | current | must become |
|---|---|---|
| L11 | "artifact **SETARA** (757,760 ≤ 1,488,978 gate)" | under the tolerance registry now in force (`rel` 2 %, `abs_cap` 2 %) 757,760 vs 718,185 B is 5.5 % apart against a 1.45 % tolerance ⇒ **KALAH**; 1,488,978 is the F2 budget, not a verdict boundary. Either state the old 1.0 MB floor that produced SETARA, or publish KALAH — `docs/frameworks/records/decision-next-step.json` L260 already publishes KALAH for this cell. |
| L15 | "EXPECTED_CORPUS_SHA256 mismatch (**2c6702d0** vs computed **8a31fb71**)" | both strings are digests of the **same** 677,295 B / 100-file tree: `2c6702d0` is sha256 over the concatenated per-file sha256 hex values (recomputed, exact), `8a31fb71` is the harness's own method and is not reproducible by the canonical algorithm. The repo's canonical `git-blob-path-sha256-v1` digest of that tree is **`24ee7fa9`**. Say "method mismatch, canonical digest 24ee7fa9". |
| L50 | "F2 VERIFIED CLOSED on OUR **canonical corpus** … ingested canonical corpus **8a31fb71**" | `8a31fb71` is the 677,295 B / 15,448-LOC fanout tree; the **admitted** canonical L1 corpus is `225a9f7a`, 1,307,413 B / 16,860 LOC (`l1-run11-report.md` L7-10). Label it "wave8 fanout corpus (677 KB), not the admitted L1 corpus". |
| L54 | "two corpora (ours **8a31fb71** canonical / theirs **225a9f7a** M3-defective)" | inverted. `docs/research` runs 9, 10 and 11 treat `225a9f7a` as the admitted canonical corpus and never call it defective; `8a31fb71` is the untracked fanout tree. |
| L92 | "recomputed all 6 corpus digests … (pin 2c6702d0…, **harness 8a31fb71**…)" | `8a31fb71` is a corpus digest; the harness is `c890c361…`. Contradicts L15/L34/L54 of the same file. |
| L34 | "F1 ACCEPTANCE … median **64.81 MB**" and L30 "artifact **0.727 MB**" | no retained artifact holds the three `f1-w20-r{1,2,3}` rows or a 0.727 MB artifact (`wave20/` contains only a before/after single-report pair). Mark `BELUM TERUKUR` or attach the rows. |

### C8 — `docs/frameworks/LEDGER.md`

| line | current | must become |
|---|---|---|
| L220 (L-014) | "30 modules / **536,624 B** (524 KiB)" | `run11/wave6/run-freeze.json` `instrument_archive`: 30 files / **538,568 B** (525.9 KiB), sha `1ca409cf…`. `l1-run11-report.md` L12 already has the correct number. |
| L61-65 (L-004) | "`stats.proposed=45, failed=56`" on a 100-file corpus | every L1 ledger records scanned 100 / proposed 45 / **failed 55**; 45+56 = 101. |
| L266-267 (L-016) | "Applied: `l1-run10-report.md` §2 corrected" | true only in part: §2 now prints a descending sort labelled "execution order", and §5 finding 06 still asserts the retracted drift. |

### C9 — `l2-run2-report.md`

| line | current | must become |
|---|---|---|
| L146 | "codegraph's index is 7.1× kyc's (**81.7 vs 11.5 KiB**)" | the ratio is right, the unit is not: 81,671 **B** (79.8 KiB) vs 11,488 **B** (11.2 KiB). Same for "15.6 KiB" at L147. |
| L148 | "codegraph also accepted **57 %** of the files kyc did" | 411/845 = **48.6 %**. 57 % is graphify's 481/845. |

### C10 — `l1-run9-report.md`

| line | current | must become |
|---|---|---|
| L5 | "every deterministic metric is **1.000× run8**" | kyc artifact 1.000 and query RSS 0.999, but codegraph artifact **1.0045**, kyc ingest peak RSS **1.0055**, codegraph query RSS **1.0032** (as `l1-run9-verification.md` §3.1 already states). |
| L5 | "inflated **1.60–1.81×**" for CPU-second and wall | CPU-s 1.617–1.698, wall 1.605–1.671; 1.81 is graphify's p50 ratio. |
| L5 | "plus **12 unlogged throwaway probes** bracket the swing" | no artifact exists for those probes; the 24 logged probes cover the kyc leg only (`cg_cpu` 0/24 over its own threshold). |

### C11 — ordering defects (the same class as L-016) in three reports

Per-rep cells are printed in ascending order rather than rep order, so the column labels are wrong even though the medians are right:

- `l1-run6-report.md` L20 wall → 4.0855 / 4.4139 / 4.5822; L26 p50 → 560.5 / 644.7 / 671.0; L27 solo → 488.5 / 584.2 / 599.6
- `l1-run7-report.md` L28 p50 → 637.6 / 646.8 / 660.6
- `l1-run8-report.md` L28 p50 → 529.9 / 582.8 / 613.3; L29 solo → 507.4 / 543.6 / 537.6

### C12 — `l1-throughput-calibration.md`

- L80: wave22's corpus digest is `8a31fb71…` in the ledger rows (the harness method); `2c6702d0…` is the expected pin over the same 677,295 B tree. Rewrite the parenthesis to name both and add the canonical `24ee7fa9…`.
- L78: "1.25× above run8's actual cell (3.39 s / 3.28 CPU-s vs 2.885 / 2.618)" — 1.25 is the **CPU** ratio; the wall ratio is 1.175. Say which.

---

## Claims that must be withdrawn

Withdrawn = not repairable by editing a digit; the sentence asserts something the artifacts contradict or cannot support.

1. **"run5 / run6 / run8: INVALID — evidence absent"** (`l1-run5-verification.md`, `l1-run6-verification.md`, `l1-run8-verification.md`). All three runs exist with 9 rows each and were completed **after** the documents were written. Withdraw the verdicts, not just the tables.
2. **"Every deterministic metric is 1.000× run8"** (`l1-run9-report.md` L5). Withdraw; the same file already quotes ×0.999 for RSS, and codegraph's artifact moved ×1.0045.
3. **"12 unlogged throwaway probes bracket the swing"** (`l1-run9-report.md` L5). No artifact. Withdraw or produce the rows.
4. **"The artifact is byte-identical across all three reps"** (`l1-run10-report.md` L63; `run10/improvement-ledger-graphify.jsonl` carried-finding note). Withdraw; L-012 itself explains why it cannot be true.
5. **"Nine samples drifted 6.463 → 7.493 (+16 %)"** (`l1-run10-report.md` L113-115). Withdraw; §2 of the same file disproves it.
6. **"Samples in execution order"** (`l1-run10-report.md` L34) — the list is sorted. Withdraw the label.
7. **"8/10 pairwise metric cells"** (`l1-run5-report.md` L29) and **"KALAH vs both opponents"** (`l1-equivalence-assessment.md` L23): the scorer records one KALAH (graphify) and SETARA vs codegraph.
8. **"T3 IMPROVED to MENANG vs graphify"** (`l1-equivalence-assessment.md` L18) — SETARA.
9. **final-head-to-head totals**: `29 MENANG / 12 SETARA / 3 KALAH` (L6) and `23/14/5` (L248) are both withdrawn; only per-row recounts survive, and they give 20/15/5. Also withdraw `2268,4 MB` as the L4 storm figure and `11 MENANG / 0 SETARA / 0 KALAH` (L24).
10. **`27 MENANG / 11 SETARA / 2 KALAH`** (`canonical-matrix-2026-11-20.md` L28) and **L4 9/0/1** (L26) — withdraw pending a recount against retained rows.
11. **`artifact SETARA (757,760 ≤ 1,488,978 gate)`** (`STATE.md` L11) and the wave22 report's "ingest_artifact_mb SETARA" — under the tolerance now in force the cell is KALAH, and `decision-next-step.json` already says so. Withdraw one of the two; they cannot both stand.
12. **`harness 8a31fb71`** (`STATE.md` L92) and **`theirs 225a9f7a M3-defective`** (`STATE.md` L54). Withdraw; both are mislabels that invert which corpus is admitted.
13. **`codegraph also accepted 57 % of the files kyc did`** (`l2-run2-report.md` L148) — 48.6 %.
14. **`15/15 probe executions … result counts and token estimates byte-identical across reps`** (`l1-holdout-results.md` L30) — only one rep's payloads are retained (`scratch/holdout/H*.json`); the cross-rep claim cannot be re-derived.
15. **Every headline number in `cluster-a-verdict.md`, `cluster-b-verdict.md`, `cluster-c-verdict.md`** — their declared source (`/root/.hermes/cache/scratch/cluster-b/`, `cx_scan.py` output, `bench/institutional/institutional-latest.json`) does not exist. Demote to `HISTORICAL / unreproducible` or re-measure.
16. **`L4 ingest 305,235 s`** and the rest of the SUB-217 block in `final-head-to-head.md` L17-27 — superseded by the same file's tables and by commit `0b4ba98`; the blockquote's "L4 = 11 MENANG / 0 SETARA / 0 KALAH" is arithmetically impossible for a 10-row table.

### Not withdrawn, but superseded — must be relabelled

- `task1-push200-verdict.md` L9-15: every figure is exact against the ledger it names (`20261109T192827Z`). A later official ledger on the same day (`20261109T195827Z`) records composite **406.0997 / 1363.0488** and professionalism **79.88 / 119.25**. Add "superseded by `ledger-20261109T195827Z`".
- `STATE.md` wave22 numbers (757,760 / 718,185 / 2.819785 s / 64.957 MB): correct **for the 677,295 B fanout corpus**, but they are presented in an "L1" context beside `docs/research` numbers measured on the 1,307,413 B admitted corpus. Add the corpus digest to every line that quotes them.
- `l1-holdout-results.md` L14: 3 → 4 nodes from the expected file.

---

## Top five findings (severity order)

1. **Three verification documents declare a run non-existent that exists, and each was written before its window opened.** `l1-run5-verification.md` 17:32:03Z vs window 17:32:30Z (27 s); `l1-run6-verification.md` 18:49:14Z vs 18:50:38Z (84 s); `l1-run8-verification.md` 21:00:00Z vs 22:04:21Z (64 min). `l1-run4-verification.md` was written mid-window and still says 1 of 9 cells. `LEDGER.md` L-001 records this exact failure and claims the rule was applied — five of the six affected documents (run3, run4, run5, run6, run8) were never rewritten; only run9's was superseded. Anyone reading the verification folder today concludes L1 has no valid run after run3.
2. **The headline L1–L4 verdict arithmetic is impossible.** `final-head-to-head.md` prints 29/12/3 (header), 23/14/5 (body total) and per-level subtotals that sum to 42 verdicts over 40 cells; the tables themselves recount to 20/15/5, with L2 off by one MENANG and L4 off by two. `canonical-matrix-2026-11-20.md` gives a third total (27/11/2, recount 26/12/2) from a different window whose opponents' absolute times differ by 2.4–3.1× (L1 codegraph ingest 3.84 s vs 11.8 s).
3. **The run10 "correction" did not correct.** §2 replaces sorted ascending triplets with a sorted **descending** list still labelled "execution order" (manifest order is 7.493/6.703/6.753/7.120/6.667/6.718/7.457/6.831/6.463); finding 06 still asserts the retracted "+16 % drift" 80 lines below the paragraph that disproves it; and §3 keeps "byte-identical at 905 445 B" for codegraph thirty lines above the paragraph explaining that byte-identity is impossible. L-016's "Applied" note is therefore only half true.
4. **Two corpora, one word "canonical", and a verdict that flips with the corpus.** 757,760/718,185 B are measured on the 677,295 B wave8 fanout tree; 729,088/773,363 B on the 1,307,413 B admitted L1 tree. Under the tolerance now in force the wave22 artifact cell is **KALAH** (5.5 % vs 1.45 %), not the SETARA that `STATE.md` and the wave22 report publish — and `decision-next-step.json` already publishes KALAH for the same cell. `STATE.md` simultaneously calls 8a31fb71 "canonical" and 225a9f7a "theirs … M3-defective", the inverse of every `docs/research` run.
5. **The top-level L1–L4 matrix has no surviving raw data.** `scratch/stress3/` (both `results2.jsonl` and `results_final.jsonl`, plus `canonical-20261120T054627Z/`) does not exist on this host, and the harness (`harness_final.py`) is gone with it. Every absolute number in `final-head-to-head.md` and `canonical-matrix-2026-11-20.md` is therefore UNSOURCED, including the two competing totals above — the repository cannot arbitrate between them.

Honourable mentions: `LEDGER.md` L-014 understates the run11 instrument archive by 1,944 B; `LEDGER.md` L-004's `failed=56` is impossible on a 100-file corpus; `l1-run5-report.md`'s −18.3 % uses the 3.29 s threshold as if it were run4's measurement; `l1-equivalence-assessment.md`'s three dropped indexes sum to 421,888 B, not the 413,696 B claimed; `l1-holdout-results.md` undercounts H1's expected-file hits (3 vs 4).

---

## Coverage

220 claims across 33 documents were recomputed claim-by-claim. The remaining ~109 files under `docs/research/` are corpus/admission plans, gate definitions, licence reviews and wave runbooks: their numbers are contract minima (`levels.py`), inventory counts, or plan targets, and they were checked only where they feed a table above (L2/L3/L4 corpus totals, shortfalls, admission refusal arithmetic — all MATCH in `l1-run11-report.md` and `l2-run2-report.md`). Two groups deserve explicit flags rather than silent omission:

- **Planning/gate documents** (`l1-run4-gate.md`, `competitor-improvement-finding-schema.md`, `final-score-schema.md`, `levels.py` mirrors): their numbers are definitions, not measurements. `l1-run4-gate.md` §4 is the source of the "9/10 vs 8/10" discrepancy and should be the arbiter.
- **Admission/inventory documents** (`corpus-exact-admission-audit.md`, `global-corpus-allocation-optimization.md`, `l4-*.md`, `canonical-*.md`): internally consistent where checked (6,791 − 6,484 = 307 duplicates; L5/L6 shortfalls 3,483 / 13,757), but they cite inventory runs whose JSON is not retained under `docs/`. They are UNSOURCED at the same level as the cluster verdicts and should be labelled `HISTORICAL` until the inventory is re-emitted.

No report was edited, no code was changed, no commit was made. This file is the only artifact.
