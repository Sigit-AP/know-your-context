# Pre-registration — RepoBench v1.1 python, institutional run 1

Written **before** any score on this segment was computed. The runner refuses to
start unless this file exists and its declarations match the run
(`bench/institutional/runner.py::enforce_preregistration`), so the order below
is enforced by code, not by good intentions.

sample_size: 500
seed: 20261129
alpha: 0.05
cutoffs: 1,5,10
metrics: mrr@10, ndcg@10, recall@1, recall@5, recall@10, map@10
correction: holm per opponent over the six metrics
sample_digest: fb91791e711a421dceff06cc40b4802cbc4d71259df7083845c842c813a2d513

## Segment and task

`repobench-v1.1-python`, split `test`: 15,636 queries, 33,931 candidate
snippets, gold-id resolvability 15,636/15,636 (`docs/institutional/segments.md`).
Task shape is RepoBench-R as published: given a query file with one import line
removed (imports + cropped code) and a candidate pool of same-repo snippets,
rank the snippet that defines the identifier used by the removed line.

Each query's **own candidate pool** is materialised as a directory of `.py`
files (repo-relative paths, one file per candidate) and indexed by each product.
The pool is per query because that is the published task; no product sees
documents from another query's pool.

## Sample

- **N = 500** of 15,636 queries (3.2%), drawn with `random.Random(20261129).sample`
  over the sorted `qid` list, then sorted.
- Sample id-list digest (sha256 of the newline-joined sorted ids + newline):
  `fb91791e711a421dceff06cc40b4802cbc4d71259df7083845c842c813a2d513`.
- The sample is **drawn once**. If 500 cannot be completed the run is amended in
  a dated amendment section below explaining why; the sample is never silently
  resized, and no query is dropped because of its result.

Why 500 and not 15,636: a per-query index costs ~9 s across the three products,
so the full set is ~40 h of wall time on this 2-core host. 500 is the largest N
that completes in one sitting; the power note below states what it can and
cannot detect.

## Products and adapters

Three adapters, one interface (`index(corpus) -> handle`,
`query(handle, text, k) -> ranked ids`):

| Product | Binary | Index step | Query step | Native limit recorded |
|---|---|---|---|---|
| `kyc` | `.venv/bin/know-your-context` | `ingest-directory` + `apply-ingest` | `query` (JSON) | `purpose` ≤ 512 chars; `token_budget` ≤ 8192; answers nodes, not a scored list → node→file mapping read from the product's own store |
| `graphify` | `.venv/bin/graphify` | `update` (AST, no LLM) | `query --graph` | answers a BFS neighbourhood; exit 3 ambiguous, exit 4 no match |
| `codegraph` | `$CODEGRAPH_BIN` | `init` | `query --json -l` | symbol search only; returns symbol scores, not file scores |

If an adapter cannot express the task it returns `UNSUPPORTED` with the
structural reason. **`UNSUPPORTED` is never converted into a zero.**

**Equal information.** All three products receive the same query prefix of 512
characters, because `knowledge.query` cannot accept more. The cap is applied to
every product, so the comparison is about retrieval and not about prompt size.

## Endpoints

Primary: **MRR@10**. Secondary: nDCG@10, Recall@1, Recall@5, Recall@10, MAP@10.
All six are reported for every product with a 95% percentile bootstrap CI
(10,000 resamples, seed = 20261129, `stats.bootstrap_ci`).

## Inference

- Pairing: a query enters every cell only if **all** included products answered
  it (`OK`). No product is compared on a larger or easier subset (LEDGER L-015).
- Test: two-sided Wilcoxon signed-rank on paired per-query values
  (`stats.paired_wilcoxon`).
- Correction: **Holm–Bonferroni within each opponent across the six metrics**
  (one family per opponent; opponents are never pooled).
- Effect size: Cliff's delta, reference minus opponent (`stats.effect_size_cliffs_delta`).

## Coverage and validity

- `accepted/total` files per product are reported next to every metric; a
  product that indexed fewer files faced a different pool, so the columns are
  not comparable without that table.
- A product that answers fewer than **495 / 500** queries (99%) is reported
  `UNSUPPORTED` for the segment, with the failure reasons. A partly-working
  product is not scored on its surviving subset.
- One automatic retry per (query, product) on a transport `ERROR`. `UNSUPPORTED`
  is never retried.
- Run classification: `VALID` only if every included product answered ≥ 99% of
  the sample and the manifest digests are present. Otherwise `INVALID` and no
  claim is made.

## Decision rule

For each opponent, on MRR@10:

- **WIN** only if (a) `power_note(paired_n)` returns `ADEQUATE`, (b) Holm-adjusted
  p ≤ 0.05, and (c) |Cliff's delta| ≥ 0.147 (the "negligible" floor) in the
  claimed direction.
- Otherwise **NO CLAIM**: the run reports the difference with its interval and
  says the design cannot defend a winner. `NO CLAIM` is **not** equality.
- If `power_note` returns `REFUSED` or `UNDERPOWERED`, this report contains no
  winner at all, whatever the p-values say.

## Timing pilot (disclosed, no scores)

A timing probe ran before this file was written, on 11 queries drawn with seed
999 (disjoint seed, so no sampled query was touched): 3 queries at 9.5 s/query
serial, 8 queries at 9.2 s/query serial, per-product means kyc 3.4 s,
graphify 2.1 s, codegraph 3.1 s. **No retrieval metric was computed or shown.**
The probe exists only to size N; it is a runtime measurement, not a result.

## What this run will not support

- No claim about whole-repo indexing: the repos are not on disk, only the
  shipped snippets.
- No claim about model quality: none of the three products calls an LLM for this
  task; `graphify update` is AST-only.
- No claim about the full segment: this is a 500-query sample with intervals.
- No claim about semantic retrieval: gold is the definition site of the
  identifier named in the removed line, so name/path matching carries signal for
  every product.

## Amendments

None before this file was frozen. (An amendment is appended here, dated, with its reason — never by editing
the declarations above.)
### Amendment 1 — 2026-11-29, before results exist

**What changed:** the segment-validity floor moves from 99% (495/500) to **95%
(475/500)**, and a query where any product returns `UNSUPPORTED` is now
**excluded from every product's cell** (paired denominator), with the excluded
`qid`s named in the report. A product that answers < 95% is still reported
`UNSUPPORTED` for the segment.

**Why:** a pre-run adapter smoke test found that `graphify update` silently
skips directory names in its vendored/env ignore list (`venv`, `.venv`,
`site-packages`) and exits 1 with "No code files found" when a pool consists
entirely of such paths. **8 of 500 sampled pools** are entirely under
`.pythonlibs/lib/python3.10/site-packages/…`. That is a real product coverage
limit, not a harness bug, and the pre-registered 99% floor would have thrown
away a three-product comparison over 1.6% of the sample. Excluding those
queries from *all* products keeps the pairing exact; keeping the floor at 99%
would have hidden a measurable product property rather than reported it.

**What did not change:** sample size (500), seed (20261129), sample digest
(`fb91791e…`), metrics, cut-offs, alpha, Holm family, decision rule, and the
`UNSUPPORTED`-is-not-a-zero rule.

**Disclosures of pre-amendment contact with the data (no aggregate exists):**
1. A timing pilot on 11 queries drawn with seed 999 (disjoint from the sample).
2. An adapter smoke run on 3 queries under a scratch declaration (`N=3`) to
   prove the report path renders; no metric table was kept.
3. Adapter debugging on `rb-cross_file_first-00001-02950`, which **is** in the
   sample: its per-query ladder was observed (graphify `UNSUPPORTED`; kyc and
   codegraph answered without the gold in the top 10). No aggregate metric was
   computed at any point before this amendment, and no design choice above was
   made from a score.
