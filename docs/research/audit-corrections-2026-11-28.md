# Corrections record — 2026-11-28

**Scope:** documentation only. No code changed, no benchmark re-run, no commit.
**Specification:** the three audits of 2026-11-27/28 —
`audit-numeric-2026-11-27.md`, `audit-hallucinations-2026-11-27.md`,
`audit-code-health-2026-11-27.md`. Their findings were taken as verified; this record
contains only what was changed, the evidence that justifies each replacement, and the
proof that the retracted claims no longer stand anywhere.

**Rule applied throughout:** no number was replaced by an unsourced one. Where an
artifact exists, the replacement is recomputed from it; where none exists, the text says
`UNSOURCED` and the claim is withdrawn rather than re-guessed.

---

## 1. Files touched and claims corrected

| file | claims corrected | claims withdrawn | class of defect |
|---|---:|---:|---|
| `docs/research/l1-run4-verification.md` | 3 | 3 | stale verifier ("run incomplete", written 83 s into the window) |
| `docs/research/l1-run5-verification.md` | 5 | 3 | stale verifier ("no evidence exists", written 27 s before the window) |
| `docs/research/l1-run6-verification.md` | 4 | 3 | stale verifier ("the run does not exist", written 84 s before the window) |
| `docs/research/l1-run8-verification.md` | 5 | 3 | stale verifier ("evidence absent", written 64 min before the window) |
| `docs/research/l1-run10-report.md` | 3 | 2 | sorted list labelled execution order; retracted drift; "byte-identical" |
| `docs/research/l1-run10-verification.md` | 2 | 1 | stale quote (D11); "zero numeric discrepancies" over-broad |
| `.superpowers/finish-loop/STATE.md` | 6 | 3 | inverted corpus labels; SETARA from a deleted tolerance; byte-identity |
| `docs/research/final-head-to-head.md` | 4 | 3 | impossible tallies (29/12/3, 23/14/5); 2268,4 MB storm row |
| `docs/research/canonical-matrix-2026-11-20.md` | 2 | 2 | L4 tally 9/0/1 and total 27/11/2; "canonical" claim; missing raw output |
| `docs/frameworks/LEDGER.md` | 3 | 0 | L-014 archive size; L-004 `failed=56` (plus L-016 applied-note) |
| `README.md` | 1 | 0 | determinism claim ("same input, same bytes") |
| `README.id.md` | 1 | 0 | same claim in Indonesian |
| **total** | **39** | **23** | **62 corrections across 12 files** |

Four of the twelve files are documents that had to be rebuilt rather than edited: the
run4/5/6/8 verifications each carried a verdict ("the run does not exist") that the
run's own evidence tree contradicts. Each was rewritten from `run-manifest.json`,
`ledger-{kyc,graphify,codegraph}.jsonl` and `parsial-verdict-L1.json`, with a header
stating when it was rewritten and why the original verdict was wrong (including the
timing: each file was written **before** its window opened).

---

## 2. What each rewrite rests on

Every number in the four rewritten verifiers is recomputed, not transcribed. Programmatic
check performed after writing:

- **36 cell rows** (9 cells × 4 runs: product, rep, ingest exit, artifact bytes, wall,
  peak RSS, error count, w1/w2) compared field-by-field against the ledgers → 36/36 match.
- **108 metric cells** (9 metrics × 3 products in each of the four documents) compared
  against `parsial-verdict-L1.json` → all match after four 4th-decimal rounding fixes
  (run6 graphify `solo_w1`; run8 kyc artifact median, kyc `query_all_p50` band, graphify `solo_w1`).

Key values, with their source:

| run | window (UTC) | cells | ingest exits | query exits | artifact (kyc) | wall median | verdict |
|---|---|---:|---|---:|---:|---:|---|
| run4 | 16:12:11 → 16:15:00 | 9 | 9/9 = 0 | 90/90 = 0 | 1,941,504 B | 3.4098 s | INVALID (P5) |
| run5 | 17:32:30 → 17:35:18 | 9 | 9/9 = 0 | 90/90 = 0 | 1,941,504 B | 2.6877 s | VALID |
| run6 | 18:50:38 → 18:53:17 | 9 | 9/9 = 0 | 72/90 = 0 | 815,104 B | 4.4139 s | INVALID (P1/P3/P5) |
| run8 | 22:04:21 → 22:06:47 | 9 | 9/9 = 0 | 90/90 = 0 | 819,200 B (median) | 2.8851 s | VALID (P9 blocks §4) |

All four: corpus `225a9f7a…19dc0`, workload `2d61b086…b3a6e`, harness `e9ae50b9…41a8`,
`contamination.clean = true`, `serial = true`, 306 raw files each.

Two claims inside the rewritten run8 verifier are deliberately left as `UNSOURCED` rather
than repaired: the full-suite counts (`456 failed / 16 617 passed / 162 errors`) have no
retained log, and the N3 stale-store probe has no capture in `run8/`.

---

## 3. The five arithmetic/identity corrections in detail

### 3.1 Final head-to-head tallies

Recounted from the document's own twelve tables under its own rule (MENANG = strictly best
of both opponents, SETARA = within the 5 % band or a tie, KALAH = outside it):

| level | MENANG | SETARA | KALAH | printed before | printed now |
|---|---:|---:|---:|---|---|
| L1 | 4 | 5 | 1 | 4/5/1 | 4/5/1 (added recount note) |
| L2 | 5 | 5 | 0 | **6**/4/0 | **5/5/0** |
| L3 | 7 | 1 | 2 | 7/1/2 | 7/1/2 (added recount note) |
| L4 | 4 | 4 | 2 | **6**/4/2 | **4/4/2** |
| **total** | **20** | **15** | **5** | **29/12/3** and **23/14/5** | **20/15/5** |

29 + 12 + 3 = 44 verdicts, 23 + 14 + 5 = 42, on a 40-cell grid: both totals were
arithmetically impossible independently of the tables.

### 3.2 Canonical matrix (the third total)

| level | recount | printed before |
|---|---|---|
| L1 | 5/5/0 | 5/5/0 |
| L2 | 6/4/0 | 6/4/0 |
| L3 | 7/2/1 | 7/2/1 |
| L4 | **8/1/1** (`w2_hit` 50/50 vs codegraph 50/50 is a tie) | **9**/0/1 |
| total | **26/12/2** | **27**/11/2 |

The file's absolute values remain but are labelled `UNSOURCED — historical`: neither
`/root/.hermes/cache/scratch/stress3/canonical-20261120T054627Z/` nor `harness_final.py`
exists on this host, for this file or for `final-head-to-head.md`.

### 3.3 STATE.md corpus labels and the wave-22 artifact verdict

- `225a9f7a…` = **admitted canonical** L1 corpus (1,307,413 B / 100 files / 16,860 LOC),
  `verification-pass1.json` and `-pass2.json` both `status PASS`.
- `8a31fb71…` = harness-method digest of the **677,295 B staging fan-out tree** (canonical
  `24ee7fa9…`), which `verify_materialized` rejects (`plan_missing`
  `codegraph/CHANGELOG.md`, `plan_extra` `codegraph/__tests__/absent-member-calls.test.ts`).
- The M3 defect is a 642,093 B `codegraph/CHANGELOG.md` that exists **in** the admitted tree
  and is absent from the staging tree; it is not a label for `225a9f7a`.
- Wave-22 artifact: 757,760 vs 718,185 B = +39,575 B (+5.5 %) against
  `min(max(rel·a, band/2), abs_cap, 0.5·b)` with `rel = abs_cap = 0.02` → 1.45 % ⇒ **KALAH**.
  `1,488,978 B` is the F2 budget, not a verdict boundary.
- Authority line added: **run11 on the admitted corpus is the current L1 position.**

### 3.4 Run10 report

- §2 now prints `calibration.samples[]` order — 7.493 / 6.703 / 6.753 / 7.120 / 6.667 /
  6.718 / 7.457 / 6.831 / 6.463, labelled pre‑01…post‑03. The list previously printed was
  the same nine values sorted descending, still labelled "execution order".
- §5.6 no longer asserts a "+16 % monotone drift"; it rests on `max/min` 1.1594 with block
  medians 6.7533 → 6.8313 (ratio 1.0116) and slope −0.0455.
- §3 no longer says the three codegraph reps were byte-identical: 905,445 B total
  (905,216 B `codegraph.db` = 221 × 4096 pages + 229 B `.gitignore`), with three distinct
  db hashes `4eff7fdf…` / `32909847…` / `8a9c0cb2…`, consistent with LEDGER L-012.
- §1 now carries both corpus identities: `corpus_id` `…L1:0383d3c698ee…`, tree digest
  `225a9f7a…`.

### 3.5 Ledger numbers

- **L-014:** 536,624 B → **538,568 B** (525.9 KiB). Source:
  `run11/wave6/run-freeze.json` → `code_identity.instrument.instrument_bytes: 538568` and
  the 30 archived files, which sum to 538,568 B. The old figure was 1,944 B short.
- **L-004:** `stats.proposed=45, failed=56` → **`failed=55`**. Source: every L1 ledger and
  `run10/raw/kyc/rep1/ingest.stdout` → `{"stats":{"deleted":0,"failed":55,"proposed":45,
  "scanned":100,"skipped":0}}`. 45 + 56 = 101 on a 100-file corpus is impossible.

---

## 4. README determinism claim

Before: *"Same input, same bytes, every run — across two extraction engines, across
processes, across hash seeds."* After: deterministic **size, page count and ordered
knowledge content**; five provenance tables (`schema_migration`, `schema_versions`,
`system_state`, `event_log`, `invocation_journal`) differ by design because they carry
timestamps and `uuid4` invocation ids, so file bytes are not identical and cannot be
without falsifying provenance. Evidence: LEDGER L-012 and the three distinct kyc store
hashes at one size in `l1-run10-verification.md` §D1. Applied in both languages.

---

## 5. Proof — retracted strings no longer stand as claims

Method: for each retracted string, every occurrence was classified. An occurrence is a
**quotation** if it sits inside a section whose heading matches `correct|koreksi`, or
within six lines of a withdrawal marker (`withdrawn`, `ditarik`, `corrected`, `false`,
`earlier`, `dikoreksi`, …). Anything else counts as an **assertion**.

| file | retracted string | assertions left | quotations (correction notes) |
|---|---|---:|---:|
| `l1-run5-verification.md` | `CANNOT BE CLASSIFIED` / `NO EVIDENCE EXISTS` | **0** | 2 / 2 |
| `l1-run6-verification.md` | `the run does not exist` / `no run6/ directory` | **0** | 2 / 2 |
| `l1-run8-verification.md` | `INVALID — fail-closed` / `Latest verifiable run is run7` | **0** | 1 / 2 |
| `l1-run4-verification.md` | `CANNOT BE VERIFIED` | **0** | 1 |
| `l1-run10-report.md` | `+16 %` / `byte-identical at 905` / `three reps identical` | **0** | 2 / 2 / 1 |
| `STATE.md` | `M3-defective` / `artifact SETARA (757,760` / `ledger byte-identity` / `canonical corpus 8a31fb71` / `0.727 MB` | **0** | 2 / 1 / 1 / 2 / 2 |
| `final-head-to-head.md` | `29 MENANG` / `2268,4 MB` | **0** | 1 / 9 |
| `canonical-matrix-2026-11-20.md` | `27 MENANG / 11 SETARA / 2 KALAH` / `9 MENANG / 0 SETARA` | **0** | 2 / 1 |
| `LEDGER.md` | `536,624` / `failed=56` | **0** | 2 / 2 |
| `README.md` | `Same input, same bytes, every run` | **0** | 1 |
| `README.id.md` | `Input sama, byte sama, setiap run` | **0** | 1 |
| **total** | 23 retracted strings | **0** | 44 quoted occurrences |

`23 MENANG / 14 SETARA / 5 KALAH` no longer occurs at all (0 assertions, 0 quotations): the
body total was replaced outright.

### Reproducing the proof

```bash
cd /root/know-your-context
# 1. every retracted string, per file (0 assertions once correction notes are excluded)
grep -c "CANNOT BE CLASSIFIED" docs/research/l1-run5-verification.md
grep -c "byte-identical at 905" docs/research/l1-run10-report.md
grep -c "+16 %" docs/research/l1-run10-report.md
grep -c "M3-defective" .superpowers/finish-loop/STATE.md
grep -c "536,624" docs/frameworks/LEDGER.md
# 2. the totals that replaced them
grep -n "20 MENANG / 15 SETARA / 5 KALAH" docs/research/final-head-to-head.md
grep -n "26 MENANG / 12 SETARA / 2 KALAH" docs/research/canonical-matrix-2026-11-20.md
# 3. cell tables vs ledgers (all 36 rows)
python3 - <<'PY'
import json,re
for run in ("run4","run5","run6","run8"):
    for p in ("kyc","graphify","codegraph"):
        rows=[json.loads(l) for l in open(f".cache/competitive-acquisition/benchmarks/L1/{run}/ledger-{p}.jsonl")]
        print(run,p,len(rows),sum(r["ingest"]["exit"] for r in rows),sum(r["query"]["error_count"] for r in rows))
PY
```

The `grep -c` counts are non-zero only because the correction notes quote what they
withdrew; the assertion scan above is the discriminating check (**0 of 23 strings assert** —
all 44 remaining occurrences sit inside a `Corrections`/`Koreksi` section or within six
lines of a withdrawal marker).

The two audit files (`audit-numeric-2026-11-27.md`, `audit-hallucinations-2026-11-27.md`)
still contain every string by design: they are the specification, not the corrected
documents, and editing them would destroy the record of what was found.

---

## 6. Deliberately not changed

- **Measurement tables that were already MATCH.** Every table in the four verifiers that
  reproduced from the artifacts is preserved verbatim; only stale verdicts, absent-run
  claims and mislabelled columns were replaced.
- **Absolute values in `final-head-to-head.md` and `canonical-matrix-2026-11-20.md`.** The
  underlying ledgers are gone from this host; the numbers are labelled unreproducible rather
  than rewritten. Only self-contradictory totals and the one `storm_rss` row that its own
  table refutes were corrected/withdrawn.
- **`l1-run9-report.md`, `l1-equivalence-assessment.md`, `l2-run2-report.md`,
  `l1-holdout-results.md`, `l1-throughput-calibration.md`, `l1-run3-verification.md`** —
  each has open findings in the audits (C4, C9–C12) but none was in this task's correction
  set. They are still wrong where the audit says they are wrong.
- **`docs/verification.md`, `docs/audit-release.md`** — no superseded banner added; the
  hallucination audit F-14 recommends one but it is outside this change set.