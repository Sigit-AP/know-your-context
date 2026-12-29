# Wave 5 — independent corpus-capacity audit

**Kind:** independent recomputation. **Repo HEAD:** `4064f32`. **Date:** 2026-11-25 UTC.
**Authority:** `docs/plans/FINISH-COORDINATOR.md` → *Work selection and execution*.
**Contract:** `bench/competitive/corpus/canonical-inventory.json` (7 sources, L1–L6 minima).

## Independence statement

Every capacity total below was recomputed from the seven pinned git trees using
`git ls-tree -r --full-tree <commit>` plus `git cat-file --batch`, then re-hashed.
Prior artifacts (`wave1/graphify-eligibility.json`, `wave1/codegraph-eligibility.json`,
`wave2/headroom-files.json`, `wave4/level-plan-fair-share.json`) were read **only to learn
what to test**; none of their totals is used as an input to any number here. The single
exception is the eligibility *decision* for the three REVIEWED sources — that decision is
itself the reviewed artifact, so it is reused, but its recorded `sha256`/`bytes`/`loc` were
independently re-verified against the blobs rather than trusted (0 mismatches; see §2).

`loc` throughout is the raw newline count `data.count(b"\n")` on the committed blob — the
same convention as `wave3/*-loc.json`, not `splitlines()` and not language-aware.

## 1. Pin verification

All seven commits in `canonical-inventory.json` were verified by recomputing
`sha256` over sorted `relative_path || NUL || sha256(blob)` and comparing to the recorded
`tree_sha256`. **All seven match.**

| source | commit (abbrev) | tracked files | tree sha256 |
|---|---|---:|---|
| graphify | `10130e7` | 1,068 | match |
| codegraph | `c306967` | 1,695 | match |
| headroom | `df11f27` | 2,641 | match |
| pm-skills | `07b34f6` | 161 | match |
| rtk | `f16beca` | 798 | match |
| skills | `49dd158` | 190 | match |
| superpowers | `bb92a77` | 238 | match |

## 2. Sample re-hash (contract requires ≥40 blobs per source)

Method: deterministic even stride across each source's path-sorted eligible population,
re-reading **one blob at a time** with `git cat-file blob <sha>`, then comparing sha256 and
byte length to the artifact.

| source | eligible population | sampled | mismatches |
|---|---:|---:|---:|
| graphify | 748 | **64** | 0 |
| codegraph | 1,567 | **64** | 0 |
| headroom | 2,326 | **64** | 0 |
| **total** | | **192** | **0** |

Bonus cross-check: **all 4,641** reviewed-eligibility records were resolved against the
pinned trees — 0 absent, 0 sha256/byte mismatches, and headroom's 2,326 `loc` values all
recheck against a fresh `blob.count(b"\n")`. Wave3's LOC backfill is independently confirmed.

## 3. Claim A — the reviewed pool — **CONFIRMED**

> "The eligible pool from the three REVIEWED sources is 4,633 unique contents /
> 1,506,176 loc / 63,890,417 bytes."

Recomputed from scratch: **4,633 / 1,506,176 / 63,890,417** — an exact three-way match.

Construction: 748 + 1,567 + 2,326 = 4,641 eligible records → drop 3 zero-byte graphify
files (`tests/__init__.py`, `tools/__init__.py`, `tools/skillgen/__init__.py`) → 4,638
non-empty → dedupe by content sha256 removes 5 duplicate contents (1,740 B / 35 loc) → 4,633.

The 5 duplicates: `codegraph telemetry-worker/tsconfig.json`,
`graphify tests/fixtures/cpp_logger/b/Logger.{cpp,h}`,
`graphify tools/skillgen/fragments/always-on/gemini-md.md`,
`graphify tools/skillgen/fragments/extra/.gitkeep`.

**One precision note, not an error.** The three quoted figures are the *unique-content*
totals and equal `wave4/level-plan-fair-share.json` → `levels.L3.actual` exactly. They are
not the artifact's `pool` block verbatim: `pool.file_count=4638`, `pool.loc=1506211`,
`pool.bytes=63892157`, because the pool block counts the 5 duplicate records *before*
dedupe. `pool.unique_content_count=4633` is where 4633 comes from. Substance confirmed;
the citation should name the unique-content view rather than `pool.loc`/`pool.bytes`.

## 4. Claim B — the unreviewed upper bound — **REFUTED**

> "The four UNREVIEWED pinned sources hold an UPPER BOUND of 976 files / 267,901 loc /
> 10.63 MB … pm-skills 151/13,724/0.63MB, skills 164/9,812/0.72MB,
> superpowers 206/47,837/1.96MB, rtk 455/196,528/7.32MB."

| source | claimed | recomputed | delta |
|---|---|---|---:|
| pm-skills | 151 / 13,724 / 630,000 | **154 / 13,755 / 631,386** | +3 / +31 |
| rtk | 455 / 196,528 / 7,320,000 | **633 / 206,640 / 7,679,340** | **+178** / +10,112 |
| skills | 164 / 9,812 / 720,000 | **171 / 10,021 / 730,302** | +7 / +209 |
| superpowers | 206 / 47,837 / 1,960,000 | **235 / 49,066 / 2,003,677** | +29 / +1,229 |
| **total** | **976 / 267,901 / 10.63 MB** | **1,193 / 279,482 / 11.04 MB** | **+217 / +11,581** |

**A number below the true count is not an upper bound.** The claim's direction of error is
what makes it wrong: the real ceiling is 18% *higher* in files and 4% higher in bytes.

### Definition of "text/code" (there are two, both given)

- **Reading 1 — all file types:** only the declared path exclusions applied
  (`rtk engine/ proxy/ .claude/`; `pm-skills .github/ .docs/`; `skills .changeset/`;
  `superpowers` none). Result: **1,198 files / 280,194 loc / 11.13 MB.**
- **Reading 2 — text only** (headline above): Reading 1 plus *non-empty, no NUL anywhere,
  valid UTF-8*. Drops 3 rtk fixtures (`latin1_blob.pck`, two `.gz`) and 2 superpowers PNGs.
  Result: **1,193 files / 279,482 loc / 11.04 MB.**

Readings differ by 5 files / 1,848 B. **Neither is close to 976.** Note rtk has
`hooks/hermes/tests/__init__.py` as a tracked **zero-byte** file, so the non-empty rule
binds: 634 non-empty text files under Reading 2.

### Why the numbers cannot be a stated-rule output

Every subset of top-level directories and every subset of file extensions (up to 7 members)
was brute-forced against each claimed `(files, loc)` pair:

- **rtk** — 4,370 directory subsets hit 455 files, but *none* also hits 196,528 loc; closest
  is 199,700 (+3,172). Zero extension subsets reproduce it.
- **skills** — no directory or extension subset reproduces 164 / 9,812.
- **superpowers** — 4,177 subsets hit 206 files, closest loc 47,831 (−6). No exact pair.
- **pm-skills** — 151 / 13,724 *is* reproducible, but only by excluding extension-less files
  plus `.gitattributes`/`.gitignore` — i.e. by also dropping `LICENSE`. The declared
  `.github//.docs/` rule yields 154 / 13,755.

No single consistent filter produces the claimed set. The figures are unreproducible from
the pinned commits.

### Corroboration from a parallel track (second independent refutation)

A parallel wave5 track published per-file eligibility artifacts for the same four sources
(`wave5/{pm-skills,rtk,skills,superpowers}-eligibility.json`) using a *finer* licence rule —
it excludes rtk's `engine/`, `proxy/` **and** `plugin/` as BSL 1.1, plus lockfiles and
generated changelogs. This audit independently re-verified every one of those records
against the pinned blobs: **0 absent, 0 sha256, 0 byte, 0 loc mismatches.**

| source | parallel-review eligible (byte-verified) |
|---|---:|
| pm-skills | 155 / 13,837 / 625,550 |
| rtk | 672 / 212,394 / 7,750,027 |
| skills | 167 / 8,133 / 620,763 |
| superpowers | 231 / 47,750 / 1,941,162 |
| **deduped total** | **1,224 / 282,113 / 10.94 MB** |

This stricter review lands **further** from 976 than my coarser reading (1,193) and on the
same side. **Two independent rule sets both exceed the claimed "upper bound"**, so claim B
fails under either definition. With the parallel review, U4 = 5,857 files / 1,788,289 loc /
74.83 MB — L3 feasible, L4 short on loc (−329,309) and bytes (−1,972,103), still *not* on
files (+720). The conclusion is unchanged; only the margin moves slightly.

## 5. Claim C — the ceiling — **PARTIAL**

### Arithmetic on its own inputs: correct

`4,633 + 976 = 5,609` ✓ · `1,506,176 + 267,901 = 1,774,077` ✓
· `63,890,417 + 10,630,000 = 74,520,417` = 74.52 MB ✓

### Corrected universe

| reading | files | loc | bytes |
|---|---:|---:|---:|
| text-only (Reading 2) | **5,826** | **1,785,658** | **74,935,122** (74.94 MB) |
| all types (Reading 1) | 5,831 | 1,786,370 | 75,020,198 (75.02 MB) |

### L3 feasible — **CONFIRMED**, with a caveat that matters

On the corrected union L3 passes comfortably: files 5,826/5,000 (+826), loc
1,785,658/294,082 (+1,491,576), bytes 74,935,122/20,000,000 (+54,935,122).

**Caveat:** L3 is *not* feasible on the three reviewed sources alone — 4,633 < 5,000, short
exactly 367 files, which is what `wave4/level-plan-fair-share.json` already reports as
`INSUFFICIENT_CAPACITY`. **L3 therefore depends on admitting the four unreviewed sources**,
i.e. on a licence/eligibility review that has not happened. "L3 becomes feasible" is true
only conditionally.

### L4 infeasible — conclusion **CONFIRMED**, stated reason **REFUTED**

| axis | have | need | margin |
|---|---:|---:|---:|
| files | 5,826 | 5,137 | **+689 (not short)** |
| loc | 1,785,658 | 2,117,598 | **−331,940** |
| bytes | 74,935,122 | 76,800,000 | **−1,864,878** |

Two corrections to the stated form:

1. **Files are not the binding axis.** The prior tick's "short 504 files" measured L4
   against the *reviewed pool only* (4,633 vs 5,137). Adding the four unreviewed sources
   removes the file shortfall entirely. L4 is short on **loc** and **bytes**. This tick is
   right to abandon file-count reasoning, but the replacement reason must be loc + bytes.
2. **"Unreachable regardless of selection, dedupe, or nesting" is REFUTED as written.**
   It is not a property of the corpus; it is a property of the eligibility rules plus the
   76.8 MB byte floor:

| universe | files | loc | bytes | L4 |
|---|---:|---:|---:|---|
| all tracked, non-empty, deduped | 6,483 | 4,831,244 | 288,570,831 | **FEASIBLE** (loc +2,713,646) |
| minus all 29 codegraph generated tree-sitter tables | 6,454 | 2,468,178 | 210,708,694 | **FEASIBLE** (loc +352,985) |
| text-only | 6,416 | 4,449,586 | 176,720,755 | **FEASIBLE** |
| reviewed-eligible only | 4,633 | 1,506,176 | 63,890,417 | INFEASIBLE (and L3 also fails) |
| reviewed + four unreviewed, text | 5,826 | 1,785,658 | 74,935,122 | INFEASIBLE |

**Correct form:** *within the reviewed-eligible plus unreviewed-text universe*, L4 is
unreachable on loc and bytes at any selection, dedupe or nesting — but L4 **is** reachable
in the broader tracked tree. The distinction changes the remediation: L4 is an
**eligibility + byte-floor** wall, not a physical capacity wall.

### L5 / L6 — strong claim **CONFIRMED**

L5 short 4,448 files / 2,449,538 loc / 78,664,878 B; L6 short 14,722 / 6,684,734 /
232,264,878. Even the full tracked tree cannot meet the L5/L6 *file* counts (short 3,791 and
14,065), so those levels *are* unreachable in the strong sense that L4 is not.

## 6. Can L4 be a nested superset of L3? — **No, and nesting cannot help**

The contract's own increment is the whole problem. `L4 − L3` is **+137 files** carrying
**+1,823,516 loc** and **+56,800,000 bytes** — an average of **13,310 loc/file** for those
files alone.

| quantity | value |
|---|---:|
| loc the 137 extra files must supply | 1,823,516 |
| loc the 137 loc-richest eligible files actually supply | 468,118 (**25.7%**) |
| eligible files with loc ≥ 13,310 | 2 |
| largest eligible file | 28,056 loc |

**Nesting can never rescue this**, because nesting only ever permits *fewer* additions than
an independent selection, never more. The ceiling is set by the independent case: the 5,137
loc-richest eligible files total **1,777,697** loc — still **339,901 short** — and taking
**all 5,826** eligible files gives 1,785,658, still 331,940 short.

In the *full tracked tree* nesting is arithmetically possible (the 137 loc-richest files
total 3,280,624 loc), but that increment is supplied by codegraph's generated tree-sitter
parser tables — the top 3 alone are 2,142,706 loc — which codegraph's own reviewed rule
excludes as vendor-grammar/generated. **The only construction that satisfies L4 nests it
over generated code the eligibility review rejects.**

## 7. What L4 actually is — provenance

**Verdict: neither an authored escalation step nor a transcription error. L4 is a frozen
one-off *measurement* of a different, ad-hoc corpus.**

`docs/research/stress-3-products.md:16`:

> `| L4 SUPER | korpus real terbesar yang bisa dirakit di host: union sha256-dedup`
> `` `/root/src` + `/usr/lib/python3.10` + site-packages graphify + `src/tests` kyc ``
> `(112 duplikat dibuang) | 5.137 | 2.117.598 | 76,8 MB |`

The three minima are literally the measured totals of the 2026-11-19 stress corpus, a
host-wide union that included `/usr/lib/python3.10` and site-packages — **files that are in
none of the seven pinned repositories**. `docs/research/reference-repo-coverage-audit.md:95`
corroborates: "Those are **product/corpus measurements**".

### The density jump is explained, not slipped

| band | loc/file | bytes/file | bytes/loc | character |
|---|---:|---:|---:|---|
| L1–L3 | 58.4–58.8 | 4,000 | 68.0 | synthetic deterministic Python (`gen_corpus.py`, seed 7) — prose-like uniformity |
| L4–L6 | 412.22 | 14,950 | 36.27 | compiled-code density |

Measured cross-check: eligible compiled code (c/h/cc/cpp/go/rs/java/kt/cs/swift/scala/m) is
**37.10 bytes/loc** and 535.8 loc/file; the staged vscode/src corpus is 363 loc/file at
16,943 B/file. L4's 36.27 B/loc sits on the compiled-code side of the line. **The 7.0×
density jump is the corpus swap, not an editing error.**

L4–L6 form their own ladder anchored on L4 — L5 = exactly **2×** L4 and L6 = exactly **2×**
L5 on all three axes (5,137 → 10,274 → 20,548; 2,117,598 → 4,235,196 → 8,470,392;
76.8 → 153.6 → 307.2 MB). L4's file count is 5,000 + 137, *not* a doubling — the signature
of an observed count rather than a designed step.

### On the "620%" framing

620.1% is the **increment** (1,823,516 / 294,082). L4's *total* loc is **720%** of L3's
(ratio 7.2007), and the per-file density ratio is **7.01×**. All three readings are
arithmetically correct; only the labels differ.

### What would decide it — and what did

| evidence | status |
|---|---|
| `git blame` / `git log` of `bench/competitive/levels.py` | **IMPOSSIBLE** — the whole `bench/competitive/` tree is untracked (`git ls-files` returns 0; no log for the path). The constant has no history. |
| the plan doc that derives 2,117,598 | **FOUND** — `docs/research/stress-3-products.md:16`, via `reference-repo-coverage-audit.md:95`. Derivation is a corpus measurement. |
| the generator `scratch/stress3/gen_corpus.py` | **ABSENT** from this host — L1–L3 corpora and the L4 union cannot be regenerated byte-for-byte. |
| reassemble the L4 union today | 7,098 files / 5,120,367 loc / 299.3 MB, because `/root/src` has grown — confirming 5,137/2,117,598 is a point-in-time snapshot, not an invariant. |

**Pin integrity:** `levels.py` sha256 = `89d5b9e1…c35c`, matching
`requirements_binding.source_sha256`, and the compact-sorted `requirements` hash matches
`requirements_sha256`. The pin is *internally* valid — but it pins an untracked file, so the
contract's own history is unauditable by git. That is the structural reason this question
could only be answered from a research doc.

## 8. Corrections to prior artifacts

| artifact | wrong | corrected |
|---|---|---|
| previous tick's claim B figures | four sources = 976 / 267,901 / 10.63 MB "upper bound" | **1,193 / 279,482 / 11.04 MB** (text) or 1,198 / 280,194 / 11.13 MB (all types); rtk 633/206,640, skills 171/10,021, superpowers 235/49,066 |
| previous tick's "L4 short 504 files" | file count as the binding axis | files are **not** short (+689); L4 is short on **loc (−331,940)** and **bytes (−1,864,878)** |
| this tick's "unreachable regardless of selection/dedupe/nesting" | intrinsic capacity property | true only **within the eligible universe**; the tracked tree passes L4 (4,831,244 loc, 288.6 MB), even minus generated trees (2,468,178 loc) |
| `canonical-inventory.json` (informational) | L4–L6 minima presented as contract constants with no recorded origin | they are frozen measurements of a superseded ad-hoc corpus |

## 9. Verdicts

| claim | verdict |
|---|---|
| **A** — reviewed pool 4,633 / 1,506,176 / 63,890,417 | **CONFIRMED** (exact; 192-blob re-hash, 0 mismatches) |
| **B** — four sources bounded by 976 / 267,901 / 10.63 MB | **REFUTED** (true 1,193 / 279,482 / 11.04 MB; not a bound, an underestimate) |
| **C** — pool+four ceiling and L4 unreachable | **PARTIAL** — arithmetic and L3/L4 *conclusions* hold; the stated *reason* and the "regardless of selection" strong form do not |
| L4 a nested superset of L3 | **NO** within the eligible universe; nesting cannot help in principle |
| L4 origin | **frozen measurement** of a host-wide ad-hoc union, not an authored step or a typo |

**Bottom line for the coordinator:** A stands. B must be re-stated upward. C's operational
conclusion (do not plan L4 from this corpus) survives, but it should be re-based on loc and
bytes rather than file count, and scoped to the eligible universe — because the L4 wall is
made of the eligibility exclusions and the 76.8 MB floor, and the 76.8 MB floor is itself a
measurement of a corpus that no longer exists.
