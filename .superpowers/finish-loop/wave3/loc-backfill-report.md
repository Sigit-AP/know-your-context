# Wave 3 — honest per-file `loc` backfill for Graphify and CodeGraph

Status: **DONE (metadata only)**. Wave-1 eligibility artifacts are untouched (frozen
evidence, mtimes still 2026-11-23). Nothing was admitted, materialized, ingested,
benchmarked, or committed; `/root/src` was read-only throughout.

- Module: `bench/competitive/corpus/eligibility_loc.py` (new)
- Tests: `tests/competitive/test_eligibility_loc.py` (new, 17 tests)
- Artifacts: `.superpowers/finish-loop/wave3/graphify-loc.json`,
  `.superpowers/finish-loop/wave3/codegraph-loc.json`

## 1. The blocker, reproduced before any fix

Both wave-1 artifacts carry `sha256` and a byte count per file and **no `loc` at all**;
only Headroom carries `loc` (`wave2/headroom-files.json`, 2326 eligible / 748,949 loc).

Reproduction (`plan_nested` fed the eligible records of all three sources, missing `loc`
treated as the absent-fact it is, zero-byte records dropped because the planner rejects
`bytes <= 0`, L1 requirement `{file_count: 100, loc: 5843, bytes: 400000}` from
`bench/competitive/levels.py:70`):

```
L1 status PLANNED  files 2321  loc 6502  bytes 34466920  overshoot 86.2x
composition {'codegraph': 1566, 'graphify': 741, 'headroom': 14}
```

The byte total reproduces the coordinator's `34,466,920` **exactly**; the file count is
2321 rather than 2322 because `plan_nested` refuses zero-byte records and Graphify's
eligible set contains 3 (see §6). The defect is confirmed as stated: the L1 `loc` minimum
can only be reached by walking almost the entire alphabetically-earlier byte mass and then
14 large Headroom files, i.e. an 86x byte overshoot for a corpus that is still effectively
single-product.

## 2. What the backfill does

`eligibility_loc.backfill()`:

1. refuses unless `git rev-parse HEAD` equals `--expected-head` (40-hex validated) **and**
   `git status --porcelain` is empty, and refuses a records document that declares a
   different head in `head`/`source.head`;
2. consumes only records the artifact already marks `eligible_internal_ingestion` — no
   rule is re-evaluated, no path is added or dropped;
3. resolves each eligible path to its blob oid via `git ls-tree -r -z <pin>` (fails closed
   on a path absent at the pin, a duplicate path, or an unsupported mode) and, when the
   record carries `git_blob`/`git_blob_oid`, requires it to equal the pinned tree's oid;
4. reads every blob through a single `git cat-file --batch` process (2,315 blobs in ~0.5 s)
   with a strict frame parser: `missing`, non-blob, truncated payload and trailing-garbage
   all raise instead of yielding partial bytes;
5. re-verifies each record's claimed `sha256` and `bytes` against the real blob and records
   `loc = data.count(b"\n")` only after both agree; any mismatch aborts the whole run and
   names the offending paths;
6. emits records sorted by UTF-8 path bytes, each exactly
   `{source_id, path, sha256, bytes, loc}` — the `plan_nested` field set — plus document-level
   provenance: repo, head, records-document sha256, verification counts, totals, zero-byte
   paths, `loc_convention`, and limitations.

`loc` never depends on decodability: non-UTF-8 and NUL-containing blobs are counted byte-wise
like any other (test `test_non_utf8_bytes_still_get_a_correct_newline_count`).

## 3. Real totals (from the committed blobs)

| source | eligible files | bytes | loc | loc/byte | zero-byte eligible |
|---|---|---|---|---|---|
| graphify | 748 | 11,514,898 | **245,506** | 0.0213 | 3 |
| codegraph | 1,567 | 22,697,770 | **511,756** | 0.0225 | 0 |
| *headroom (wave 2, for context)* | *2,326* | *29,679,489* | *748,949* | *0.0252* | *0* |

Byte totals agree with the wave-1 documents' own eligible totals
(`bytes_by_classification.eligible_internal_ingestion` = 11,514,898;
`summary.eligible_bytes` = 22,697,770), so the backfill changed nothing but added `loc`.

## 4. Commands and exit codes

```
$ .venv/bin/python -m pytest tests/competitive/test_eligibility_loc.py -q      # 17 passed, EXIT=0
$ .venv/bin/ruff check bench/competitive/corpus/eligibility_loc.py \
      tests/competitive/test_eligibility_loc.py                                # All checks passed!, EXIT=0
$ .venv/bin/python -m bench.competitive.corpus.eligibility_loc \
      --source-id graphify --repo /root/src/graphify \
      --expected-head 10130e79ed9caf8f60d998073e097531eaa1a395 \
      --records .superpowers/finish-loop/wave1/graphify-eligibility.json \
      --json .superpowers/finish-loop/wave3/graphify-loc.json                  # EXIT=0, 0.51 s
$ .venv/bin/python -m bench.competitive.corpus.eligibility_loc \
      --source-id codegraph --repo /root/src/codegraph \
      --expected-head c30696703dcc01814d2531e24481fcbdd33572f7 \
      --records .superpowers/finish-loop/wave1/codegraph-eligibility.json \
      --json .superpowers/finish-loop/wave3/codegraph-loc.json                 # EXIT=0, 0.60 s
$ .venv/bin/python -m pytest tests/competitive/test_eligibility_loc.py \
      tests/competitive/test_nested_plan.py \
      tests/competitive/test_headroom_eligibility.py -q                        # 55 passed, EXIT=0
```

RED was observed first and for the right reason: 17 failed with
`ModuleNotFoundError: No module named 'bench.competitive.corpus.eligibility_loc'`.
Two subsequent failures were my own test bugs (a "corrupt oid" that used the correct oid;
and asserting the planner accepts a zero-byte record), fixed in the tests, not by weakening
the module.

Independent post-hoc cross-check using a **different** code path (`git rev-parse <pin>:<path>`
+ single-object `git cat-file blob`, outside the module): 2,315/2,315 records match on
sha256, bytes and `loc`; 0 mismatches.

## 5. Effect on the L1 plan (informational, not an admitted corpus)

Feeding the real backfilled records to `plan_nested` with the L1 requirement
`{100, 5843, 400000}`:

```
canonical prefix order (codegraph < graphify < headroom):
  PLANNED  files 100  loc 22642  bytes 1550454  overshoot 3.88x  {'codegraph': 100}

round-robin fair-share interleave (illustration only, no planner change made):
  31 files  loc 6097  bytes 865168  overshoot 2.16x  {'codegraph': 11, 'graphify': 10, 'headroom': 10}
```

The 86x byte overshoot is gone: graphify and codegraph carry ~45 bytes per loc, so the loc
minimum and the 400,000-byte minimum are now of the same order. Note that prefix order alone
still yields a single-product L1 — now CodeGraph rather than Headroom — because CodeGraph alone
holds 511,756 loc. Source mixing is an allocator policy decision, not a `loc` defect, and is
left to the planner owners.

## 6. Limits, stated plainly

- **`loc` is a raw newline count** (`data.count(b"\n")`, the corpus allocator convention), not
  a language-aware benchmark LOC. It is not code lines, it is not comparable across languages,
  and a file whose last line has no trailing newline counts one fewer. Do not report it as
  SLOC/LLOC.
- **Re-verification proves metadata-versus-bytes agreement only.** That every recorded
  `sha256`/`bytes` matches the blob at the pin says nothing about whether ingesting that file
  is licensed, and is not legal advice or an approval.
- **Graphify has 3 zero-byte eligible records** (`tests/__init__.py`, `tools/__init__.py`,
  `tools/skillgen/__init__.py`). They are carried honestly as `bytes: 0, loc: 0` and listed in
  `zero_byte_paths`; `plan_nested` rejects `bytes <= 0`, so a consumer must filter them (that is
  consuming a planner constraint, not re-deciding eligibility). Headroom already excluded its
  empty files for the same reason (`X_EMPTY`), so `graphify-eligibility.json` is internally
  inconsistent with the house rule — a wave-1 defect, left frozen and reported rather than
  silently patched.
- Eligibility is **not** re-decided here. A later rule change still requires re-running the
  wave-1 evaluator; this artifact matches the frozen decision it was built from.
- Whole-file granularity: a partially readable blob fails the run rather than producing a
  plausible-looking `loc`.

## 7. Biggest remaining risk in this metadata

The `loc` values are trustworthy — 2,315/2,315 re-verified against real pinned blobs and
independently cross-checked — but they are **only as good as the frozen eligibility decision
behind them**. The wave-1 Graphify/CodeGraph artifacts were produced by an earlier evaluator
and were never re-reviewed with the Headroom module's content-safety overrides, and Graphify's
inclusion of zero-byte files proves the two rule sets diverge in at least one place. If a
wave-1 inclusion is wrong (e.g. a vendored or restrictively licensed path marked eligible),
this backfill faithfully attaches an honest `loc` to a file that should not be in the corpus
at all; re-verification cannot detect that, because the hash agrees with the very blob it
ingests. The concrete next check is therefore a path-scoped re-audit of the 748 + 1,567 eligible
paths against the Headroom rules (X1/X4/X5/X_TEXT/X_EMPTY), not another hash pass — and the
3 zero-byte records are the first evidence that such an audit will find real deltas.