# Headroom per-file internal-ingestion eligibility (wave 2)

Closes the wave-1 gap: wave 1 produced Headroom **rules** but no per-file list, so
the L1 nested corpus plan could not include Headroom. This artifact is the missing
per-file record set, in the same shape Graphify and CodeGraph emitted.

- Artifact: `.superpowers/finish-loop/wave2/headroom-files.json`
- Artifact SHA-256: `d3bf3dca43e475c20cd84c97f3f5071eb0fb1ba0204c95841882ec83cf127e01` (1,046,369 bytes)
- Schema: `headroom-path-eligibility-per-file/v1`
- Evaluator: `bench/competitive/corpus/headroom_eligibility.py`
- Tests: `tests/competitive/test_headroom_eligibility.py`

**This is eligibility metadata. It is not verification that bytes on disk match the
recorded hashes — a separate independent check owns that — and it is not legal
advice, approval, or a redistribution permission.**

## Pinned source and integrity re-checked at run time

| Fact | Value |
| --- | --- |
| Source | `/root/src/headroom` |
| Pinned HEAD (matches wave 1) | `df11f2749862a0090db11f7fca3e7dc42a75b612` |
| Worktree | clean (`git status --porcelain` empty) |
| Tracked files | 2,641 (matches wave-1 count) |
| NUL-delimited tracked-path listing SHA-256 | `9bfb52f8e80ceb39a194b3ba52ea2d87785411c48ac60b40650522c86acc3a19` (matches wave-1 evidence) |
| Total tracked bytes | 72,947,813 (equals per-file `bytes` sum) |
| Total tracked newlines | 1,020,215 (equals per-file `loc` sum) |

The evaluator refuses rather than guessing: a HEAD that differs from the pin, a
non-empty `git status --porcelain`, a tracked count or tracked-path listing hash
different from the wave-1 evidence, a duplicate path, a non-regular tree entry, or
an unreadable blob each raise `EligibilityError`. Blobs are read only via
`git -C /root/src/headroom cat-file blob <oid>` from the pinned commit; the worktree
is never read as content, so an uncommitted edit cannot leak into a record.

## Result

```json
"counts":                  {"eligible_internal_ingestion": 2326, "exclude": 315}
"bytes_by_classification": {"eligible_internal_ingestion": 29679489, "exclude": 43268324}
"loc_by_classification":   {"eligible_internal_ingestion": 748949,  "exclude": 271266}
```

2326 + 315 = 2641 tracked files. 29,679,489 + 43,268,324 = 72,947,813 bytes.

### Per-rule counts

| Rule | Decision | Files | What it is |
| --- | --- | --- | --- |
| `R1_SCOPE` | eligible | 2,324 | wave-1 R1 include scopes plus the named root project/legal files |
| `R2_DASHBOARD_ASSET` | eligible | 2 | `headroom/dashboard/static/{tailwind,alpine}.min.js` (MIT in `NOTICE`) |
| `X1_DATASET` | exclude | 1 | `headroom/evals/datasets.py` (CC-BY-NC-SA-4.0) |
| `X2_LOCK_OR_SBOM` | exclude | 17 | `sbom/**` (9) + `Cargo.lock`, `uv.lock`, `docs/bun.lock`, 5 × `package-lock.json` |
| `X3_GENERATED` | exclude | 4 | `CHANGELOG.md`, `.changelog.md`, `benchmarks/results/index_proof_table.txt`, `headroom/providers/opencode/_dist/index.js` |
| `X4_VENDOR_THIRD_PARTY` | exclude | 1 | `crates/headroom-proxy/data/model_prices_and_context_window.json` (vendored LiteLLM snapshot) |
| `X5_RESTRICTIVE` | exclude | 0 | declared and evaluated; no tracked path in an additional restrictive scope |
| `X_TEXT` | exclude | 12 | NUL-containing / non-UTF-8 files (12 PNG/GIF) |
| `X_EMPTY` | exclude | 15 | zero-byte files (`__init__.py`, `py.typed`, `.gitkeep`) |
| `D_DEFAULT` | exclude | 265 | outside every enumerated wave-1 include scope |

Eligible files by scope: `tests` 1,256 · `headroom` 576 · `crates` 231 · `docs` 98 ·
`benchmarks` 39 · `scripts` 39 · `wiki` 39 · `e2e` 18 · root files 12 ·
`plugins/headroom-oauth2` 10 · `deploy` 8.

### Default-excluded set (review material, not a decision)

265 files / 1,522,050 bytes stay excluded because wave-1 R1 did not enumerate their
scope. They are listed per file with full metadata, so widening R1 is a reviewed
rule change with exact blast radius instead of a re-derivation:

| Scope | Files | Bytes |
| --- | --- | --- |
| `plugins/` (openclaw, opencode, headroom-snip, headroom-agent-hooks) | 65 | 349,243 |
| `sdk/` (TypeScript SDK) | 62 | 346,609 |
| `.github/` | 49 | 234,372 |
| `examples/` | 31 | 286,166 |
| `REALIGNMENT/` | 14 | 197,173 |
| `docker/` | 5 | 12,000 |
| `sql/` | 5 | 15,325 |
| `.devcontainer/` | 5 | 9,151 |
| `.serena/` | 2 | 9,653 |
| `.cargo/`, `.claude-plugin/`, `.codegraph/` | 3 | 2,746 |
| root-level files (`.actrc`, `.env*.example`, `llms.txt`, `server.json`, …) | 24 | 59,612 |

## Commands and exit codes

Run from `/root/know-your-context` with `.venv/bin/python`.

| # | Command | Exit | Meaning |
| --- | --- | --- | --- |
| 1 | `.venv/bin/python -m pytest tests/competitive/test_headroom_eligibility.py -q` (RED, before the module existed) | 1 | 15 failed, all `ModuleNotFoundError: No module named 'bench.competitive.corpus.headroom_eligibility'` — the intended RED reason |
| 2 | `.venv/bin/python -m pytest tests/competitive/test_headroom_eligibility.py -q` (GREEN) | 0 | 15 passed |
| 3 | `.venv/bin/python -m pytest tests/competitive/test_nested_plan.py tests/competitive/test_headroom_eligibility.py -q` | 0 | 38 passed (planner contract unchanged and still green) |
| 4 | `.venv/bin/ruff check bench/competitive/corpus/headroom_eligibility.py tests/competitive/test_headroom_eligibility.py` | 0 | All checks passed |
| 5 | `.venv/bin/python -m bench.competitive.corpus.headroom_eligibility --json .superpowers/finish-loop/wave2/headroom-files.json` | 0 | wrote the artifact; printed the counts above |
| 6 | re-run to a scratch path, then `sha256sum` both files | 0 | identical SHA-256 `d3bf3dc…27e01` — byte-stable across runs |
| 7 | `.venv/bin/python -m pytest tests/competitive -q` | 0 | 328 passed in 246.28s — no regression anywhere in the competitive suite |

Independent arithmetic re-derivation outside the evaluator (raw `git cat-file` over
all 2,641 blobs): tracked bytes 72,947,813 and newlines 1,020,215 exactly equal the
artifact sums; 2,641 unique paths; all 2,326 eligible records satisfy the
`nested_plan` contract (`bytes > 0`, `0 <= loc <= bytes`, lowercase 64-hex sha256),
and all 2,326 content hashes are distinct.

## Test coverage

`tests/competitive/test_headroom_eligibility.py` builds throwaway local git
repositories and asserts: default-exclude for unreviewed scopes; exclusion over
include precedence (`headroom/evals/datasets.py` under an included scope, lock
records under included `docs/`, `benchmarks/results/` under included `benchmarks/`);
vendor matching on whole path components (`crates/.../bedrock/vendor.rs` stays
eligible); the named root/legal files and the R2 dashboard exception; `loc` equals
`data.count(b"\n")` with a CR-only file where `splitlines()` would disagree;
NUL/binary and non-UTF-8 rejection; zero-byte exclusion; refusal on HEAD mismatch,
dirty worktree, missing source, wrong tracked count and wrong listing hash;
determinism and ordering under reversed insertion order with no invented files;
planner-contract compatibility; CLI success and CLI error exit 2; and the real
pinned source (2,641 files, matching wave-1 count and listing hash).

## Limitations

1. **Metadata only.** No record here is a verification that the bytes currently on
   disk match `sha256`/`bytes`/`loc`. That independent check is a separate owner.
2. **Not legal advice and not approval.** These are path-scoped internal-ingestion
   classifications under the existing user authorization in
   `docs/plans/FINISH-COORDINATOR.md`; no signature is claimed and no redistribution
   right is granted. Corpus contents must not be redistributed without satisfying
   the actual licenses.
3. **Whole-file granularity.** wave-1 X3 names "release-generated changelog
   sections"; since the corpus ingests whole files, the containing files
   (`CHANGELOG.md`, `.changelog.md`) are excluded rather than partially admitted.
4. **`loc` on non-text files** is a raw byte-stream newline count, per the corpus
   allocator convention, not a text line count. All 12 non-text files are excluded,
   so the figure is never used as an eligible text size.
5. **Nothing was admitted or materialized** (`admitted: false`,
   `materialized: false` in the artifact). No benchmark was run and no competitive
   claim follows from these numbers.
6. **The eligible byte total is not a corpus size.** Aliases by content hash are
   de-duplicated by the planner, not here; the evaluator deliberately reports
   per-file truth and leaves de-duplication/admission to the existing components.
7. Aggregating 2,326 eligible records is a metadata total, not evidence that a
   future materialized L1 level can satisfy a specific requirement — that is
   `plan_nested`'s job and it reports deficits explicitly.

## Rule matches resolved during implementation, and why

1. **Vendor matching is per path component.** A substring test would have excluded
   `crates/headroom-proxy/src/bedrock/vendor.rs`, a repository-authored Bedrock
   vendor-resolution module. Only `vendor/`, `vendored/`, `node_modules/`,
   `third_party/`, `third-party/` as whole components count, so wave-1 X4 applies
   where it was meant and R2 stays the single asset exception.
2. **Lock records beyond the three named names.** X2 names `Cargo.lock`, `uv.lock`
   and `docs/bun.lock` but reasons about dependency resolution output generally, so
   the same class at any depth is matched: 5 tracked `package-lock.json` (docs, e2e,
   plugins ×2, sdk) were added to the 12 named/metadata paths. `bun.lockb`,
   `yarn.lock`, `pnpm-lock.yaml` and `poetry.lock` are handled by the same test even
   though none is tracked today.
3. **Vendored LiteLLM pricing snapshot (X4).** `scripts/refresh_model_limits.sh`
   documents that `crates/headroom-proxy/data/model_prices_and_context_window.json`
   is downloaded from BerriAI/litellm and committed as a vendored snapshot, and the
   file itself marks entries `proprietary`. It sits under an included scope
   (`crates/`), so it is excluded explicitly by X4 rather than inheriting the
   repository license.
4. **Generated dist bundle (X3).** `headroom/providers/opencode/_dist/index.js`
   contains inlined `node_modules/zod/...` sources — third-party bundled build
   output under an included scope — so X3 excludes it. It is a path-based rule
   match, not a scan of incidental text.
5. **Content safety overrides run after licensing exclusions, before includes.**
   A file excluded by a license rule keeps that rule attribution; otherwise a
   zero-byte or non-text file is excluded even inside an included scope. This is
   why `headroom/py.typed` (0 bytes, `headroom/`) is `X_EMPTY` and not `R1_SCOPE`,
   and why the 12 tracked PNG/GIF files are `X_TEXT` rather than `R1_SCOPE` — the
   planner requires `bytes > 0` and text-only inputs, so calling them eligible
   would break the existing contract.
6. **X5 had no remaining match.** No tracked path is in an additional restrictive
   scope once X1/X2/X4 are applied: the only CC-BY-NC and NOASSERTION/proprietary
   hits are `headroom/evals/datasets.py`, the SBOM files, the vendored LiteLLM data
   and prose mentions inside repository-authored source/docs (a mention is not a
   license scope). The rule stays declared with an explicit path set so a future
   tree that does match is excluded instead of silently folded into an include.
7. **`LICENSE` and `NOTICE` are eligible.** R1 requires retaining them, and wave-1
   used them as license evidence; they are repository-authored legal files, not
   third-party content.
