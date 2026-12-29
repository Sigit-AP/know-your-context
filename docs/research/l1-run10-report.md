# L1 run10 — v9 deterministic store, per-opponent window

**Corrections (2026-11-28, UTC).** Three defects found by the numeric and hallucination
audits are corrected in place; the measurement tables are unchanged:

1. §2 printed the calibration samples **sorted descending** and labelled them "execution
   order". It now prints `calibration.samples[]` order with block boundaries.
2. §5 finding 06 repeated the retracted **"+16 % monotone drift"**, which §2 of the same
   file disproves. Withdrawn; the finding now rests on the `max/min` arithmetic.
3. §3 said codegraph's three reps were **"byte-identical at 905 445 B"**. They share a size
   and have three distinct file hashes; restated, consistent with LEDGER L-012.
4. §1 line 2 gave the corpus as `…L1:225a9f7a9b0a…`; `225a9f7a…` is the **tree digest**,
   the ledger's `corpus_id` is `…L1:0383d3c698ee…`. Both now appear with their roles.

**Classification: `WINDOW_NOT_CERTIFIABLE`** (`WINDOW_UNSTABLE`). Deterministic metrics are
publishable; **P5/P6/P7 carry no verdict**. Harness exit code **3**.

- run id `run10`, window `run10@2026-11-26T12:44:11.732581Z` → `12:48:36.088489Z`
- corpus `competitive-acquisition/admitted/L1:0383d3c698ee…` (ledger `corpus_id`), tree digest `225a9f7a…` (100 files / 16 860 loc / 1 307 413 B)
- code pin `bb088d1a6f18fa2acce20296f1cdb2f3584dc21c85f106d48585bdf611f9caa9` (164 source files), per-run freeze `run10/wave6/run-freeze.json`
- products: kyc `0.3.0` (launcher `033e3ee1…`, entry-point bytes only), graphify `0.9.95` `abd1f618…`, codegraph `1.6.2` `80419260…`

## 1. Pre-window gate — two attempts, one refusal, one admission

| # | UTC | codegraph CPU-s samples | f | spread | in_band | harness |
|---|---|---|---|---|---|---|
| 1 | 12:38:38 | 4.234 / 4.039 / 3.818 | 0.724 | 1.109 | true | **refused, exit 1** |
| 2 | 12:43:51 | 3.747 / 3.730 / 3.800 | 0.672 | 1.019 | true | admitted |

Attempt 1's exact refusal line:

```
window refused: pre-window probe not admissible: no calibration samples recorded
```

It was a **format** refusal, not a host refusal: the probe rows carried `cpu_s` while
`load_prewindow_probe`'s jsonl branch reads `cg_cpu`. No run directory was created, so the
refusal left zero artifacts (L-007). It did not consume the 3-attempt budget. The gate opened
on a host faster than the reference (`f` = 0.67 against `REF` 5.578 CPU-s).

## 2. In-window calibration — nine samples, and the window failed its own test

`f = 1.2107`, `f_lo = 1.2017`, `f_hi = 1.2764`, `n = 9`, `max/min = 1.1594 > 1.15` ⇒
`WINDOW_UNSTABLE`, `certifiable: false`.

Samples in **execution order** (CPU-s, manifest `calibration.samples[]`, blocks pre/mid/post):
7.493 (pre‑01) / 6.703 (pre‑02) / 6.753 (pre‑03) / 7.120 (mid‑01) / 6.667 (mid‑02) / 6.718 (mid‑03) /
7.457 (post‑01) / 6.831 (post‑02) / 6.463 (post‑03).
An earlier draft of this section printed them **sorted descending** and called that execution
order, and a draft before it described a monotone 16 % upward drift.
Recomputing from `run10/run-manifest.json`: the block medians are
6.7533 → 6.8313 (`block_ratio` 1.0116, flat), the least-squares slope is −0.0455 CPU-s/sample, and
the first sample of each block is the slow one (1.1137 / 1.0639 / 1.1219). The spread is a
per-block cold-start artefact, not host drift; the `max/min` extreme still exceeds 1.15, so
`WINDOW_UNSTABLE` stands on the arithmetic rather than on a trend claim. **No retry was attempted**
— the gate opened, and re-running for a calmer spread is optional stopping against the same rule.

## 3. Per-opponent results (medians of 3 reps, never merged)

KYC: `ingest_wall_s` 2.8397 [2.8001–3.1108]; `query_all_p50_ms` 583.20 [537.36–643.73];
`solo_w1_p50_ms` 545.42 [536.05–588.31]; `ingest_peak_rss_mb` 64.79 [64.55–64.94];
`query_peak_agg_rss_mb` 38.86 [38.85–39.03]; w1 6/6, w2 4/4, errors 0, sigkill 0 — every rep.

| metric | kyc | graphify | codegraph |
|---|---|---|---|
| `ingest_artifact_mb` | 0.6953125 (729 088 B) | 0.7375364 (773 363 B) | 0.8634996 (905 445 B) |
| `ingest_wall_s` raw / `÷f` / `÷f_lo` | 2.840 / 2.346 / 2.363 | 5.677 / 4.689 / 4.724 | 6.081 / 5.023 / 5.060 |
| `query_all_p50_ms` raw / `÷f` / `÷f_lo` | 583.20 / 481.70 / 485.32 | 818.27 / 675.86 / 680.94 | 847.78 / 700.24 / 705.50 |
| `solo_w1_p50_ms` raw / `÷f` / `÷f_lo` | 545.42 / 450.50 / 453.88 | 758.40 / 626.42 / 631.12 | 856.27 / 707.26 / 712.56 |
| `query_peak_agg_rss_mb` | 38.86 | 46.91 | 141.51 |
| w1 / w2 / errors / sigkill | 6/6 · 4/4 · 0 · 0 | 6/6 · 4/4 · 0 · 0 | 6/6 · 4/4 · 0 · 0 |

Normalisation uses the single 9-sample block above (`f` everywhere; `f_lo` for the pessimistic end).

**Artifact, against each reference separately.** KYC 729 088 B is **44 275 B (5.72 %) below
graphify 773 363 B** and **176 357 B (19.48 %) below codegraph's paired 905 445 B**. Against the
brief's codegraph reference of 862 978 B the gap would read 133 890 B (15.5 %), but **run10 did not
reproduce 862 978 B in any cell** — its three codegraph reps produced an **identical artifact size
of 905 445 B with three distinct file hashes** (`codegraph.db` 905 216 B = 221 × 4096-byte pages,
sha256 `4eff7fdf…` / `32909847…` / `8a9c0cb2…`, plus a 229 B `.gitignore`), and a relocated cell
produced 893 157 B (§5.2). Identical size, distinct bytes: the directory total (905 445 B) and the
sqlite page count (905 216 B) measure different objects and neither corroborates the other's hash.
The 862 978 B figure is therefore a reference of
unverified provenance and is not used as the comparison denominator.

Artifact **size** is identical across all three reps for all three products — the v9 determinism
claim holds under the benchmark, not just in a rebuild. **Size, not file bytes.** Verification
hashed all 21 tables: the 16 knowledge tables are identical row-for-row across reps, while five
provenance tables (`schema_migration`, `schema_versions`, `system_state`, `event_log`,
`invocation_journal`) differ because they carry run timestamps and `uuid4` correlation ids. The
three reps therefore have three distinct file sha256 values, exactly as LEDGER.md **L-012** says
they must. An earlier draft of this paragraph claimed byte-identical artifacts; that contradicted
the rule it cited and has been corrected here.

## 4. P1–P8 (kyc, median [min–max])

| gate | metric | value | threshold | verdict |
|---|---|---|---|---|
| P1 | `w1_hit_rate` | 1.0 [1.0–1.0] (6/6 ×3) | 1.0 | **PASS** |
| P2 | `w2_hit_rate` | 1.0 [1.0–1.0] (4/4 ×3) | 1.0 | **PASS** |
| P3 | `query_error_rate` | 0 [0–0] | 0 | **PASS** |
| P4 | `query_sigkill` | 0 [0–0] | 0 | **PASS** |
| P5 | `ingest_wall_s` | 2.840 [2.800–3.111]; ÷f_lo 2.363 | ≤ 3.29 | **INDETERMINATE** (window) |
| P6 | `query_all_p50_ms` | 583.20 [537.36–643.73]; ÷f_lo 485.32 | ≤ 685 | **INDETERMINATE** (window) |
| P7 | `solo_w1_p50_ms` | 545.42 [536.05–588.31]; ÷f_lo 453.88 | ≤ 723 | **INDETERMINATE** (window) |
| P8 | `ingest_peak_rss_mb` | 64.79 [64.55–64.94] | ≤ 81 | **PASS** |

P5/P6/P7 clear their thresholds at *every* point of the calibration band, raw and normalized —
and still get no verdict, because §4.2(4) refuses the window. The refusal is a statement about
the window, not about the product, and it is not softened here.

## 5. Open findings

1. **`L1-RUN10-01` — the pre-window probe is not the cell it gates.** Staging the same codegraph
   cell inside the repo costs 6.578 CPU-s / yields 905 445 B; outside any repo, 3.931 CPU-s /
   893 157 B. The admitted probe was staged under `/root/.hermes/cache/scratch` and measured
   `f` = 0.672 while the in-window block measured 1.211 — a 1.80× mismatch between the gate's
   instrument and the window's. Admission was not wrong (1.21 also passes 2.50), but the probe's
   number is not comparable evidence. Fix: stage probe and calibration in the same location class.
2. **`L1-RUN10-02` — the probe-log contract is a legacy field name.** `load_prewindow_probe`
   accepts only `cg_cpu` from a jsonl log and silently yields "no calibration samples" otherwise;
   the refusal message blames the host. Fix: accept `cpu_s` too, or say "field missing".
3. **`L1-RUN10-03` — codegraph's measured cost depends on the enclosing git root** (same corpus,
   same argv, 1.67× CPU and +12 288 B artifact). Until quantified, any claim that compares KYC to
   codegraph in an in-repo staging carries this as an unquantified penalty on the opponent.
4. **`L1-RUN10-04` — the 1.0 MB `ingest_artifact_mb` tolerance floor was larger than the whole L1
   artifact** (0.695–0.905 MB), so every artifact cell returned SETARA and the 5.72 % win could
   not appear as a verdict. **Resolved after this run:** the floor was removed
   (`verifier.py`: `rel` 2 %, `abs_cap` 2 %), which is why the same pair is KALAH on the wave-22
   tree and MENANG here. The byte delta is still the honest quote; the verdict now tracks it.
5. **`L1-RUN10-05` — reference provenance.** codegraph 862 978 B is quoted as a reference but no
   cell in this run reproduces it; run8 measured 0.8596 MB, run9/run10 0.8635 MB. Needs a pinned
   provenance or removal.
6. **`L1-RUN10-06` — a four-minute window is not stationary here.** `max/min` 1.1594 exceeds 1.15
   on the arithmetic of the extremes (7.493 vs 6.463 CPU-s); that is why the stability rule fired.
   The series is **not** monotone (block medians 6.7533 → 6.8313, ratio 1.0116; slope −0.0455) — the
   spread is a first-of-block cold-start artefact (the first sample of each block is the slow one,
   +11 % / +6 % / +12 %), not host drift. Any earlier statement that the brief's samples drifted
   monotonically upward by 16 % is withdrawn: it read a sorted list as a time series
   (LEDGER L-016).
7. **Carried, closed:** `F-run9-graphify-ingest_artifact_mb` (KYC behind graphify on artifact
   bytes at run9) is **RETESTED_CLOSED** — KYC is now 44 275 B smaller, at an identical size across
   all three reps (729,088 B), with three distinct file hashes as L-012 requires.

## 6. §4 equivalence criteria — blocked, and where

No "equivalent-or-better" claim is made. §4.2(1) is satisfied (9 samples, fresh stores, argv and
exit recorded), §4.2(2) and (3) satisfied (`f` 1.211 ≤ 2.50), §4.2(6) tripwires clean, §4.2(5)
passes arithmetically — but **§4.2(4) window stability blocks**: `max/min` 1.1594 > 1.15. One
criterion unmet is enough, and it is the one about the host, not the products.

## 7. Files

`run10/{ledger-{kyc,graphify,codegraph}.jsonl, run-manifest.json, product-identity.json,
parsial-verdict-L1.json, PARSIAL-verdict-L1.md, prewindow-gate.json, prewindow-probe.jsonl,
prewindow-probe-attempt1-format-refused.jsonl, probe-location-check.json,
improvement-ledger-{graphify,codegraph}.jsonl, calibration/, stores/, raw/, wave6/}`.
The harness also writes `L1/inputs/` and `L1/fan-out-report.json` and the shared freeze pointer
`L1/wave6/run-freeze-pointer.json`; those are harness outputs, not authored for this run.

## 8. Corrections applied (2026-11-28)

| # | original text | corrected to | evidence |
|---|---|---|---|
| 1 | §2 "Samples in execution order: 7.493 / 7.457 / 7.120 / 6.831 / 6.753 / 6.718 / 6.703 / 6.667 / 6.463" | manifest order 7.493 / 6.703 / 6.753 / 7.120 / 6.667 / 6.718 / 7.457 / 6.831 / 6.463, labelled by block | `run10/run-manifest.json` `calibration.samples[]` |
| 2 | §5.6 "drifted 6.463 → 7.493 CPU-s (+16 %), which is why the stability rule fired" | withdrawn; `max/min` 1.1594 on extremes, no trend (block ratio 1.0116, slope −0.0455) | same manifest; §2 of this file |
| 3 | §3 "three codegraph reps were byte-identical at 905 445 B" | identical **size** 905 445 B with three distinct `codegraph.db` hashes (`4eff7fdf…` / `32909847…` / `8a9c0cb2…`), 905 216 B db + 229 B sidecar | `run10/stores/codegraph/rep*/input/.codegraph/` |
| 4 | §1 "corpus `…L1:225a9f7a9b0a…`" | ledger `corpus_id` `…L1:0383d3c698ee…`; `225a9f7a…` is the tree digest | `ledger-kyc.jsonl` |
| 5 | §5.7 "three reps identical" | identical size (729,088 B) with distinct hashes | `run10/stores/kyc/rep*/kyc.sqlite3` |
