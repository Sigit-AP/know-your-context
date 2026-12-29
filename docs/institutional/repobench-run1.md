# RepoBench v1.1 python — institutional run 1 (pre-registered)

Segment: `repobench-v1.1-python` · sample **N = 500** of 15,636 queries · seed **20261129**
· sample id digest `fb91791e711a421d` · started 2026-11-29T01:31:15Z · run id `fb91791e711a`

Design fixed before measurement in `docs/institutional/preregistration-repobench.md` (written 2026-11-29T01:25:25Z, this run started 2026-11-29T01:31:15Z). Cut-offs k=1,5,10; alpha=0.05; Holm within each opponent across the six metrics; bootstrap 10000 resamples at seed 20261129.

## What this is

Each query's candidate pool (2–75 snippets, mean 11.29) is written once as a directory of `.py` files, indexed by each product, and ranked by that product for the query text (imports + masked file). Products see identical bytes and the same 512-character query prefix, because `knowledge.query` caps `purpose` at 512 characters. Scores are computed by `bench/institutional/metrics.py`; intervals and tests by `bench/institutional/stats.py`.

## Bottom line

Paired on 484 queries. MRR@10: kyc 0.354 [0.325, 0.383]; graphify 0.353 [0.323, 0.384]; codegraph 0.363 [0.333, 0.393].
No winner against codegraph: Cliff's d -0.012, Holm p = 1, power verdict ADEQUATE. That is a difference this design cannot defend, not equality.
No winner against graphify: Cliff's d +0.016, Holm p = 1, power verdict ADEQUATE. That is a difference this design cannot defend, not equality.
Holm-significant secondary differences exist — recall@10 favours the reference vs graphify (Cliff's d +0.095); recall@10 favours the reference vs codegraph (Cliff's d +0.058). They are reported and are not the pre-registered endpoint.

## Coverage (LEDGER L-015)

| Product | Queries answered | Files accepted / offered | Empty rankings |
|---|---|---|---|
| `kyc` | 489/500 | 4259/5128 (83.1%) | 8 |
| `graphify` | 486/500 | 4839/4987 (97.0%) | 2 |
| `codegraph` | 500/500 | 5133/5309 (96.7%) | 11 |

Coverage is not comparable across rows: a product that indexed fewer files faced an easier or harder pool, so the metric columns below are only interpretable next to this table.

Run classification: **VALID**.

## Excluded queries (16) — Amendment 1

A query where any product returned `UNSUPPORTED` is removed from every product's cell, so the paired denominator stays exact. It is named here rather than silently dropped.

| qid | product | status | reason |
|---|---|---|---|
| `rb-cross_file_first-00000-00064` | `kyc` | ERROR | query: RuntimeError('query exit 1: {"error":{"audit_event_id":null,"code":"ProjectionValidationError","message":"generat |
| `rb-cross_file_first-00000-02603` | `kyc` | ERROR | query: RuntimeError('query exit 1: {"error":{"audit_event_id":null,"code":"ProjectionValidationError","message":"generat |
| `rb-cross_file_first-00001-02235` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_first-00001-02285` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_first-00001-02457` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_first-00001-02559` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_first-00001-02948` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_first-00001-02950` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_first-00001-03774` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_random-00000-00041` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_random-00000-06220` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_random-00000-06551` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_random-00000-06826` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_random-00000-06876` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_random-00000-06952` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |
| `rb-cross_file_random-00000-07258` | `graphify` | UNSUPPORTED | update exit 1: Nothing to update or rebuild failed — check output above. |

## Results — paired on n = 484 queries (all products answered)

| Metric | `kyc` | `graphify` | `codegraph` |
|---|---|---|---|
| mrr@10 | 0.3535 [0.3250, 0.3833] | 0.3532 [0.3234, 0.3837] | 0.3626 [0.3328, 0.3930] |
| ndcg@10 | 0.4676 [0.4408, 0.4948] | 0.4465 [0.4165, 0.4757] | 0.4623 [0.4334, 0.4915] |
| recall@1 | 0.1612 [0.1281, 0.1942] | 0.1715 [0.1384, 0.2066] | 0.1694 [0.1364, 0.2045] |
| recall@5 | 0.6198 [0.5764, 0.6632] | 0.6074 [0.5640, 0.6508] | 0.6405 [0.5971, 0.6818] |
| recall@10 | 0.8347 [0.8017, 0.8657] | 0.7397 [0.7004, 0.7789] | 0.7769 [0.7397, 0.8120] |
| map@10 | 0.3535 [0.3250, 0.3833] | 0.3532 [0.3234, 0.3837] | 0.3626 [0.3328, 0.3930] |

Intervals are percentile bootstraps over the paired query values; each cell's interval belongs to one (metric, product) pair and must not be compared across rows.

## Pairwise vs `kyc` (Wilcoxon signed-rank, Holm within opponent, Cliff's delta)

| Opponent | Metric | ref mean | opp mean | Cliff's d | n pairs | p | p (Holm) | reject α |
|---|---|---|---|---|---|---|---|---|
| `graphify` | mrr@10 | 0.3535 | 0.3532 | +0.0155 | 344 | 0.6593 | 1.0000 | no |
| `graphify` | ndcg@10 | 0.4676 | 0.4465 | +0.0155 | 344 | 0.1297 | 0.6483 | no |
| `graphify` | recall@1 | 0.1612 | 0.1715 | -0.0103 | 121 | 0.6505 | 1.0000 | no |
| `graphify` | recall@5 | 0.6198 | 0.6074 | +0.0124 | 104 | 0.5576 | 1.0000 | no |
| `graphify` | recall@10 | 0.8347 | 0.7397 | +0.0950 | 90 | 1.257e-06 | 0.0000 | yes |
| `graphify` | map@10 | 0.3535 | 0.3532 | +0.0155 | 344 | 0.6593 | 1.0000 | no |
| `codegraph` | mrr@10 | 0.3535 | 0.3626 | -0.0123 | 367 | 0.5629 | 1.0000 | no |
| `codegraph` | ndcg@10 | 0.4676 | 0.4623 | -0.0123 | 367 | 0.8095 | 1.0000 | no |
| `codegraph` | recall@1 | 0.1612 | 0.1694 | -0.0083 | 122 | 0.7183 | 1.0000 | no |
| `codegraph` | recall@5 | 0.6198 | 0.6405 | -0.0207 | 124 | 0.3699 | 1.0000 | no |
| `codegraph` | recall@10 | 0.8347 | 0.7769 | +0.0579 | 90 | 0.003187 | 0.0191 | yes |
| `codegraph` | map@10 | 0.3535 | 0.3626 | -0.0123 | 367 | 0.5629 | 1.0000 | no |

The `n pairs` column is the Wilcoxon test size after zero differences are discarded (the paired denominator stays 484); the power note is computed on the paired denominator, which is the conservative reading.

## Power (fail-closed)

- `codegraph`: ADEQUATE — 484 paired samples support claims about |d| >= 0.13 at 80% power; smaller effects remain untested in this cell (absence of evidence is not evidence of absence).
- `graphify`: ADEQUATE — 484 paired samples support claims about |d| >= 0.13 at 80% power; smaller effects remain untested in this cell (absence of evidence is not evidence of absence).

## Decision rule applied

| Opponent | Claim | adequate power | Holm-significant | Cliff's d |
|---|---|---|---|---|
| `codegraph` | **NO CLAIM** | True | False | -0.0123 |
| `graphify` | **NO CLAIM** | True | False | +0.0155 |

A `WIN` requires all three: `ADEQUATE` power, Holm-adjusted p ≤ alpha, and |Cliff's d| ≥ 0.147 in the claimed direction. Anything else is reported as a difference this design cannot defend — not as equality.

## Determinism and artifacts

| Item | Value |
|---|---|
| alpha | `0.05` |
| bootstrap_resamples | `10000` |
| bootstrap_seed | `20261129` |
| candidates_jsonl_sha256 | `5a8aceae4a93fc3428127050747a2c09f28558f7cf275d3564b14f1f8cfcfa43` |
| correction | `holm per opponent over 6 metrics` |
| cutoffs | `1,5,10` |
| elapsed_seconds | `3016.9` |
| git_head | `4064f32e9e79abe3ca0e9195f4373511894faf60` |
| prereg_sha256 | `0232935b3b5432ec2928ab5cf512fe95a3ee70f6f00bbe8f786a40e5c92fcc73` |
| products | `kyc,graphify,codegraph` |
| python | `3.14.9` |
| query_pool_digest | `9b09bece9120328b88998e5e4f53c38bbd031298302bebe9bae0fa5852a077ec` |
| query_prefix_chars | `512` |
| retrieval_depth | `10` |
| runner_version | `repobench-runner/1` |
| sample_id_digest | `fb91791e711a421dceff06cc40b4802cbc4d71259df7083845c842c813a2d513` |
| sample_size | `500` |
| seed | `20261129` |
| segment | `repobench-v1.1-python` |
| started_utc | `2026-11-29T01:31:15Z` |
| test_jsonl_sha256 | `cf48f5b11e55bf88ff14e779b438dfa71d9240cb1a2747116fc8bd04dd183ff0` |
| version_codegraph | `codegraph 1.6.2` |
| version_graphify | `graphify 0.9.95` |
| version_kyc | `know-your-context 0.3.0` |

Raw per-query records: `bench/institutional/results/repobench-run1/raw/`; manifest `manifest.json`; table `summary.json`.

## Product defects observed (named, not excused)

2 of the 16 excluded queries are `kyc` answering with a `ProjectionValidationError` (`Edge ... target 'variable:...' does not match any node id`), and 14 are `graphify update` exiting 1 with "No code files found" because every path in that pool sits under `.pythonlibs/lib/python3.10/site-packages/`. Both are real product behaviour on real candidate pools, reported with the query ids above.

## Independent verification (run after the table was written)

```text
$ .venv/bin/python -  # recount from raw/, without importing score_runs
shared 484
kyc       mrr@10 recomputed 0.3535 vs table 0.3535 | recall@10 0.8347 vs 0.8347
graphify  mrr@10 recomputed 0.3532 vs table 0.3532 | recall@10 0.7397 vs 0.7397
codegraph mrr@10 recomputed 0.3626 vs table 0.3626 | recall@10 0.7769 vs 0.7769

$ # re-run 3 sampled queries through all three adapters, compare to raw/{product}.jsonl
reproduction 9 / 9

$ # materialise the same pool twice, second time from reversed input order
digest stable under input order: True
```

## Limits

- The repos are **not on disk**: only the shipped candidate snippets are indexed, so this measures ranking a handful of same-repo snippets — not whole-repo search (see `docs/institutional/segments.md`).
- Gold is the definition site of the identifier in the removed line, so identifier/path matching carries real signal; a product that only matches names scores above chance for a reason that is not semantic retrieval.
- `codegraph query` is a symbol search; it receives the same query text as the others and may return nothing, which is scored as a miss rather than excused.
- 512-character query prefix: the masked line can fall outside it on very long files; that cost is identical for every product.
- This is a **sample** of 15,636 queries, not the whole segment; see the interval widths and the power note before reading any single number as the segment's value.

