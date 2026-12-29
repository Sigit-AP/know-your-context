# SWE-bench-Lite file localization — institutional run 1 (pre-registered)

Segment `swebench-lite-file-localization` · sample **N = 36** of 300 instances (3 per repository, 12 repositories) · seed **20261129** · sample id digest `4bd7e6ae0956556c`
· segment sha256 `88b16689daaa2ee4` · started 2026-11-29T22:51:58Z · run id `4bd7e6ae0956`

## Bottom line

MRR@10: `kyc` 0.2004 [0.0961, 0.3248]; `graphify` 0.3765 [0.2496, 0.5107]; `codegraph` 0.3158 [0.1832, 0.4603] on n = 35 paired instances.
- vs `graphify`: **WIN** — Cliff's d -0.3143, Holm p (across opponents) 0.0209, power ADEQUATE.
- vs `codegraph`: **INDETERMINATE** — Cliff's d -0.1078, Holm p (across opponents) 0.0742, power ADEQUATE.

Design fixed before measurement in `docs/institutional/preregistration-swebench-localization.md` (written 2026-11-29T22:06:00Z, this run started 2026-11-29T22:51:58Z). k = 1,5,10; alpha = 0.05; Holm across the two opponents on MRR@10; bootstrap 10000 resamples at seed 20261129.

## What this is

Each instance is one repository tree at its `base_commit`. The candidate pool is every `.py` file in that tree (76–2,757 files, median ~900) and the query is the issue text, truncated to the same 512-character prefix for all three products because `knowledge.query` caps `purpose` at 512. Gold is the single file the upstream patch touched — a **derived** label, not an official SWE-bench localization metric.

## Coverage per instance (LEDGER L-015)

| Product | Instances answered | Files accepted / offered | Empty rankings | Cells with exit 0 |
|---|---|---|---|---|
| `kyc` | 35/36 | 26194/26194 (100.0%) | 0 | 35/35 |
| `graphify` | 35/36 | 16892/26194 (64.5%) | 0 | 35/35 |
| `codegraph` | 36/36 | 11043/27749 (39.8%) | 1 | 36/36 |

`accepted/total` is a product property, not a harness setting: kyc reports the files it proposed into the graph, graphify the source files its AST pass saw, codegraph the files its indexer counted. A product that indexed fewer files faced a different pool, so no metric column below is readable without this table.

### Per-cell cost (median [min, max] over answered cells)

| Product | wall s | CPU s | peak RSS MiB | artifact bytes |
|---|---|---|---|---|
| `kyc` | 194.5 [16.9, 3780.4] | 147.8 [13.8, 2991.1] | 297 [99, 1252] | 66,960,851 [8,585,533, 362,925,531] |
| `graphify` | 47.7 [9.3, 294.5] | 27.7 [4.6, 176.2] | 384 [178, 1552] | 24,094,274 [3,777,784, 135,869,745] |
| `codegraph` | 24.8 [5.4, 716.8] | 21.9 [4.9, 734.6] | 468 [293, 1464] | 30,224,613 [3,629,285, 425,115,877] |

Run classification: **VALID**.

## Excluded instances (1)

| qid | product | status | reason (truncated) |
|---|---|---|---|
| `sympy__sympy-24066` | `graphify` | UNSUPPORTED | update exit -15: warning: 69 code file(s) yielded no symbols (0.09 MB) — a data file, or source this extractor models no symbols for: bin/test_import. |

## Results — paired on n = 35 instances (every product answered)

| Metric | `kyc` | `graphify` | `codegraph` |
|---|---|---|---|
| mrr@10 | 0.2004 [0.0961, 0.3248] | 0.3765 [0.2496, 0.5107] | 0.3158 [0.1832, 0.4603] |
| ndcg@10 | 0.2530 [0.1431, 0.3788] | 0.4503 [0.3234, 0.5796] | 0.3555 [0.2197, 0.4986] |
| recall@1 | 0.1429 [0.0286, 0.2571] | 0.2571 [0.1143, 0.4000] | 0.2571 [0.1143, 0.4000] |
| recall@5 | 0.2571 [0.1143, 0.4000] | 0.5714 [0.4000, 0.7429] | 0.4000 [0.2286, 0.5714] |
| recall@10 | 0.4286 [0.2571, 0.6000] | 0.6857 [0.5143, 0.8286] | 0.4857 [0.3143, 0.6571] |
| map@10 | 0.2004 [0.0961, 0.3248] | 0.3765 [0.2496, 0.5107] | 0.3158 [0.1832, 0.4603] |

Intervals are percentile bootstraps over the paired per-instance values, each belonging to one (metric, product) cell — they are not comparable across rows.

## Pairwise vs `kyc` — Wilcoxon signed-rank, Holm across opponents (primary), Cliff's delta

| Opponent | Metric | ref mean | opp mean | Cliff's d | n pairs | p | p Holm (opponents) | reject |
|---|---|---|---|---|---|---|---|---|
| `graphify` | mrr@10 | 0.2004 | 0.3765 | -0.3143 | 20 | 0.01045 | 0.0209 | yes |
| `graphify` | ndcg@10 | 0.2530 | 0.4503 | -0.3143 | 20 | 0.007486 | 0.0374 | yes |
| `graphify` | recall@1 | 0.1429 | 0.2571 | -0.1143 | 8 | 0.1817 | 0.1817 | no |
| `graphify` | recall@5 | 0.2571 | 0.5714 | -0.3143 | 11 | 0.001089 | 0.0065 | yes |
| `graphify` | recall@10 | 0.4286 | 0.6857 | -0.2571 | 11 | 0.007737 | 0.0374 | yes |
| `graphify` | map@10 | 0.2004 | 0.3765 | -0.3143 | 20 | 0.01045 | 0.0374 | yes |
| `codegraph` | mrr@10 | 0.2004 | 0.3158 | -0.1078 | 16 | 0.07419 | 0.0742 | no |
| `codegraph` | ndcg@10 | 0.2530 | 0.3555 | -0.1078 | 16 | 0.08282 | 0.4356 | no |
| `codegraph` | recall@1 | 0.1429 | 0.2571 | -0.1143 | 8 | 0.1817 | 0.4356 | no |
| `codegraph` | recall@5 | 0.2571 | 0.4000 | -0.1429 | 7 | 0.0726 | 0.4356 | no |
| `codegraph` | recall@10 | 0.4286 | 0.4857 | -0.0571 | 6 | 0.484 | 0.4840 | no |
| `codegraph` | map@10 | 0.2004 | 0.3158 | -0.1078 | 16 | 0.07419 | 0.4356 | no |

The primary family is the two MRR@10 comparisons (one per opponent); the secondary rows keep the instrument's within-opponent Holm across six metrics. `n pairs` is the Wilcoxon size after zero differences are discarded; the power note is computed on the paired denominator.

## Power (fail-closed) and the pre-registered decision rule

- `power_note(35)`: **ADEQUATE — 35 paired samples support claims about |d| >= 0.47 at 80% power; smaller effects remain untested in this cell (absence of evidence is not evidence of absence).**
- Design MDE at n = 35: |dz| ≥ 0.4736, which is |Cliff's δ| ≥ 0.2623 on the same scale (δ = 2Φ(dz/√2) − 1). The project floor is δ ≥ 0.147.

| Opponent | Verdict | Cliff's d | Holm p | power |
|---|---|---|---|---|
| `graphify` | **WIN** | -0.3143 | 0.0209 | ADEQUATE |
| `codegraph` | **INDETERMINATE** | -0.1078 | 0.0742 | ADEQUATE |

Only `WIN` is a win. `INDETERMINATE` means the observed effect is below what n = 35 can resolve and is not significant: the sample must be enlarged, and the result may never be reported as a win or as equality. `SIGNIFICANT-BUT-SMALL` is a real but smaller-than-design effect and is not the level's win either.

## Per-repository breakdown (point estimates; n = 3 per repo)

| Repository | n | `kyc` MRR / R@10 | `graphify` MRR / R@10 | `codegraph` MRR / R@10 |
|---|---|---|---|---|
| `astropy/astropy` | 3 | 0.148 / 0.67 | 0.250 / 1.00 | 0.444 / 0.67 |
| `django/django` | 3 | 0.056 / 0.33 | 0.333 / 0.33 | 0.000 / 0.00 |
| `matplotlib/matplotlib` | 3 | 0.067 / 0.33 | 0.222 / 0.67 | 0.333 / 0.33 |
| `mwaskom/seaborn` | 3 | 0.139 / 0.67 | 0.242 / 1.00 | 0.159 / 0.67 |
| `pallets/flask` | 3 | 0.381 / 0.67 | 0.400 / 0.67 | 0.667 / 0.67 |
| `psf/requests` | 3 | 0.667 / 0.67 | 0.444 / 0.67 | 0.167 / 0.33 |
| `pydata/xarray` | 3 | 0.048 / 0.33 | 0.500 / 0.67 | 0.370 / 0.67 |
| `pylint-dev/pylint` | 3 | 0.000 / 0.00 | 0.333 / 0.33 | 0.000 / 0.00 |
| `pytest-dev/pytest` | 3 | 0.333 / 0.33 | 0.208 / 0.67 | 0.333 / 0.33 |
| `scikit-learn/scikit-learn` | 3 | 0.333 / 0.33 | 0.750 / 1.00 | 0.367 / 0.67 |
| `sphinx-doc/sphinx` | 3 | 0.056 / 0.33 | 0.333 / 0.33 | 0.400 / 0.67 |
| `sympy/sympy` | 2 | 0.167 / 0.50 | 0.562 / 1.00 | 0.667 / 1.00 |

With three instances per repository these cells are descriptive: a bootstrap interval over n = 3 spans nearly the whole unit range, so none is quoted. The table exists so a repository that behaves differently from the pooled mean is visible rather than averaged away.

## Secondary view — the 30-instance no-name subset (77.0 % of the segment)

77.0 % of the segment's issue texts contain neither the gold basename nor the gold path, so a name matcher has nothing to match on. The segment document makes reporting this subset a **reporting obligation**, not an optional cut. It is a secondary view: the pre-registered endpoint is the full 36.

| Metric | `kyc` | `graphify` | `codegraph` |
|---|---|---|---|
| mrr@10 | 0.1861 [0.0722, 0.3208] | 0.4135 [0.2652, 0.5672] | 0.3303 [0.1774, 0.4916] |
| ndcg@10 | 0.2303 [0.1100, 0.3661] | 0.4718 [0.3242, 0.6205] | 0.3658 [0.2118, 0.5268] |
| recall@1 | 0.1379 [0.0345, 0.2759] | 0.3103 [0.1379, 0.4828] | 0.2759 [0.1379, 0.4483] |
| recall@5 | 0.2069 [0.0690, 0.3448] | 0.5862 [0.4138, 0.7586] | 0.4138 [0.2414, 0.5862] |
| recall@10 | 0.3793 [0.2069, 0.5517] | 0.6552 [0.4828, 0.8276] | 0.4828 [0.3103, 0.6552] |
| map@10 | 0.1861 [0.0722, 0.3208] | 0.4135 [0.2652, 0.5672] | 0.3303 [0.1774, 0.4916] |

Paired n on this subset: **29**.

## Determinism and artifacts

| Item | Value |
|---|---|
| segment | `swebench-lite-file-localization` |
| segment_sha256 | `88b16689daaa2ee47b0aadee6de1e997454904d69d63b3d7e2a270a997a69057` |
| build_report_sha256 | `0be7c5d7e05e8b9612ffc6f7f679e1cc1df8d032e72bd827b40dae187bfc20ce` |
| sample_size | `36` |
| per_repo | `3` |
| repositories | `12` |
| seed | `20261129` |
| sample_id_digest | `4bd7e6ae0956556cb262319e2ed920a62939852a0176c75488fc0e9f644f9a9b` |
| alpha | `0.05` |
| cutoffs | `1,5,10` |
| retrieval_depth | `10` |
| query_prefix_chars | `512` |
| candidate_pool | `*.py files at tree-relative paths` |
| bootstrap_seed | `20261129` |
| bootstrap_resamples | `10000` |
| correction | `holm across opponents on mrr@10 (primary); holm within opponent over 6 metrics (secondary)` |
| prereg_sha256 | `5744da55dbc872afea394524b4ec5bb0c2f5cb8baba89ce45e22e007630b49fc` |
| prereg_written_utc | `2026-11-29T22:06:00Z` |
| git_head | `4064f32e9e79abe3ca0e9195f4373511894faf60` |
| runner_version | `swebench-localization-runner/1` |
| kyc_ingest | `ops ingest --max-files 65536 --max-nodes 4000000 --max-edges 4000000 --max-refs 0` |
| products | `kyc,graphify,codegraph` |
| version_kyc | `know-your-context 0.3.0` |
| version_graphify | `graphify 0.9.95` |
| version_codegraph | `codegraph 1.6.2` |
| python | `3.14.9` |
| host_cores | `2` |
| started_utc | `2026-11-29T22:51:58Z` |
| queue_seconds | `0.0` |
| no_name_subset_n | `30` |
| tree_digest_map | `07746562613b7b9f52a0c1c124a2bf3da79b2adc2da06bb4016d2b84a4cf83fd` |

Raw per-cell records: `bench/institutional/results/swebench-run1/raw/<product>.jsonl` (one row per instance, with exit codes, wall, CPU, peak RSS and artifact bytes); manifest `manifest.json`; table `summary.json`; per-repo table `per_repo.json`.

## Product limits observed (named, not excused)

**`kyc` — the frozen `ingest-directory` knowledge verb cannot represent any tree in this segment larger than ~1,000 files.** Both refusals are typed and fail-closed, and both were measured on this host before the run:

```text
$ know-your-context ... ingest-directory --max-files 65536 <django tree, 2,715 .py>   # 121.63 s
INGESTION_BUDGET_EXCEEDED: nodes budget exceeded: 65576 > 65536 (fail-closed)
$ know-your-context ... ingest-directory --max-files 65536 <sympy tree, 1,310 .py>    # 35.38 s
INGESTION_BUDGET_EXCEEDED: refs budget exceeded: 422816 > 420266 (fail-closed)
```

The verb caps a walk at 1,024 files, a proposal at 65,536 nodes and refs at one per 64 bytes walked, and exposes no flag to raise any of the three. This run therefore indexes kyc through the ops `ingest` verb with `ops ingest --max-files 65536 --max-nodes 4000000 --max-edges 4000000 --max-refs 0` — the product's own whole-repository surface, whose `--help` calls `--apply` "the official ingest → apply → query path". The `query` path, node→file mapping, basename fallback and stale-projection refusal are the inherited `KycAdapter` code. The frozen verb's refusal is a real coverage limit for a whole-repository task and is reported as such.

**Store growth.** kyc's store for a 910-file astropy tree is ~113 MiB before projection; the artifact column in the cost table is the honest size of what the product writes, including the projection.

## Limits

- The gold label is **derived** from the gold patch's `b/` path; it is not a published localization metric and cannot be compared with published SWE-bench numbers.
- All three products see a **512-character** prefix of the issue text, because `knowledge.query` caps `purpose` at 512 characters. Longer reports lose information for every product equally.
- The candidate pool is `*.py` only. All 300 gold paths are `.py`, so nothing gold is excluded, but non-Python files are not ranked.
- This is a 36-instance stratified sample, not the 300-instance segment. Read every number with its interval and the power note.
- `kyc` is indexed through the ops `ingest` verb because the frozen `ingest-directory` verb refuses a django tree at its 65,536-node cap (see the product-limits section).

