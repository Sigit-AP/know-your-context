# L1 run11 — canonical corpus, all three products, per-opponent window

**Classification: `WINDOW_NOT_CERTIFIABLE` (`WINDOW_UNSTABLE`).** Deterministic metrics are
publishable; **P5/P6/P7 carry no verdict**. Harness exit code **3**.

- run id `run11`, window `run11@2026-11-27T08:42:41.524320Z` → `08:47:05.362218Z`, serial, concurrency 1
- corpus `.cache/competitive-acquisition/admitted/L1`: **100 files / 1,307,413 B / 16,860 LOC**, tree
  `225a9f7a9b0a494f73c3fae795b70b97fb1b6d9cee4fb035129d96ea04719dc0` (`git-blob-path-sha256-v1`, root
  `manifest.json` 41,778 B excluded), recomputed independently from disk this session — matches the
  manifest and both admission verification records. Contract minimums (100 / 5,843 / 400,000 B) met.
- product identity: kyc `0.3.0` (`033e3ee1…`, entry-point bytes only) · graphify `0.9.95` `abd1f618…` ·
  codegraph `1.6.2` `80419260…`; instrument `1ca409cf…` (30 modules / 538,568 B archived in `wave6/instrument/`).

## 1. Which corpus, and why

`.superpowers/finish-loop/wave5/corpus-L1` is **excluded, not compared**. It is 696,083 B on disk
(677,295 B content + 18,788 B manifest) against the canonical 1,307,413 B, its own tree digest is
`24ee7fa9…` not `225a9f7a…`, `.gitignore:6` ignores `.superpowers/`, and `verify_materialized` returns
**FAIL** on it: `plan_missing` 1 (`codegraph/CHANGELOG.md`), `plan_extra` 1
(`codegraph/__tests__/absent-member-calls.test.ts`). That failure is what
`tests/competitive/test_verify_materialized.py::test_real_l1_corpus_if_present` reports — this session:
**1 failed, 17 passed, exit 1**. `225a9f7a` is canonical because it is the pinned digest recomputed from
the tracked, admitted corpus, **not** because it produced better numbers; both failure modes are corpus
identity, not product behaviour, so nothing about either product changes with the choice.

## 2. Pre-window gate — one attempt, admitted

| # | probe `cg_cpu` (CPU-s) | f | spread | in_band | outcome |
|---|---|---|---|---|---|
| 1 | 6.7027 / 7.4194 / 7.3552 | 1.3186 | 1.1069 | true | **admitted, exit 0** |

Cell was the window's own codegraph cell (same argv, same input digest, `inside-git-root`); the
post-window audit confirms it (`ratio` 1.1226 ≤ 1.15, `agree: true`). Attempts used 1 of 3; no retry needed.

## 3. In-window calibration — nine samples, window failed its own test

`f = 1.1745`, `f_lo = 1.1515`, `f_hi = 1.2082`, `n = 9`, `max/min = 1.1981 > 1.15` ⇒ `WINDOW_UNSTABLE`,
`certifiable: false`. Execution order (CPU-s): 7.272 / 6.739 / 6.423 / 6.535 / 6.552 / 6.696 / 6.258 /
6.191 / 7.417. Block medians 6.739 → 6.258 (`block_ratio` 0.9286), slope −0.0206 CPU-s/sample,
first-of-block 0.9865×. The extreme is one late sample (7.417) against a minimum of 6.191; the record
does not support a drift claim in either direction, and none is made. No retry: re-running for a calmer
spread is optional stopping against the same rule.

## 4. Per-opponent results (medians of 3 reps, never merged)

KYC: `ingest_wall_s` 2.5408 [2.3396–3.1375]; `query_all_p50_ms` 540.19 [500.00–585.09]; `solo_w1_p50_ms`
528.10 [505.94–543.73]; `ingest_peak_rss_mb` 64.86 [64.73–64.96]; `query_peak_agg_rss_mb` 38.97
[38.95–39.14]; w1 6/6, w2 4/4, errors 0, sigkill 0 — every rep; 9/9 ingest exit 0.

| metric | kyc | graphify | codegraph | verdict vs graphify / vs codegraph |
|---|---|---|---|---|
| coverage (accepted / 100) | **45/100** (55 rejected, reason UNDECLARED) | **82/100** (18, "no supported extension or shebang") | **26/100** (74, reason UNDECLARED) | — |
| `ingest_artifact_mb` | 0.6953125 MiB (**729,088 B**) | 0.7375364 MiB (**773,363 B**) | 0.8634996 MiB (**905,445 B**) | MENANG / MENANG |
| `ingest_wall_s` raw [min–max] / ÷f / ÷f_lo, n=3 | 2.5408 [2.3396–3.1375] / 2.1633 / 2.2066 | 5.8632 [5.4322–6.2982] / 4.9919 / 5.0920 | 6.8287 [6.6653–7.1554] / 5.8139 / 5.9305 | MENANG / MENANG |
| `query_all_p50_ms` raw / ÷f / ÷f_lo, n=3 | 540.19 / 459.92 / 469.14 | 884.20 / 752.80 / 767.90 | 772.16 / 657.41 / 670.59 | MENANG / MENANG |
| `solo_w1_p50_ms` raw / ÷f / ÷f_lo, n=3 | 528.10 / 449.62 / 458.64 | 839.53 / 714.77 / 729.10 | 741.85 / 631.60 / 644.27 | MENANG / MENANG |
| `ingest_peak_rss_mb` | 64.86 | 184.02 | 308.42 | MENANG / MENANG |
| `query_peak_agg_rss_mb` | 38.97 [38.95–39.14] | 47.07 [47.04–47.08] | 141.02 [139.93–141.07] | SETARA / MENANG |
| w1 / w2 / query_error / sigkill | 6/6 · 4/4 · 0 · 0 | 6/6 · 4/4 · 0 · 0 | 6/6 · 4/4 · 0 · 0 | SETARA / SETARA |

Verdicts are `bench/competitive/runners/l1_baseline.py report` output for `run11`
(`parsial-verdict-L1.json`), 10 metrics × 2 opponents = 20 cells, 0 `BELUM TERUKUR`. One difference from
run10 is an instrument property, not a result: `PAIRWISE_TOLERANCE["ingest_artifact_mb"]` in the current
tree uses `rel` 2 % with `abs_cap` 2 %, where run10 applied a 1.0 MiB absolute floor that exceeded the
whole artifact and forced SETARA. This task changed no tolerance; the byte delta is quoted in both
readings, and both directions of the artifact comparison favour KYC on bytes.

Normalisation: single 9-sample block, `f` throughout, `f_lo` for the pessimistic end. Artifact bytes are
deterministic across all three reps for all three products (one byte value per product; L-012 provenance
tables differ by design). **Artifact, against each reference separately:** KYC 729,088 B is **44,275 B
(5.72 %) below graphify** 773,363 B and **176,357 B (19.48 %) below codegraph** 905,445 B; graphify is
132,082 B (14.59 %) below codegraph. Coverage differs per product (45 / 82 / 26 of 100), so each number
is read with its own accepted subset (L-015) — codegraph's 26-file index is not a 100-file measurement.

## 5. P1–P8 (kyc, median [min–max], n=3)

| gate | metric | value | threshold | verdict |
|---|---|---|---|---|
| P1 | `w1_hit_rate` | 1.0 [1.0–1.0] (6/6 ×3) | 1.0 | **PASS** |
| P2 | `w2_hit_rate` | 1.0 [1.0–1.0] (4/4 ×3) | 1.0 | **PASS** |
| P3 | `query_error_rate` | 0 [0–0] | 0 | **PASS** |
| P4 | `query_sigkill` | 0 [0–0] | 0 | **PASS** |
| P5 | `ingest_wall_s` | 2.5408 [2.3396–3.1375]; ÷f_lo 2.2066 | ≤ 3.29 | **INDETERMINATE** (window) |
| P6 | `query_all_p50_ms` | 540.19 [500.00–585.09]; ÷f_lo 469.14 | ≤ 685 | **INDETERMINATE** (window) |
| P7 | `solo_w1_p50_ms` | 528.10 [505.94–543.73]; ÷f_lo 458.64 | ≤ 723 | **INDETERMINATE** (window) |
| P8 | `ingest_peak_rss_mb` | 64.86 [64.73–64.96] | ≤ 81 | **PASS** |

P5/P6/P7 clear their thresholds raw and at every point of the calibration band and still receive no
verdict: §4.2(4) refuses the window. That is a statement about the host, not the product.

## 6. L2–L6 — BLOCKED, measured deltas from `bench/competitive/levels.py`

Host measured this session: **2 physical cores, 4,101,312,512 B RAM (3,911.3 MiB), 90,515,689,472 B free
disk (84.30 GiB)**. No contract or threshold is lowered to admit a level.

| level | contract (levels.py) | measured host | exact shortfall | corpus | what would have to change |
|---|---|---|---|---|---|
| L2 MEDIUM | 2 cores / 4 GiB RAM / 2 GiB disk; 1,000 files / 58,295 LOC / 4,000,000 B; conc 10, 60 queries | 2 cores / 3,911.3 MiB / 84.30 GiB | **RAM −193,654,784 B (−184.7 MiB)**; cores 0; disk 0 | present & verified PASS: 1,000 files / 230,681 LOC / 10,186,372 B, digest `232e1dba…` | +184.7 MiB usable RAM (4 GiB total); `admission_check("L2")` refuses on this one reason only |
| L3 HIGH | 4 cores / 8 GiB / 4 GiB; 5,000 files / 294,082 LOC / 20,000,000 B; conc 50, 100 queries | 2 cores / 3,911.3 MiB / 84.30 GiB | **−2 cores; RAM −4,488,622,080 B (−4,280.7 MiB ≈ 4.18 GiB)**; disk 0 | tree on disk at `benchmarks/L2/admitted/L3`: 5,000 files / 2,120,254 LOC / 193,197,047 B — clears the corpus minimums, **no verification record** | host with ≥4 physical cores and ≥8 GiB RAM; corpus then needs a `verify_materialized` PASS |
| L4 SUPER-COMPLEX | 4 cores / 8 GiB / 4 GiB; 5,137 files / 2,117,598 LOC / 76,800,000 B; conc 50, 100 queries | as above | **−2 cores; RAM −4,280.7 MiB**; disk 0 | staging tree at `20261122-l4/staging/L4`: 12,939 files / 4,698,899 LOC / 219,223,954 B — above every minimum, **not an admitted corpus** | same host change; the L4 corpus has to be re-cut to contract and verified, not just present |
| L5 EXTREME-1 | 4 cores / 8 GiB / 8 GiB; 10,274 files / 4,235,196 LOC / 153,600,000 B; conc 100, 200 queries | as above | **−2 cores; RAM −4,280.7 MiB**; disk 0 | absent | ≥4 cores / 8 GiB; concurrency 100 also unproven on 2 cores |
| L6 EXTREME-2 | 8 cores / 16 GiB / 16 GiB; 20,548 files / 8,470,392 LOC / 307,200,000 B; conc 200, 400 queries | as above | **−6 cores; RAM −12,472.7 MiB (12.18 GiB)**; disk 0 | absent | a different host class entirely: ≥8 cores, ≥16 GiB |

Disk is never the blocker here (84.30 GiB free vs 1–16 GiB floors). L2's corpus exists and verifies;
L3–L6 have no materialized corpus and would still fail admission after materialization, because the
resource deficit is independent of corpus size.

## 7. Files

`run11/{run-manifest.json, ledger-{kyc,graphify,codegraph}.jsonl, product-identity.json,
parsial-verdict-L1.json, PARSIAL-verdict-L1.md, prewindow-gate.json, prewindow-probe.jsonl,
l1-run11-verdict.json, run11-console.log, ps-snapshot-pre-run.txt, raw/, stores/, calibration/,
wave6/}`. Harness side effects outside `run11/` (by design, unchanged by this task):
`benchmarks/L1/prewindow-probe.jsonl` + `.prewindow-probe/` (pre-window evidence must live outside the
run dir so a refusal leaves no run artifacts, L-007), and the rewritten `benchmarks/L1/{inputs/,
fan-out-report.json, product-identity.json, wave6/run-freeze-pointer.json}`. No commit.