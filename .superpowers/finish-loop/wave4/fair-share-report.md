# Fair-share source interleave — implementation and real L1–L4 plan

Implements `.superpowers/finish-loop/wave4/fair-share-ruling.md` (decisions unchanged),
with `wave1/nested-methodology.md` semantics preserved. Additive selector only:
`bench/competitive/corpus/nested_plan.py`, the pinned contract
(`bench/competitive/corpus/canonical-inventory.json`) and every wave1/wave2/wave3
artifact are untouched.

- Module: `bench/competitive/corpus/fair_share_plan.py` (`plan_fair_share`, `policy_version = fair-share-interleave.v1`)
- Tests: `tests/competitive/test_fair_share_plan.py` (39 tests)
- Plan artifact: `.superpowers/finish-loop/wave4/level-plan-fair-share.json`

## 1. Reproduced blocker (before any new code)

Pool built from the three verified artifacts (graphify 748, codegraph 1,567,
headroom 2,326 rows with `classification == "eligible_internal_ingestion"`).

| quantity | value |
|---|---:|
| pool records | 4,641 |
| pool bytes | 63,892,157 |
| pool loc | 1,506,211 |
| unique SHA-256 | 4,633 |
| zero-byte records (rejected by the planner) | 3 (`tests/__init__.py`, `tools/__init__.py`, `tools/skillgen/__init__.py`, all graphify) |
| plannable records after that rule | 4,638 (same bytes/loc totals) |

All three parent-supplied totals confirmed exactly. `plan_nested(pool, pinned L1/L2)`
on that pool:

| Level | minimum (files/loc/bytes) | actual (files/loc/bytes) | sources represented |
|---|---|---|---:|
| L1 | 100 / 5,843 / 400,000 | 100 / 22,642 / 1,550,454 | codegraph 100 / 100 |
| L2 | 1,000 / 58,295 / 4,000,000 | 1,000 / 272,603 / 11,859,667 | codegraph 1,000 / 1,000 |

Confirmed exactly as the parent measured: the canonical-prefix selector produces a
single-source corpus because `codegraph` sorts first and alone overshoots every
minimum. The bytes are real; the selection is the defect.

## 2. Real L1–L4 planar result (fair-share selector)

| Level | status | files obs/min | loc obs/min | bytes obs/min | deficits | bytes overshoot vs min | degenerate single source |
|---|---|---|---:|---:|---:|---|---:|---|
| L1 | PLANNED | 100 / 100 | 31,747 / 5,843 | 2,339,363 / 400,000 | 0 / 0 / 0 | 5.85× | no |
| L2 | PLANNED | 1,000 / 1,000 | 326,761 / 58,295 | 14,994,104 / 4,000,000 | 0 / 0 / 0 | 3.75× | no |
| L3 | **INSUFFICIENT_CAPACITY** | 4,633 / 5,000 | 1,506,176 / 294,082 | 63,890,417 / 20,000,000 | files 367, loc 0, bytes 0 | 3.19× | no |
| L4 | **INSUFFICIENT_CAPACITY** | 4,633 / 5,137 | 1,506,176 / 2,117,598 | 63,890,417 / 76,800,000 | files 504, loc 611,422, bytes 12,909,583 | 0.83× (below min) | no |

Pool as consumed by the planner: 4,638 records, 63,892,157 bytes,
1,506,211 loc, 4,633 unique contents (3 zero-byte + 5 duplicate-content aliases
removed: 1 in codegraph, 4 in graphify).

### Per-source breakdown (`by_source`)

| Level | source | files | share | loc | bytes | pool files | unique content available | exhausted |
|---|---|---:|---:|---:|---:|---:|---:|---|
| L1 | codegraph | 34 | 34.0% | 9,729 | 1,047,489 | 1,567 | 1,566 | no |
| L1 | graphify | 33 | 33.0% | 5,019 | 654,854 | 745 | 741 | no |
| L1 | headroom | 33 | 33.0% | 16,999 | 637,020 | 2,326 | 2,326 | no |
| L2 | codegraph | 334 | 33.4% | 81,517 | 3,819,191 | 1,567 | 1,566 | no |
| L2 | graphify | 333 | 33.3% | 123,179 | 6,480,391 | 745 | 741 | no |
| L2 | headroom | 333 | 33.3% | 122,065 | 4,694,522 | 2,326 | 2,326 | no |
| L3 | codegraph | 1,566 | 33.8% | 511,739 | 22,697,351 | 1,567 | 1,566 | yes |
| L3 | graphify | 741 | 16.0% | 245,488 | 11,513,577 | 745 | 741 | yes |
| L3 | headroom | 2,326 | 50.2% | 748,949 | 29,679,489 | 2,326 | 2,326 | yes |
| L4 | codegraph | 1,566 | 33.8% | 511,739 | 22,697,351 | 1,567 | 1,566 | yes |
| L4 | graphify | 741 | 16.0% | 245,488 | 11,513,577 | 745 | 741 | yes |
| L4 | headroom | 2,326 | 50.2% | 748,949 | 29,679,489 | 2,326 | 2,326 | yes |

Nesting verified: the L1 file list is a prefix of L2, which is a prefix of L3, which
equals L4 (`[100, 1000, 4633, 4633]` files). `by_source` file/loc/byte rows sum exactly
to each level's totals (asserted in code and in the test suite).

### Honest reading of the insufficiency

- **L3** is short by exactly **367 files** (4,633 vs 5,000). The pool contains only
  4,633 distinct eligible contents, so no selection order can satisfy it. Its loc and
  byte minima are exceeded (5.12× and 3.19×).
- **L4** is short by **504 files, 611,422 loc and 12,909,583 bytes**, because the whole
  pool holds 1,506,211 loc / 63,892,157 bytes. L4 asks for 2,117,598 loc and
  76,800,000 bytes — more than exist in the eligible pool under any policy. This is
  pool capacity, not an ordering defect; the contract was not adjusted.
- No level is `degenerate_single_source`.

## 3. What the selector does (ruling, as implemented)

1. Records validated: `source_id`/`path` nonempty strings, lowercase 64-hex `sha256`,
   `bytes > 0`, `0 <= loc <= bytes`; conflicting content at one `(source_id, path)` and
   conflicting `bytes/loc` for one hash are rejected regardless of input order.
2. Sources in sorted `source_id` order (`codegraph`, `graphify`, `headroom`); each
   source's files in canonical `(source_id, path)` order.
3. Rounds: every source with remaining unique content contributes exactly one file per
   round. A duplicate hash is skipped and the source offers its next unique file; a
   source with nothing unique left stops contributing and the round continues.
4. Levels are cumulative prefixes of that single stream, so L(n+1) ⊇ L(n) by
   construction, and dedup-within-level is stable under nesting (first occurrence in the
   stream wins, and that occurrence is in every ancestor level).
5. Per level: `minimum`, `actual` (also mirrored as `observed`), `deficits`
   (componentwise, clamped at zero), `exact`, `status`, `by_source`, `files`,
   `degenerate_single_source` + `degenerate_source_id`.
6. No file I/O, materialization, eligibility decision, or admission in the selector;
   `admitted` and `materialized` are always `false`.

The CLI reads caller-supplied JSON metadata only and reports per-input provenance
(SHA-256 of each document, records read/used, records excluded as zero-byte, records
excluded by `--classification`).

## 4. TDD evidence

RED (new test file, implementation absent) — failed for the right reason:

```
$ .venv/bin/python -m pytest tests/competitive/test_fair_share_plan.py -q
ModuleNotFoundError: No module named 'bench.competitive.corpus.fair_share_plan'
39 failed in 1.49s
exit 1
```

GREEN and gates:

```
$ .venv/bin/python -m pytest tests/competitive/test_fair_share_plan.py -q
39 passed in 0.47s
exit 0

$ .venv/bin/python -m pytest tests/competitive/test_nested_plan.py tests/competitive/test_fair_share_plan.py -q
62 passed in 0.57s
exit 0

$ .venv/bin/python -m ruff check bench/competitive/corpus/fair_share_plan.py tests/competitive/test_fair_share_plan.py
All checks passed!
exit 0
```

Real plan:

```
$ .venv/bin/python -m bench.competitive.corpus.fair_share_plan \
    --pool-files .superpowers/finish-loop/wave3/graphify-loc.json \
                 .superpowers/finish-loop/wave3/codegraph-loc.json \
                 .superpowers/finish-loop/wave2/headroom-files.json \
    --classification eligible_internal_ingestion \
    --requirements bench/competitive/corpus/canonical-inventory.json \
    --levels L1 L2 L3 L4 \
    --json .superpowers/finish-loop/wave4/level-plan-fair-share.json
L1 PLANNED files=100/100 loc=31747/5843 bytes=2339363/400000 deficits={'file_count': 0, 'loc': 0, 'bytes': 0} by_source={'codegraph': 34, 'graphify': 33, 'headroom': 33} degenerate=False
L2 PLANNED files=1000/1000 loc=326761/58295 bytes=14994104/4000000 deficits={'file_count': 0, 'loc': 0, 'bytes': 0} by_source={'codegraph': 334, 'graphify': 333, 'headroom': 333} degenerate=False
L3 INSUFFICIENT_CAPACITY files=4633/5000 loc=1506176/294082 bytes=63890417/20000000 deficits={'file_count': 367, 'loc': 0, 'bytes': 0} by_source={'codegraph': 1566, 'graphify': 741, 'headroom': 2326} degenerate=False
L4 INSUFFICIENT_CAPACITY files=4633/5137 loc=1506176/2117598 bytes=63890417/76800000 deficits={'file_count': 504, 'loc': 611422, 'bytes': 12909583} by_source={'codegraph': 1566, 'graphify': 741, 'headroom': 2326} degenerate=False
pool files=4638 bytes=63892157 loc=1506211 unique=4633
wrote .superpowers/finish-loop/wave4/level-plan-fair-share.json
exit 0
```

Determinism on the real pool: re-running with all three input documents record-shuffled
in a scratch copy produced byte-identical `levels` and `pool` objects (exit 0).

Note: `tests/competitive` as a whole did not complete inside a 180 s foreground window
(unrelated pre-existing suites run long); the two selector suites, which are the ones
this change touches, pass in 0.57 s. `ruff format --check` is not a repository gate —
the pre-existing `nested_plan.py`/`test_nested_plan.py` also fail it — so `ruff check`
is the lint evidence reported here.

## 5. Limits (do not overread this plan)

- **Planning is not admission and not materialization.** These are metadata projections.
  No bytes were read from `/root/src`, no corpus was built, all products have not yet
  received identical bytes, and no hash in this plan was re-verified against content
  here. Those are separate, later, coordinator-owned steps.
- **Per-source equality is a construction choice, not proof of corpus quality.** Equal
  file counts keep the selector metric-neutral by file count; they say nothing about
  language mix, file-size distribution, or how representative any source is.
- **Level minima no longer bound the workload tightly.** L1 is 5.85× its byte minimum
  (2,339,363 vs 400,000) and 5.43× its loc minimum; interleaving mixes small and large
  files, so byte overshoot grew versus the single-source prefix (1,550,454 → 2,339,363,
  1.51× more bytes at the same 100 files). Anyone comparing against a nominal
  "400 KB L1" would be comparing against a fiction.
- **Deep levels converge on larger sources by exhaustion, legitimately.** At L3/L4
  graphify contributes 16.0% of files and headroom 50.2%, because graphify has only 741
  unique eligible contents. That is reported per level, not hidden, and will be the
  normal shape of L5/L6 if they are ever reachable.
- **L3/L4 are unreachable with the current eligible pool** (4,633 unique contents;
  L4 additionally needs 2,117,598 loc / 76.8 MB against a 1,506,211 loc / 63.9 MB pool).
  Reaching them requires more eligible sources or an explicit contract revision by the
  coordinator — not a selector change, and not something this task adjusted.
- **Byte-weight skew remains.** Equal file shares do not give equal byte or LOC shares:
  at L1 codegraph holds 44.8% of bytes, at L2 graphify holds 43.2%. Byte-normalized
  metrics therefore still see a level-dependent source weight, and the alphabetical
  round order gives the first source the extra file at every odd-sized level
  (L1: 34/33/33).

## 6. Biggest risk in this selection policy

Equal **file counts** are not equal **work**, and the policy's tie-break is alphabetical.
Measuring the plan: byte shares at L1 are codegraph 44.8% / graphify 28.0% / headroom
27.2%; at L2 they are 25.5% / 43.2% / 31.3%; at L3–L4 35.5% / 18.0% / 46.5%. The skew is
not a constant that one normalizer can absorb, and it is larger than pool-wide mean file
size would suggest (codegraph ≈ 14.5 KB, graphify ≈ 15.4 KB, headroom ≈ 12.8 KB) because
canonical `path` order is not size-neutral — L1's selected codegraph files average 30.8 KB
against a 14.5 KB pool mean. On top of that, the round always starts at `codegraph`, so
the alphabetically first source takes the leftover slot at every odd-sized level
(L1: 34/33/33).
A product whose own source happens to be byte-heavy at a given level can therefore still
look favorable on byte-normalized throughput/latency without any real advantage.
The mitigation available today is only detection: `by_source` is emitted per level, so a
reviewer can see the weights rather than infer them — that is reporting, not a fix.