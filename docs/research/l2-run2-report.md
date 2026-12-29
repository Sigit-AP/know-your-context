# L2 capability run — full matrix on the verified fair-share corpus

**Two results, never merged.** The admission verdict stays REFUSED; the matrix is an explicitly
labelled **CAPABILITY RUN** under the same corpus and query contract with nothing reduced.

1. **ADMISSION VERDICT: `REFUSED`** — `ram_bytes below contract (4294967296)`; host `4,101,312,512 B`,
   short `193,654,784 B` (184.7 MiB). Byte-identical copy (sha256 `4961ca41…`): `run2/admission-L2.verbatim.json`.
2. **CAPABILITY RUN: 9/9 cells exit 0** — 3 products × 3 serial reps on `fair-share/L2` (1,000 files /
   230,681 LOC / 10,186,372 B, digest `232e1dba…`), 0 OOM, 0 SIGKILL, max peak RSS 482.4 MiB.
   No product failed to ingest, so no cell is UNMEASURED.

Window 2026-11-27 10:26:10Z → 10:47:34Z; reps and products serial in fixed order kyc → graphify →
codegraph, pristine 1,000-file copy per cell, RSS sampled at 50 ms over the live process tree.

| rep | product | exit | wall s | CPU s | peak RSS MiB | artifact B | artifact MiB | coverage |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | kyc | 0 | 335.572 | 334.468 | 191.8 | 9,707,520 | 9.26 | 845/1,000 (84.5 %) |
| 1 | graphify | 0 | 47.586 | 28.877 | 269.2 | 7,511,785 | 7.16 | 481/1,000 (48.1 %) |
| 1 | codegraph | 0 | 34.061 | 38.108 | 480.6 | 33,566,949 | 32.01 | 411/1,000 (41.1 %) |
| 2 | kyc | 0 | 336.985 | 336.354 | 190.4 | 9,707,520 | 9.26 | 845/1,000 (84.5 %) |
| 2 | graphify | 0 | 45.037 | 30.544 | 269.5 | 7,511,785 | 7.16 | 481/1,000 (48.1 %) |
| 2 | codegraph | 0 | 30.018 | 34.165 | 477.4 | 33,566,949 | 32.01 | 411/1,000 (41.1 %) |
| 3 | kyc | 0 | 313.158 | 312.281 | 192.4 | 9,707,520 | 9.26 | 845/1,000 (84.5 %) |
| 3 | graphify | 0 | 35.546 | 23.696 | 269.4 | 7,511,785 | 7.16 | 481/1,000 (48.1 %) |
| 3 | codegraph | 0 | 26.468 | 29.791 | 482.4 | 33,566,949 | 32.01 | 411/1,000 (41.1 %) |

Artifact = persisted index: kyc `kyc.sqlite3` (33,491 nodes / 32,646 edges), graphify `graph.json`
(7,260 nodes / 15,587 links; state dir 19,055,688 B), codegraph `.codegraph/codegraph.db` (7,352
nodes / 20,261 edges). Rejects, constant across reps: **kyc** 155 `UNSUPPORTED_MEDIA_TYPE` (41
`.json`, 34 extensionless, 33 `.yaml`, 31 `.yml`, 13 `.toml`, 3 other); **graphify** 519 skipped —
477 `.md`, 28 extensionless, 10 `.toml`, 4 other (`--code-only`); **codegraph** 589 unindexed
languages — 477 `.md`, 41 `.json`, 34 extensionless, 20 `.sh`, 13 `.toml`, 4 other.

KYC 60-query workload (40 W1 + 20 W2, concurrency 10), per rep: R1 28.94 s / 52.26 CPU s / 387.6 MB
aggregate peak / **32 errors**; R2 23.56 / 43.33 / 386.2 / 32; R3 21.24 / 37.71 / 385.0 / 32; zero
SIGKILL, zero OOM, 20/20 W2 exit 0. All 32 are W1 exit 1 `CODEINTEL_QUERY: unknown symbol` — a
manifest/corpus binding gap, not a query failure: the frozen W1 set was resolved on run1's corpus
(`corpus_sha256 9bd370ca…`); here only 23/160 candidates resolve, 8 of the frozen 40. Count and
shape were not altered to hide this (`run2/w1-resolvability-fair-share.json`).

**What L2 completion would require beyond this run**

- Admission: **+193,654,784 B (184.7 MiB) installed RAM** to reach 4,294,967,296 B; cores (2/2) and disk (90.5 GB vs 2 GiB) pass, so RAM is the sole gate.
- A like-for-like verdict: same corpus is not the same *files* — coverage 84.5 / 48.1 / 41.1 %, so a per-opponent verdict needs a declared common extractable subset or coverage-weighted reporting.
- graphify's doc/semantic path (477 `.md`, 10 `.toml`) is unmeasured; `--code-only` was the only offline mode (no LLM backend credential on this host).
- A relevance verdict needs the W1 set re-resolved against digest `232e1dba…` (60-query count/shape unchanged); n = 3 deterministic reps shows capability, not variance.

Artifacts: `run2/` (`summary.json`, `capability-run-declaration.json`, `coverage.json`, `cells.jsonl`,
`window.json`, reps, harness, `w1-resolvability-fair-share.json`); no commit, no threshold, contract
value or corpus changed.

---

# Addendum — W1 re-resolved against `232e1dba…`, workload re-run, artifacts per accepted file

Appended after the run above; **nothing in the preceding section was edited**. Three changes, all in
`benchmarks/L2/run3/`: the W1 query set is re-resolved against the corpus it is actually run on, the
60-query workload is re-run 3× against the existing run2 stores, and the artifact table gains a
coverage-normalised column. No re-ingest, no corpus/contract/threshold change, no commit.

## 1. Why the 32 errors existed, and what resolves

The run2 manifest was resolved on run1's corpus (`corpus_sha256 9bd370ca…`); this run's corpus is
`fair-share/L2` (`tree_digest 232e1dba…`), a different 1,000 files. Re-probing the frozen 40 against a
fair-share store (exact workload argv, `codeintel callers-of <target> --depth 1`):

| set | probed | resolved (exit 0) | unresolved | reason classes |
|---|---:|---:|---:|---|
| run2's frozen 40 (bound to `9bd370ca…`) | 40 | **8** | **32** | `ABSENT_FROM_CORPUS` 32 |
| W1 pool re-derived from `232e1dba…` | 160 | **111** | **49** | `SYMBOL_NOT_EXTRACTED` 49 |
| frozen W1 for run3 (first 40 resolvable, pool order) | 40 | **40** | 0 | — |

Every one of the 32 is `ABSENT_FROM_CORPUS`: the defining file exists in the run1 tree and does not
exist in the fair-share tree at all (all 32 are `codegraph/__tests__/**` fixtures that the fair-share
selection does not carry). None is a query failure, and none is a missing-symbol typo.
All 81 unresolved rows were re-verified against disk and store by a second code path
(`run3/verify_reasons.py`, `PASS`, 0 contradictions); the per-row table with target, exit code,
reason and defining file is `run3/w1-resolution-table.json`.

Honesty constraints observed: the pool is produced by the *same* generator rule as
`query-manifest-L2-candidates.json` — `run3/regen_w1_pool.py` re-runs that rule against `admitted/L2`
first and **refuses to proceed unless it reproduces the frozen 160 exactly** (it does) — only the
corpus path is re-bound. The frozen 40 are the first 40 resolvable candidates in pool order
(the rule `run1/probe_resolvable.py` already used), not a hand-picked set. The 49 unresolved pool
candidates stay in the record with their class; they were not swapped out to raise the count.

Composition of the frozen 40, stated because it bounds what W1 can measure: 27 `constant`, 9 `class`,
1 `function`, 1 `method`, 1 `type`, 1 `import`; **10 of 40 have at least one indexed caller**. W1
therefore measures resolution and empty-answer behaviour honestly — a definition with no callers
returns `entry_count 0`, exit 0. Both denominators are reported below and neither is dropped.

W2 is unchanged and its provenance is a declared gap: the 20 phrases were taken from `admitted/L2`
docstrings and **0/20 occur verbatim in the fair-share corpus** (`run3/w2-provenance.json`). They are
carried verbatim rather than rewritten, so W2 measures retrieval over prose this corpus does not
contain; re-deriving W2 is out of this task's scope and remains open.

## 2. Re-run: 60 queries (40 W1 + 20 W2, concurrency 10), 3 serial reps, existing stores

Harness unchanged (`run2/run_queries.py`, sha256 `f29c879d…`), stores are run2's own
(`run2/rep<N>/kyc/kyc.sqlite3`), manifest `run3/query-manifest-L2-resolved-fair-share.json`
(sha256 `7610358f…`, `corpus_sha256 232e1dba…`), window 11:19:35Z → 11:20:40Z.

| rep | wall s | CPU s | peak agg RSS MiB | errors | error classes | W1 resolved | W1 with callers | W2 non-empty | p50 ms | p95 ms |
|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| 1 | 20.927 | 37.939 | 376.6 | **0** | `OK` 60 | 40/40 | 10/40 | 20/20 | 3,162.6 | 4,545.6 |
| 2 | 21.072 | 39.029 | 389.8 | **0** | `OK` 60 | 40/40 | 10/40 | 20/20 | 3,239.6 | 4,673.4 |
| 3 | 21.975 | 40.605 | 393.0 | **0** | `OK` 60 | 40/40 | 10/40 | 20/20 | 3,205.1 | 5,114.0 |

Median wall 21.072 s, CPU 39.029 s, peak aggregate RSS 389.8 MiB; 0 SIGKILL, 0 OOM, 0 timeouts,
0 empty stdout.

**Before → after, same 60-query shape, same stores, same harness:**

| | run2 (manifest on `9bd370ca…`) | run3 (manifest on `232e1dba…`) |
|---|---|---|
| errors / rep | **32, 32, 32** | **0, 0, 0** |
| W1 exit 0 / rep | 8 | 40 |
| W1 with ≥1 caller / rep | 0 | 10 |
| W2 exit 0 / rep | 20 | 20 |
| wall s | 28.94 / 23.56 / 21.24 | 20.93 / 21.07 / 21.98 |

The 32 → 0 is entirely removal of the manifest/corpus binding defect: identical queries would have
resolved on run2's corpus, and identical stores answer them now. W1 with callers stays a small
fraction because the generator samples *definitions*, most of which have no indexed callers on this
tree; that is a property of the workload, reported rather than tuned away.

Store side-effect, declared: query execution appended audit rows (`event_log` /
`invocation_journal` 21 → 41 rows, +53,248…57,344 B on disk). Indexed content is unchanged —
33,489 nodes / 32,646 symbols / 39,625 edges / 845 files and content digest `c58facf1…` are identical
across all three stores (`run3/artifact-per-file.json` → `post_query_store_size`). Ingest was not
re-run and run2's 9,707,520 B artifact measurement is left as recorded.

## 3. Artifact size per accepted file (L-015)

Each product ingested a different subset of the same 1,000-file corpus, so **raw artifact totals are
not comparable across products** — the number is partly a coverage number. The per-file column is
the only cross-product comparison this table supports, and it is meaningless without the
accepted-file count beside it. Raw totals are kept unchanged; nothing is replaced.

| product | accepted / corpus | coverage | artifact (primary) B | primary B per accepted file | whole state B | whole state B per accepted file | B per corpus file |
|---|---:|---:|---:|---:|---:|---:|---:|
| kyc | 845 / 1,000 | 84.5 % | 9,707,520 | 11,488.2 | 9,707,520 | 11,488.2 | 9,707.5 |
| graphify | 481 / 1,000 | 48.1 % | 7,511,785 | 15,617.0 | 19,055,688 | 39,616.8 | 19,055.7 |
| codegraph | 411 / 1,000 | 41.1 % | 33,566,949 | 81,671.4 | 33,566,949 | 81,671.4 | 33,566.9 |

Read per accepted file, codegraph's persisted index is 7.1× kyc's (81.7 vs 11.5 KiB) and 5.2×
graphify's graph.json (15.6 KiB); read as raw totals it looks 3.5× kyc, which understates the gap
because codegraph also accepted 57 % of the files kyc did. graphify's *whole state dir* (19,055,688 B /
39.6 KiB per file) is the fair denominator for its primary artifact (7,511,785 B), and that dir total
is not rep-constant (19,055,688 / 19,055,669 / 19,055,659 B; the graph.json itself is constant).

**Raw artifact totals are not comparable across products with different coverage**; compare the
per-accepted-file column, and only with its coverage cell attached.

## 4. Observations outside this task's scope (recorded, not fixed)

- `run2/coverage.json` totals for kyc are 33,491 nodes / 32,646 edges (from ingest stdout); the
  store's own counts are 33,489 nodes / 39,625 edges with 32,646 *symbols*. Both values are recorded
  here (L-010); the difference is not reconciled and no run3 claim depends on either.
- graphify's whole-state byte total drifts by 29 B across reps; the primary graph.json does not.
- W2 provenance (0/20 phrases in this corpus) is open, as above.

Artifacts (`benchmarks/L2/run3/`): `regen_w1_pool.py`, `resolve_w1.py`, `run_reps.py`, `summarise.py`,
`coverage_normalised.py`, `verify_reasons.py`; `query-manifest-L2-fair-share-candidates.json`,
`query-manifest-L2-resolved-fair-share.json`, `w1-resolution-table.json`, `w1-reason-verification.json`,
`w2-provenance.json`, `run-manifest.json`, `summary.json`, `artifact-per-file.json`, `rep{1,2,3}/`.
No commit.

---

# Addendum 2 — W2 re-derived from `232e1dba…`, 60-query workload re-run

Appended after the run3 addendum; **nothing above was edited**. The run3 record declared W2's
provenance gap and carried the phrases verbatim. This section closes the gap the only way it can be
closed without a contract change: the phrase set is **re-derived from the corpus the workload runs
on**, by the repository's own generator rule, and every phrase is independently verified present
before any query is run. All artifacts are in `benchmarks/L2/run4/`. No re-ingest, no corpus,
contract, threshold or store change, no commit.

## 1. Derivation: same generator, corpus path re-bound

The rule is `build_workload.py:63-92` — `.md` files in sorted path order, each line whitespace-
normalised, kept if 40-90 chars, capitalised, ≥5 spaces, no code syntax, ending in `.`/`:`/`?`,
collection stopping at 40 candidates, order-preserving de-duplication, first 20.
`run4/regen_w2_pool.py` carries that rule unchanged and re-binds **only** the corpus path.

Before emitting anything it re-runs the identical code against `admitted/L2` and refuses on any
difference. Measured output, exit code 0:

```
reproduction check PASS: 160 frozen W1 candidates and 20 frozen W2 phrases reproduced exactly on admitted/L2
```

The re-bound run then produced 20 phrases from 40 collected candidates
(`query-manifest-L2-fair-share-w2-candidates.json`, sha256 `e6127e71…`). No phrase was added,
removed, reordered or rewritten by hand. Composition, stated because it bounds the set: all 20 come
from 5 `codegraph` documents (`SKILL.md`, `AGENTS.md`, `CLAUDE.md`, `README.md`). That is a property
of the rule — alphabetical file order plus the stop-at-40-candidates cutoff — and the old set was
also 20/20 `codegraph` for the same reason; the repair did not introduce it.

## 2. Presence: 20/20, second code path, corpus digest recomputed

`run4/verify_w2_presence.py` never re-uses the generator's line filter. It shells out to
`grep -rFl` (fixed string, recursive) over the tree, re-reads the matched file in Python to pin the
path and line, and requires the containing file to be in the store's `files` table.

| check | result |
|---|---|
| phrases present verbatim in `fair-share/L2` | **20 / 20** |
| same file as the generator's source row | 20 / 20 |
| source file present in the store's `files` table | 20 / 20 |
| verification verdict / rows | **PASS** / 20 |
| digest recomputed from `manifest.json` (1,000 files) | `232e1dba…`, matches |

The digest is recomputed from the corpus manifest's own `sha256` per file
(`git-blob-path-sha256-v1`), so the claim "present in `232e1dba…`" is checked against the tree that
digest names, not against a path that happens to exist.

## 3. Re-run: 60 queries (40 W1 + 20 W2), concurrency 10, 3 serial reps, existing stores

Harness unchanged (`run2/run_queries.py`, sha256 `f29c879d…`), stores are run2's own
(`run2/rep<N>/kyc/kyc.sqlite3`), manifest `run4/query-manifest-L2-resolved-fair-share-w2.json`
(sha256 `eacd82ec…`, `corpus_sha256 232e1dba…`). W1's 40 queries are carried **byte-identically**
from run3 (subset sha256 `26bcfce2…`); only the W2 block differs. Window 11:47:56Z → 11:49:13Z.

| rep | wall s | CPU s | peak agg RSS MiB | errors | error classes | W1 resolved | W1 with callers | W2 non-empty | W2 source doc reached | p50 ms | p95 ms |
|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | 24.753 | 44.766 | 371.5 | **0** | `OK` 60 | 40/40 | 10/40 | 20/20 | 2/20 | 3,693.8 | 5,351.3 |
| 2 | 23.681 | 43.911 | 393.8 | **0** | `OK` 60 | 40/40 | 10/40 | 20/20 | 2/20 | 3,813.9 | 4,770.6 |
| 3 | 27.295 | 49.013 | 379.2 | **0** | `OK` 60 | 40/40 | 10/40 | 20/20 | 2/20 | 3,610.3 | 7,954.7 |

Median wall 24.753 s, CPU 44.766 s, peak aggregate RSS 379.2 MiB; 0 SIGKILL, 0 OOM, 0 timeouts,
0 empty stdout. Wall is 1.7-5.3 s higher than run3's 20.93/21.07/21.98 s on the same stores and
harness; the cause is not attributed here (the new phrases are shorter on average, 9.9 vs 11.3
words, so phrase length does not explain it). Store side-effect declared: `event_log` /
`invocation_journal` grew 41 → 61 rows per store; indexed content is unchanged across all three
stores — 845 files / 33,489 nodes / 32,646 symbols / 39,625 edges.

**Before → after, W2 only, same 60-query shape, same stores, same harness:**

| | run3 W2 (phrases from `9bd370ca…`) | run4 W2 (phrases from `232e1dba…`) |
|---|---|---|
| phrases present in the ingested corpus | **0 / 20** | **20 / 20** (independent verification, PASS) |
| exit 0 / rep | 20, 20, 20 | 20, 20, 20 |
| non-empty results / rep | 20, 20, 20 | 20, 20, 20 |
| returned the phrase's own source document / rep | 0, 0, 0 | **2, 2, 2** |

## 4. What this does and does not fix

The phrases are now real: every one occurs verbatim in the tree the stores were built from, in a
file the store ingested. Before, none did. That removes the specific defect — W2 was measuring
retrieval over prose the corpus does not contain.

It does **not** turn W2 into a relevance signal, and the measurement says why rather than leaving it
implied. The `query` path runs retrieval-v2, which indexes `symbols(name, kind, path)`; no table in
the store holds file prose, and markdown paragraphs are named by offset (`l14:o723`) with only
section headings carrying text. Consequences, measured on rep1
(`run4/w2-retrieval-observation.json`):

- 204 results across the 20 queries; **142 (69.6 %)** are symbols whose name literally occurs in the
  query sentence (`copy`, `build`, `json`, `lines`, `src`, `index`…) — token coincidence, not prose
  retrieval.
- Only **2 of 20** queries return the document the phrase came from at all (`CLAUDE.md` via the
  words "project"/"code"; `README.md` via "follow"), and those two are themselves name-token hits
  that happen to sit in that file.
- Therefore W2 `w2_hit = 20/20` must not be read as relevance. **W1 remains the only
  relevance-bearing workload in this set**; W2 is a physical-capability probe (does the query path
  answer, and how fast) whose non-empty rate is not a quality claim.

Every figure above is recomputed from raw artifacts by `run4/verify_report_numbers.py`:
**33/33 checks passed**, exit 0.

Artifacts (`benchmarks/L2/run4/`): `regen_w2_pool.py`, `verify_w2_presence.py`, `build_manifest.py`,
`run_reps.py`, `summarise.py`, `w2_retrieval_observation.py`, `verify_report_numbers.py`;
`query-manifest-L2-fair-share-w2-candidates.json`, `query-manifest-L2-resolved-fair-share-w2.json`,
`w2-presence-verification.json`, `w2-retrieval-observation.json`, `run-manifest.json`,
`summary.json`, `rep{1,2,3}/`, `README.md`. No commit.
