# Institutional retrieval segments

Three public labeled retrieval segments, normalized to JSONL, pinned by commit,
digest-verified, with the gold-id resolvability rate measured. Everything here
was built from artifacts on disk under `.cache/institutional/` (gitignored:
`.gitignore:23` `.cache/`); no product code was changed and nothing was
committed.

The third (`swebench-lite-file-localization`) is a whole-repository file
localization segment whose label is **derived from the gold patch** — see
`docs/institutional/swebench-localization-segment.md` for its scope and limits.
The first two are the segments the RepoBench-era numbers were measured on.

This layer exists to replace self-authored queries. `docs/verdict.md:8` records
that "retrieval relevance with ground truth" was **BELUM TERUKUR**; these
segments are the ground truth that measurement needs.

## Where things are

| Path | What |
|---|---|
| `.cache/institutional/CodeXGLUE/` | clone, `ac74a62` — source of segment A |
| `.cache/institutional/codexglue-advtest/dataset/` | `dataset.zip` extracted (train/valid/test URL lists + `test_code.jsonl`) |
| `.cache/institutional/repobench/` | clone, `e0cfd34` — code only, **no data** |
| `.cache/institutional/repobench-hf/` | the 4 parquet files of `tianyang/repobench_python_v1.1` — source of segment B |
| `.cache/institutional/swebench-lite/`, `SWE-bench/`, `human-eval/` | `swebench-lite` dataset + source clones; `human-eval` recorded only |
| `.cache/institutional/swebench-localization/` | **segment 3**: 297 materialized trees, `segment.jsonl`, build + verifier |
| `.cache/institutional/normalized/` | **the deliverable**: JSONL segments + `provenance.json`, `build-report.json`, `verify-report.json`, `reference-segments.json` |
| `.cache/institutional/build_dataset.py` | deterministic builder (no network, no clock) |
| `.cache/institutional/verify_dataset.py` | independent verifier — reads only the written JSONL |

```bash
cd .cache/institutional
./venv/bin/python build_dataset.py      # rewrites normalized/, prints the build report
./venv/bin/python write_provenance.py   # re-pins commits + licence/artifact digests
./venv/bin/python verify_dataset.py     # exit 0 = PASS, exit 1 = any failed check
```

`verify_dataset.py` exits **0** on the state recorded below.

## Row schema

Every query row, both segments, exactly these nine keys:

```json
{"segment": "...", "task": "...", "qid": "...", "query": "...",
 "candidates": ["..."] | null, "corpus_id": "...", "gold_ids": ["..."],
 "language": "python", "split": "test"}
```

`candidates` is the per-query pool; `null` means "the whole corpus named by
`corpus_id`". Candidate rows (`corpus.jsonl`, `candidates.jsonl`) carry
`{segment, corpus_id, doc_id, path, language, code}`.

## Segment summary

| Segment | Task | Split | Queries | Candidates | Test-file sha256 (first 16) |
|---|---|---|---|---|---|
| `codexglue-advtest` | `code_search` (docstring → function) | test | 19,210 | 45,244 (shared corpus) | `eb0d61342c85c916` |
| `codexglue-advtest` | same | valid | 9,604 | 45,244 (shared corpus) | `eb299984762b78b2` |
| `codexglue-advtest` | same | train | 251,820 declared, **0 materialized** | — | n/a (see BLOCKED) |
| `repobench-v1.1-python` | `repo_snippet_retrieval` | test | 15,636 | 2–75 per query (mean 11.29); 33,931 unique snippet docs | `cf48f5b11e55bf88` |
| `swebench-lite-file-localization` | `file_localization` (derived label) | test | 300 | whole repository tree per query: 121–6,712 files (median 1,968) | `88b16689daaa2ee4` |

For the first two segments the last column is the digest of the query JSONL; for
`swebench-lite-file-localization` it is the digest of `segment.jsonl` under
`.cache/institutional/swebench-localization/` (the segment is not built by
`build_dataset.py` and has its own verifier).

Gold-id resolvability, measured against the candidate set actually written:

| Segment | Resolvable | Rate | Failures |
|---|---|---|---|
| `codexglue-advtest` test | 19,210 / 19,210 | 100.00% | none; every gold URL is a `doc_id` in `corpus.jsonl` |
| `codexglue-advtest` valid | 9,604 / 9,604 | 100.00% | none |
| `repobench-v1.1-python` test | 15,636 / 15,636 | 100.00% | 15 upstream rows dropped before emission — named below |
| `repobench-v1.1-python` raw | 15,621 / 15,636 eligible | 99.90% | `gold_snippet_index >= len(context)` in 15 rows |
| `swebench-lite-file-localization` test | 300 / 300 | 100.00% | none; each gold path is a regular file in its tree **and** present in `git ls-tree -r <base_commit>` |

---

## Segment A — `codexglue-advtest` (CodeSearchNet Python, AdvTest split)

**Source.** `https://github.com/microsoft/CodeXGLUE.git`, commit
`ac74a62802a0dd159b3258c78a2df8ad36cdf2b9` (2024-04-23T06:09:25Z). The data used
is `Text-Code/NL-code-search-Adv/dataset.zip` (25,115,627 B, sha256
`b4d5157699ca3bda7a33674f17d7b24294b4c8f36f650cea01d3d0dbcefdc656`), which
contains `train.txt` / `valid.txt` / `test.txt` (one code URL per line) and
`test_code.jsonl` (45,244 functions with docstring, path, repo, code).

**Licence.** Code `MIT` (`CodeXGLUE/LICENSE`, sha256 `c2cfccb8…e15383`); data
`CC0-1.0` (`CodeXGLUE/Data_LICENCE`, sha256 `1db48e48…eb6170`) — Microsoft's
Computational Use of Data Agreement. Recorded per source in
`normalized/provenance.json`. Caveat that CC0 covers Microsoft's compilation,
not the upstream GitHub files the snippets were taken from.

**What it measures.** Given a natural-language docstring, rank the source
function that implements it. The split is AdvTest: function names and
parameters in the *test* code are replaced with special tokens (`def
Func(arg_0)`), so identifier matching is deliberately useless and the task is
about body/docstring semantics. Metric it supports: MRR / Recall@k over the
45,244-function corpus.

**Files.** `normalized/codexglue-advtest/corpus.jsonl` (45,244 rows,
100,111,667 B, sha256 `4fe8d4af4994e2d0c56edb05ea57852fcbd20c6560e3aeee3d29366b3512849c`);
`test.jsonl` (19,210 rows, 12,261,242 B, sha256
`eb0d61342c85c916178b3f59658bf25aecbed915bb5b6d0099263fedf61c92ae`);
`valid.jsonl` (9,604 rows, 6,028,457 B, sha256
`eb299984762b78b28669135b7970c157813d703117e96860d6acbb137d0b4bb0`).

**Split counts and non-leakage (verified, not assumed).** `train.txt` 251,820
lines, `valid.txt` 9,604, `test.txt` 19,210, all unique. URL-set overlap:
test∩valid = 0, test∩train = 0, valid∩train = 0. Every test and valid URL
resolves into `test_code.jsonl` (19,210/19,210 and 9,604/9,604) — which is why
`dropped` is 0 for both. `qid` is `cxg-adv-{valid|test}-NNNNNN`, numbered from
the official index space (valid starts at 0, test at 9,604) so the ids line up
with `preprocess.py`'s `idx`.

**Corpus composition.** 19,210 test functions, 9,604 valid functions, and
16,430 functions that appear in no split file (they are in `test_code.jsonl`
but in none of the three URL lists). They stay in the corpus as distractors —
removing them would make the task easier than the published one.

**Defect found and how it is handled — the query is inside the answer.**
In this dataset the code text carries its own docstring, so the gold function
literally contains the query: **17,730 / 19,210 (92.3%)** of test gold snippets
contain the query docstring verbatim. A substring matcher would score near
ceiling without any retrieval ability. The corpus therefore carries two
fields: `code` (published text, unchanged) and `code_nodoc` (the same text with
every verbatim docstring line removed — 43,832 of 45,244 rows had something
removed). After stripping, verbatim query leakage falls to **111 / 19,210
(0.58%)**. **Any retrieval claim on this segment must be computed over
`code_nodoc`**; `code` is kept only so the published text stays auditable.

**Other measured defects.** 6 test queries share a docstring with another test
query (duplicate text, distinct gold) — an unavoidable ambiguity for any
text-only retriever, left in place and counted here rather than silently
deduplicated.

**What this segment can support.** "On a public, license-clean CodeSearchNet
Python split with relevance labels, product X retrieves the docstring's
implementing function at MRR = …". It is the only segment here with a large,
single-language, function-level gold set.

**What it cannot support.** Not repository-level: there is no repo on disk, no
file tree, no imports, no call graph, and the 45,244 functions come from 1,359
different repos. It cannot support any claim about repo navigation, multi-file
reasoning, ranking *within* a repository, or issue resolution. It cannot
distinguish products that index symbol names (the names are masked to `Func`).
It says nothing about latency, and nothing about non-Python languages.

---

## Segment B — `repobench-v1.1-python` (repo-level snippet retrieval)

**Source.** Code: `https://github.com/Leolty/repobench.git`, commit
`e0cfd34c9e7cd8f057efd32b9280b9719ae12a91` (2024-08-16T00:08:26-07:00) —
**the clone contains no data** (`data/` is a README plus a utils module). The
data comes from the HuggingFace dataset `tianyang/repobench_python_v1.1`
(public, HTTP 200), revision `8a7cf0c8942cc1aa066bf261839650ac55a2ff79`, four
parquet files (fetched from `resolve/main`, content-pinned by sha256 in
`normalized/provenance.json`):

| File | Rows | sha256 (first 16) |
|---|---|---|
| `cross_file_first-00000-of-00002-baebda7f3a6e980a.parquet` | 4,017 | `b647180f86f0db47` |
| `cross_file_first-00001-of-00002-5780ed62c5162a3e.parquet` | 4,016 | `64d9c69a7050e08a` |
| `cross_file_random-00000-of-00001-523c739d72005569.parquet` | 7,618 | `d304461ebe4e73ce` |
| `in_file-00000-of-00001-9721c68f6224a587.parquet` | 7,910 | `d88b0c82e60fd8e8` |

**Licence.** `CC-BY-4.0` (`repobench/LICENSE`, sha256
`7e7170e3cebf88a9f60c7b8421418323c09304da1af4d5e90f4da1dc1c8a2661`). The HF
dataset card also declares `cc`. Attribution to Liu, Xu, McAuley (ICLR 2024,
arXiv:2306.03091) is required for redistribution.

**What it measures.** RepoBench-R shape: the query is a file with one line
removed (`import_statement` + `cropped_code`), and the candidate pool is the
set of cross-file snippets the row carries (`context[]` — 2 to 75 entries,
mean 11.29, each with `identifier`, `path`, `snippet`). The gold is the single
snippet that defines the identifier the removed line used
(`gold_snippet_index`). It measures **ranking a handful of same-repo snippets
for a masked line**, not repository search over a whole tree.

**Normalization decisions.**
- `query` = `import_statement` + `\n\n` + `cropped_code`, stripped.
- Candidate id = `{repo}::{path}::{identifier}::{sha1(snippet)[:10]}` — the
  content hash makes the id collision-free, so two different snippets at the
  same repo/path/identifier cannot silently overwrite each other in the corpus.
- `in_file` rows have `gold_snippet_index = -1` (the masked line has no
  cross-file dependency). They are **excluded** from the retrieval segment:
  7,910 rows, no gold, nothing to retrieve. They are not a defect; they are a
  different task (in-file completion).
- 15 cross-file rows point outside their own `context` list — an upstream data
  defect, dropped and named below rather than emitted with an unresolvable gold.

**Gold-index defects (all 15, upstream in the parquet).** `gold_snippet_index`
≥ `len(context)`, so the gold snippet does not exist in the row's candidate
list:

| File | Row | repo | gold_index | context_len |
|---|---|---|---|---|
| `cross_file_first-…-baebda7f…` | 1252 | `UWNetworksLab/adn-compiler` | 2 | 2 |
| `cross_file_first-…-baebda7f…` | 1655 | `linyiLYi/voice-assistant` | 12 | 2 |
| `cross_file_first-…-baebda7f…` | 3243 | `allenai/unified-io-2` | 9 | 7 |
| `cross_file_first-…-5780ed62…` | 521 | `m-abr/FCPCodebase` | 5 | 4 |
| `cross_file_first-…-5780ed62…` | 768 | `HKU-BAL/ClairS-TO` | 3 | 3 |
| `cross_file_first-…-5780ed62…` | 2045 | `xxlong0/Wonder3D` | 4 | 3 |
| `cross_file_first-…-5780ed62…` | 3824 | `MarilynKeller/aitviewer-skel` | 7 | 4 |
| `cross_file_random-…-523c739d…` | 2368 | `WSH032/fastapi-proxy-lib` | 6 | 5 |
| `cross_file_random-…-523c739d…` | 3150 | `JoaoPedro9674/django-ledger` | 2 | 2 |
| `cross_file_random-…-523c739d…` | 4166 | `merlresearch/PixPNet` | 6 | 5 |
| `cross_file_random-…-523c739d…` | 4186 | `m-abr/FCPCodebase` | 7 | 2 |
| `cross_file_random-…-523c739d…` | 4674 | `m-abr/FCPCodebase` | 5 | 4 |
| `cross_file_random-…-523c739d…` | 5936 | `nv-tlabs/vid2player3d` | 6 | 3 |
| `cross_file_random-…-523c739d…` | 7251 | `MarilynKeller/aitviewer-skel` | 9 | 9 |
| `cross_file_random-…-523c739d…` | 7469 | `MarilynKeller/aitviewer-skel` | 7 | 4 |

Row counts reconcile exactly: 23,561 source rows = 7,910 `in_file` + 15
gold-index defects + 15,636 emitted retrieval rows.

**Splits.** One split only. RepoBench v1.1 ships no train/valid/test partition
— every row is evaluation data (collected 2023-10-06 … 2023-12-31, deduped
against The Stack v2). So `split` is `test` for all 15,636 rows, and there is
no train/valid leakage to check because no train/valid exists. Any claim of a
"held-out" RepoBench number must say the benchmark has no training split.

**Files.** `normalized/repobench-v1.1-python/test.jsonl` (15,636 rows,
91,548,012 B, sha256
`cf48f5b11e55bf88ff14e779b438dfa71d9240cb1a2747116fc8bd04dd183ff0`);
`candidates.jsonl` (33,931 rows, 98,136,029 B, sha256
`5a8aceae4a93fc3428127050747a2c09f28558f7cf275d3564b14f1f8cfcfa43`).

**What this segment can support.** "Given a masked line and its imports, product
X ranks the correct same-repo definition at top-k = …", stratified by prompt
size (`level` column of the source: 2k…128k, 1,519–2,000 rows per bucket).
It is the only segment here that is repository-shaped.

**What it cannot support.** The repos are **not** on disk — only the candidate
snippets are shipped, so a product cannot ingest the real repository; a driver
must either build a synthetic tree from the snippet list or feed snippets to
the product as text. It cannot support claims about whole-repo indexing,
cross-repo search, or imports/call-graph traversal. The gold is by construction
the definition site of the identifier named in the removed line, so an
identifier-matching baseline is strong and mostly shares the identifier with
distractors — a product that only does name lookup will score above chance
here for a reason that is not retrieval quality. And 128k-level rows (189)
dwarf everything else in token cost.

---

## Reference segments (recorded, deliberately not normalized)

`normalized/reference-segments.json` holds these with the same pins and digests.

**`swe-bench-lite` — TWO TASKS, TWO VERDICTS.** Clone
`princeton-nlp/SWE-bench` at `02e7a74ffd0b707aab73d203fe87bdc7c76afc8e`
(2026-09-02T01:50:34Z), `MIT` (`SWE-bench/LICENSE`, sha256 `2bd2e08d…b02f57`).
The clone has no dataset; the Lite subset is public on HF and was downloaded
(`dev.parquet` 23 rows sha256 `8312f321…99b5c`, `test.parquet` 300 rows sha256
`7a21f37b…3551b4`).

*Patch generation — NOT A RETRIEVAL SEGMENT.* An instance is an issue text plus
a repo state plus a gold patch, and the metric is whether a generated patch
makes `FAIL_TO_PASS` tests pass. For that task there is no candidate set and no
relevance label, and scoring it needs a solver plus containerised test
execution. Forcing **that** into this layer would have meant inventing a ranking
the data does not contain.

*File localization — IS A RETRIEVAL SEGMENT (derived label).* The gold patch's
`diff --git a/… b/…` header names the file the maintainer changed, and it is a
single file in **300/300** instances. Treating that path as the relevance label
gives a genuine whole-repository ranking task: 300 queries, 12 repos, 297 base
commits, 121–6,712 candidate files per query, and only **23.0 %** of queries
contain the gold basename (**16.0 %** the full path), so **77.0 %** admit no
string match. Built and verified at
`docs/institutional/swebench-localization-segment.md`
(`segment.jsonl` 300 rows, sha256 `88b16689…69057`, gold-exists 300/300,
independent verifier exit 0). The label is **derived from the patch**, not a
published localization gold set, and the segment supports Recall@k / MRR@k on
file paths only — not patch resolution.

Recorded here so that the patch task's absence from the retrieval numbers is
explicit, and so the localization task is not mistaken for it.
`normalized/reference-segments.json` also records only the **patch-task**
assessment (`claim_it_can_support: "none for retrieval"`); that entry is left as
written because it is the pinned record of a different question, not a
description of the localization segment above.

**`human-eval` — OUT OF SCOPE.** Clone `openai/human-eval` at
`b9453e8f1865df0a0057a1383767caa400acfbcf`, `MIT`, 164 test problems
(`HumanEval.jsonl.gz`, sha256 `b796127e…06979ef`), fields
`task_id/prompt/canonical_solution/test`. No corpus, no relevance label; it
measures pass@k of generated functions. Neither retrieval nor resolution over a
repository.

## BLOCKED

| Source | Kind | HTTP | Exact error / state | Consequence |
|---|---|---|---|---|
| `github/CodeSearchNet` | HF dataset | **401** | `401 Unauthorized` on `https://huggingface.co/api/datasets/github/CodeSearchNet` — gated, needs an accepted licence + token | Multi-language CodeSearchNet not obtained. Python survives via CodeXGLUE AdvTest; other languages are absent from this layer. |
| `salesforce/cosqa` | HF dataset | **401** | `401 Unauthorized` on `https://huggingface.co/api/datasets/salesforce/cosqa` | Not obtained. CodeXGLUE ships `NL-code-search-WebQuery` (a web-query paraphrase copy of CoSQA, `train.txt` 29.3 MB + `test_webquery.json`), but it is a different label shape from the binary-relevance CoSQA set, so it was **not** substituted in. |
| `codexglue-advtest` train text | zenodo | **200** (897 MiB) | `https://zenodo.org/records/7857872/files/python.zip`, `content-length: 940909997`. Reachable with a browser UA (403 with the default curl UA); download was started and stopped at 380 MB by budget, not by access. The pinned git clone contains only URL lists for train. | `train.jsonl` is not written: 251,820 train query URLs exist, their docstrings/code do not. Reported as 0 materialized rows, not as a fabricated split. |

No synthetic or substitute data was inserted anywhere in this layer.

## Can each product even attempt each segment?

Facts used, all checked on this host: `know-your-context` (this repo) exposes
`ingest-directory` and `query`; its `retrieval_v2` FTS5 index covers
`symbols(name, kind, path)` plus a name/path trigram index — **no function
bodies** (`src/know_your_context/retrieval_v2/fts.py:124`,
`trigram.py:122`). `graphify` is installed at `/usr/local/bin/graphify` and its
`query "<question>"` is documented as "BFS traversal of graph.json for a
question". `codegraph` is **not installed** on this host (`which codegraph` →
not found); only `bench/competitive/adapters/__init__.py` declares a `query`
capability for it, so its behaviour is unverified here.

| Segment | know-your-context (ours) | graphify | codegraph |
|---|---|---|---|
| `codexglue-advtest` | **Attemptable only through a shim, and weakly.** 45,244 single functions from 1,359 repos must be materialised as a directory of `.py` files (one function per file) so `ingest-directory` can build the projection; `query` then ranks *symbols*. The test split masks every identifier to `Func`/`arg_0`, and the index holds name/kind/path, not bodies — so the native channel has almost nothing to match. A run would measure the shim, not the product. | **Attemptable only through a shim.** `extract`/`update` on a synthetic tree builds `graph.json` (code extraction needs no LLM), but `query` returns BFS context, not a ranked id list; a driver must turn node hits into a ranking. Names are masked, so keyword matching on function names fails for the same reason. | **Unknown / not attemptable here** — CLI absent, cannot be run, no claim possible. |
| `repobench-v1.1-python` | **Attemptable, closest fit.** Repository-shaped, per-row candidate snippets with paths; a driver builds a directory from `candidates.jsonl` per row and asks `query` with the query text. Path/name channels can match `from pkg.mod import name` against `pkg/mod.py`, which is the signal RepoBench-R rewards. Still a driver-ranked shim, and the 128k-token rows exceed a token-budgeted query. | **Attemptable, also repo-shaped.** `update <path>` + `query` per row; same ranking-shim caveat: `query` answers with context, and exits 3 on an ambiguous name (a ranking driver must handle that), not a scored candidate list. | **Unknown** — CLI absent. |
| `swe-bench-lite` | **No.** Needs a patch generator + containerised test execution; KYC is a read-only knowledge service. | **No.** Same; graphify answers questions about a graph, it does not emit patches. | **No** (same reason; and CLI absent). |
| `human-eval` | **No.** Function synthesis, not retrieval. | **No.** | **No.** |

The honest summary: **one of the two normalized segments (RepoBench) is
structurally attemptable by all three products; the other (CodeXGLUE AdvTest)
is only attemptable by any of them via a driver that builds a fake repository,
and its masked identifiers defeat name-based indexes by design.** No product
can attempt SWE-bench without a solver, and none can attempt HumanEval at all.

## Verification output

`./venv/bin/python verify_dataset.py` → `"verdict": "PASS"`, `failures: []`,
exit 0. It independently re-reads every JSONL and checks: row counts, file
sha256, the nine-key schema on every row (not a sample), unique `qid`, empty
queries, gold-id resolvability against the candidate set actually written, and
that every candidate id referenced by a RepoBench row exists in
`candidates.jsonl` (15,636/15,636). Full report:
`.cache/institutional/normalized/verify-report.json`.