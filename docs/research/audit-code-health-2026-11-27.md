# Code and repository health audit — the uncommitted session tree

**Date:** 2026-11-28 (UTC) · **Auditor:** independent sub-agent (read/run only)
**HEAD:** `4064f32` — *docs: canonical single-window 12-cell matrix and fail-closed finish evidence* (2026-11-20 08:09 UTC)
**Branch:** `main` · **Scope:** the working tree as it stands. Nothing was committed, fixed, deleted, or reformatted. The only file written by this audit is this one.

**Method.** Every number below came from a command run against this tree, not from prose. Full-suite run: `.venv/bin/pytest -q tests/ -p no:cacheprovider` → `5 failed, 17412 passed, 1 skipped, 5 warnings in 2644.93s (0:44:04)`. Lint: `.venv/bin/ruff check src tests tools bench/competitive` (534 files). Types: `.venv/bin/pyright src`. Schema claims were re-derived by migrating and rolling back a *copy* of the tracked store, never the store itself.

---

## Verdict

The tree is **green on lint, red on types, 5 red on tests, and it is the only copy of roughly six weeks of work.** No commit has landed since 2026-11-20. `git reflog` shows five consecutive `reset: moving to HEAD` entries, so the work has already survived at least five discard attempts and one more `git reset --hard` ends it.

| gate | result | delta vs HEAD | verdict |
|---|---|---|---|
| `ruff check src tests tools bench/competitive` | **All checks passed** (534 files) | green | PASS |
| `pyright src` | **16 diagnostics / 8 distinct sites** | HEAD: 0 at these sites (all are added lines) | **FAIL** |
| `pytest -q tests/` | **17 412 passed / 5 failed / 1 skipped** | +172 passed, +2 failed vs the recorded 17 240/3/1 | FAIL (3 pre-existing, 1 flake, 1 new) |
| schema ↔ migrations | parity + round-trip lossless on real data | n/a | PASS |
| `tools/framework_gate.py` over `docs/frameworks/records/` | 2 OK / 2 FAIL (both by design, neither declared) | new tool | **PARTIAL** |
| `tools/professional_vote.py` | reproduces **92.35 → SELECTED A** | new tool | PASS (but the figure is recorded nowhere) |

---

## 1. Git inventory

### 1.1 Shape of the tree

```
$ git status --porcelain=v1 | awk '{print $1}' | sort | uniq -c
    154 ??          # 152 at first count, 154 at last — sibling agents were writing docs/ throughout
     54 M
```

- **209 status entries at final count. 68 293 untracked files. 0 staged. 0 deleted. 0 stashes.** The count is live: the tree is being written to while it is audited (152 → 155 untracked paths, 206 → 209 entries, between the first and last reading).
- Tracked files: **2 041**. Tracked `*.py` lines: **197 794**.
- Modified: **54** — 18 under `src/`, 31 under `tests/`, 1 doc, 2 READMEs, `pyproject.toml`, `tools/power_of_ten_justifications.json`. Diff: **+2 848 / −739**.
- Untracked, **excluding** `.cache/` and `scratch/`: **242 files / 42 983 lines** (132 `.md`, 92 `.py`, 12 `.json`, 6 `.sql`).

### 1.2 Untracked, by directory

| path | files | size | tracked already? |
|---|---|---|---|
| `.cache/competitive-acquisition/` | **67 494** | **5.3 GB** | no — and **not in `.gitignore`** |
| `scratch/w-c/` | 436 | 26 MB | no |
| `docs/research/` | 110 → 111 | 1.9 MB | partially — 34 tracked, the rest new. **The directory grew from 142 to 145 files *during* this audit** (parallel agents writing) |
| `scratch/w-a/` | 101 | 9.3 MB | no |
| `tests/competitive/` | **52** | 2.3 MB | **entirely new** (0 tracked) |
| `bench/competitive/` | 36 | 1.9 MB | 8 tracked children, 36 new |
| `scratch/w-a-fix/` | 16 | 15 MB | no |
| `docs/plans/` | 12 | 236 KB | **entirely new** (0 tracked) |
| `docs/frameworks/` | 11 | 92 KB | **entirely new** (0 tracked) |
| `src/.../migrations/versions/` | 6 | 351 lines | no — `0007..0009_{up,down}.sql` |
| `scratch/holdout/` | 5 | 36 KB | no |
| `tests/` (root-level new) | 11 | — | `test_store_v7/v8/v9`, `test_framework_gate`, `test_professional_vote`, `test_v8_schema_fix`, `test_ingest_retry_sweep`, `test_ingest_refs_budget`, `test_first_query_projection_warm`, `_graph_views.py` |
| `tools/` | 2 | 599 lines | `framework_gate.py`, `professional_vote.py` |
| root | 2 | — | **`AGENTS.md`**, `CLAUDE.md` |

Directories that exist **only** in the working tree: `docs/frameworks/`, `docs/plans/`, `tests/competitive/`, all of `scratch/*`, `.cache/competitive-acquisition/`.

### 1.3 What would be lost if the working tree were discarded

This is not a list of side effects — it is the whole session, and the repo's governance layer with it.

1. **The entire v7/v8/v9 schema wave.** `HEAD`'s `store.py` is `SCHEMA_VERSION = 6`; the working tree is **9**. `git show HEAD:.../store.py | grep SCHEMA_VERSION` → `6`. Lost with the tree: `store.py` +874 lines, `ingest/pipeline.py` +430, `ops/schema_migrations.py` +101, the six `0007..0009_{up,down}.sql` artifacts (351 lines), and `tests/test_store_v7.py|v8.py|v9.py|test_v8_schema_fix.py`. The interning diet (paths/nodes/kinds/first_seen as INTEGER FKs) is unrecoverable from `HEAD`.
2. **The four-framework governance layer.** `AGENTS.md` itself is **untracked**, and it points at `docs/frameworks/*.md` (11 files, 1 073 lines, all untracked) and `tools/framework_gate.py` (untracked). A fresh clone of `HEAD` has an `AGENTS.md`-less root and no framework docs — the contract that governs every agent in the repo exists nowhere in git.
3. **134 research/plan documents** (111 `docs/research`, 12 `docs/plans`, 11 `docs/frameworks`) carrying the evidence behind the benchmark and admission claims. `docs/research/audit-numeric-2026-11-27.md` alone recomputes 220 quantitative claims from raw artifacts.
4. **52 competitive test files + 36 benchmark harness files** — the only tests and runners for the competitive track.
5. **Two working tools with tests**: `framework_gate.py` (383 lines, `test_framework_gate.py`), `professional_vote.py` (216 lines, `test_professional_vote.py`).
6. **50 MB of `scratch/` evidence** — 24 SQLite stores, `scratch/w-a/report.md`, `scratch/w-a-fix/phase_timings.json`, `profile_summary.json`. Note that `store.py:474,493` and `test_store_v7.py:4`, `test_store_v8.py:4`, `test_ingest_retry_sweep.py:3,9` cite `scratch/w-a/report.md` and `scratch/w-a-fix/*.json` **as the source of the measured numbers in docstrings and tests**. Losing `scratch/` orphans those claims.
7. **The 1.9 MB tracked store would be overwritten in place** if anything opens it with this build (see §6.4) — an unrecoverable 1.9 MB binary diff on a *tracked* file, produced as a side effect of running a query.

`git reflog` — five identical entries, no commits since the freeze:

```
4064f32 HEAD@{0}: reset: moving to HEAD
4064f32 HEAD@{1}: reset: moving to HEAD
4064f32 HEAD@{2}: reset: moving to HEAD
4064f32 HEAD@{3}: reset: moving to HEAD
4064f32 HEAD@{4}: reset: moving to HEAD
```

---

## 2. Lint and types

### 2.1 Ruff — clean

`.venv/bin/ruff check src tests tools bench/competitive --no-cache` → `All checks passed!`, exit 0, **534 files** (both tracked and the 92 new `.py`). `select = ["E","F","I","UP","B"]`, `line-length = 120`, `exclude = ["tests/fixtures"]`. No new or pre-existing findings. `.pytest_cache`, `.ruff_cache`, `.hypothesis` are all covered by `.gitignore`.

### 2.2 Pyright — 16 diagnostics, 8 sites, **all introduced by this session**

`.venv/bin/pyright src` → `16 errors, 0 warnings, 0 informations`. Each site is reported twice (8 × 2); the dedupe below is by `file:line:col`.

| file:line | diagnostic | count | new? |
|---|---|---|---|
| `src/.../ingest/pipeline.py:209:16` | `int \| None` → `ConvertibleToInt` (`int(cursor.lastrowid)`) | 2 | **new** — inside hunk `@@ -199,0 +203,123 @@` |
| `src/.../ingest/pipeline.py:218:16` | same | 2 | **new** |
| `src/.../ingest/pipeline.py:227:16` | same | 2 | **new** |
| `src/.../ingest/pipeline.py:1059:37` | `list[dict[str, Any]]` → `list[GraphNode]` at `_commit_analyzed` | 1 | **new cause** (call site unchanged; `_RunState.proposals_nodes` retyped at line 683) |
| `src/.../ingest/pipeline.py:1060:37` | same | 1 | **new cause** |
| `src/.../ingest/pipeline.py:1437:70/87` | `list[GraphNode]` → `list[dict[str, Any]]` at `_collect_proposal_nodes` | 2 | **new cause** (signature at 1335 still `list[GraphNode]`) |
| `src/.../store.py:2342:20` | `int(cursor.lastrowid)` | 2 | **new** — inside hunk `@@ -1859,0 +2336,35 @@` |
| `src/.../store.py:2350:20` | same | 2 | **new** |
| `src/.../store.py:2358:20` | same | 2 | **new** |

Two distinct defects, both real:

**(a) Half-finished `lastrowid` hardening.** `_intern_first_seen` in both files does it correctly:

```python
new_id = cursor.lastrowid
assert new_id is not None  # AUTOINCREMENT table: SQLite always assigns one
return int(new_id)
```

`_intern_path`, `_intern_node`, `_intern_kind` do not — in `store.py` (3 sites) and `pipeline.py` (3 sites). Six of the eight sites. The same fix pattern was applied in one place out of four and left in the other three, in both files.

**(b) A half-applied type change.** `_RunState.proposals_nodes` and `.proposals_edges` were changed from `list[GraphNode]`/`list[GraphEdge]` to `list[dict[str, Any]]` (line 683-686), but `_commit_analyzed` (line 1335) and `_collect_proposal_nodes` (line 1700) still declare `list[GraphNode]`. Runtime behaviour is dicts throughout, so the annotations are the lie — but `pyright src` is a gate named in `AGENTS.md` §"How to run the gates", and it is now red.

Note on attribution: a clean-HEAD pyright baseline could not be measured, because the venv's editable install still resolves `know_your_context` to `/root/know-your-context/src`, so analysing an extracted `HEAD` tree reports module-identity artefacts (`src.know_your_context…` vs `know_your_context…`). Attribution here is by hunk membership instead, which is decisive: `git show HEAD:src/.../pipeline.py | grep -c _intern_path` → `0`, and `git show HEAD:src/.../store.py | grep -c lastrowid` → `1`. None of the eight sites exists at HEAD.

---

## 3. Test suite

```
$ .venv/bin/pytest -q tests/ -p no:cacheprovider
5 failed, 17412 passed, 1 skipped, 5 warnings in 2644.93s (0:44:04)
```

**Baseline discrepancy — flag first.** The brief's reference figure "17 406 passed / 3 failed" **does not exist anywhere in the repository**: `grep -rn "17,406\|17406" --include="*.md" .` → no matches. The only recorded figures on disk are:

- `docs/research/l1-run9-verification.md:179` — "17 240 passed / 3 failed / 1 skipped", explicitly marked *recorded, not independently reproduced*;
- `docs/research/audit-numeric-2026-11-27.md:144` — same, with `MATCH` against `/root/.hermes/cache/scratch/fullsuite2.log`.

So the true delta is **17 240 → 17 412 (+172 passed)** and **3 → 5 failed (+2)**, not +6. Two different "last recorded" figures circulating is itself a defect: there is no single canonical baseline.

### 3.1 The five failures, attributed

| # | test | status | evidence |
|---|---|---|---|
| 1 | `tests/competitive/test_verify_materialized.py::test_real_l1_corpus_if_present` | **pre-existing** | `assert 'FAIL' == 'PASS'`, `mismatches == []`. Same test, same mechanism as recorded at run9. New detail: the verifier returns `FAIL` with an **empty** mismatch list, so the failure is unexplainable from its own output. |
| 2 | `tests/test_acceptance_e2e.py::TestNoHermesSourceModification::test_hermes_source_tree_is_unmodified` | **pre-existing, external** | install-tree HEAD `9b203a66…` ≠ tag `v0.22.5` `bf0203a7…`. A local provider-wizard commit in `/root/.hermes/hermes-agent`, outside this repo. |
| 3 | `tests/test_hardware_stress.py::TestHardwareStress::test_scaling_up_1_to_10_agents` | **pre-existing, environmental** | `no scale-up: 1 agent 10534.3/s vs 10 agents 10731.7/s`, needs ×1.1. Byte-identical numbers to the run9 record → deterministic on this 2-vCPU host, structurally GIL-bound. |
| 4 | `tests/test_serve_writer_supervision.py::test_writer_restart_budget_exhaustion_is_terminal` | **pre-existing flake, not a regression** | `assert kinds.count("restart") == 2` → `1`. Isolated reruns on the working tree: **2 pass / 1 fail in 3**. Isolated reruns on a clean `HEAD` tree: **2 pass / 2 fail in 4**. Same flake on both sides; `docs/recovery/task1-push200-sub166.md:33` already documents it as a 2-vCPU contention flake. |
| 5 | `tests/test_verdict.py::test_real_measure_deterministic` | **new — and a real hermeticity defect** | `l1.doc_lines.ours` `35491.0` vs `35496.0`. Isolated: 2 pass / 2 in 221 s each. Fails only inside a full run. |

### 3.2 Finding: `test_real_measure_deterministic` measures a surface its own guard does not cover

`bench/verdict/metrics.py:132` collects doc files as `("*.md", "docs/**/*.md")` of `REPO_ROOT`, and `m_doc_lines` sums non-blank lines over them. The test's concurrency guard is:

```python
for base in ("src", "tests"):          # bench/verdict or tests/test_verdict.py:_src_snapshot
    for p in sorted(root.rglob("*.py")):
```

It hashes `src/` and `tests/*.py` only. **`docs/` is inside the measured surface and outside the guard.** Any agent writing a `.md` under `docs/` between the two `measure_all()` calls changes `l1.doc_lines` and the test fails instead of skipping. That is exactly what this repo does all day: the tree already carries 110 → 111 new `docs/research/*.md` files from parallel agents, and the count is still moving — measured during this audit: **351 doc files / 35 529 non-blank lines**, versus 35 491 and 35 496 inside the single failing run. The filter is correct in intent and wrong in scope.

### 3.3 Coverage of the new work

`tests/competitive/` (52 files, entirely untracked) **did** execute in the full run — only one of its tests failed. The schema/tooling tests pass:

```
$ .venv/bin/pytest -q tests/test_schema_migrations.py tests/test_store_v7.py tests/test_store_v8.py \
    tests/test_store_v9.py tests/test_ops_migrate.py tests/test_framework_gate.py tests/test_professional_vote.py
154 passed in 21.45s
```

---

## 4. Leftovers and housekeeping

Nothing here is a correctness defect; all of it is what would land in the first commit if `git add -A` were run.

| item | size / count | status |
|---|---|---|
| `.cache/competitive-acquisition/` inside the repo | **5.3 GB / 67 494 files / 9 nested `.git` repos** | untracked **and not ignored** — see §4.1 |
| `scratch/` inside the repo | 50 MB / 606 files (559 untracked, 4 tracked, rest ignored) | untracked, not ignored; **24 SQLite stores** |
| `scratch/prove_webview_v8_routes.py` | 1.8 KB | one-off probe at the `scratch/` root, not under a wave dir |
| `.pytest_cache/`, `.ruff_cache/`, `.hypothesis/`.superpowers/ | — | present, correctly ignored |
| `know-your-context.sqlite3.codeintel-cache.lock` | 0 B | **tracked in git.** A lock file is a committed artifact. |
| root `AGENTS.md`, `CLAUDE.md` | 4.2 KB / 88 B | untracked; `CLAUDE.md` is a 1-line pointer to `AGENTS.md` |
| byte-identical duplicate docs | **0** — `md5sum` over all 343 `docs/**/*.md` yields no collision | clean |
| `*.bak`, `*backup*`, `*.orig`, `*.rej`, `*.tmp` | **0** (only `src/.../backup.py`, a real module) | clean |
| `downloads/` | empty | clean |
| git object store | 5 112 loose objects, **241 MiB, 0 packs** | `git gc` has never run on this clone |
| `docs/design/` | 213 MB tracked (513 files; `refs/` 76 MB, `fase2/` 61 MB) | pre-existing bloat, not from this session |

### 4.1 `git add -A` would try to commit 5.3 GB and 9 embedded repositories

```
$ git add -An . | wc -l
68369
$ git add -An . 2>&1 | grep -c "embedded git repository"
9
```

`.cache/` is **not** in `.gitignore` (the file lists `.venv/`, `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.ruff_cache/`, `.superpowers/`, `graphify-out/`, `.hermes-knowledge/`, `know-your-context-projection/`, `*.sqlite3-wal`, `*.sqlite3-shm`, `bench/results/*`, `kernel-rust/target/`). A reflexive `git add -A && git commit` in this tree would stage 68 369 paths, hit nine embedded-repository warnings, and produce gitlinks for the cloned competitor repos. It would also drag `scratch/` (50 MB, 25 live stores) into history.

The trap is sharper than "big": `tests/test_ingest_retry_sweep.py:38` reads

```python
L1_INPUT = REPO / ".cache/competitive-acquisition/benchmarks/L1/run4/stores/kyc/rep1/input"
```

with **no skip guard**, and 15 test modules reference `.cache/competitive-acquisition` (`grep` count 15). Committing the directory is unacceptable; deleting it breaks the suite; ignoring it silently makes the suite unreproducible off this host. The right shape is a small tracked `admitted/` corpus (1.8 MB) plus an explicit download step, and `skipif` on the 4.1 GB `benchmarks/` tree.

---

## 5. Framework tooling reproducibility

### 5.1 `tools/framework_gate.py` over `docs/frameworks/records/`

Four files in the records directory. A naive sweep exits 1:

```
--- docs/frameworks/records/decision-next-step.json
FAIL <unknown>: 6 violation(s)
  [missing_field] required field 'task_id' is absent ... 'files_touched' is absent
exit=1
--- docs/frameworks/records/T-0002-v9-lever-ab.json
OK T-0002-v9-lever-ab: every mechanical precondition holds
exit=0
--- docs/frameworks/records/T-0003-negative-case.json
FAIL T-0003-run9-parallel-verifier-negative-case: 1 violation(s)
  [dod_pass_without_evidence] (Superpowers (L-005)) dod[0] is marked pass with no evidence; quote the output
exit=1
--- docs/frameworks/records/T-0004-v9-determinism-and-vacuum.json
OK T-0004-v9-determinism-and-vacuum: every mechanical precondition holds
exit=0
```

Both failures are **correct behaviour, wrongly filed**:

- `decision-next-step.json` is not a task record at all. Its top-level keys are `['decision','bar','criteria','voters','options']` — it is the **input to `professional_vote.py`**, sitting in the directory that `docs/frameworks/README.md:37` documents as holding task records. It has no `task_id`, so the gate reports `task_id: "<unknown>"` and six missing fields.
- `T-0003-negative-case.json` is a deliberate negative fixture (`"task_id": "T-0003-run9-parallel-verifier-negative-case"`, objective: *"Demonstrate that the gate rejects the real failure shape"*, DoD item `status: "pass"` with no `evidence`). It is *supposed* to fail.

**The defect is not the two failures — it is that nothing declares them.** There is no expected-verdict manifest, no filename convention the gate honours, and no test that sweeps `records/`. So "the gate passes on the existing records" is not a checkable statement: running it over the directory exits 1, and a fresh operator cannot tell a designed failure from a regression. Two mechanically distinct artifact kinds and one intentional negative live in one directory.

### 5.2 `tools/professional_vote.py` — reproduces, but the figure is recorded nowhere

```
$ .venv/bin/python tools/professional_vote.py docs/frameworks/records/decision-next-step.json
DECISION: Which next step maximises verified progress toward Finish #2, given the measured host ceiling of 2 vCPU / 3.82 GiB?  (bar 90.0)

option                                   score  qualified  voters
A: close L1 canonically (all opponents   92.35        YES  5
C: run L3-L6 on a rented cloud host      71.05         no  5
B: obtain a larger host, then run L3-L   59.40         no  5
E: keep both corpora, report per-corpu   58.41         no  5
    VETO: bench:evidence_integrity=52, arch:evidence_integrity=50, pm:evidence_integrity=45, audit:evidence_integrity=48, eng:evidence_integrity=50
D: lower the L3-L6 contract thresholds   40.52         no  5
    VETO: bench:evidence_integrity=5, arch:evidence_integrity=5, pm:evidence_integrity=2, audit:evidence_integrity=2, eng:evidence_integrity=2

SELECTED: A: close L1 canonically (all opponents, incl codegraph)
```

exit 0. **92.35 and "SELECTED A" reproduce exactly and deterministically.** The two vetoes fire on option D as designed ("do not lower the threshold to make a run pass").

But the number is not stored anywhere to compare against: `grep -rn "92\.3"` over the repo finds only unrelated `bench/verdict/results/*.json` codegraph scores of `92.3077` and one `.superpowers` verdict note. The decision's *own* output is the only record of its result. Reproducibility is verified; **regression-detectability is not**, because there is no pinned expected value in a doc or fixture. Both tools are pyright-clean (`0 errors`) and both have passing tests (`test_framework_gate.py`, `test_professional_vote.py` — inside the 154 above).

---

## 6. Schema and migration coherence

### 6.1 Registry ↔ code ↔ artifacts

| check | result |
|---|---|
| `SCHEMA_VERSION` (working tree) | **9** |
| `SCHEMA_VERSION` at `HEAD` | **6** |
| `MIGRATIONS` registry versions | `[3, 4, 5, 6, 7, 8, 9]`, max **9** — matches `SCHEMA_VERSION` |
| up/down artifact pairs | all 14 files for v3–v9 exist on disk; `0007/0008/0009_{up,down}.sql` are the new six |

### 6.2 Parity is genuinely pinned, and independently verified

`tests/test_schema_migrations.py::test_up_sql_matches_store_constants` asserts, for v3–v9, that the SQL file's statement *multiset* (normalised) equals the store's `_SCHEMA_V*_STATEMENTS` — same count, same set. It passes. My own crude text diff initially reported differences; those were artefacts of splitting on `;` inside `BEGIN … END` trigger bodies. The real statement counts agree: v7 = 3, v8 = 42, v9 = 9.

Independent end-to-end check on a **copy** of the 1.9 MB tracked store:

- **Forward, in-code path** (`EventStore(path)` open): v6 → v9, `verify_schema` → `{'recorded_version': 9, 'versions': [1..9], 'consistent': True, 'problems': []}`.
- **Forward, SQL path** (apply `0007/0008/0009_up.sql` verbatim): same result, and `sqlite_master` comparison gives **67 objects on both sides, 0 objects only-in-code, 0 only-in-SQL, 0 row-count differences**. The only text differences are whitespace/quoting of two `CREATE TABLE` statements (`unresolved_refs`, `first_seen`).
- **Round trip** v6 →(in-code)→ v9 →(`rollback_to(…, 6)`, which applies `0009/0008/0007_down.sql`)→ v6: `RollbackReport(..., to_version=6, statements_executed=46, verified=True)`. Result: **60 objects, identical to the original, 0 row-count differences, and all 976 `unresolved_refs` rows identical including `name_tail`, `status` and `first_seen`.**

Agent.md invariant #3 ("no silent data loss") holds on real data for this wave.

### 6.3 Structural asymmetry worth knowing

`Migration.up_file` / `up_sql()` exist, but **no product code path ever applies an up migration.** `__all__` exposes only `verify_schema`, `plan_rollback`, `recorded_schema_version`, `rollback_to`, `MIGRATIONS`. The forward path is exclusively in-code in `store.py`; the `_up.sql` files are consumed by exactly one test, which asserts the file exists (`test_sql_files_exist`) and by the parity test. So a future divergence would be caught by tests but can never be caught at runtime, and `0007..0009_up.sql` cannot repair a store on disk — only `EventStore` can.

Also documented in `0009_down.sql`'s own header: the `name_tail` reconstruction is *not* exact for one row shape neither producer writes (a resurrected path target whose edge kind is not `references`). It did not occur in the 976 rows here; it is an acknowledged, bounded inexactness rather than a silent one.

### 6.4 Stores on disk — a tracked v6 store under a v9 build

25 → **24** SQLite files inside the repo (excluding `.venv/` and `.cache/`), versioned with `verify_schema`:

| version | where | consequence under this build |
|---|---|---|
| **6** | **`know-your-context.sqlite3` (tracked in git)**, `scratch/w-c/{cold,cold2,cold3,probe}.sqlite3`, `scratch/w-c/rep{,2,3,4}/kyc.sqlite3`, `scratch/w-a/{md,py}.sqlite3` | **silently auto-migrates v6→v9 on first open** |
| 7 | `scratch/w-a/l1.sqlite3`, `l1_dieted.sqlite3`, `scratch/w-a-fix/{phase,profile}_rep*.sqlite3`, `profile_cprofile.sqlite3` | silently auto-migrates v7→v9 |
| 0 / not versioned | `know-your-context.extraction.sqlite3` (tracked) | `verify_schema` → `recorded_version: 0, versions: []`, `consistent: True` — not a versioned store at all, so no migration state exists for it |
| 0 / **inconsistent** | `scratch/w-a-fix/micro_v6_insert_or_ignore.sqlite3`, `micro_v7_where_not_exists.sqlite3` | `consistent: False` — `"v3 tables exist without a schema_versions record: ['graph_edges']"` → opening them **raises `SchemaStateError`** (correctly fails closed) |

**No store on disk is at v7 in the tracked tree** — the tracked store is at **v6**, and the build is v9. Consequences:

1. Any command that opens `know-your-context.sqlite3` (a query, a webview start, a test that points at the default store) rewrites a **tracked 1.9 MB binary** into a v9 store. `git status` then shows the store as modified with no author intent, and the diff is opaque.
2. The migration runs **in place with no backup**: `EventStore._apply_versioned_migrations` (`store.py:1077`) takes no copy, and `backup.py` is never invoked on this path. The down scripts do restore the store losslessly (verified in §6.2), but only if someone knows to run them before committing or discarding.
3. Conversely, a fresh clone at `HEAD` gets v6 code *and* a v6 store — consistent. The inconsistency exists only because the working tree advanced the code without touching the store. **Committing the tree without migrating the store would commit a v9 codebase next to a v6 store**; the first open then migrates it for whoever comes next, silently.

---

## 7. Prioritised defects

**P0 — data loss / unrecoverable state**

- **P0-1. Six weeks of work exists only in an uncommitted working tree, with five `reset: moving to HEAD` entries already in the reflog.** 54 modified files (+2 848/−739), 242 untracked source/doc files (42 983 lines), 68 293 untracked files total. Includes `AGENTS.md` and all 11 `docs/frameworks/*.md`. Loss is total and unrecoverable from git.
- **P0-2. The tracked store is at v6 while the build is v9, and opening it mutates a tracked binary in place with no backup** (§6.4). Irreversible without the down scripts; produces an opaque 1.9 MB diff nobody authored.
- **P0-3. `.cache/` (5.3 GB, 67 494 files, 9 embedded repos) is inside the repo and not ignored**, while 15 test modules hard-depend on it with no `skipif`. One reflexive `git add -A` poisons history; one cleanup breaks the suite. There is no path where both are safe today.

**P1 — gates that are red or cannot be trusted**

- **P1-1. `pyright src` is red: 16 diagnostics at 8 sites, all introduced by this session** (§2.2). Two mechanical fixes: guard `lastrowid` in the 6 remaining `_intern_*` helpers, and reconcile `list[GraphNode]` vs `list[dict[str, Any]]` on `proposals_nodes`/`proposals_edges`.
- **P1-2. `test_real_measure_deterministic` is non-hermetic in a way this repo guarantees to trigger** (§3.2): the metric reads `docs/**/*.md`, the guard hashes only `src/` and `tests/*.py`. It will fail whenever a parallel agent writes a doc. This failure appeared *because* this session ran parallel agents.
- **P1-3. No canonical test baseline.** "17 406 / 3 failed" appears nowhere; the recorded figures are 17 240/3/1 (run9) and that same number restated in `audit-numeric`. Two baselines in circulation means no regression can be judged against "the last figure".
- **P1-4. `framework_gate` cannot certify its own records directory.** Two by-design failures sit in `docs/frameworks/records/` with no manifest of expected verdicts, and one of the four files is not a task record at all (§5.1).

**P2 — reproducibility and hygiene**

- **P2-1.** `professional_vote`'s 92.35 result is reproducible but recorded nowhere; no pinned expected value, so a silent behaviour change is undetectable (§5.2).
- **P2-2.** The test suite is not reproducible off this host: 15 modules depend on untracked `.cache/competitive-acquisition` artifacts (4.1 GB of `benchmarks/` and 1.3 GB of `20261122-l4`) with zero `skipif` guards; `tests/test_ingest_retry_sweep.py:38` will raise, not skip, on a clean clone.
- **P2-3.** `scratch/w-a/report.md` and `scratch/w-a-fix/*.json` are cited as the evidentiary source in `store.py:474,493` and in three new test docstrings, but `scratch/` is untracked and unignored — the citations will either dangle or get committed as 50 MB of stores.
- **P2-4.** A 0-byte `know-your-context.sqlite3.codeintel-cache.lock` is tracked in git.
- **P2-5.** `docs/frameworks/records/` mixes three artifact kinds in one directory (task records, a negative fixture, a vote input).
- **P2-6.** No `skipif` for the external `test_hermes_source_tree_is_unmodified` and `test_scaling_up_1_to_10_agents` failures, which are environmental and will fail on every host that is not this one.

**P3 — cosmetic / pre-existing**

- **P3-1.** 5 112 loose objects, 241 MiB, **0 packs** — `git gc` has never run.
- **P3-2.** `docs/design/` is 213 MB of tracked assets (513 files); repo-wide bloat, not from this session.
- **P3-3.** 142 files in `docs/research/`, 7 sequential `next-recovery-wave-{2..7}.md` plans and 110 untracked here. No byte-identical duplicates (verified), but the reading surface is now larger than the code surface it describes.
- **P3-4.** `tests/competitive/test_verify_materialized.py::test_real_l1_corpus_if_present` reports `FAIL` with an **empty** `mismatches` list — a verifier that fails without saying why.
- **P3-5.** `pyproject.toml` adds `"."` to `pythonpath` (from `["src"]`), a repo-wide test-config change made so new tests can `import tools.*` / `bench.*`. It makes the repo root importable for the whole suite; a narrower mechanism would be safer.

---

## 8. Data at risk — explicit inventory

**Nothing in this section is recoverable from git.** `HEAD` is `4064f32` (2026-11-20). No stash, no branch, no index copy.

| # | asset | volume | inside git? | how it dies |
|---|---|---|---|---|
| 1 | Working-tree source changes | 54 files, +2 848/−739 lines | **no** (uncommitted) | `git reset --hard`, `git checkout -- .`, a failed rebase, a disk loss |
| 2 | v7/v8/v9 migration wave | `store.py` +874, `pipeline.py` +430, `schema_migrations.py` +101, 6 SQL files (351 lines), 4 store test modules | **no** | same |
| 3 | Framework layer | `AGENTS.md` (108 lines), `CLAUDE.md`, `docs/frameworks/*` (11 files / 1 073 lines), `tools/framework_gate.py` (383), `tools/professional_vote.py` (216) | **no** | same — and a fresh clone has no `AGENTS.md` at all |
| 4 | Research & plans | **134 untracked files** (~23 758 lines across `docs/research` 111 + `docs/plans` 12, plus 1 073 lines in `docs/frameworks` 11) | **no** | same |
| 5 | Competitive tests + harness | `tests/competitive/` 52 files (2.3 MB), `bench/competitive/` 36 new files (1.9 MB) | **no** | same |
| 6 | Scratch evidence cited in code/tests | 50 MB, 24 stores, `scratch/w-a/report.md`, `scratch/w-a-fix/*.json`, 606 files | **no** (untracked, not ignored) | a `scratch/` cleanup, or a commit that either omits it (citations dangle) or includes it (50 MB of stores in history) |
| 7 | Competitive corpus artifacts | 5.3 GB, 67 494 files, `admitted/` 1.8 MB is the part 15 test modules need | **no** (untracked, not ignored) | deleting breaks the suite; committing is unacceptable; ignoring makes the suite host-specific |
| 8 | The tracked store's v6 state | 1.9 MB binary, `know-your-context.sqlite3` | **yes, but being overwritten** | first open with this build rewrites it to v9 in place, no backup — the v6 bytes are then recoverable only from git history, and the v9 bytes were never backed up |
| 9 | The 92.35 decision result | one number, printed to stdout | **no** | nothing on disk records it; regenerating it requires the untracked `decision-next-step.json` |

Images/corpora aside, **the irreducible core at risk is 242 files and 42 983 lines of source, test and document**, of which the schema wave (#2) is the part with no equivalent anywhere else in the repository.

---

## 9. Not measured (deliberately)

- **Coverage.** `pytest --cov` was not run; 17 412 passing tests say nothing about what they cover, and `tests/competitive/` raises the count without obviously raising coverage of `src/`.
- **A clean-`HEAD` pyright baseline**, for the editable-install reason given in §2.2. Attribution was done by hunk membership instead.
- **The 4.1 GB `benchmarks/` tree** was counted and sized, not validated; its contents are not reproducible from the repo.
- **The `0009_down.sql` acknowledged inexactness** (§6.3) is documented by its author and did not occur in the 976 rows of this store; it was not constructed into a failing case here.
- **Failure 4's root cause.** The writer restart budget flake was shown to be present at `HEAD` (2/4 failures) as well as in the tree (1/3), which is enough to exclude a regression, but the race itself was not diagnosed.
- **`docs/research/audit-numeric-2026-11-27.md`'s 220 numeric claims** — audited by another sub-agent in this same session; not re-audited here.
