# L1 run10 Independent Verification

**Date:** 2026-11-26 · **Amended:** 2026-11-28 (UTC) — D11 re-quoted against the corrected
report; "zero numeric discrepancies" narrowed to "zero **arithmetic** discrepancies" (D1 and
D2 are identity discrepancies, not arithmetic). No verdict changed.
**Verifier:** independent subagent (not the run10 operator); read-only — no benchmark executed, no code changed, no commit, no re-run
**Scope:** the frozen artifacts under `.cache/competitive-acquisition/benchmarks/L1/run10/` plus `docs/research/l1-run10-report.md`, against `docs/frameworks/superpowers.md` (fail-closed verification), `docs/frameworks/LEDGER.md` L-001/L-005/L-006/L-010/L-012, and `docs/research/l1-run4-gate.md` §3.2
**Output:** this file only.

## Verdict

**run10: VALID AS EVIDENCE, WITH TWELVE RECORDED DISCREPANCIES, THREE MATERIAL — the classification holds, every headline number reproduces, and the artifact win is real but is *not* byte-identity.**

- `WINDOW_NOT_CERTIFIABLE` / `WINDOW_UNSTABLE`, harness exit 3 — **verified** (`run-manifest.json` `window_state`, `parsial-verdict-L1.json`, harness source §`main()` (`return 0 if certifiable else 3`, version `21798cbd…`), and `RUN_EXIT=3` in the harness log).
- Nine cells, unique keys, serial, 9/9 exit 0, 306 raw files = 9 × 34, one window id — **verified**.
- Every number in the builder's brief recomputes from the raw rows to the quoted precision. **Zero arithmetic discrepancies.** The two identity discrepancies this file itself raises (D1 byte-identity, D2 `corpus_id` misquote) are not arithmetic and are counted separately. All defects are in prose and in evidence shape, not in the arithmetic.
- **P1–P4, P8 PASS; P5/P6/P7 INDETERMINATE — verified.** §4 "equivalent-or-better": **NOT PERMITTED**, and the run correctly makes no such claim.
- **The artifact win is window-independent and stands on its own**: KYC 729 088 B vs graphify 773 363 B = −44 275 B (−5.72 %), and vs the paired codegraph 905 445 B = −176 357 B (−19.48 %). Neither figure needs a certifiable window, a normalised number, or a cross-window comparison. What it does need — same corpus, same code, same product versions — is pinned and still matches on disk today (§0).
- **`F-run9-graphify-ingest_artifact_mb` → `RETESTED_CLOSED` is justified**, but for a narrower reason than the report gives, and one of its stated justifications ("byte-identical") is false (§6.1).
- **Defects:** (D12) the run10 harness (`21798cbd…`, 71 772 B) was rewritten at 13:21Z and no copy is retained — the ledger pin identifies it but cannot restore it; the freeze covers only `src/`. (D1) "byte-identical across all three reps" is false for KYC and codegraph — three distinct sha256 per artifact; only the *size* and the *knowledge content* are identical, which is exactly what L-012 says to expect. (D4) the three artifact numbers use three different inclusion conventions. (D5) the three products ingested different subsets of the same corpus (45 / 26 / 82 files) and neither the ledger nor the report declares it. (D7) `probe-location-check.json`'s in-repo half has no retained raw evidence. (D11) the report's pre/mid/post sample series is the *sorted* values re-chunked into threes, so its "monotonically upward drift" is invented — the block's first sample is the highest and its last is the lowest. The refusal is unaffected: it is arithmetic on the extremes, not on a trend.

---

## 0. Pinned state — what I read

At read time (12:59Z) no `bench/**/*.py` had changed since the window opened, and the harness hash in all nine ledger rows matched the file on disk byte-for-byte. The harness and verifier were rewritten at **13:16–13:21Z**, after this verification started; that drift is recorded as D12 and is out of scope for the verdict.

| object | pin (sha256) | mtime (UTC) at read time (12:59Z) | note |
|---|---|---|---|
| `bench/competitive/runners/l1_baseline.py` | `21798cbd…f4cdb2`, 71 772 B | 2026-11-26 08:10:40 | **equals `harness_sha256` in 9/9 ledger rows** — this is the file that ran run10 |
| `bench/competitive/verifier.py` | (read) | 2026-11-26 07:27:20 | tolerance registry + digest algorithm |
| any `bench/**/*.py` newer than 12:44:11Z | **none** | — | `find -newermt` returned empty at 12:59Z |
| `src/know_your_context` (164 `.py`/`.sql`) | `bb088d1a…f9caa9` | — | **recomputed by me**; matches `run-freeze.json`, `code_identity`, and 0/164 per-file diffs |
| `.venv/bin/graphify` | `abd1f618…c2ef93b7` | — | matches |
| `codegraph` (node bin) | `80419260…642b1877` | — | matches |
| `.venv/bin/know-your-context` | `033e3ee1…0e045ce1` | — | launcher shim only (L-008), pins no code |

`bench/` is **untracked in git** (`git status --porcelain bench/` → `??`), so the `harness_sha256` is the only pin that exists; it is a content hash of the file that ran, which is the right pin.

Frozen artifacts read (size / mtime / sha256 prefix):

| artifact | bytes | mtime | sha256 |
|---|---|---|---|
| `run-manifest.json` | 27 760 | 12:48:36 | `815414bd…` |
| `parsial-verdict-L1.json` | 17 047 | 12:49:03 | `27a78199…` |
| `PARSIAL-verdict-L1.md` | 2 070 | 12:49:03 | `48996c9e…` |
| `ledger-kyc.jsonl` | 27 221 | 12:47:36 | `790ad19a…` |
| `ledger-codegraph.jsonl` | 29 670 | 12:48:16 | `7ebad759…` |
| `ledger-graphify.jsonl` | 27 084 | 12:47:56 | `537fe6f7…` |
| `product-identity.json` | 18 242 | 12:45:02 | `e8d4e09a…` |
| `ps-snapshot-pre-run.txt` | 16 634 | 12:45:02 | `d0d001fb…` (= manifest) |
| `prewindow-probe.jsonl` | 1 537 | **12:54:09** | `9ca92319…` |
| `prewindow-probe-attempt1-format-refused.jsonl` | 1 442 | **12:54:09** | `da40b0a9…` |
| `prewindow-gate.json` | 1 613 | **12:54:09** | `23fd9ec6…` |
| `probe-location-check.json` | 1 492 | **12:54:09** | `6fc2fcce…` |
| `improvement-ledger-{codegraph,graphify}.jsonl` | 3 714 / 4 274 | **12:55:28** | `04651481…` / `694a3dd4…` |

**The run10 harness is no longer recoverable (D12).** At 12:59Z the file on disk hashed to `21798cbd…f4cdb2`, matching all nine ledger rows; every source citation in this document was read from that version. Between 13:07 and 13:21Z — after this verification began — `bench/competitive/verifier.py` (`714c821f…`, 13:16), `bench/competitive/runners/l1_baseline.py` (`c23cd749…`, 94 333 B, 13:21), and two new test files (`test_artifact_tolerance.py` 13:07, `test_run10_probe_contract.py` 13:17) were rewritten. **No copy of the 71 772-byte run10 harness is retained anywhere on this host**, and `run-freeze.json` covers only `src/know_your_context` (164 files) — `code-file-manifest.txt` contains **zero** `bench/` entries. The sha256 in the ledger is therefore a pin whose bytes are gone: the run can be *identified* but not *re-executed*. This is L-008 one level worse — there the pin covered less than the claim, here the pin survives its subject.

The patches are consistent with this run's findings and are useful corroboration, not contradiction: `ingest_artifact_mb` now has `floor: 0.0, rel: 0.02, abs_cap: 0.02` (finding 04 accepted — the 1.0 MB floor is gone); `load_prewindow_probe` now accepts `PROBE_LEGACY_CPU_FIELDS = ("cpu_s",)` alongside `cg_cpu` (finding 02 accepted); and the probe now stages under `PROBE_LOCATION_SUBDIR` inside `bench_root` with a distinct refusal for a foreign git root (findings 01/03 accepted). `CALIB_MIN_SAMPLES = 9`, `CALIB_MAX_SPREAD = 1.15` and `return … else 3` are unchanged, so the run10 gate arithmetic still describes the current code path.

**Provenance note (not a defect in content):** the four pre-window files and the two improvement ledgers were written at 12:54–12:55, six to seven minutes **after** the window closed (12:48:36) and after the verdict (12:49:03). The probe bodies are byte-identical to the surviving scratch originals — `/root/.hermes/cache/scratch/l1run10-probe-attempt1.jsonl` and `…-attempt2.jsonl`, same sha256 — so the *rows* are contemporaneous; `prewindow-gate.json` itself is a post-hoc assembly of numbers, and it is the only place the attempt-1 harness refusal line is recorded. Treat it as a transcript reconstruction, not a contemporaneous gate output.

---

## 1. Criterion 1 — nine cells, unique keys, serial, exits, contamination

Recovered from the three ledgers (only source of truth; 9 rows total).

| # | product | rep | started | ended | wall s | gap from prev end | ingest exit | q exits |
|---|---|---|---|---|---|---|---|---|
| 1 | kyc | 1 | 12:45:22.353 | 12:45:34.789 | 2.840 | — | 0 | 0 ×10, 0 ×6 solo |
| 2 | graphify | 1 | 12:45:34.827 | 12:45:53.638 | 5.565 | +0.04 s | 0 | 0 |
| 3 | codegraph | 1 | 12:45:53.673 | 12:46:13.307 | 6.081 | +0.03 s | 0 | 0 |
| 4 | kyc | 2 | 12:46:13.358 | 12:46:25.933 | 2.800 | +0.05 s | 0 | 0 |
| 5 | graphify | 2 | 12:46:25.977 | 12:46:44.892 | 5.677 | +0.04 s | 0 | 0 |
| 6 | codegraph | 2 | 12:46:44.940 | 12:47:04.492 | 6.055 | +0.05 s | 0 | 0 |
| — | *mid calibration* | — | 12:47:11 | 12:47:23 | — | +6.8 s | — | — |
| 7 | kyc | 3 | 12:47:23.549 | 12:47:36.701 | 3.111 | +19.06 s | 0 | 0 |
| 8 | graphify | 3 | 12:47:36.745 | 12:47:56.106 | 5.804 | +0.04 s | 0 | 0 |
| 9 | codegraph | 3 | 12:47:56.155 | 12:48:16.660 | 6.235 | +0.05 s | 0 | 0 |

- **9 cells, unique keys** (`run_id, window_id, product, repetition`) — 9 distinct, no duplicates, no orphans.
- **Serial** — every cell starts after the previous one ends; the 19 s gap before rep 3 is the mid-window calibration block (three codegraph samples at 12:47:11–12:47:23), not an unexplained interleave. `serial: true`, `concurrency: 1`.
- **Exit codes** — 9/9 ingest exit 0, 90/90 query exits 0, 54/54 solo exits 0, zero timeouts, zero sigkills.
- **Window identity** — one `window_id` (`run10@2026-11-26T12:44:11.732581Z`) across all 9 rows, one `corpus_sha256` (`225a9f7a…`), one `workload_id`.
- **Raw fan-out** — `raw/` holds exactly **306** files = 9 cells × 34 (2 ingest + 10 queries × 2 + 6 solo × 2). Exact match to the declared shape.
- **Contamination** — `ps-snapshot-pre-run.txt` sha256 matches the manifest, 183 lines (header + 182 process rows), and **I read it**: no `pytest`, no `graphify watch`, no `codegraph daemon`, no second benchmark process (the only L1 process is the harness itself). The *boolean* nevertheless comes from the same three-string blocklist L-006 condemned (`contamination_snapshot()` — `blocklist = ("pytest", "graphify watch", "codegraph daemon")`); `clean: true` therefore carries no weight on its own. What actually discriminates here is the nine-sample spread, and it fired (`WINDOW_UNSTABLE`).

**Criterion 1: PASS.** One weak point (D8, non-discriminating contamination boolean) that does not change the outcome.

---

## 2. Criterion 2 — every claimed number, recomputed from raw rows

Medians are `statistics.median` of 3 reps. Values recomputed from `ledger-*.jsonl`, then cross-checked against `parsial-verdict-L1.json` (which stores the same medians independently).

| claim (brief / report) | recomputed | status |
|---|---|---|
| classification `WINDOW_NOT_CERTIFIABLE` / `WINDOW_UNSTABLE` | `status: WINDOW_UNSTABLE`, `certifiable: false`, reason `max/min=1.1594084614 > 1.15` | reproduces |
| harness exit **3** | source: `return 0 if window_state certifiable else 3`; harness log line `RUN_EXIT=3` | reproduces (see §8: not present in a frozen artifact) |
| attempt 1 refused at `f=0.724`, spread `1.109`, zero artifacts | `f=0.724095`, `spread=1.108958`, no file under `run10/` predates 12:45:02 | reproduces |
| attempt 2 admitted at `f=0.672`, spread `1.019`; window opened 12:44:11Z | `f=0.671746`, `spread=1.018767`, `started_utc=12:44:11.732581Z` | reproduces |
| calibration 9 samples `f=1.2107, f_lo=1.2017, f_hi=1.2764, max/min=1.1594` | `1.2106942 / 1.2016786 / 1.2763745 / 1.1594085` | reproduces (see D3) |
| artifact 729 088 B, all 3 reps | `0.6953125 MiB × 1 048 576 = 729 088` in 3/3 | reproduces |
| vs graphify 773 363 B = −44 275 B (−5.72 %) | `773 363 − 729 088 = 44 275`; `44 275/773 363 = 5.724996 %` | reproduces |
| vs codegraph 905 445 B = −176 357 B (−19.48 %) | `905 445 − 729 088 = 176 357`; `176 357/905 445 = 19.477384 %` | reproduces |
| `ingest_wall_s` median 2.840 [2.800–3.111] | `2.839731` [2.800127, 3.110813] | reproduces |
| `query_all_p50_ms` 583.20 [537.36–643.73] | `583.196053` [537.364639, 643.728149] | reproduces |
| `solo_w1_p50_ms` 545.42 [536.05–588.31] | `545.422106` [536.045500, 588.305006] | reproduces |
| ingest peak RSS 64.79 | `64.792969` [64.554688, 64.941406] | reproduces |
| query peak agg RSS 38.86 | `38.863281` [38.847656, 39.027344] | reproduces |
| w1 6/6, w2 4/4, errors 0, sigkill 0 | 6/6 · 4/4 · 0 · 0 in 9/9 cells | reproduces |
| normalised wall 2.346 / 2.363 | `2.839731/1.210694 = 2.345540`; `/1.201679 = 2.363137` | reproduces |
| normalised p50 481.70 / 485.32 | `481.703864` / `485.317849` | reproduces |
| normalised solo 450.50 / 453.88 | `450.503625` / `453.883530` | reproduces |
| P1–P4, P8 PASS; P5/P6/P7 INDETERMINATE | P5 `÷f_lo 2.363 ≤ 3.29`, P6 `485.32 ≤ 685`, P7 `453.88 ≤ 723`, all three forced `INDETERMINATE` by `protected_gate()`; P1 1.0, P2 1.0, P3 0, P4 0, P8 64.79 ≤ 81 | reproduces |
| finding 01: probe 6.578 CPU-s / 905 445 B vs 3.931 / 893 157 B; f 0.672 vs 1.211 = 1.80× | `1.210694/0.671746 = 1.80231`; `6.578/3.931 = 1.67337`; outside-repo artifact **re-measured on disk = 893 157 B** (892 928 B db = 218 pages + 229 B `.gitignore`) | ratio reproduces; in-repo CPU figure not recomputable (D7) |
| finding 04: 1.0 MB tolerance floor exceeds the artifact | `tol = max(1.0, 0.05×0.7375, 0) = 1.0 MB = 1 048 576 B > 729 088 B` | reproduces |
| report §3: "against 862 978 B the gap would read 133 890 B (15.5 %)" | `862 978 − 729 088 = 133 890`; `15.5149 %` | reproduces |

**PARSIAL reconciliation verified**: 10 metrics × 2 opponents = 20 cells, 0 `BELUM TERUKUR` (9 `MENANG`, 11 `SETARA`). Note what the 9 `MENANG` mean: the wall/p50/solo cells are *pairwise, within-window* comparisons — KYC faster than the opponent **in this window** — not certified absolutes. That is exactly why P5/P6/P7 can be `MENANG` as pairwise cells and `INDETERMINATE` as absolute gates at the same time, and why §4 of the gate is not satisfied.

Two checks the builder did not run, both of which pass:

- **p50 convention reproduced 9/9.** Nearest-rank `ceil(n/2)` over each cell's 10 `wall_ms` values equals the stored `query.all.p50_ms` exactly (0.0 difference, all nine cells); the same over the 6 `solo_w1` values equals `solo_w1_stats.p50_ms` exactly (9/9).
- **Answer payloads are deterministic.** All six W1 stdout payloads are byte-identical across the three reps. The four W2 payload digests differ across reps *only* because of the random `audit_event_id` field: after masking `"audit_event_id":"<32 hex>"`, all four W2 payloads hash identically across reps and byte lengths are equal (3 784 / 3 828 / 3 917 / 4 020). Same bytes, same result counts — the digest mismatch is provenance, not a content difference.

**Criterion 2: PASS — zero numeric discrepancies.**

---

## 3. Criterion 3 — artifact identity: real bytes, identical size, *not* identical files

### 3.1 The byte count is real

| check | kyc.sqlite3 rep1/2/3 | graph.json rep1/2/3 | codegraph.db rep1/2/3 |
|---|---|---|---|
| `stat` size | 729 088 / 729 088 / 729 088 | 773 363 ×3 | 905 216 ×3 |
| `page_count × page_size` | 178 × 4096 = **729 088** ×3 | n/a | 221 × 4096 = 905 216 ×3 |
| freelist pages | 0 / 0 / 0 | n/a | — |
| inode | 1472767 / 1473524 / 1474988 | distinct ×3 | distinct ×3 |
| mtime | 12:45:31 / 12:46:22 / 12:47:33 | 12:45:40 / 12:46:31 / 12:47:42 | 12:45:59 / 12:46:50 / 12:48:01 |
| sha256 | `920ab975…` / `d4a986cd…` / `83c97f4e…` | `42c72ab7…` ×3 | `4eff7fdf…` / `32909847…` / `8a9c0cb2…` |

Distinct inodes, distinct mtimes that track each rep's slot in the serial schedule, distinct `audit_event_id` per ingest (three different ids in the three `ingest.stdout` files). **No rep was copied.**

### 3.2 "Byte-identical" is false for KYC and codegraph — and L-012 says it must be

The report (§3) says *"Artifact bytes are byte-identical across all three reps, on disk and in the ledger, for all three products"*, and `improvement-ledger-graphify.jsonl` says *"the artifact is byte-identical across all three reps"*. Both statements are false as written:

- **graphify**: true — `graph.json` is `42c72ab7…` in all three reps.
- **kyc**: false — three distinct sha256. What *is* identical is the size (178 pages), and the **knowledge content**. I hashed every table's rows in each rep:

| table | rows | identical across 3 reps? |
|---|---|---|
| `files` | 45 | **yes** |
| `paths` | 45 | **yes** |
| `first_seen` | 45 | **yes** |
| `kinds` | 13 | **yes** |
| `nodes` | 2 652 | **yes** |
| `symbols` | 2 607 | **yes** |
| `graph_edges` | 2 750 | **yes** |
| `unresolved_refs` | 1 121 | **yes** |
| `symbols_watch`, `sqlite_sequence` | 1, 3 | **yes** |
| 9 empty tables | 0 | yes (trivially) |
| `event_log` | 5 | no |
| `invocation_journal` | 5 | no |
| `schema_migration` | 2 | no |
| `schema_versions` | 9 | no |
| `system_state` | 4 | no |

Exactly the L-012 finding: a byte-identical file is impossible because the artifact embeds a tamper-evident audit ledger whose content is "when this ran" plus a random invocation id. Five of 21 tables differ; all five are provenance. The honest formulation is the one L-012 prescribes — **size, page count and per-object content identical; 5 provenance tables non-deterministic by design** — and that is what the evidence supports. It is not what the report says.
- **codegraph**: false — three distinct `codegraph.db` hashes (`4eff7fdf… / 32909847… / 8a9c0cb2…`), same 905 216 B. The report's *"its three codegraph reps were byte-identical at 905 445 B"* is the same error.

**Severity: medium.** No verdict depends on byte-identity (the artifact claim is a size claim), but this is the precise claim L-012 exists to prevent, in a doc that cites L-012's fix. A reader who trusts "byte-identical" would believe determinism was proven more strongly than it was.

### 3.3 What the ledger records

`ledger-*.jsonl` records `artifact_mb` only — no artifact digest, no page count, no per-object digest. The "deterministic substitute" L-012 asks for (size, pages, ordered knowledge digest) exists in the store but is **not recorded in the ledger**; I had to recompute it here. That is the gap that let "byte-identical" be asserted without contradiction.

**Criterion 3: size-identity and knowledge-identity VERIFIED; byte-identity FALSE.**

---

## 4. Criterion 4 — calibration arithmetic from the nine sample rows

Samples come from `run-manifest.json.calibration.cpu_samples` and from the nine `calibration/{pre,mid,post}-0{1,2,3}` directories, which exist with stdout and recorded hashes. `REF = 5.578` CPU-s (codegraph run8 median), pinned in source as `CALIB_REF_CPU_S`.

| sample | CPU-s | ÷ REF | UTC (stdout mtime) |
|---|---|---|---|
| pre-01 | 7.493425 | 1.343389 | 12:45:09 |
| pre-02 | 6.702963 | 1.201679 | 12:45:15 |
| pre-03 | 6.753252 | 1.210694 | 12:45:22 |
| mid-01 | 7.119617 | 1.276375 | 12:47:11 |
| mid-02 | 6.666550 | 1.195151 | 12:47:17 |
| mid-03 | 6.717820 | 1.204342 | 12:47:23 |
| post-01 | 7.457265 | 1.336907 | 12:48:23 |
| post-02 | 6.831307 | 1.224688 | 12:48:29 |
| post-03 | 6.463145 | 1.158685 | 12:48:35 |

Mapping taken from `run-manifest.json.calibration.samples[].{sample,cpu_s}`, not from the report's prose (the report's series is wrong — see D11).

Sorted: `6.463145, 6.666550, 6.702963, 6.717820, 6.753252, 6.831307, 7.119617, 7.457265, 7.493425`. n = 9 ≥ `CALIB_MIN_SAMPLES = 9`.

| quantity | recomputed | claimed | status |
|---|---|---|---|
| `f` = median / REF | `6.753252 / 5.578 = 1.2106941556` | 1.2107 | reproduces |
| `f_lo` = p25 / REF | `6.702963 / 5.578 = 1.2016785586` | 1.2017 | reproduces |
| `f_hi` = p75 / REF | `7.119617 / 5.578 = 1.2763745070` | 1.2764 | reproduces |
| `spread` = max / min | `7.493425 / 6.463145 = 1.1594084614` | 1.1594 | reproduces |
| verdict | `1.1594 > 1.15` ⇒ `WINDOW_UNSTABLE` | same | reproduces |

**Both gate attempts recompute the same way** (`f` = median/REF; `f_lo/f_hi` = min/max of 3):

- attempt 1: samples 4.234 / 4.039 / 3.818 → `f = 4.039/5.578 = 0.724095`, `f_lo = 3.818/5.578 = 0.684475`, spread `4.234/3.818 = 1.108958`. Recorded `0.7241 / 0.6845 / 1.109` ✓.
- attempt 2: 3.747 / 3.730 / 3.800 → `f = 3.747/5.578 = 0.671746`, `f_lo = 3.730/5.578 = 0.668698`, `f_hi = 3.800/5.578 = 0.681248`, spread `3.800/3.730 = 1.018767`. Recorded `0.6717 / 0.6687 / 1.0188` ✓.

`in_band` recomputed independently: attempt 1 `f 0.724 ≤ 2.50`, `1.109 ≤ 1.15` → in band; attempt 2 `0.672 ≤ 2.50`, `1.019 ≤ 1.15` → in band. Both correct.

**Criterion 4: PASS.** Two reporting defects: (D3) `f_lo`/`f_hi` are the 25th/75th percentiles, not the sample extremes — the actual observed band is `[1.1587, 1.3434]`, wider on both sides than the quoted `[1.2017, 1.2764]`; (D11) the report's per-sample series is misassigned, which manufactures a monotone drift the data does not contain. Neither touches the arithmetic or the `WINDOW_UNSTABLE` verdict.

---

## 5. Criterion 5 — was attempt 1 a *format* refusal or a *host* refusal?

**Format/instrument refusal. Verified at four levels, none of which is prose.**

1. **The rows.** `prewindow-probe-attempt1-format-refused.jsonl` (sha256 `da40b0a9…`, byte-identical to the scratch original) has three probe rows carrying `cpu_s` — 4.234 / 4.039 / 3.818 — and **no `cg_cpu` key at all**.
2. **The reader.** `load_prewindow_probe()`'s jsonl branch is literally `samples = [float(r["cg_cpu"]) for r in rows if isinstance(r.get("cg_cpu"), (int, float))]` → 0 samples. (Its first branch tries `json.loads` on the whole file, which fails on a multi-line jsonl, so the row loop is what runs.)
3. **The reason string.** With 0 samples, `calibration_factor([])` yields `f = f_lo = f_hi = None`, so `window_state()` appends exactly one reason — `"no calibration samples recorded"` — and `prewindow_refusal()` returns `False`. The other three probe rows all carry `in_band: true`, so `"probe reported out of band"` cannot fire, and with `f = None` no host reason can fire either. The recorded line matches the source's f-string exactly: `window refused: pre-window probe not admissible: no calibration samples recorded`.
4. **The outcome.** The refusal is raised **before** `run_dir.mkdir()`, so zero artifacts: the earliest file anywhere under `run10/` is 12:45:02, about six minutes after the probe. `SystemExit(str)` → exit status 1, which is what `prewindow-gate.json` records.

**And the host was fine at attempt 1**: `f = 0.724 ≤ 2.50` and `spread = 1.109 ≤ 1.15` (recomputed above). Had the rows carried the field the reader expected, attempt 1 would have been admitted. The distinction is therefore not cosmetic — it is the difference between "the host was bad" and "the instrument was wired to the wrong key".

**Recorded correctly?** Yes in substance: `prewindow-gate.json` `cause` says *"probe rows used cpu_s; load_prewindow_probe's jsonl branch reads cg_cpu. Instrument-format refusal, not a host refusal; window never opened"*, and the report §1 and finding `L1-RUN10-02` say the same. Three caveats:
- The **harness's own message blames nobody and explains nothing** — "no calibration samples recorded" is indistinguishable to an operator from an empty probe. The report flags exactly this (`L1-RUN10-02`: *"the refusal message blames the host"* — arguably it blames no one; either way it does not say "field missing").
- "It did not consume the 3-attempt budget" is **not verifiable**: no artifact records a budget counter. It is a policy statement, consistent with the code path but not measured.
- The whole record of this refusal lives in a file written at 12:54:09 (§0), so it is a reconstruction from the operator's transcript, corroborated by the rows and the source. There is no contemporaneous log of the attempt-1 harness invocation.

**Criterion 5: PASS (with the provenance caveat above).**

---

## 6. Criterion 6 — what is window-independent, what is not

This is the criterion the run's own classification turns on, so it is worth separating explicitly.

| claim | depends on the window? | depends on corpus / code / versions? | status |
|---|---|---|---|
| KYC artifact = 729 088 B (178 × 4096, freelist 0) | **no** — bytes are not CPU-bound; the harness does not normalise them (`normalize: False` for `ingest_artifact_mb`) | yes: corpus tree `225a9f7a…`, code `bb088d1a…`, KYC 0.3.0, staging inside the repo | **valid** |
| graphify artifact = 773 363 B | **no** — same bytes in run8, run9 and run10, i.e. across a ~1.7× host swing | yes: corpus, graphify 0.9.95 | **valid** |
| codegraph artifact = 905 445 B | **no**, but see next row | yes, **and** staging location (in-repo 905 445 vs outside 893 157) **and** run (run8 901 349 = 220 pages vs run9/10 905 445 = 221 pages, same corpus, same version) | **valid ± 1 page (±0.45 %)** |
| −44 275 B (−5.72 %) vs graphify | **no** | yes | **valid** |
| −176 357 B (−19.48 %) vs codegraph | **no** | yes, plus the one-page instability above | **valid, ±0.45 % denominator uncertainty** |
| hit rates 6/6, 4/4; errors 0; sigkill 0 | **no** — counted, not timed | yes | **valid** |
| ingest RSS 64.79; query agg RSS 38.86 | effectively no (not normalised by design; L-009/§1.3 says RSS moves ×1.000–1.007 across a 1.62× swing) | yes | **valid** |
| wall 2.840 / p50 583.20 / solo 545.42 **raw** | **yes** — absolute times on a host whose nine calibration samples spanned 6.463–7.493 CPU-s | — | **recorded, not certifiable** |
| normalised wall 2.346 / p50 481.70 / solo 450.50 | **yes** — normalisation is only as good as the window it divides by, and this window failed its own stability rule | — | **arithmetic only; no verdict** |
| P5 PASS / P6 PASS / P7 PASS | **yes** | — | **not permitted** — correctly withheld as INDETERMINATE |
| "equivalent-or-better" (§4 of the gate) | **yes** — §4.2(4) is unmet | — | **NOT PERMITTED**, and not claimed |

**The artifact win is valid independent of the window.** Two independent supports: (a) the mechanism — artifact bytes are a function of the corpus, the code and the product, and the harness itself refuses to normalise them; (b) the empirical record — graphify produced byte-identical 773 363 B artifacts in run8, run9 and run10, three windows whose CPU throughput differed by ~1.7×, and codegraph produced 905 445 B in run9 and run10.

**No "equivalent-or-better" claim is permitted**, for three separate reasons, any one of which suffices:
1. P5/P6/P7 are INDETERMINATE by contract — the run cannot assert an absolute latency/wall gate;
2. the latency/wall comparisons are within one window, so they are `MENANG` *relative* results on a host that failed its stability rule, not certified absolutes;
3. the artifact cells that carry the size advantage return **SETARA**, not MENANG, because `tol = max(1.0 MB, 5 %, band/2) = 1.0 MB` and `1.0 MB > 0.695 MB` — the cell cannot discriminate until an opponent artifact exceeds `0.6953 + 1.0 = 1.6953 MB` (2.44× KYC's own size). The 5.72 % win is invisible in the verdict field by construction (finding 04 is correct and I recomputed it).

## 6.1 `F-run9-graphify-ingest_artifact_mb` → `RETESTED_CLOSED`

**Justified — but on the within-run comparison, not on the report's cross-run narrative.**

- **What is sound.** Within one run, one corpus, one code pin, one window: KYC 729 088 B < graphify 773 363 B by 44 275 B. Both numbers are deterministic, both are medians of three reps whose *sizes* agree exactly, and the direction is unambiguous. A deterministic byte comparison **does not need a certifiable window** — no normalisation divisor enters it. That is enough to close a finding whose content was "KYC is behind graphify on artifact bytes".
- **What is not sound as stated.** The ledger's closure note — *"closed by measurement, not by tolerance: the byte direction reversed and the artifact is byte-identical across all three reps"* — rests on a false clause (D1). The direction reversal is real; the byte-identity is not, and it is not needed.
- **What is unpinned.** The report's *"KYC is now 44 275 B smaller"* implicitly leans on the run9→run10 change (819 200 B → 729 088 B, −90 112 B, −11.0 %). run9's `product-identity.json` carries **no `code_identity`** (older schema) and the version string stayed `know-your-context 0.3.0`, so **the claim that the code changed between run9 and run10 is asserted, not pinned**. It does not matter: the closure needs only run10's own two numbers.
- **What it must carry.** The 862 978 B reference is correctly excluded (run10 reproduces neither 862 978 nor 893 157 in any measured cell, and the report says so). Good.

---

## 7. Discrepancies — both values

| # | where | value A (as claimed) | value B (as measured) | severity |
|---|---|---|---|---|
| **D1** | run10 report §3; `improvement-ledger-graphify.jsonl` closure note | "artifact bytes are **byte-identical** across all three reps … for all three products"; "the artifact is byte-identical across all three reps" | kyc `920ab975… / d4a986cd… / 83c97f4e…`; codegraph `4eff7fdf… / 32909847… / 8a9c0cb2…`. Identical **size** (729 088 = 178 pages; 905 216 = 221 pages) and identical **knowledge content** (5 of 21 tables differ, all provenance: `event_log`, `invocation_journal`, `schema_migration`, `schema_versions`, `system_state`) — exactly the L-012 exception | **medium** — contradicted by on-disk bytes and by L-012; no verdict depends on it |
| **D2** | run10 report §header | corpus `competitive-acquisition/admitted/L1:225a9f7a9b0a…` | ledger `corpus_id` = `…L1:0383d3c698eeea08…`; `225a9f7a9b0a…` is the `tree_digest` (verified against `admitted/L1/manifest.json`) | low — both digest strings are real, the id is misquoted |
| **D3** | report §2 and §4 note | "`f_lo = 1.2017`, `f_hi = 1.2764` … clear their thresholds at *every* point of the calibration band" | `f_lo`/`f_hi` are p25/p75 (`s[2]`, `s[6]`); the observed range is `min/REF = 1.1587 … max/REF = 1.3434`. P5/P6/P7 still clear at both true extremes — wall `2.8397/1.1587 = 2.451 ≤ 3.29`, p50 `583.20/1.1587 = 503.3 ≤ 685`, solo `545.42/1.1587 = 470.7 ≤ 723` — so no verdict changes | low-medium — the band is understated by ~4 % at each end |
| **D4** | report §3 + both improvement ledgers | KYC 729 088 (sqlite file only) vs graphify 773 363 (`graph.json` only) vs codegraph 905 445 (**whole** `.codegraph/` dir incl. a 229 B `.gitignore`) | whole-output convention: KYC store **737 547 B** (13 files), graphify `graphify-out/` **3 304 665 B** (92 files, incl. `graph.html` 898 007), codegraph **905 445 B** (2 files) → KYC −167 898 B (−18.54 %) vs codegraph, −77.7 % vs graphify | **medium** — three inclusion rules in one table; the *sign* survives both conventions, the *magnitude* does not |
| **D5** | ledger rows, both improvement ledgers, report | corpus described as "100 files" for all three products | KYC ingested **45/100** (`stats: scanned 100, proposed 45, failed 55 UNSUPPORTED_MEDIA_TYPE`); codegraph indexed **26/100**; graphify skipped 18 as unclassified (**82**) | **medium** — this is the L-004 hazard; the admitted-file counts live only in `raw/*/ingest.stdout`, not in the ledger row or the report. The size claim is *stronger* than stated (KYC is smaller while ingesting fewer files) but the comparison is not like-for-like and must be declared |
| **D6** | report §3, ledger | codegraph artifact 905 445 B treated as a fixed denominator | run8 = 901 349 B (220 pages), run9 = run10 = 905 445 B (221 pages), same corpus `225a9f7a…`, same version 1.6.2 → 1 page (4 096 B, 0.45 %) of run-to-run instability | low — moves −19.477 % to about −19.38 %/−19.57 % |
| **D7** | `probe-location-check.json` | in-repo cell "6.578 CPU-s / 905 445 B", presented as a measurement | `run10/probe-location-check/` **does not exist**; only the summary JSON survives. The outside-repo cell **is** re-measurable (893 157 B = 218 pages, 26 files / 139 nodes / 333 edges — I re-read it), and 905 445 B matches the frozen in-repo cell, but **6.578 CPU-s has no raw row** | **medium** — the finding is directionally corroborated and internally consistent, but half of it is a single unreproducible number |
| **D8** | `run-manifest.json` `contamination.clean: true` | "clean" | the flag is still `blocklist = ("pytest", "graphify watch", "codegraph daemon")` — an input that would make it false is unlikely, i.e. decoration (L-006). The snapshot itself is real and I read it: no competing load | low-medium — the window-stability check is the real discriminator and it fired |
| **D9** | `prewindow-gate.json`, `probe-location-check.json`, both improvement ledgers | presented as run artifacts | written at **12:54:09 / 12:55:28**, 6–7 min after the window closed and after the verdict; probe bodies byte-identical to scratch originals, but the gate file and the finding ledgers are post-hoc | low — content provenance OK, contemporaneity is not |
| **D10** | `prewindow-gate.json` note; report §1 | "attempt 1 did not count against the 3-attempt budget" | no artifact records an attempt counter; 0 matching rows anywhere | low — policy claim, unverifiable |
| **D11** | run10 report §2 | **as originally verified (13:27Z revision):** "Samples (CPU-s): pre 6.463 / 6.667 / 6.703 · mid 6.718 / 6.753 / 6.831 · post 7.120 / 7.457 / 7.493"; "The window drifted monotonically upward by 16 %". **As of the 13:58Z rewrite (quoted here on 2026-11-28):** "Samples in execution order: 7.493 / 7.457 / 7.120 / 6.831 / 6.753 / 6.718 / 6.703 / 6.667 / 6.463" — a descending sort, again labelled execution order | the manifest's actual per-sample map is pre **7.493 / 6.703 / 6.753** · mid **7.120 / 6.667 / 6.718** · post **7.457 / 6.831 / 6.463**. The block's **first** sample is the highest and its **last** is the lowest; the series is non-monotone (pre-02/03 sit below mid-01; post-03 is the minimum). Both printed series are sorts of the same nine values, not the execution order | **medium** — the monotonicity is invented, and it is the report's stated rationale for refusing the window. The refusal itself does not depend on it: `max/min = 7.493425/6.463145 = 1.1594 > 1.15` is arithmetic on the extremes and stands |
| **D12** | `run-freeze.json`, `wave6/code-file-manifest.txt`, `bench/` | the run is pinned ("code pin `bb088d1a…`", `harness_sha256 21798cbd…`) | the harness pin has **no retained bytes** and the freeze covers only `src/know_your_context` (164 files, 0 `bench/` entries); the harness was rewritten at **13:21Z**, ~37 min after the window closed, so `21798cbd…` (71 772 B) is unrecoverable on this host | **medium** — identification survives, re-execution does not; a benchmark whose instrument cannot be restored can be audited but not reproduced |

---

## 8. What I could not verify, and why

- **The run10 harness bytes** — `21798cbd…` is gone from disk and from the freeze; all source claims here were read from that version at 12:59Z, before the 13:16–13:21Z rewrite (D12).
- **The 6.578 CPU-s in-repo location-check measurement** — no raw timing row retained (D7). Only the artifact size half is re-measurable.
- **The attempt budget counter** — no such artifact exists (D10).
- **Exit code 3 as frozen evidence** — it is verified from the harness source (`return … else 3`) and from `RUN_EXIT=3` in `/root/.hermes/cache/scratch/l1run10-window.log`, but **no artifact inside `run10/` records the process exit status**. The log is a live scratch file, not part of the frozen set.
- **Cross-run code change (run9 → run10)** — run9's `product-identity.json` predates `code_identity`; the version string is unchanged. The 729 088 B figure is pinned and reproducible today, but *why* it is 90 112 B smaller than run9 cannot be shown from artifacts.
- **The 862 978 B codegraph reference** — not reproduced by any run10 cell (correctly excluded by the report); provenance unverified here, out of scope.
- **`sysctl`/host-level load during the window** — no in-window loadavg series beyond the three probe rows and the 9 calibration samples.

---

## 9. Bottom line for the orchestrator

1. The **classification is correct** and fail-closed: `WINDOW_NOT_CERTIFIABLE (WINDOW_UNSTABLE)`, exit 3, `publishable: false`, P5/P6/P7 withheld.
2. Every **number** in the brief reproduces. Do not re-derive them from the prose — the prose carries most of the defects above while the numbers carry none.
3. The **artifact win is real and window-free**: −44 275 B (−5.72 %) vs graphify, −176 357 B (−19.48 %) vs the paired codegraph, signed and reproducible on pinned inputs. Quote it as a byte delta, never as the `ingest_artifact_mb` verdict (SETARA by tolerance floor), and never as "byte-identical".
4. **No equivalence claim.** Fix D1, D5 and D11 before this run is cited anywhere: "byte-identical" → "identical in size, page count and knowledge content; 5 provenance tables differ by design"; add the per-product admitted-file counts (45 / 26 / 82) beside the byte table; replace the invented monotone drift with the actual non-monotone series.
5. `F-run9-graphify-ingest_artifact_mb` → `RETESTED_CLOSED` stands on run10's own within-run comparison; drop the byte-identity justification, keep the direction.
6. **Restore the harness pin before run11.** The fixes already landed (artifact floor 0.0/2 %, `cpu_s` accepted on read, probe staged in the same git root) address findings 01–04; what is still missing is that `bench/` is not in the freeze, so no future run can be re-executed from its own artifacts. Extend `code_identity()` to cover the runner, or record the runner bytes alongside `code-file-manifest.txt`.

---

## 10. Corrections applied (2026-11-28)

| # | original text | corrected to | evidence |
|---|---|---|---|
| 1 | header: no amendment note | amendment note: D11 re-quoted against the 13:58Z report; "zero numeric" → "zero arithmetic" | this file (13:27:07Z) predates the report rewrite (13:58:56Z) |
| 2 | L14 "**Zero numeric discrepancies**" | "zero **arithmetic** discrepancies"; D1 (byte-identity) and D2 (`corpus_id`) are identity discrepancies and are counted separately | D1 and D2 rows of this file |
| 3 | D11 quoted report text ("pre 6.463 / 6.667 / 6.703 … drifted monotonically upward by 16 %") that no longer exists | D11 now quotes both revisions — the original, and the 13:58Z replacement, which printed a descending sort still labelled "execution order" | `run10/run-manifest.json` `calibration.samples[]` |
