# Four-source internal-ingestion eligibility review (wave 5)

**Status: internal ingestion eligibility, not legal approval.** These are path-scoped
internal-use classifications under the existing user authorization. Nothing here is a
redistribution permission, a legal opinion, an admission, or a benchmark run. No file was
copied, moved, ingested or executed; only committed blobs of the pinned commits were read
(`git cat-file --batch`), never the worktree, and `/root/src/**` was not modified.

| source | HEAD | tracked | eligible | excluded | eligible bytes | eligible loc |
|---|---|---:|---:|---:|---:|---:|
| pm-skills | `07b34f6` | 161 | 155 | 6 | 625,550 | 13,837 |
| rtk | `f16beca` | 798 | 672 | 126 | 7,750,027 | 212,394 |
| skills | `49dd158` | 190 | 167 | 23 | 620,763 | 8,133 |
| superpowers | `bb92a77` | 238 | 231 | 7 | 1,941,162 | 47,750 |
| **total** | | **1,387** | **1,225** | **162** | **10,937,502** | **282,114** |

Every tracked path appears in its source's `files` array, eligible or excluded — 1,387 rows for
1,387 tracked paths, no drops. `loc` is `blob.count(b"\n")` on the committed blob (raw newline
count), so `0 <= loc <= bytes` holds for every row and no zero-byte row is ever eligible.

Machine-readable artifacts: `pm-skills-eligibility.json`, `rtk-eligibility.json`,
`skills-eligibility.json`, `superpowers-eligibility.json` (same directory), emitted by
`bench/competitive/corpus/four_source_eligibility.py` and validated by
`tests/competitive/test_four_source_eligibility.py` (74 tests).

## Integrity pins

Each spec carries the commit, tracked-file count and `git-blob-path-sha256-v1` tree hash from
`bench/competitive/corpus/canonical-inventory.json`; all four recomputed and matched before any
record was produced. An independent recomputation from the inventory side also matched all four
(and headroom):

- pm-skills `37fbe6a5…247f`, 161 files, 6,298,622 B
- rtk `e9bc5cf7…a084`, 798 files, 9,337,838 B
- skills `459b8bc8…af11`, 190 files, 735,198 B
- superpowers `51ba2f36…e6b8`, 238 files, 2,068,598 B

The engine refuses on a HEAD mismatch, a dirty worktree, a tracked-count drift, a tree-hash
drift, a missing repository, a duplicate tracked path, an unsupported object mode, a duplicate
path after record construction, a `loc`/`bytes` violation, or a missing licence-evidence blob.

Per-source NUL-delimited tracked-path listing digests (the wave-1 convention, recomputed):

- pm-skills `661884c69ad7452b7a2734869e552a9b80a08b3d46234f0e4031dc52771a41b7`
- rtk `d54da4c9fa2d700c688228cb8c82858434476fecf7a477b665511e5b56ba924a`
- skills `f53b9715dc5438892f275d1d8e8f7523b4c57c93a3e08f6d03d5e2b5ec661edf`
- superpowers `1828f63115fe0bb2fe5844386fddb40245e010b37f1c931e971fd9485e2665e3`

## Licence evidence actually read

| source | path | sha256 (first 12) | licence |
|---|---|---|---|
| pm-skills | `LICENSE` | `a2c922f9b81b` | MIT, Copyright (c) 2026 Pawel Huryn |
| rtk | `LICENSE` | `33f694a31d9f` | Apache-2.0 |
| rtk | `engine/LICENSE` | `4e3d24d5ae06` | **BUSL-1.1**, Licensed Work `rtk-engine`, Change Date 2030-09-09 |
| rtk | `proxy/LICENSE` | `b77ec08c3c0d` | **BUSL-1.1**, Licensed Work `rtk-proxy`, Change Date 2030-09-09 |
| rtk | `plugin/Cargo.toml` | `e7360de45367` | `license = "BUSL-1.1"` (no nested LICENSE file) |
| rtk | `Formula/rtk.rb` | `8bc1149976ba` | `license all_of: ["Apache-2.0", "BUSL-1.1"]` |
| rtk | `DISCLAIMER.md` | `7271c84154b3` | restates the Apache-2.0 / BUSL-1.1 split |
| skills | `LICENSE` | `0e7ac423bf2c` | MIT, Copyright (c) 2026 Matt Pocock |
| skills | `package.json` | `95475078ea00` | `"license": "MIT"` |
| superpowers | `LICENSE` | `a37e0e969714` | MIT, Copyright (c) 2025 Jesse Vincent |
| superpowers | `package.json` | `cac93fa9fd47` | `"license": "MIT"` |

The full sha256 of each is in the artifact's `license_evidence` array.

## rtk: what the BSL actually allows, and why it is a separate class

Root `LICENSE` is Apache-2.0 and covers the `rtk` CLI and `rtk-text` crates. `engine/**` (67
files, 592,364 B) and `proxy/**` (49 files, 747,689 B) are Business Source License 1.1, and
`plugin/**` (3 files) declares `license = "BUSL-1.1"` in its own `Cargo.toml` with no nested
LICENSE file — found by reading every manifest, not by path convention. Together that is 119
files / 1,347,530 B / 38,261 loc, **14.4% of rtk's tracked bytes**.

Quoted from `engine/LICENSE`:

> The Licensor hereby grants you the right to copy, modify, create derivative works,
> redistribute, and make non-production use of the Licensed Work. The Licensor may make an
> Additional Use Grant, above, permitting limited production use.

and its Additional Use Grant:

> You may use the Licensed Work in production, without charge, including as a component of the
> `rtk` command-line binary and the `rtk-proxy` daemon distributed by RTK AI Labs. This grant
> does not permit offering the Licensed Work, or a derivative of it, to third parties as a paid
> or hosted product or service; for that, contact contact@rtk-ai.app.

So the class **allows** copying, modification, derivative works, redistribution and
non-production use, plus production use only inside RTK's own binaries; it **does not allow**
offering the work or a derivative to third parties as a paid or hosted product or service, and
converts to Apache-2.0 on 2030-09-09. It is source-available, not OSI-open-source.

**Decision (flagged as the one judgement call most open to challenge):** the two subtrees and
the plugin crate are `exclude` under rules `X_BSL_ENGINE`, `X_BSL_PROXY`, `X_BSL_PLUGIN`, with
their licence text and quoted grant carried in the artifact's `license_classes`. They are *not*
folded into the Apache-2.0 include. Rationale: an internal benchmark corpus would plausibly be
"non-production use", but the corpus class is one homogeneous bucket that the planner treats as
interchangeably usable, and mixing BSL bytes in would misstate what the grant covers for any
later use. If the parent prefers to carry them, the honest form is a *third* status
(`eligible_internal_nonproduction_only`) threaded through the planner — that is a contract
change, not an eligibility tweak, and it was not made here. This is the single place where the
review deliberately leaves capacity on the table (1.35 MB, 38k loc).

Other rtk scopes ruled explicitly:

- `src/**` (252 files, 5,782,916 B — the largest scope) has **no vendored third-party tree**: a
  full scan for SPDX identifiers, copyright headers, "vendored / ported from / adapted from"
  markers returned only the engine/proxy licence texts, one filter fixture quoting Microsoft's
  build banner, and generated-output strings inside repository-authored code. It is eligible.
- `.claude/**` (44 files), `hooks/**` (28), `openclaw/**` (4), `examples/**` (8), `scripts/**`
  (20), `docs/**` (34), `tests/**` (246, of which 206 are captured-output fixtures — command logs
  from git/mvn/dotnet/phpstan/glab, treated as repository test data, not licensed source and not
  source code), `Formula/`, `.cargo/`, `.rtk/`, `.github/` — all eligible.
- `Cargo.lock` → `X_LOCKFILE`; `CHANGELOG.md` + `.release-please-manifest.json` →
  `X_CHANGELOG_GENERATED` (the repo's own `.claude/agents/rust-rtk.md` says "auto-generated by
  release-please — do not edit manually"); `hooks/hermes/tests/__init__.py` (0 B) → `X_EMPTY`;
  `tests/fixtures/git/latin1_blob.pck`, `tests/fixtures/mvn_*_raw.txt.gz` (gzip), and one more
  non-UTF-8 fixture → `X_TEXT`.
- 16 content-identical pairs remain (15 are the `engine/tests/fixtures/posthook/` ↔
  `tests/fixtures/posthook/` duplicates, 1 a pair of identical Java stubs). Both files are
  recorded; the planner's cross-source dedupe costs one file at L4, which is reported, not hidden.

## pm-skills

- `.docs/**` → `X_DOCS_ARTWORK`: 5 files, **5,659,530 of 6,298,622 bytes (89.9%)** — one
  install GIF (4,958,538 B) plus four PNG/WebP screenshots; all five carry NUL bytes and none is
  UTF-8-decodable, i.e. no reviewable text was thrown away. Ruled out explicitly rather than
  carried in by a broad include. This is the single largest exclusion in the review and the main
  reason pm-skills contributes only 625 KB.
- `pm-ai-shipping/commands/security-audit-static.md` → `X_THIRD_PARTY_DERIVATIVE`: the file
  states its method is "adapted from the public, Apache-2.0 `security-guidance` plugin in
  Anthropic's `claude-plugins-official` repository". Apache-2.0, but a *different* licence with
  its own NOTICE obligations, so it is carved out of the MIT class instead of absorbed.
- Eligible: the nine `pm-*/` plugin trees (skills, commands, references, both editor manifests),
  `tests/**`, `.github/**`, `.claude-plugin/`, `.cursor-plugin/`, `validate_plugins.py` and the
  named root files. `CHANGELOG.md` is **included**: `.github/workflows/tag-on-merge.yml` only
  *reads* it to cut tags, so it is hand-authored, not generated.

## skills

- `.changeset/**` → `X_CHANGESET` (18 files): release-note fragments consumed and deleted by
  `changeset version`, plus their config — release bookkeeping, not source (as instructed).
- `CHANGELOG.md` → `X_CHANGELOG_GENERATED`: `.github/workflows/release.yml` runs
  `npm run version` = `changeset version`, which rewrites it from those fragments.
- `skills/engineering/pr/SKILL.md` + `skills/engineering/pr/CREDITS.md` →
  `X_THIRD_PARTY_DERIVATIVE`: `CREDITS.md` says the Summary section comes from Dex Horthy's
  `show-me` skill, "reproduced almost word for word", and `SKILL.md` frontmatter carries the
  same credit. **The upstream skill's licence is not established in this tree** — flagged as an
  open item; it is excluded rather than inheriting the repo MIT. The sibling
  `docs/engineering/pr.md` prose is the repo's own writing and stays eligible.
- `package-lock.json` → `X_LOCKFILE`; `AGENTS.md` is a tracked **symlink** (mode `120000`,
  blob = `CLAUDE.md`) → `X_NONREGULAR`.
- Eligible: every `skills/**` skill (SKILL.md, references, `agents/openai.yaml`, scripts,
  templates), `docs/**`, `.agents/` ADRs, `.out-of-scope/` proposals, `scripts/`, `.github/`,
  plugin manifests and root files.

## superpowers

- `skills/writing-skills/anthropic-best-practices.md` → `X_VENDORED_ADAPTATION`: `RELEASE-NOTES.md`
  calls it the "Official Anthropic skill authoring guide" and
  `docs/superpowers/specs/2026-05-05-platform-neutral-prose-design.md` calls it "a vendored
  adaptation of an external doc". No tracked grant for that upstream text.
- `CODE_OF_CONDUCT.md` → `X_SHARE_ALIKE`: adapted from Contributor Covenant v3.0, **CC BY-SA
  4.0** — a share-alike class, excluded so the MIT bucket stays homogeneous.
- `assets/**` → `X_ARTWORK` (2 PNG logos + 1 SVG mark, 66,654 B).
- `tests/brainstorm-server/package-lock.json` → `X_LOCKFILE`;
  `tests/hermes/__init__.py` (0 B) → `X_EMPTY`.
- Eligible: `skills/**` (74), `tests/**` (the JS/shell/Python suites, fixture prompts),
  `docs/**` including the dated plans/specs and the eval-results writeups, `hooks/`, `scripts/`,
  every per-harness plugin manifest (`.hermes-plugin/`, `.opencode/`, `.pi/`, `.kimi-plugin/`,
  `.devin-plugin/`, `.antigravity-plugin/`, `.muse-plugin/`, `.codex-plugin/`, `.cursor-plugin/`,
  `.claude-plugin/`), and `RELEASE-NOTES.md`. `RELEASE-NOTES.md` is **included**: no workflow
  regenerates it and the repo's own plan says "Annotate, don't rewrite (dated artifact)".

## What this buys at the contract levels

Pool rebuilt from the existing wave-2/3 headroom+codegraph+graphify metadata plus these four
artifacts, and run through the unmodified `fair_share_plan.plan_fair_share`:

| level | before (3 sources) | after (+4 sources) | requirement |
|---|---|---|---|
| pool | 4,633 unique / 63,892,157 B | **5,857 unique / 74,827,897 B** | — |
| L1 | PLANNED | PLANNED 100 files, 7 sources | 100 / 5,843 loc / 400,000 B |
| L2 | PLANNED | PLANNED 1,000 files, 7 sources | 1,000 / 58,295 / 4,000,000 |
| L3 | INSUFFICIENT_CAPACITY (4,633 of 5,000) | **PLANNED 5,000 files**, 64,635,428 B | 5,000 / 294,082 / 20,000,000 |
| L4 | INSUFFICIENT_CAPACITY | INSUFFICIENT_CAPACITY 5,857 of 5,137 files; short **329,309 loc** and **1,972,103 B** | 5,137 / 2,117,598 / 76,800,000 |
| L5 | blocked | short 4,417 files / 78.8 MB | 10,274 / 153,600,000 |
| L6 | blocked | short 14,691 files / 232.4 MB | 20,548 / 307,200,000 |

So this review clears **L3** (the file-count blocker) and no longer. L4 is now short only on
**loc and bytes**, not file count — 720 files of slack, but 1.97 MB and 329k loc missing. L5/L6
remain unreachable by roughly 2× and 4.2×. Reaching L4 honestly needs either a reviewed widening
of headroom's default-excluded scopes (265 files / 1,522,050 B, per STATE.md alternative B),
carrying the rtk BSL subtrees under an explicit narrower status (+1.35 MB / 38k loc), or a
contract revision — none of which this review did.

## Flagged: not decided here / open

1. **rtk BSL subtrees** — excluded, but a defensible alternative is a separate
   `eligible_internal_nonproduction_only` status requiring a planner change. Needs a contract
   owner decision; the quoted grant is in the artifact so that decision needs no re-reading.
2. **`skills/engineering/pr/SKILL.md` + `CREDITS.md`** — upstream `show-me` licence unknown.
   If it is MIT/Apache-2.0 with attribution, these two files (~4.8 KB) become eligible.
3. **pm-skills `.docs/` (5.66 MB, 89.9% of the repo)** — excluded as unreviewed binary artwork.
   This is the largest single block of capacity left behind in the whole review; if a reviewer
   confirms the images are the author's own screenshots, that is a 5.6 MB gain but only 5 files.
4. **superpowers `anthropic-best-practices.md`** — no upstream licence text tracked; excluded.
   Recovering it needs the upstream doc's licence, not a judgement call.
5. **16 content-identical file pairs in rtk** (mostly engine↔tests fixture duplication) are
   recorded whole; dedupe happens downstream in the planner and costs exactly 1 file at L4.
6. **Whole-file granularity**: three files are partly generated or partly third-party
   (`skills/engineering/pr/SKILL.md`, pm-skills' `security-audit-static.md`, superpowers'
   best-practices doc). Path rules exclude the whole file because the corpus ingests whole files;
   partial inclusion would need a section-level ingest that does not exist.
7. **No byte-level verification of disk content** is claimed: this artifact maps pinned blobs to
   metadata. Independent verification of the `sha256`/`bytes`/`loc` claims against a materialized
   tree remains a separate gate (`verify_acquisition.py` / `eligibility_loc.py`).

## Method

`bench/competitive/corpus/four_source_eligibility.py` is one generic engine with a per-source
`SourceSpec` (pin, rule set, licence evidence). Rules are ordered, first match wins, excludes
before includes; three shared safety overrides (`X_NONREGULAR`, `X_EMPTY`, `X_TEXT`) run after
path exclusions and before any include, so an empty, binary or symlink object can never be
eligible whatever its scope. Unmatched paths fall to `D_DEFAULT` (`exclude`) — never admitted by
omission. Re-run with:

```
.venv/bin/python -m bench.competitive.corpus.four_source_eligibility --out-dir .superpowers/finish-loop/wave5
```

`loc_convention` and `limitations` are embedded in every artifact. Tests:
`pytest tests/competitive/test_four_source_eligibility.py -q` → **74 passed**; `ruff check` on
both new files → **exit 0**. RED was demonstrated by removing the module and re-running the same
test file (**74 failed**), then restoring it (**74 passed**). One test re-evaluates each committed
artifact against the pinned tree, so a stale `*-eligibility.json` fails the suite instead of
silently feeding the planner. Wider regression: `pytest tests/competitive -q` → **495 passed**
(exit 0), so nothing in the existing competitive contract moved.
