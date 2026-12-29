# SWE-bench-Lite file localization — institutional run 1 (pre-registered)

Segment `swebench-lite-file-localization` · sample **N = 36** of 300 instances (3 per repository, 12 repositories) · seed **20261129** · sample id digest `4bd7e6ae0956556c`
· segment sha256 `88b16689daaa2ee4` · started 2026-11-30T06:33:38Z · run id `4bd7e6ae0956`

## Bottom line

MRR@10: `kyc` n/a on n = 0 paired instances.

Design fixed before measurement in `docs/institutional/preregistration-swebench-localization.md` (written 2026-11-29T22:06:00Z, this run started 2026-11-30T06:33:38Z). k = 1,5,10; alpha = 0.05; Holm across the two opponents on MRR@10; bootstrap 10000 resamples at seed 20261129.

## What this is

Each instance is one repository tree at its `base_commit`. The candidate pool is every `.py` file in that tree (76–2,757 files, median ~900) and the query is the issue text, truncated to the same 512-character prefix for all three products because `knowledge.query` caps `purpose` at 512. Gold is the single file the upstream patch touched — a **derived** label, not an official SWE-bench localization metric.

## Coverage per instance (LEDGER L-015)

| Product | Instances answered | Files accepted / offered | Empty rankings | Cells with exit 0 |
|---|---|---|---|---|
| `kyc` | 35/36 | 0/0 (0.0%) | 0 | 35/35 |

`accepted/total` is a product property, not a harness setting: kyc reports the files it proposed into the graph, graphify the source files its AST pass saw, codegraph the files its indexer counted. A product that indexed fewer files faced a different pool, so no metric column below is readable without this table.

### Per-cell cost (median [min, max] over answered cells)

| Product | wall s | CPU s | peak RSS MiB | artifact bytes |
|---|---|---|---|---|
| `kyc` | 242.0 [27.2, 1873.8] | 180.0 [20.8, 1448.2] | 296 [98, 1262] | 67,554,771 [8,663,357, 366,087,643] |

Run classification: **INVALID — fewer than two products completed**.

## Results — paired on n = 0 instances (every product answered)

| Metric | `kyc` |
|---|---|
| mrr@10 | n/a |
| ndcg@10 | n/a |
| recall@1 | n/a |
| recall@5 | n/a |
| recall@10 | n/a |
| map@10 | n/a |

Intervals are percentile bootstraps over the paired per-instance values, each belonging to one (metric, product) cell — they are not comparable across rows.

## Pairwise vs `kyc` — Wilcoxon signed-rank, Holm across opponents (primary), Cliff's delta

| Opponent | Metric | ref mean | opp mean | Cliff's d | n pairs | p | p Holm (opponents) | reject |
|---|---|---|---|---|---|---|---|---|

The primary family is the two MRR@10 comparisons (one per opponent); the secondary rows keep the instrument's within-opponent Holm across six metrics. `n pairs` is the Wilcoxon size after zero differences are discarded; the power note is computed on the paired denominator.

## Power (fail-closed) and the pre-registered decision rule

- `power_note(0)`: **REFUSED — 0 paired samples cannot support any claim: the smallest attainable two-sided p-value at n=0 is 1.0000, above alpha=0.05. No effect, however large, is significant here; report the cell as inconclusive.**
- Design MDE at n = 0: |dz| ≥ nan, which is |Cliff's δ| ≥ nan on the same scale (δ = 2Φ(dz/√2) − 1). The project floor is δ ≥ 0.147.

| Opponent | Verdict | Cliff's d | Holm p | power |
|---|---|---|---|---|

Only `WIN` is a win. `INDETERMINATE` means the observed effect is below what n = 0 can resolve and is not significant: the sample must be enlarged, and the result may never be reported as a win or as equality. `SIGNIFICANT-BUT-SMALL` is a real but smaller-than-design effect and is not the level's win either.

## Per-repository breakdown (point estimates; n = 3 per repo)

| Repository | n | `kyc` MRR / R@10 |
|---|---|---|

With three instances per repository these cells are descriptive: a bootstrap interval over n = 3 spans nearly the whole unit range, so none is quoted. The table exists so a repository that behaves differently from the pooled mean is visible rather than averaged away.

## Secondary view — the 30-instance no-name subset (77.0 % of the segment)

77.0 % of the segment's issue texts contain neither the gold basename nor the gold path, so a name matcher has nothing to match on. The segment document makes reporting this subset a **reporting obligation**, not an optional cut. It is a secondary view: the pre-registered endpoint is the full 36.

| Metric | `kyc` |
|---|---|

Paired n on this subset: **0**.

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
| products | `kyc` |
| version_kyc | `know-your-context 0.3.0` |
| python | `3.14.9` |
| host_cores | `2` |
| started_utc | `2026-11-30T06:33:38Z` |
| queue_seconds | `7898.0` |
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

