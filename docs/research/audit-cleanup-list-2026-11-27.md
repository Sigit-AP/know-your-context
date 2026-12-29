# Cleanup disposition list — leftovers in the working tree

**Date:** 2026-11-28 (UTC) · **HEAD:** `4064f32` · **Scope:** inventory + proposed
disposition only. **Nothing in this document was deleted.** Deletion requires an
explicit instruction, per `AGENTS.md` invariant #6.

Every count below came from a command run against this tree on the date above.
Companion to `docs/research/audit-code-health-2026-11-27.md` §4.

## Effect of the new `.gitignore` block (P0-3 closed)

The ignore rules land first, so the items below are already unstageable before
anyone decides whether to keep them. Measured before and after:

```
$ git add -An . | wc -l           # 68350  -> 298
$ git add -An . 2>&1 | grep -c "embedded git repository"   # 9 -> 0
$ git status --porcelain | wc -l  # 209 -> 204
$ git status --porcelain --untracked-files=no | wc -l      # 54 -> 54 (unchanged)
```

Tracked-file state is byte-identical: the same 54 modifications, nothing staged,
nothing removed from the index. The 298 remaining stageable paths are the real
session work (docs, tests, src, tools, AGENTS.md) — that is what a correct
`git add` should offer.

| pattern | ignore line | proves |
|---|---|---|
| `.cache/` | `.gitignore:23` | `git check-ignore -v .cache/competitive-acquisition/benchmarks/L1/run4/stores/kyc/rep1/input` → matched by `.cache/` |
| `/scratch/*` (minus two allowlisted dirs) | `.gitignore:28` | `git check-ignore -v scratch/w-a/report.md` → matched |
| scratch stores | `.gitignore:31` | `git check-ignore -v scratch/w-c/cold.sqlite3` → matched |
| `*.bak`, `*.orig`, `*.rej`, `*~` | `.gitignore:35-38` | `git check-ignore -v docs/report.bak` → matched |
| `__pycache__/`, `.pytest_cache/` | `.gitignore:2,4` (pre-existing) | matched at any depth |

`.cache/` is **ignored, not deleted**: all 11 test modules that read it at
runtime still find their files. Ignoring changes what git will stage; it does
not touch the filesystem.

## Inventory and disposition

Dispositions: **keep** = stays on disk, gets committed (it is real work);
**ignore** = stays on disk, must never be committed (now enforced);
**delete after review** = removable once a human confirms nothing cites it.

### 1. `.cache/`

| path | count | size | git | disposition |
|---|---|---|---|---|
| `.cache/competitive-acquisition/` | 67 494 git paths / 122 213 files on disk, 9 nested `.git` repos | 5.3 GB | untracked → **ignored** | **ignore.** Downloaded competitor corpora. 11 test modules read it, so deletion breaks the suite; committing is unacceptable (5.3 GB + 9 gitlinks). Long-term fix is `docs/audit-code-health-2026-11-27.md` §4.1: track a small `admitted/` corpus, add `skipif` for the 4.1 GB `benchmarks/` tree. |

### 2. `scratch/`

| path | files | size | git | disposition |
|---|---|---|---|---|
| `scratch/w-a/` | 108 | 9.4 MB | untracked → **ignored** | **ignore now.** Holds `report.md`, cited as the source of measured numbers by `store.py:474,493` and 3 test docstrings. Do not delete until those citations are either inlined into the docstrings or copied to `docs/research/`. |
| `scratch/w-c/` | 492 | 26 MB | untracked → **ignored** | **ignore.** Largest scratch blob; profiling stores only. |
| `scratch/w-a-fix/` | 30 | 15 MB | untracked → **ignored** | **ignore.** `phase_timings.json`, `profile_summary.json` are cited by `test_store_v7.py:4`, `test_store_v8.py:4`, `test_ingest_retry_sweep.py:3,9` — same rule as `w-a/`. |
| `scratch/holdout/` | 5 | 36 KB | untracked → **ignored** | **ignore.** Small; candidate to delete after review. |
| `scratch/sub192-ab/` | 1 | 8 KB | **partly tracked** (`ab_ingest_dump.py`) | **keep.** Tracked harness script stays visible via the `!/scratch/sub192-ab/` allowlist. |
| `scratch/sub185/` | 3 | 24 KB | **tracked** | **keep.** Three tracked profiling scripts, allowlisted. |
| `scratch/sub211/` | 0 | 4 KB | untracked → **ignored** | **delete after review.** Empty directory. |
| `scratch/prove_webview_v8_routes.py` | 1 | 1.8 KB | untracked → **ignored** | **delete after review.** One-off probe at the `scratch/` root, not under a wave dir; nothing imports it. |
| `scratch/**/*.sqlite3` | 22 stores | — | untracked → **ignored** | **ignore.** Never commit a store; `git check-ignore` proves the rule covers them. |

`scratch/` total: 640 files, 50 MB, 22 SQLite stores, 253 `.md` files.

**Why the allowlist instead of a blanket `scratch/`:** four files under
`scratch/sub185/` and `scratch/sub192-ab/` are **already tracked**. A bare
`scratch/` line would leave tracked files in an ignored directory — `git`
keeps tracking them, but they vanish from `git status` and from path-completion,
so real edits would go unnoticed. The `/scratch/*` + `!` allowlist keeps exactly
those four visible and ignores the 636 other files.

### 3. Backup, patch and editor debris

| pattern | found | disposition |
|---|---|---|
| `*.bak`, `*.orig`, `*.rej`, `*.tmp`, `*~` | **0** (only `src/know_your_context/backup.py`, a real module) | **ignore** defensively — the rules are now in `.gitignore` so the first one that appears cannot be staged |
| `*backup*` | 0 source files (one `.pyc` under `__pycache__/`, already ignored) | nothing to do |
| `.DS_Store`, `*.swp`, `*.swo`, `Thumbs.db`, `.idea/`, `.vscode/` | **0** | nothing to do; add patterns only if they appear |
| `*copy*`, `*Copy*` | 0 | nothing to do |

### 4. Duplicate reports

`md5sum` over all `docs/**/*.md` → **0 hash collisions**. No byte-identical
duplicates exist. What does exist is a **series**, not duplicates:

| item | count | disposition |
|---|---|---|
| `docs/research/next-recovery-wave-{2..7}.md` + `next-recovery-wave-plan.md` | 7, 15.5–8.1 KB, sequential | **keep.** Each supersedes the previous; they are the audit trail of the recovery plan, not copies. |
| `docs/research/l1-run{2..11}-report.md` | 10 | **keep.** One per benchmark run; the run index is the evidence chain. |
| `docs/research/*audit*.md` | 10 | **keep.** 4 are dated 2026-11-27 audits of *different* surfaces (code health, numeric claims, hallucinations, corpus admission). No overlap. |
| `docs/research/` untracked | 111 of 145 | **keep** — this is session work and must be committed, not cleaned. |
| `docs/plans/` | 12 files, 0 tracked | **keep** — must be committed; the plans behind the Finish #1/#2 waves. |

**Correction to the audit's framing:** the audit hinted at "duplicate reports"
as a hygiene item. Measurement says there are none — 0 md5 collisions across
343 `.md` files. The volume (`docs/research/` 145 files) is real; duplication is
not.

### 5. Tracked artifacts that should not be tracked

| path | size | disposition |
|---|---|---|
| `know-your-context.sqlite3.codeintel-cache.lock` | 0 B | **delete after review** (from git, not disk). A lock file in history is a committed artifact. Needs a deliberate `git rm --cached` — out of scope for this task, which is prohibited from commits. |
| `know-your-context.sqlite3` | 1.9 MB | **keep for now.** Tracked at v6 while the build is v9; first open rewrites it in place (§6.4 of the audit). Separately a P0. |
| `.coverage` | 52 KB | **delete after review** (from git). A coverage data file, regenerated every run; currently tracked and clean. |

Both removals are `git rm --cached`, i.e. **index changes**, so they are
deliberately left undone here.

### 6. Other debris

| path | count | disposition |
|---|---|---|
| `.hypothesis/` | 884 files | **ignore.** Self-ignoring: its own `.hypothesis/.gitignore` contains `*` (`git check-ignore -v .hypothesis/` → matched). Nothing from it is stageable. |
| `dist/` | 3 files, incl. `know_your_soul-0.1.0-*.whl` / `.tar.gz` | **ignore.** Self-ignoring via `dist/.gitignore` (`*`); `git add -An` lists nothing from it. The wheel is a stale pre-rebrand artifact (old package name) — **delete after review**. |
| `downloads/` | 0 files | nothing to do |
| `tools/__pycache__/` | — | ignored at any depth (`.gitignore:2`) |

## Summary counts

| class | items | disposition |
|---|---|---|
| ignore (must never be staged) | `.cache/` 5.3 GB, `scratch/` 636 files, `*.sqlite3` stores, debris patterns, `dist/` | enforced by `.gitignore` |
| keep (real work, commit it) | 298 stageable paths: 111 `docs/research`, 12 `docs/plans`, 11 `docs/frameworks`, 52 `tests/competitive`, 36 `bench/competitive`, `AGENTS.md`, `tools/` | none — ready for a commit someone else authorises |
| delete after review | 2 tracked files (`.coverage`, `*.lock`), `scratch/sub211/` (empty), `scratch/prove_webview_v8_routes.py` | needs explicit instruction |
| duplicates found | **0** | — |
