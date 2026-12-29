# Audit — hallucinations, unsupported verdict words, and softened gates

**Date:** 2026-11-28 · **Scope:** read-only audit of the finished Finish #1/#2 work
**Repo:** `/root/know-your-context` @ `4064f32e9e79abe3ca0e9195f4373511894faf60` (dirty tree)
**Method:** every claim below was checked against the bytes on disk, the raw ledger
rows, or the shipped scorer — never against another document's prose. Commands that
produce each contradiction are in the Appendix.

Severity scale: **BLOCKER** = a published verdict or closure is wrong as written;
**MAJOR** = a claim a reader will act on is unsupported or self-contradictory;
**MINOR** = wrong unit/word that does not change a conclusion but corrupts the record.

---

## 0. Summary

| # | Finding | Severity |
|---|---|---|
| F-01 | The corpus called "canonical" throughout the finish-loop is a 677,295 B staging tree that **fails** materialisation verification; the admitted canonical corpus is 1,307,413 B / `225a9f7a` | **BLOCKER** |
| F-02 | The "M3-defective" label is attached to the wrong corpus — it belongs to the tree that STATE.md calls canonical | **BLOCKER** |
| F-03 | Wave 22's six verdicts (`MENANG`/`SETARA`, "ALL PASS") cannot be produced by the shipped scorer: the rows carry no `window_id`, and the instrument that made them is not on disk | **BLOCKER** |
| F-04 | "artifact SETARA" in wave 22 was computed with a **1.0 MiB tolerance floor that no longer exists**; at the current rule the same pair is `KALAH` | **BLOCKER** |
| F-05 | "ALL PASS" was issued with **no in-window calibration, no spread, no sample count** (§4.2(1)–(4)) **and no coverage declaration** (L-015) | **MAJOR** |
| F-06 | `README.md` / `README.id.md`: "Same input, same bytes, every run … across hash seeds" is explicitly false and is contradicted by `LEDGER.md` L-012 | **MAJOR** |
| F-07 | `l1-run10-report.md` §5.6 still repeats the invented "+16 % monotone drift", and the §2 "correction" prints a **sorted** list labelled "execution order" | **MAJOR** |
| F-08 | `l1-run10-report.md:63` "three codegraph reps were byte-identical at 905,445 B" — three distinct hashes, and the byte figure and the page figure measure different objects | **MAJOR** |
| F-09 | `STATE.md:13` "ledger byte-identity — zero divergence" — a byte-identity claim in the one metric family where the repo's own ledger says byte identity is impossible | **MAJOR** |
| F-10 | `final-head-to-head.md` publishes **two incompatible totals for one run** (29/12/3 and 23/14/5) plus level tallies that disagree with its own tables; two further totals exist elsewhere | **MAJOR** |
| F-11 | A second document (`canonical-matrix-2026-11-20.md`) is also called "canonical" with different numbers and a different total | **MAJOR** |
| F-12 | Five **tracked** docs quote L1–L4 metric values and verdict words with no corpus, size, digest or window anywhere in the file | **MAJOR** |
| F-13 | Every measurement instrument and almost every research doc is **outside version control**: `bench/competitive` 36/44 untracked, 108/142 `docs/research` untracked, `.superpowers/` git-ignored, `AGENTS.md` untracked | **MAJOR** |
| F-14 | `docs/verification.md` and `docs/audit-release.md` still read as current verdicts ("INTEGRATED", "ALL LAUNCH BLOCKERS CLOSED") at a HEAD 140 commits behind | **MAJOR** |
| F-15 | F1 "KALAH→SETARA CLOSED" substitutes a **cross-window** tolerance boundary for the stated ≤62 MB target that was missed | **MAJOR** |
| F-16 | `STATE.md:38` "0.727 MB" matches no byte count under either MB or MiB convention | **MINOR** |
| F-17 | `freeze.json` pins a hard-coded midnight `freeze_utc` and a harness hash against itself; G14 downgraded both to INFO | **MINOR** |
| F-18 | `880,640 → 757,760 B (−122,880)` is explained as "a different artifact arrangement" with no mechanism | **MINOR** |

---

## 1. Which number is authoritative

Two corpora, both described as "L1 canonical", are in use:

| corpus | files | bytes | digest | verification |
|---|---:|---:|---|---|
| `.cache/competitive-acquisition/admitted/L1` | 100 | **1,307,413** | `225a9f7a…19dc0` | **PASS** — `admitted/verification-pass1.json` and `-pass2.json` (`status PASS`, 0 mismatches); named canonical by `docs/research/l1-run11-report.md:7-10` |
| `.superpowers/finish-loop/wave8/fanout/{kyc,graphify}` | 100 | **677,295** | `24ee7fa9…a86b4` (canonical method) / `2c6702d0…ba81e` (pin method) / `8a31fb71…64b5a` (harness method) | `verify_materialized` **FAIL** — `plan_missing codegraph/CHANGELOG.md`, `plan_extra codegraph/__tests__/absent-member-calls.test.ts` (`docs/research/l1-run11-report.md:16-24`, `docs/research/l1-run9-report.md:31`) |

They differ by 630,118 B (93 %) — the admitted corpus contains
`codegraph/CHANGELOG.md` at 642,093 B, which the staging tree does not, plus a
11,975 B test file the staging tree has and the admitted corpus does not
(`1,307,413 − 642,093 + 11,975 = 677,295`; verified with `stat` and `diff -rq`).

Consequences, stated plainly:

- `729,088 B` (`l1-run10-report.md:51`, `l1-run11-report.md:53`, and the three
  `run11/stores/kyc/rep*/kyc.sqlite3` files on disk) is the only artifact figure
  measured on a corpus that passes admission, with a `window_id` and a declared
  45/100 coverage. It is **publishable as a deterministic metric** and it is *not*
  certifiable as a wall-clock/verdict result (`WINDOW_NOT_CERTIFIABLE`).
- `757,760 B` (`wave22-report.md:23,74,80`, `STATE.md:9,11`) is measured on the
  unverified 677,295 B tree with an instrument that no longer exists, and — unlike
  run11 — with **no coverage declaration**, so it is impossible to tell whether it
  ingested the same 45 files. It is **3.9 % larger** than the run11 figure for the
  same product. If the accepted subset is the same 45 files (both corpora differ only
  by a 642,093 B file and a 11,975 B file, and run11 rejects 55 files), then the
  39,575 B gap is an unexplained code/version difference on identical input; if the
  subset differs, the two numbers are not comparable at all. Wave 22 cannot answer
  which, because it declares no coverage. Either way the two must never be quoted in
  one sentence as "the" artifact.
- Both are far under the `1,488,978 B` F2 gate, so the **conclusion** "F2 is
  closed" survives on `729,088 B`. The **evidence chain** offered for it does not.

**Which is authoritative, and does `STATE.md` say so?** The admitted corpus
(`225a9f7a`, `verification-pass1/2.json` = PASS) is authoritative, and run11 is the
only run that measures it with a `window_id` and declared coverage. `STATE.md` never
states which corpus its own numbers describe; at `:54` it asserts the inverse
("ours 8a31fb71 canonical / theirs 225a9f7a M3-defective"), and at `:153-168` it keeps
planning a "confirmatory re-run on canonical corpus 8a31fb71" — i.e. it treats the
rejected tree as canonical and instructs future work to keep using it. No file
reconciles the two; the divergence is recorded only as a standing blocker "needs user
reconciliation". Until that is resolved, `STATE.md` is **not** an authority for any
corpus-scoped number, and its `757,760 B` cannot be reconciled with the canonical run.

---

## 2. Findings

### F-01 — BLOCKER — the "canonical corpus" is not the canonical corpus

**Claim.** "Corpus: wave8 fanout, tree sha enforced by harness (`2c6702d0…ba81e`);
per-cell corpus rehash passed in every row" — `.superpowers/finish-loop/wave22/wave22-report.md:8`;
"All three staging tree digests **equal** the canonical corpus tree digest" —
`.superpowers/finish-loop/wave8/fanout/fanout-report.md:21`; "Canonical tree SHA-256 …
`2c6702d0…ba81e`" — `.superpowers/finish-loop/wave12/g10-freeze.md:14`; "our canonical
corpus 8a31fb71" — `.superpowers/finish-loop/STATE.md:34,50,54`.

**Contradicting evidence.** `docs/research/l1-run11-report.md:16-24` states that the
only corpus that is canonical is `.cache/competitive-acquisition/admitted/L1`
(100 files / 1,307,413 B / digest `225a9f7a…`), and explicitly excludes the staging
tree: "its own tree digest is `24ee7fa9…` not `225a9f7a…` … `verify_materialized`
returns **FAIL** on it: `plan_missing` 1 (`codegraph/CHANGELOG.md`), `plan_extra` 1
(`codegraph/__tests__/absent-member-calls.test.ts`)". `docs/research/l1-run9-report.md:31`
records the same mismatch independently ("plan totals 16860 loc/1 307 413 B vs
materialized 15448/677 295").

Reproduced this session: the fanout tree hashes to `24ee7fa9…` under the
`git-blob-path-sha256-v1` method and to `2c6702d0…` under the pin method; the
admitted corpus hashes to `225a9f7a…`. Sizes: 677,295 vs 1,307,413 B.

**Damage.** Every wave12/wave19/wave20/wave22 number — 1,712,128 → 880,640 →
757,760 B artifact, 80.16 → 64.96 MB RSS, 3.099 → 2.820 s wall — was measured on a
tree that the repo's own verifier rejects, and is labelled with a digest that belongs
to that rejected tree. Wave 14 and wave 22 "independent" reviews checked that the
digest was stable, never that the corpus was admissible.

**Correction.** Rename the staging corpus everywhere as
`L1-staging-partial (24ee7fa9, 677,295 B, verify_materialized=FAIL)`; repoint G10/G11
at `.cache/competitive-acquisition/admitted/L1`; re-run any cell whose verdict is
still needed, or withdraw the number. State in `STATE.md` that the wave12–wave22
series is on a **different corpus** from run1–run11 and is therefore not comparable
to it.

---

### F-02 — BLOCKER — the M3 defect is attributed to the wrong corpus

**Claim.** "`225a9f7a` = pre-wave7 M3-defective" — `.superpowers/finish-loop/STATE.md:49`;
"two corpora (ours 8a31fb71 canonical / theirs 225a9f7a M3-defective)" — `STATE.md:54`;
"corpus digest 225a9f7a (the PRE-wave7 corpus with the M3 codegraph/CHANGELOG.md
defect — 49.1% of bytes)" — `STATE.md:75`.

**Contradicting evidence.** M3 was the finding that one release-notes file supplied
49.11 % of L1's bytes — `.superpowers/finish-loop/wave6/reaudit-wave12-rules.md:146`
("**49.11 %** — matches the claimed 642,093 B / 49.1%. **M3 CONFIRMED**"). The
642,093 B `codegraph/CHANGELOG.md` **exists in `225a9f7a`** and is **absent from the
tree that `8a31fb71` digests** (`stat` = 642,093 B; `diff -rq`). A file cannot be "the
defect of" a corpus that does not contain it, and the corpus that *does* contain it is
the one STATE.md labels defective.

**Damage.** The label told the reader that the *admitted, verified* corpus was the
defective one and that the *unverified* 677 KB tree was the clean one — the exact
inversion of F-01. It is the root of the "corpus/harness divergence needs user
reconciliation" blocker that stalled waves 24–30.

**Correction.** Delete the M3 attribution from `225a9f7a`; record that M3 was
resolved by **removing** the 642 KB changelog, which is precisely why the staging
tree is 677,295 B and why it now fails `verify_materialized` against a plan that
still lists the file. That is a plan/corpus inconsistency to fix, not a corpus to
bless.

---

### F-03 — BLOCKER — wave 22's verdicts are not reproducible by the shipped scorer

**Claim.** "FULL L1 RE-RUN + G12 RE-SCORE + G14 RE-REVIEW: ALL PASS" —
`.superpowers/finish-loop/STATE.md:3`; "All six printed medians mechanically verified
against `bench/competitive/runners/l1_baseline.py::score_ledgers` run on the
`g22w22`-prefixed ledger rows" — `wave22-report.md:51`; "All medians, verdicts …
independently recomputed with zero mismatches" — `wave22/g14-rereview.md:138`.

**Contradicting evidence.** Running the shipped scorer on exactly those six rows:

```
$ python -c "score_ledgers(<wave22 rows>)"
ingest_artifact_mb  … CURRENT-CODE verdict: TIDAK DIBANDINGKAN
ingest_peak_rss_mb  … CURRENT-CODE verdict: TIDAK DIBANDINGKAN
ingest_wall_s       … CURRENT-CODE verdict: TIDAK DIBANDINGKAN
reason: "window id missing (a=None, b=None); an unidentified window cannot be
         assumed to match the other side"
```

Every wave22 row has `window_id: null` (the key is absent), `scorer_version:
stress3-rebuild-1.0.0`; run11 rows carry `window_id: run11@2026-11-27T08:42:41Z`,
`scorer_version: l1-baseline.v3` (`bench/competitive/runners/l1_baseline.py:62`).
`scored-g22w22.json` contains only `{per_product, verdicts}`; the current
`score_ledgers` returns `{per_product, verdicts, windows, protected}` — it is the
output of a different program than the one it claims to have been checked against.
The medians *do* reproduce; the verdicts cannot be recomputed at all.

The instrument is also gone: `wave22/freeze.json` points at
`/root/.hermes/cache/scratch/stress3/harness_final.py`; that directory does not exist
this session, and wave22 archived no `wave6/instrument/` copy (L-014 requires one;
run11 has one). The run is not re-executable and its harness hash cannot be re-derived.

**Correction.** Re-score wave22 with `l1-baseline.v3` after stamping `window_id`, or
mark the six cells `TIDAK DIBANDINGKAN` and withdraw the verdicts. Archive the
instrument with the run. Remove "mechanically verified against l1_baseline.py" — it
is false.

---

### F-04 — BLOCKER — "artifact SETARA" comes from a tolerance that was deleted

**Claim.** "artifact SETARA (757,760 ≤ 1,488,978 gate)" — `STATE.md:11`;
"ingest_artifact_mb **SETARA**" — `wave22-report.md:80`; "Scorer pair:
|0.7227−0.6849| MiB ≤ **floor 1.0** → SETARA ✓" — `wave22/g14-rereview.md:91`.

**Contradicting evidence.** The 1.0 MiB floor no longer exists. The shipped registry is
`{"direction": "lower", "floor": 0.0, "rel": 0.02, "abs_cap": 0.02}`
(`bench/competitive/verifier.py:121-137`), and its own comment says the old floor was
removed because it "exceeded the whole L1 artifact … and hid a real 44,275 B (5.72 %)
win" (`verifier.py:124-129`; accepted in `docs/research/l1-run10-verification.md:58`).
At the current rule:

```
gap   = |0.72265625 − 0.68491459| = 0.037742 MiB = 39,575 B
tol   = min(max(0.02×0.7227, band/2), 0.02, 0.5×0.6849) = 0.014453 MiB
verdict = KALAH
```

`SETARA` is reachable for this pair only with a tolerance ≥ 0.037742 MiB; no rule in
the current tree supplies one (the 5 % relative form yields 0.036135 MiB and also gives
`KALAH`), while the retired 1.0 MiB floor does — and it is exactly the rule G14 cites
by name in its justification. Either the recorded score was produced by the pre-fix
instrument, or the reviewer re-derived the verdict under the pre-fix rule; in both
cases the published `SETARA` is not a current-code result.

So the cell recorded as `SETARA` is a **5.5 % / 39,575 B loss on bytes** (vs graphify).
The G14 re-review "verified" it by citing the retired floor, and `STATE.md:11`
justifies it with the *F2 budget gate* (1,488,978 B) — a different quantity from a
comparison tolerance. A budget you are 49 % under does not make you equal to your
opponent.

Note the sign: on run11 (canonical corpus, current code) KYC is **44,275 B smaller**
than graphify and the cell is `MENANG`; on the wave22 tree KYC is **39,575 B larger**
and the cell is recorded `SETARA`. The direction of the same metric reverses between
the two corpora/code states — another reason neither can be quoted as "the" artifact
result.

**Damage.** On the wave22 tree this is the one ingest metric where KYC trails, and it is
reported as a tie; the report's own §"F2 gate: PASS" and the verdict word `SETARA` were
then read as "artifact closed".

**Correction.** Re-state the cell as `KALAH (kyc 757,760 B vs graphify 718,185 B,
+39,575 B / +5.5 %)` under the current tolerance, or record
`TIDAK DIBANDINGKAN` per F-03. Keep the F2 budget statement separate and label it
"budget gate, not a pairwise verdict".

---

### F-05 — MAJOR — "ALL PASS" without the gates that define PASS

**Claim.** `STATE.md:3` ("ALL PASS"); `wave22-report.md:73-80` issues `MENANG` on
wall time and `SETARA` on three metrics.

**Contradicting evidence.** No calibration block exists anywhere in wave22
(`grep -rin "calib|spread|WINDOW_UNSTABLE|f_lo|in_band" .superpowers/finish-loop/wave22/`
returns nothing). No `f`, `f_lo`, `spread`, `n` in the report, the ledger or
`scored-g22w22.json`. No P5/P6/P7 evaluation. The ledger rows carry no
`ingest.coverage` key (run11's do — `coverage.py` schema, 45/100 kyc, 82/100
graphify, 26/100 codegraph).

On the same host, the repo's own harness had to refuse the window twice:
`max/min 1.1594 > 1.15` (`l1-run10-report.md:31`) and `1.1981 > 1.15`
(`l1-run11-report.md:37-42`), both producing `WINDOW_NOT_CERTIFIABLE` with
P5/P6/P7 "no verdict". Wave 22 reports exactly those metrics as `MENANG` with no
window test at all.

`AGENTS.md:82-85`: "Runs are classified VALID / INVALID; INVALID means no claim,
ever." `LEDGER.md` L-005/L-007: a verdict below the sample count is INDETERMINATE,
never PASS; a precondition must be an executable refusal.

**Correction.** Mark the wave22 wall/RSS/artifact cells `TIDAK DIBANDINGKAN` until
re-run with the calibrated harness, and add the coverage table (45/82/26 of 100) to
every row — without it the wall comparison is `45 files vs 82 files`, i.e. L-015.

---

### F-06 — MAJOR — README's determinism claim contradicts the ledger

**Claim.** "**Deterministic everything.** Same input, same bytes, every run — across
two extraction engines (Rust + Python), across processes, across hash seeds. If a
number changes, the input changed." — `README.md:148-150`; identical in
`README.id.md:152`.

**Contradicting evidence.** `docs/frameworks/LEDGER.md:173-177` (L-012): "a fully
byte-identical file is **impossible** here because the artifact embeds a
tamper-evident audit ledger whose content is literally 'when this ran' plus a random
invocation id. Nine of 178 pages differ between seeds … Forcing them constant would
falsify provenance." Confirmed against real artifacts:
`docs/research/l1-run10-verification.md:148-171` — kyc produced three distinct
sha256 at identical size; five provenance tables differ per rep. The tests that back
the claim compare a *canonical dump*
(`tests/test_kernel_rust.py:316-340`, `test_cross_engine_store_byte_identical`) and
*extraction JSON* across seeds (`tests/test_ingest_properties.py:88`), not store bytes.

**Damage.** The front page states the strongest possible determinism claim in the one
place L-012 exists to prevent, and it is the claim a user will quote back.

**Correction.** Replace with L-012's formulation: "same size, page count and ordered
knowledge digest for the same input; five provenance tables (timestamps, invocation
ids) differ by design, so the file bytes are not identical and cannot be."

---

### F-07 — MAJOR — the retracted "+16 % drift" survives in the same report

**Claim.** "Nine samples in one window **drifted 6.463 → 7.493 CPU-s (+16 %)**,
which is why the stability rule fired" — `docs/research/l1-run10-report.md:114`
(§5, open finding 06).

**Contradicting evidence — two layers.**

1. The retraction itself is right: the manifest's execution order is
   `7.493 / 6.703 / 6.753 / 7.120 / 6.667 / 6.718 / 7.457 / 6.831 / 6.463`
   (`.cache/competitive-acquisition/benchmarks/L1/run10/run-manifest.json`,
   `calibration.samples`), block medians 6.7533 → 6.8313 (`block_ratio` 1.0116),
   slope −0.0455; no trend in either direction.
   `docs/frameworks/LEDGER.md:254-267` (L-016) records the original error and
   `docs/research/l1-run10-verification.md:293` (D11) documents it.
2. **The correction is itself the same error.** `docs/research/l1-run10-report.md:34`
   says "Samples **in execution order** (CPU-s): 7.493 / 7.457 / 7.120 / 6.831 /
   6.753 / 6.718 / 6.703 / 6.667 / 6.463" — that is the same list **sorted
   descending**, exactly what L-016 forbids, re-labelled "execution order". The
   statistics printed in the next sentence (block medians 6.7533 → 6.8313,
   first-of-block 1.1137/1.0639/1.1219) can only be derived from the real order, so
   the paragraph's own numbers refute its own list.

**Damage.** §5 is the section a reader consults for "what is still open"; it hands
them a diagnosis of host drift that the document itself disproves. And a reader who
believes the "execution order" label will conclude the series is monotone and
therefore that the window *was* drifting — the original error, now with a correction
note that lends it authority.

**Correction.** Print the manifest order verbatim
(`7.493 / 6.703 / 6.753 / 7.120 / 6.667 / 6.718 / 7.457 / 6.831 / 6.463`), and replace
§5.6 with: "`max/min` 1.1594 exceeds 1.15 on the arithmetic of the extremes; the
series is not monotone (slope −0.0455) — the spread is a first-of-block cold-start
artefact, see §2."

---

### F-08 — MAJOR — "byte-identical" used for "same size", over two different objects

**Claim.** "its three codegraph reps were **byte-identical at 905 445 B**" —
`docs/research/l1-run10-report.md:63`.

**Contradicting evidence.** `docs/research/l1-run10-report.md:67-74` (same document)
and `docs/research/l1-run10-verification.md:171-174`: "**codegraph**: false — three
distinct `codegraph.db` hashes (`4eff7fdf… / 32909847… / 8a9c0cb2…`), same 905,216 B.
The report's *'its three codegraph reps were byte-identical at 905 445 B'* is the same
error."

A second, smaller defect sits in the same clause: the two numbers measure different
objects and neither document says so. `905,445 B` is the whole `.codegraph/`
directory (verified on the run11 store: `905,216` db + `229` `.gitignore` = `905,445`);
`905,216 B` is the sqlite page count (`221 × 4096`, `l1-run10-verification.md:137`),
i.e. the db file only. The artifact definition is
`".codegraph/ directory bytes (sqlite + wasm)"` (`l1_baseline.py:94`), so the directory
sum is the right artifact — but then the page arithmetic does not corroborate it, and
the paragraph presents them as one check.

**Correction.** "three distinct file hashes; same artifact size 905,445 B (directory:
905,216 B db = 221 × 4096 pages + 229 B sidecar)". Drop "byte-identical".

---

### F-09 — MAJOR — "ledger byte-identity" in the verification list

**Claim.** "Reviewer recomputed harness sha, HEAD, all 6 medians, verdict tolerances
… artifact bytes on disk, **ledger byte-identity** — zero divergence" —
`.superpowers/finish-loop/STATE.md:13`.

**Contradicting evidence.** Nothing in wave22 compares ledger bytes. What G14 actually
did (`wave22/g14-rereview.md:64`) was "**byte-content identical (canonical-JSON
comparison)**" of `g11/*.stdout.jsonl` to `g12/ledger-*.jsonl` — a phrase that
contradicts itself, and in practice structural equality of parsed objects, not byte
identity, and certainly not artifact byte identity, which L-012 (`LEDGER.md:173-177`)
says is impossible. The same sentence also claims the six rows are "identical to the
`g22w22` rows in the global ledger `/root/.hermes/cache/scratch/stress3/ledger.jsonl`"
— a path that no longer exists, so that half is unverifiable. The phrase borrows the
strongest possible word for the weakest check.

**Correction.** "ledger rows equal after canonical-JSON normalisation". Reserve
"byte-identical" for files whose sha256 is quoted beside the claim.

---

### F-10 — MAJOR — `final-head-to-head.md` publishes four incompatible scores

**Claim/evidence in one file** (`docs/research/final-head-to-head.md`):

| line | statement |
|---|---|
| 5-6 | "L4 **10 MENANG / 0 SETARA / 1 KALAH**; total **29 MENANG / 12 SETARA / 3 KALAH**" |
| 23-25 | "L4 = **11 MENANG / 0 SETARA / 0 KALAH**, total 29/12/3" |
| 206 | "Skor L2: **6 MENANG / 4 SETARA / 0 KALAH**" |
| 240 | "Skor L4: **6 MENANG / 4 SETARA / 2 KALAH**" |
| 248 | "**23 MENANG / 14 SETARA / 5 KALAH** — L1 4/5/1, L2 6/4/0, L3 7/1/2, L4 6/4/2" |

Compiling the ten table rows of each level this session gives
**L1 4/5/1, L2 5/5/0, L3 7/1/2, L4 4/4/2 = 20 MENANG / 15 SETARA / 5 KALAH = 40 cells.**
So: `29+12+3 = 44` and `23+14+5 = 42` both exceed the 40-cell grid; L2's line claims
6 wins where its table shows 5; L4's line claims 6 where its table shows 4; and the
header's "L4 11 cells" cannot exist in a 10-metric level. `docs/research/finish1-gap-register.md:120`
already records the contradiction ("A later update claims L3 10/1/0, L4 11/0/0, yet
keeps the total 29/12/3") — and the document was never fixed.

Additionally the L4 `storm_rss_mb` row (`:237`, kyc 2621.7 = KALAH +6.7 %) contradicts
the SUB-217 note at `:21-23` (2268.4 MB, "below both competitors", SETARA→MENANG).
`docs/plans/finish-1-performance-hardware.md:32` settles it against the document:
"prior stable L4 RSS was 2556/2584/2630 MB versus a 2268 MB outlier; docs use `tail -1`".

**Correction.** Regenerate the header and both tallies from the tables; publish
20/15/5 or the re-run's numbers, never 29/12/3. Delete the SUB-217 paragraph's
`storm_rss` sentence or mark it withdrawn; cite the 2556–2630 MB band and the KALAH.

---

### F-11 — MAJOR — a second "canonical" matrix with different numbers

**Claim.** `docs/research/canonical-matrix-2026-11-20.md:23-28`: "L1 5/5/0, L2 6/4/0,
L3 7/2/1, L4 9/0/1 … **Total: 27 MENANG / 11 SETARA / 2 KALAH** (40 metric cells)."

**Contradicting evidence.** Different per-level numbers from `final-head-to-head.md`
for the same levels and the same products: e.g. kyc L3 `ingest` 178.1 s vs 119.8 s;
L4 kyc `q_p50` 39,576 ms vs 34,588 ms; L4 total 9/0/1 vs 6/4/2. Both files are
described as the canonical matrix; neither says it supersedes the other. A fourth
tally appears in `docs/verdict.md:123-128` (4/5/1, 6/4/0, 7/1/2, 6/4/2) and a fifth
in the git subject line `cfc6888` ("23 WIN / 14 TIE / 5 LOSE").

**Correction.** Keep one matrix file and a `supersedes:` header; move the other to
`docs/research/archive/` with a one-line reason.

---

### F-12 — MAJOR — verdict words with no corpus, size, digest or window (tracked docs)

**Claim.** L1–L4 comparison tables and verdict tallies in five tracked documents.

**Evidence.** A scan of tracked `docs/**/*.md` containing `MENANG|SETARA|KALAH`
finds 11 files; 5 of them contain **no digest, no sha256 and no corpus size anywhere
in the file**:

- `docs/verdict.md` (L1–L4 tallies at :121-128, 143-145)
- `docs/research/final-score-schema.md`
- `docs/research/finish-acceptance-checklist.md`
- `docs/research/canonical-matrix-2026-11-20.md`
- `docs/research/finish-1-2-audit.md`

`AGENTS.md:82-85` (benchmark honesty: raw output, manifest, digests) and
`docs/research/professional-verdict-closure.md:117` ("Every published number has
HEAD, host, corpus/dataset digest, repetitions, median/band, exact command, exit
code, and raw ledger path") both require what these five omit. `docs/verdict.md:145`
additionally quotes "L1 `q_p50` 746 ms vs graphify 630 ms (**SETARA**)" — an 18.4 %
gap; the registry's `query_all_p50_ms` floor is 100 ms
(`verifier.py:130`), so that pair is `KALAH` under the shipped rule, not `SETARA`.

Counts, for the record:

- **5 of 11** tracked documents that use `MENANG|SETARA|KALAH` contain no digest,
  sha256 or corpus size at all (the five listed).
- **3 documents** quote the disputed L1 artifact/RSS numbers (757,760 / 729,088 /
  880,640 / 64.9 MB) without either a corpus digest or a corpus size:
  `docs/frameworks/LEDGER.md` (L-012's "729,088 B identical across five builds" names
  no corpus), `.superpowers/finish-loop/wave16/review/l3-plan-review.md`,
  `.superpowers/finish-loop/wave15/l2-diagnosis.md`.
- **2 documents** (`STATE.md`, `wave19/f2-verify.md`) call the 677,295 B staging tree
  the "canonical corpus" while `run11` calls the 1,307,413 B tree canonical — the split
  is never reconciled in any file.

**Correction.** Add a provenance header to each table (`corpus digest`, `bytes`,
`harness sha`, `window id`, `n`) or delete the table. Re-score the 746/630 pair.

---

### F-13 — MAJOR — every measurement lives outside version control

**Claim/expectation.** `AGENTS.md:82-85` requires a manifest and digests with every
number; the repo presents itself as auditable.

**Evidence (this working tree).**

```
$ git ls-files bench/competitive | wc -l          -> 8
$ git status --porcelain -uall bench/competitive | wc -l  -> 36
$ git ls-files docs/research | wc -l              -> 34
$ untracked docs/research                          -> 108
$ git check-ignore -v .superpowers                 -> .gitignore:6:.superpowers/
$ git status --porcelain | grep '^??' | wc -l      -> 152 entries (68,293 files)
```

`bench/competitive/verifier.py`, `runners/l1_baseline.py`, `coverage.py`,
`levels.py`, `corpus/` — the code that computes every verdict in this audit — are
untracked. `run11` lives in `.cache/` (untracked). All of `.superpowers/finish-loop/`
(STATE.md, wave12–wave30, G14 reviews, freeze.json) is git-ignored. `AGENTS.md`
itself is untracked.

**Damage.** `HEAD 4064f32` pins none of the evidence. A fresh clone cannot reproduce a
single number, cannot diff the scorer that produced them, and cannot tell whether
"the scatter" changed between runs. Every "frozen" claim is against a dirty tree.

**Correction.** Commit `bench/competitive/**` (or vendor it under `tools/`),
`AGENTS.md`, `docs/frameworks/`, and a `docs/evidence/` tree holding the run
manifests/ledgers that verdicts cite. Un-ignore `STATE.md` or move it under `docs/`.

---

### F-14 — MAJOR — stale verification docs read as current verdicts

**Claim.** `docs/verification.md:3`: "Status: **INTEGRATED** (Task 10, SUB-10,
2026-10-25 UTC). Every row carries fresh command output and exit codes from the final
gate run"; `docs/audit-release.md:3`: "Release decision: **ALL LAUNCH BLOCKERS
CLOSED**".

**Evidence.** Both were written at HEAD `e1835b8` / `4091aef` on 2026-10-25 against
898 tests. The tree is now at `4064f32` with a rewritten schema (v8/v9), an added
competitive harness, and a research corpus. Neither file carries a superseded banner.
They are no longer linked from `README.md` (which links only `docs/frameworks/`,
`docs/integration/hermes.md` and `docs/research/admission-wave-current-status.md`), but
they remain tracked, and both still open with a present-tense status line — a reader who
arrives by search or by `docs/` listing sees "ALL LAUNCH BLOCKERS CLOSED" with no date
context in the first line. `docs/verification.md` is additionally cited as the
verification record by `docs/audit-release.md:23`.

**Correction.** Add a hard banner to both — `> **SUPERSEDED 2026-11-25** — this
records the 2026-10-25 integration gate at HEAD e1835b8. Current evidence:
docs/research/l1-run11-report.md.`

---

### F-15 — MAJOR — F1 closed by substituting a cross-window boundary for the target

**Claim.** "Conservative target ≤62 MB missed by 2.81 MB, BUT verdict boundary ≤79.38 MB
(SETARA vs graphify 69.38) **SATISFIED** → **F1 KALAH→SETARA CLOSED**" — `STATE.md:37`;
"RSS SETARA (64.957 ≤ 79.38 boundary)" — `STATE.md:11`; "the RSS floor
69.3828125+10.0=79.3828125" — `g14-rereview.md:91`.

**Evidence.** `69.3828125` is graphify's **wave12** median; the wave22 same-window
graphify median is `69.809`. `bench/competitive/verifier.py:661-668` refuses exactly
this construction: "cross-window comparison refused … tolerance is a within-window
band and between-window swings are 1.7-4.6x it". `final-head-to-head.md:118-120`
states the same rule in prose ("angka absolut ledger lama vs final tidak bisa
dibandingkan lintas ledger … Verdict hanya dibuat di dalam ledger yang sama").

The DoD also moved: the declared target (≤62 MB, `STATE.md:37`, `:70`) was missed by
2.81 MB, and the miss was re-described as a win by importing a tolerance from another
window.

**Correction.** Write it as: "DoD ≤62 MB **missed** by 2.81 MB (64.81 MB). In-window
pairwise (wave22): 64.957 vs 69.809 MB, gap 4.85 ≤ 10 MB floor → SETARA." Two
statements, neither one dressed as the other.

---

### F-16 — MINOR — "0.727 MB" matches no measured byte count

**Claim.** "Artifact size also improved: **0.727 MB** (was 1.633 MB at wave13 …)" —
`STATE.md:38`.

**Evidence.** The artifact is 757,760 B = 0.7227 MiB = 0.7578 MB (decimal). 0.727
matches neither: 0.727 × 2²⁰ = 762,381 B; 0.727 × 10⁶ = 727,000 B. The wave19 probe on
the same corpus measured 880,640 B = 0.840 MiB. `LEDGER.md` L-003 records this exact
failure mode ("MB vs MiB almost produced a false win").

**Correction.** Quote bytes and one convention: "757,760 B (0.7227 MiB; 0.7578 MB)".

---

### F-17 — MINOR — the freeze artifact certifies itself

**Claim.** `wave22/freeze.json`: `"freeze_utc": "2026-11-25T00:00:00Z"`,
`"harness_sha_expected": "c890c361…", "harness_pin_ok": true`;
G14 `:20` calls the timestamp "placeholder-like … documentation blemish only".

**Evidence.** The measured window is `20:00:09–20:02:34 UTC` (`g11/*.meta`), so
`freeze_utc` is 20 hours off. `harness_sha_expected` is a copy of
`harness_sha256`, so `harness_pin_ok` compares the value with itself — a pin that
cannot fail (L-006: "A check that cannot discriminate is not a check"). The freeze is
the artifact that establishes "which code ran"; an unverifiable freeze is not an INFO.

**Correction.** Write the real UTC timestamp; take `harness_sha_expected` from the
independent pin record and fail if absent; downgrade "pin verified" accordingly.

---

### F-18 — MINOR — an unexplained 14 % artifact delta attributed to "arrangement"

**Claim.** "F2 artifact | 880,640 B | 757,760 B | −122,880 B (**probe measured a
different artifact arrangement**; both far under gate)" — `wave22-report.md:69`,
repeated at `g14-rereview.md:110`.

**Evidence.** `wave19/f2-verify.md:14-24` records the same corpus, same schema v8,
`ingest-directory input --max-files 1024`, exit 0. `STATE.md:50` calls that number
"independently reverified: stat=880,640 B exact match". Between the two probes the
only known difference is code churn in the shared tree — which is not an "arrangement".
122,880 B is exactly 30 pages; the mechanism is unstated and untested.

**Correction.** Either bisect the delta (schema v8 → v9? interning knob? store path?)
and name the cause, or delete the comparison and cite only the current measurement.

---

## 3. What held up (so the record is fair)

- `docs/research/l1-run11-report.md` is the most honest document in the set: it
  refuses the window (`WINDOW_NOT_CERTIFIABLE`), withholds P5/P6/P7, names the corpus
  it rejected and why, and declares per-product coverage.
- `docs/research/l1-run10-report.md` §3 (size vs bytes) and §2 (no trend) are correct
  as written; the defects are that §5 and `:63` were never updated to match.
- `LEDGER.md` L-012 and L-016 state the rules correctly. The failure is that later
  documents cite the ledger and then violate it.
- `docs/research/finish1-gap-register.md` already lists most of F-10/F-12 as open
  acceptance gaps; nothing downstream acted on it.

## 4. Minimum correction set (in order)

1. Withdraw `757,760 B`, `880,640 B` and the wave22 `MENANG`/`SETARA` set, or restate
   them as `L1-staging-partial`, `stress3-rebuild-1.0.0`, `TIDAK DIBANDINGKAN`.
2. Fix the header/tallies in `final-head-to-head.md` to the rows (20/15/5) and mark
   `canonical-matrix-2026-11-20.md` superseded.
3. Re-state the artifact cell as KALAH (+39,575 B) under the current tolerance.
4. Replace README's determinism sentence with the L-012 formulation (EN + ID).
5. Fix `l1-run10-report.md:63` and `:114`.
6. Commit `bench/competitive/` and the evidence tree; banner the two 2026-10-25 docs.

---

## Appendix — commands used

```bash
# corpus identity and sizes
.venv/bin/python - <<'PY'
import hashlib
from pathlib import Path
def tree(root):
    root=Path(root); rows=[(str(p.relative_to(root)),p.read_bytes())
        for p in root.rglob('*') if p.is_file() and p.name!='manifest.json']
    rows.sort(key=lambda r: Path(r[0]))
    h=hashlib.sha256()
    for n,b in rows: h.update(n.encode()+b'\0'+hashlib.sha256(b).digest())
    return h.hexdigest(), len(rows), sum(len(b) for _,b in rows)
print(tree('.cache/competitive-acquisition/admitted/L1'))     # 225a9f7a…, 100, 1307413
print(tree('.superpowers/finish-loop/wave8/fanout/kyc'))      # 24ee7fa9…, 100, 677295
PY

# M3 file: present in the admitted corpus, absent from the staging tree
stat -c '%s %n' .cache/competitive-acquisition/admitted/L1/codegraph/CHANGELOG.md   # 642093
diff -rq .cache/competitive-acquisition/admitted/L1 .superpowers/finish-loop/wave8/fanout/kyc

# wave22 rows cannot be scored by the shipped scorer
.venv/bin/python - <<'PY'
import json,sys; sys.path.insert(0,'.')
from bench.competitive.runners.l1_baseline import score_ledgers, ledger_window_id
rows=[json.loads(l) for l in open('.superpowers/finish-loop/wave22/g12/ledger-g22w22.jsonl')]
print(ledger_window_id(rows))                                  # None
led={}
for r in rows: led.setdefault(r['product'],[]).append(r)
print(score_ledgers(led)['verdicts']['ingest_wall_s']['vs']['graphify']['verdict'])
# -> TIDAK DIBANDINGKAN
PY

# artifact verdict under the current tolerance
.venv/bin/python - <<'PY'
import sys; sys.path.insert(0,'.')
from bench.competitive.verifier import pairwise_verdict, pair_tolerance
a,b=0.72265625,0.6849145889282227
print(pair_tolerance('ingest_artifact_mb',a,b,band_a=0.0078125))  # 0.014453125
print(pairwise_verdict('ingest_artifact_mb',a,b,window_a='w',window_b='w'))  # KALAH
PY

# tallies in final-head-to-head.md, compiled from its own tables
# L1 4/5/1  L2 5/5/0  L3 7/1/2  L4 4/4/2  -> 20/15/5 over 40 cells

# version-control coverage
git ls-files bench/competitive | wc -l ; git status --porcelain -uall bench/competitive | wc -l
git check-ignore -v .superpowers
```
