# SWE-bench-Lite file-localization segment

Step 3 (prototype/build) of the L1 cycle, built on the decision recorded in
`docs/frameworks/records/decision-l1-primary-metric.json` (GOOD 86.00 / BAD 28.00 /
Net +58.00, reversible). The segment turns the 300 SWE-bench-Lite test instances
into a **whole-repository file-localization** retrieval task: given an issue
report, rank files in the repository as it stood at the instance's `base_commit`
and put the file the gold patch modified at rank 1.

No product code was changed, nothing was committed, and no threshold moved.
RepoBench is untouched and stays recorded as a KALAH (projected). The
institutional suites still pass on this tree: `.venv/bin/pytest -q
bench/institutional/ tests/test_institutional_*.py` → **87 passed, exit 0**
(5.63 s).

---

## 1. Source and licence

| Item | Value |
|---|---|
| Dataset | `princeton-nlp/SWE-bench_Lite`, `test` split, 300 instances |
| File on disk | `.cache/institutional/swebench-lite/test.parquet` (1,119,540 B) |
| sha256 | `7a21f37b8bc179c7db5beeb14e88ac538ba283455c776e6b2535bbfb6e3551b4` |
| Upstream code | clone `princeton-nlp/SWE-bench` @ `02e7a74ffd0b707aab73d203fe87bdc7c76afc8e` |
| Licence | **MIT** (`SWE-bench/LICENSE`, sha256 `2bd2e08d…b02f57`) |
| Columns used | `instance_id`, `repo`, `base_commit`, `problem_statement`, `patch` (gold) |

`patch` is the **gold** patch (the human fix); `test_patch` is not used. The gold
file set is the set of `b/` paths in the gold patch's `diff --git` headers. That
is a **derived** label: SWE-bench publishes no localization gold set, and every
number below must be quoted as derived, never as an official SWE-bench metric.

## 2. Instance counts

| Quantity | Value |
|---|---|
| Instances | **300** |
| Repositories | **12** |
| Distinct `base_commit`s | **297** — three SymPy pairs share a commit (`14308`/`14317` @ `fb536869fb`, `15345`/`15346` @ `9ef28fba5b`, `21612`/`21614` @ `b4777fdcef`) |
| Instances with exactly one modified file in the gold patch | **300 / 300 (100.0 %)** |
| Instances with >1 gold file | **0** — none to name |
| Instances whose gold patch adds a new file | **0** — so no gold file can be absent at `base_commit` by construction |
| Renames in gold patches | 0 |

Per repo: `django/django` 114, `sympy/sympy` 77, `matplotlib/matplotlib` 23,
`scikit-learn/scikit-learn` 23, `pytest-dev/pytest` 17, `sphinx-doc/sphinx` 16,
`astropy/astropy` 6, `psf/requests` 6, `pylint-dev/pylint` 6, `pydata/xarray` 5,
`mwaskom/seaborn` 4, `pallets/flask` 3.

## 3. Materialization

Method (`.cache/institutional/swebench-localization/materialize.py`):

1. per repo, a bare-object bookkeeping repo at `git/<owner>__<name>/` (never
   checked out); commits are
   fetched with `git fetch --depth 1 --no-tags origin <sha> …` — **no history,
   no tags, no branches**. Only the 297 needed commits exist as objects.
2. each tree is written with `git archive <sha> | tar -x -C trees/<repo>/<sha[:12]>`,
   i.e. exactly the files reachable in that commit, **no `.git` directory**.
3. budget control: a plain checkout per commit is 9.27 GB of file content. After
   extraction each tree is hard-linked to the previous tree of the same repo for
   every path whose blob id is unchanged, which collapses the 9.27 GB to
   **1.97 GB of distinct file data** (+ 1.58 GB of ext4 directory blocks that
   cannot be shared, since each tree has its own directory entries).

Wall clock: ~17 min for 297 depth-1 fetches + extractions on this 2-core host
(including one crashed run that was resumed from `materialized.json`, which is
why the resume path matters). Resumable through `materialized.json`; a re-run
skips finished trees.

**Disk cost**

| Component | Bytes | GB |
|---|---|---|
| Tree content, unique inodes | 1,967,616,000 | 1.97 |
| Directory entries (386,925 dirs × 4 KiB) | ~1,585,000,000 | 1.58 |
| `trees/` total (`du -sB1`) | 3,556,032,512 | **3.56** |
| `git/` (12 shallow repos, 297 commits) | 219,844,608 | **0.22** |
| **Total added under `.cache/institutional/swebench-localization/`** | | **3.78** |

Summed tree size if every tree were a full copy: **9,269.9 MB**. The hard-link
pass saves 5.7 GB of that.

## 4. Per-repo trees

`files/tree` counts `git ls-tree -r` entries (submodule gitlinks excluded from
extraction). Digest = sha256 over `path\0mode\0blob\0size\n` for every entry of
every tree in that repo, in `base_commit` order — i.e. a digest of the *set of
trees* the segment binds to, not of one commit.

| repo | inst | trees | files/tree | tree bytes (sum) | disk (unique inodes) | repo digest (16) |
|---|---|---|---|---|---|---|
| `django/django` | 114 | 114 | 6054–6712 | 4441.3 MB | 692.1 MB | `d49097240406f07a` |
| `sympy/sympy` | 77 | 74 | 1401–1999 | 2267.6 MB | 544.6 MB | `bd7f6c8a46d5d6cb` |
| `matplotlib/matplotlib` | 23 | 23 | 4357–4563 | 1547.7 MB | 206.7 MB | `42c4d0d0dc4a5740` |
| `scikit-learn/scikit-learn` | 23 | 23 | 1103–1532 | 388.2 MB | 145.1 MB | `719886d70e7c97d6` |
| `pytest-dev/pytest` | 17 | 17 | 418–622 | 64.1 MB | 49.8 MB | `0fe9a5f4f6ebd761` |
| `sphinx-doc/sphinx` | 16 | 16 | 1416–1635 | 265.6 MB | 99.0 MB | `fbb268496d0a2461` |
| `astropy/astropy` | 6 | 6 | 1777–1877 | 205.0 MB | 154.0 MB | `4015f46860b093af` |
| `psf/requests` | 6 | 6 | 121–167 | 9.6 MB | 6.3 MB | `b15bace7b73dafd9` |
| `pylint-dev/pylint` | 6 | 6 | 2072–3393 | 27.6 MB | 30.5 MB | `421449a3e70a3fd4` |
| `pydata/xarray` | 5 | 5 | 234–284 | 27.5 MB | 22.2 MB | `afc91fe12c2308d3` |
| `mwaskom/seaborn` | 4 | 4 | 260–327 | 21.3 MB | 13.3 MB | `65ea505c3ce0f75f` |
| `pallets/flask` | 3 | 3 | 235–253 | 4.6 MB | 4.2 MB | `0e6fdb1c239e3a2a` |
| **12 repos** | **300** | **297** | | **9,269.9 MB** | **1,967.6 MB** | segment `88b16689daaa2ee4` |

Per-tree digests (all 297) are in `.cache/institutional/swebench-localization/build-report.json`
under `repos.<repo>.trees[].tree_digest`.

**Segment digest:** sha256 of `segment.jsonl` (644,767 B, 300 lines) =
`88b16689daaa2ee47b0aadee6de1e997454904d69d63b3d7e2a270a997a69057`.

## 5. Normalized rows

One JSON object per line, nine keys, sorted keys, UTF-8, `\n`-terminated:

```json
{"base_commit": "d16bfe05…ce607", "corpus_id": "astropy/astropy",
 "gold_files": ["astropy/modeling/separable.py"],
 "qid": "astropy__astropy-12907", "query": "<problem_statement, stripped>",
 "repo_path": "/root/know-your-context/.cache/institutional/swebench-localization/trees/astropy__astropy/d16bfe05a744",
 "segment": "swebench-lite-file-localization", "split": "test",
 "task": "file_localization"}
```

- `query` = `problem_statement` with leading/trailing whitespace stripped, nothing
  else removed. Mean 1,659.7 characters. `hints_text` is **not** in the query.
- `corpus_id` = `repo`; `repo_path` = the materialized tree for that row's
  `base_commit`; `gold_files` is always a one-element list.
- `qid` = `instance_id`, so rows join to the parquet and to any harness output.

## 6. Integrity

Verifier `.cache/institutional/swebench-localization/verify_segment.py` reads
**only** `segment.jsonl` and the trees, plus `git ls-tree` as the authority for
what the commit contained — never `build-report.json`. Exit code 0 = PASS.

```
PASS  schema: 300 rows, 9 keys each; 0 key mismatches [], 0 value mismatches []
PASS  counts: 300 rows, 300 unique qids, parquet has 300; dup=[]
PASS  gold_exists_in_tree: 300/300 gold paths present (300/300 instances); failures=[]
PASS  gold_in_base_commit: 0 gold paths absent from git ls-tree at base_commit []
PASS  digests: segment sha256 88b16689daaa2ee4 == build 88b16689daaa2ee4; 0 tree-digest mismatches []
PASS  leakage: recomputed basename 69/300 path 48/300 vs build 69/48
VERDICT: PASS
exit 0
```

- **Gold-exists rate: 300 / 300 (100 %).** No adapter defect; no instance named
  because none failed. Existence is a regular file in the materialized tree
  *and* a path in `git ls-tree -r <base_commit>`.
- **Gold-in-commit rate: 300 / 300.** Confirms the trees are the commits the
  parquet names, not a nearest-available checkout.
- **Digests:** all 297 tree digests recomputed independently match the build;
  the segment sha256 matches byte-for-byte.

## 7. Leakage, measured on this materialization

Definitions (all case-insensitive, on `query` only):

| Measure | Count | Rate | Research figure |
|---|---|---|---|
| gold **basename** appears verbatim | **69 / 300** | **23.0 %** | 23.0 % (69/300) |
| gold **full path** appears verbatim | **48 / 300** | **16.0 %** | 16.0 % (48/300) |
| any `File "…py", line N` traceback frame | 49 / 300 | 16.3 % | 16.3 % (49/300) |
| neither basename nor path | **231 / 300** | **77.0 %** | 77.0 % (231/300) |

**No divergence.** The independent rebuild reproduces the research's four
figures exactly, count for count. That is expected rather than lucky: the
research's §5.2 regex (`diff --git a/(\S+) b/`, first header only) and this
build's (all headers, `b/` unless `/dev/null`) select the same single path on
every instance, because the gold patch is single-file in 300/300 cases. The
match is therefore a check that the extraction and the leakage definition were
implemented identically, not a second independent measurement of the dataset.

Secondary measures that bound what a name matcher can do:

| Measure | Count | Rate |
|---|---|---|
| query names **some** `*.py` basename | 130 / 300 | 43.3 % |
| query names some `*.py` basename but **not the gold one** | 61 / 300 | 20.3 % |
| query names **no** `*.py` basename at all | 170 / 300 | 56.7 % |
| gold **dotted module** appears (e.g. `django.db.models.query`) | 24 / 300 | 8.0 % |
| gold **last two path segments** appear (e.g. `models/query.py`) | 61 / 300 | 20.3 % |
| gold basename appears in `hints_text` (not in `query`) | 64 / 300 | 21.3 % |

The last three rows sharpen the 23.0 %: the dotted form rescues only 8.0 % and
the two-segment tail 20.3 %, and nearly half of the 130 queries that name a
`.py` file (61 / 130, 46.9 %) name a file that is not the gold one. A basename
matcher therefore fires on 23.0 % of queries and is actively pointed at the
wrong file on 20.3 %.

## 8. What this segment can and cannot support

**Can support**

- Whole-repository **file-level localization**: Recall@1, Recall@5, Recall@10,
  MRR@10 over 121–6,712 candidate files per query (297 trees, median 1,968,
  mean 3,536.5). This is a structural task: the correct answer sits in a tree
  the product must have ingested, and 77.0 % of queries give no filename to
  match.
- Paired comparison against graphify/codegraph on the **same** 300 qids and the
  same trees, because every row carries its `base_commit` and tree path.
- A pre-registered claim with an unambiguous primary metric: gold file at rank 1
  (Recall@1) or MRR@10 over the full file set. The label is derived, so the
  registration must say "derived from the gold patch", not "official metric".
- Reproducibility: the parquet is pinned by sha256, every tree by a digest, the
  segment by a digest, and the verifier re-derives all three.

**Cannot support**

- **Patch generation / resolution rate.** No `FAIL_TO_PASS` execution happens
  here; this is localization only. The official SWE-bench resolution metric needs
  containers and test runs and is not measured by this segment.
- **Any comparison to published SWE-bench numbers.** Published localization
  figures (e.g. BM25/CodexGraph baselines) use their own candidate-set
  construction and often their own file filtering; this segment ranks *all* files
  in the tree, so its absolute Recall@k is not comparable to theirs without
  re-running their candidate filter.
- **Claiming the label is human-annotated.** It is the patch's file list. A
  correct fix could plausibly touch a different file that also works; the
  segment scores the upstream maintainer's choice.
- **Leakage-free claim.** 23.0 % of queries contain the gold basename. Any
  harness must report Recall@k on the 231-instance subset (77.0 %) alongside the
  full 300, or the win can be attributed to string matching rather than
  structure. This is a reporting obligation, not an optional cut.
- **Runtime validity of the repos.** Trees are source-only snapshots of the
  commits; no dependency install, no environment, no test execution was done or
  is implied. Trees contain no `.git`, so nothing here can `git checkout` or
  diff.

## 9. Reproduction

```bash
cd /root/know-your-context/.cache/institutional/swebench-localization
PY=/root/know-your-context/.venv/bin/python
$PY extract_instances.py     # parquet -> instances.json            (exit 0)
$PY materialize.py           # 297 depth-1 fetches + 297 trees      (exit 0)
$PY build_segment.py         # segment.jsonl + build-report.json    (exit 0)
$PY verify_segment.py        # independent verification, PASS       (exit 0)
$PY report_tables.py         # per-repo table + secondary leakage
```

`materialize.py` is resumable (`materialized.json`); `build_segment.py` and
`verify_segment.py` are deterministic and read only files already on disk.

## 10. Files

| Path | What |
|---|---|
| `.cache/institutional/swebench-localization/segment.jsonl` | **the segment**, 300 rows, 644,767 B, sha256 `88b16689…69057` |
| `.cache/institutional/swebench-localization/build-report.json` | counts, per-tree digests, leakage, disk |
| `.cache/institutional/swebench-localization/instances.json` | extraction record incl. multi-file / rename / new-file audits |
| `.cache/institutional/swebench-localization/materialized.json` | 297 commit → tree path / files / bytes / digest |
| `.cache/institutional/swebench-localization/trees/` | 297 materialized trees |
| `.cache/institutional/swebench-localization/git/` | 12 shallow bookkeeping repos (0.22 GB) |
| `.cache/institutional/swebench-localization/{extract_instances,materialize,build_segment,verify_segment,report_tables}.py` | build + verification |
| `.cache/institutional/swebench-localization/materialize.log` | full build log |

Everything above is under `.cache/`, which is gitignored at `.gitignore:23`
(`.cache/`); `git status` shows no addition from this build.
