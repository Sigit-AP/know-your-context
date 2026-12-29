# L1 competitive corpus — materialization and independent verification

**Status: MATERIALIZED + VERIFIED (PASS, exit 0).** First real corpus artifact of the finish effort.

## Result

| Metric | Materialized | Planner L1 | Contract minimum | Verdict |
|---|---|---|---|---|
| files | **100** | 100 | 100 | meets, equal |
| loc (newline count) | **16,860** | 16,860 | 5,843 | 2.89× minimum |
| bytes | **1,307,413** | 1,307,413 | 400,000 | 3.27× minimum |

Fair share held across all seven sources: codegraph 15, graphify 15, headroom 14, pm-skills 14, rtk 14, skills 14, superpowers 14.

**Corpus generation-time hash (tree digest): `225a9f7a9b0a494f73c3fae795b70b97fb1b6d9cee4fb035129d96ea04719dc0`**

Algorithm `git-blob-path-sha256-v1`: `sha256` over `path_bytes + NUL + sha256(file_bytes)` accumulated for paths in byte-sorted order. Same construction as the canonical inventory's `tree_sha256`, so L1 can be re-referenced later without re-materializing. Independently reproduced in three places (verifier report, standalone recheck, builder manifest) — all three agree.

Plan triple-set digest (the 100 `(source_id, path, sha256)` triples sorted): `a6ca48e8bf5d7972d2d2969153209f50034f5bdc0ed75f551a98555a320f7da3`.

## Verification — three independent passes, no trust in the builder

1. **Byte re-hash from disk.** Every one of the 100 files re-read; sha256 + byte length + `data.count(b"\n")` recomputed. 0 mismatches vs the planner record.
2. **Pinned Git blob comparison.** Each of the 100 files compared byte-for-byte against `git -C <repo> cat-file blob <commit>:<path>` at the seven canonical pins. **100/100 identical, 0 mismatches.** All seven source trees confirmed at their pin with a clean worktree before materializing and again at verification time.
3. **Set identity, not just size.** The 100 on-disk `(source_id, path, sha256)` triples are *exactly* the planner's L1 prefix: 0 missing, 0 extra, `triples_identical_to_plan = true`. Duplicate content inside L1: **0**.

Pass 1 and 2 run through `verify_materialized.py`; the full independent recheck (`/root/.hermes/cache/scratch/l1_independent_recheck.py`) shares no code with it and recomputes everything from scratch.

All seven pins: `graphify 10130e7…`, `codegraph c306967…`, `headroom df11f27…`, `pm-skills 07b34f6…`, `rtk f16beca…`, `skills 49dd158…`, `superpowers bb92a77…`, each `HEAD == pin` and `status --porcelain` empty.

## What was built

| Path | Role |
|---|---|
| `bench/competitive/corpus/verify_materialized.py` | NEW. Independent verifier + reproducible `build_level`. Takes its file set from `plan_fair_share` output, enforces admission through the real `materialize_levels._require_admission`, copies whole committed blobs, re-hashes before writing, publishes atomically. |
| `tests/competitive/test_verify_materialized.py` | NEW. 18 tests, temp-Git-repo fixtures only (portable; one skip-guarded test checks the real corpus when present). |
| `.superpowers/finish-loop/wave5/l1-selection.json` | NEW. Admitted manifest, schema prefix `competitive-corpus-source-selection.`, `admission.admitted_levels = ["L1"]`, L1 `status: "admitted"`. L2–L4 explicitly **not** admitted. |
| `.superpowers/finish-loop/wave5/corpus-L1/L1/` | NEW. 100 files under `<source_id>/<path>` plus `manifest.json` with per-file provenance. |
| `.superpowers/finish-loop/wave5/l1-verification.json` | NEW. Machine-readable verification, including the independent recheck and the pinned-source report. |
| `.superpowers/finish-loop/wave5/l1-materialization-report.md` | NEW. This document. |

`source-selection.json` was **not** modified. The new manifest is a separate v3 record at an owned path; it declares L1 only, and its L2–L4 contract entries carry minima without admission.

## Test coverage (RED first)

The suite was written before the module existed and failed at collection (`ModuleNotFoundError`), then each behaviour was pinned against a real temporary Git repository:

- tampered byte of identical size → FAIL, `mismatch_count == 1`, fields `{sha256, git_blob}`
- truncated file → FAIL on `{bytes, loc, sha256, git_blob}`
- deleted file → `plan_missing`; stray file → `plan_extra`; duplicate content → `duplicate_content_count == 1`
- plan hash disagreeing with the pinned blob → FAIL
- repo advanced past its pin → `pin_verified: false`, FAIL
- unknown source → `VerificationError`
- admission-pending manifest → build refused, destination untouched
- plan/pin hash disagreement at build time → build refused, destination untouched
- build→verify round trip; tree digest stability and sensitivity
- CLI exit codes track status (0 PASS / 2 FAIL)

```
18 passed in 3.49s          # tests/competitive/test_verify_materialized.py
ruff check ................. exit 0
ruff format --check ........ exit 0
pyright ................... 0 errors
```

## Two findings worth recording

1. **`eligibility_loc.pinned_path_index` rejects the `skills` pin.** That tree carries a committed symlink (`AGENTS.md`, mode `120000`), and the shared helper raises `unsupported tracked object mode 120000` for the whole tree — which surfaced as "all 14 skills paths absent at pin". The verifier therefore uses its own mode-aware index: regular files are hashed, non-regular entries are recorded separately, and a *planned* path that turns out to be a symlink is a hard failure (its blob is a link target, not content). L1 contains no symlinks (checked: 100/100 mode 100644/100755), so materialization is unaffected; but any later level touching a symlink path will need this distinction. The shared helper was left alone.
2. **`loc` must be `data.count(b"\n")`, not `splitlines()`.** They differ for a final line without a trailing newline; verifying with `splitlines()` would disagree with the planner and the allocator on real files.

## Boundaries honoured

No changes under `/root/src/**` (all seven trees clean at their pins, before and after). No edits to `levels.py`, `canonical-inventory.json`, `source-selection.json`, `README*`, or `STATE.md`. No commits, resets, stashes, cleans. No benchmark runs, no ingestion into any product. Files copied whole and byte-identical: no concatenation, truncation, rewrite, normalization, or padding. `.superpowers/` is git-ignored, so the corpus stays out of the working tree as required.
