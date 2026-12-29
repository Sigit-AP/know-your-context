# K-2 channel plan and pre-measurement decision

Written after `results/evidence.json` was generated and before any channel score, byte, or latency measurement.

## Step-1 evidence used

- Scope: 12 small-tree instances; run-1 KYC finds gold in 7 (`mwaskom__seaborn-3010`, `mwaskom__seaborn-3190`, `pallets__flask-4045`, `pallets__flask-4992`, `psf__requests-1963`, `psf__requests-2148`, `pydata__xarray-3364`).
- Gold ranks: 4, 6, 7, 1, 1, 1, 7 respectively.
- All 7/7 have issue-token hits in full docstrings, first docstring lines, and signatures; 6/7 retain a signature hit after declared names are removed.
- All 7/7 have at least one first-docstring-line issue token absent from the already-available name/path token sets.
- `symbol_name_only` is empty on 7/7: every issue term appearing in a gold symbol name also appears in its docstring/signature. This does **not** mean KYC saw no useful name evidence; it means there is no additional name-only class to buy.
- Counterevidence: in 4/4 instances with gold below rank 1, at least one outranking file has as many or more shared docstring terms than gold. For example, on `pallets__flask-4045` gold has 5 first-line terms, while `src/flask/app.py` has 7; on `pydata__xarray-3364` gold has 4, while `xarray/core/dataset.py` has 12.
- The small scope is not rank-gap representative: KYC beats codegraph on 4 of the 7, ties one, and loses two. Results here cannot explain the pooled 0.4399 vs 0.6502 gap by themselves.

## Candidate channels

| Channel | Mechanism | Evidence class | Decision before cost measurement |
|---|---|---|---|
| `doc1` | First physical line of every module/class/function docstring; exact issue-token match; store text in the measured KYC artifact | Novel prose in 7/7 | **Prototype**; smallest prose unit with observed novel terms |
| `signature` | Declaration headers only, including a no-declared-name diagnostic view | 7/7 raw, 6/7 after names removed | Measure separately; risk that it mostly duplicates symbol names |
| `name_stem` | Split existing symbol/file-stem names into tokens | No name-only gold evidence on 7/7 | Zero-byte query-time control only; not a new-evidence recommendation |
| `path_tokens` | Split existing path components | Already present in KYC path field | Zero-byte query-time control only; not a new-evidence recommendation |

## Fixed prototype rule (not tuned after scores)

For each existing KYC top-10 file, compute the number of distinct normalized issue tokens present in that file's channel. Sort by `(matched_token_count DESC, baseline_rank ASC)`. Files with zero channel hits retain their relative order and fall below files with hits. The candidate set is fixed to the original top-10. The same rule applies independently to all four channels; no per-instance or per-channel weight tuning is allowed.

This deliberately tests whether the evidence is discriminative. It does not emulate codegraph's full BM25 stack and cannot be presented as a codegraph reconstruction.

## Decision record — permission to run the scratch prototype

```text
DECISION: measure four isolated channel views and prototype doc1 on the fixed small-tree top-10 lists
GOOD  72.00 — 7/7 found golds carry novel doc1 terms; 6/7 retain signature evidence after name removal; scratch-only test can falsify the mechanism without product changes
BAD   34.00 — 4/4 below-rank-1 golds have a better-or-equal-evidence outranker, so wrong-file promotion is a live risk; 12-instance scope cannot support a pooled-gap claim
Net   +38.00
Evidence: results/evidence.json; docs/institutional/l1-blocker-research.md:17-40,84-125
Reversible: yes — scratch files only; no src edit, migration, threshold, or commit
```

The +38 margin authorizes measurement only. A development recommendation requires the final measured GOOD/BAD block, both artifact cells, and every kill criterion in `PREREGISTRATION.md`.

## Stop conditions

Stop without a build recommendation if doc1 fails to improve both MRR@10 and MRR|found, loses a found gold, fails to stay strictly below 773,363 B and 905,445 B, or exceeds 5 ms/query median. Name/path controls cannot be promoted as new evidence merely because their byte cost is zero.
