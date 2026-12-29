# Pre-registration — SWE-bench-Lite file localization, institutional run 1

Written **before** any retrieval score on this segment was computed. The runner
refuses to start unless this file exists and its declarations match the run
(`bench/institutional/runner.py::enforce_preregistration` +
`bench/institutional/swebench.py::main`), so the order below is enforced by
code, not by intention.

sample_size: 36
per_repo: 3
seed: 20261129
alpha: 0.05
cutoffs: 1,5,10
metrics: mrr@10, ndcg@10, recall@1, recall@5, recall@10, map@10
correction: holm across the two opponents on mrr@10 (primary); holm within each opponent over the six metrics (secondary)
sample_digest: 4bd7e6ae0956556cb262319e2ed920a62939852a0176c75488fc0e9f644f9a9b

## Segment and task

`.cache/institutional/swebench-localization/segment.jsonl` — 300 SWE-bench-Lite
`test` instances, 12 repositories, 297 distinct `base_commit` trees, segment
sha256 `88b16689daaa2ee4…a69057`, parquet sha256 `7a21f37b…3551b4` (MIT). Built
and verified in `docs/institutional/swebench-localization-segment.md`:
gold-exists **300/300**, gold-in-commit **300/300**, verifier `PASS` exit 0.

**The task.** For one instance, index the repository tree as it stood at that
instance's `base_commit` with each product, then rank the tree's files for the
issue text and put the file the upstream patch touched at rank 1.

**The label is derived, and every number below must be quoted as derived.** The
gold set is the `b/` path(s) of the gold patch — SWE-bench publishes no
localization gold set. It is single-file in **300/300** instances and every gold
path ends in `.py`, so restricting the candidate pool to `*.py` removes nothing
gold; non-Python files are not ranked. This is not an official SWE-bench metric
and is not comparable to published localization numbers, which use their own
candidate filters.

## Why this segment and not RepoBench

`docs/institutional/l1-blocker-research.md` §5.1: on RepoBench the gold
identifier appears verbatim in **484/484** queries, the pool averages **10.29**
snippets, and 95 % of candidate documents carry no import statement. It is a
name→definition lookup, and three independent levers saturated at +0.02–0.03
MRR. Here, **69/300 (23.0 %)** of issue texts contain the gold basename and
**48/300 (16.0 %)** the full path, so **231/300 (77.0 %)** admit no name match at
all; the candidate pool is the whole tree (76–2,757 `.py` files, median ~900).
Locating the file requires following the reported behaviour — the failing
symbol, its callers, the module that defines it — which is what `graph_edges`
(`calls`, `imports`) and the import resolver exist for.

## Sample

- **N = 36, stratified 3 per repository across the 12 repositories.** Strata:
  `django/django` 3, `sympy/sympy` 3, `matplotlib/matplotlib` 3,
  `scikit-learn/scikit-learn` 3, `pytest-dev/pytest` 3, `sphinx-doc/sphinx` 3,
  `astropy/astropy` 3, `psf/requests` 3, `pylint-dev/pylint` 3,
  `pydata/xarray` 3, `mwaskom/seaborn` 3, `pallets/flask` 3.
- Drawn with `random.Random(20261129).sample(sorted(qids_of_repo), 3)` per
  repository, then sorted. Stratification is mandatory here: the segment is 38 %
  django, and an unstratified draw can hand one repository 0 slots and another 6 —
  which is exactly how a repository that behaves differently disappears into a
  pooled mean.
- Sample id-list digest (sha256 of the newline-joined sorted qids + newline):
  `4bd7e6ae0956556cb262319e2ed920a62939852a0176c75488fc0e9f644f9a9b`.
- **Drawn once.** If 36 cannot be completed the run is amended in a dated
  section below; the sample is never silently resized and no instance is dropped
  because of its result.
- **No-name subset inside the sample: 30 of 36 (83.3 %)**, flagged by the same
  rule the segment document uses (case-insensitive: gold basename or full path
  present in `query`). It is a secondary view, reported beside the pooled 36.

### Why 36 and not 300

Measured on this host, not projected: kyc whole-tree ingest costs **0.335 s per
`.py` file** (898-file matplotlib tree: 301 s wall, 248 s CPU) and the resolve
pass is superlinear in node count (2,715-file django tree: **2,639 s** wall,
+1.2 GiB peak RSS, 62,251 nodes, 162,239 parked refs). The 36 sampled instances
carry **27,755 `.py` files**, i.e. ~2.6 h of kyc ingest at the flat rate and
materially more once django/pylint/sympy scale up, before graphify and
codegraph run at all. The full 300 × 3 would be **hundreds of hours** on this
2-core host. A sample is therefore mandatory — and it is pre-registered with its
detectable effect (below) so it cannot be chosen after the numbers are seen.

## Products and adapters

The three adapters from `bench/institutional/runner.py` are reused; none is
forked. `kyc` gets one substitution, declared here.

| Product | Binary | Index step | Query step | Recorded native limit |
|---|---|---|---|---|
| `kyc` | `.venv/bin/know-your-context` | `ingest --json --max-files 65536 --max-nodes 4000000 --max-edges 4000000 --max-refs 0`, then `apply-ingest --no-rebuild` | `query` (JSON) — **inherited unchanged** | `purpose` ≤ 512 chars; `token_budget` ≤ 8192; answers knowledge nodes, not a scored list |
| `graphify` | `.venv/bin/graphify` | `update` (AST, no LLM) | `query --graph --budget 4000` | BFS neighbourhood; exit 3 ambiguous, exit 4 no match |
| `codegraph` | `$CODEGRAPH_BIN` (1.6.2) | `init` | `query --json -l` | symbol search; scores symbols, not files |

**Why `kyc` uses `ingest` and not `ingest-directory`.** Measured, both refusals
verbatim:

```
$ know-your-context ... ingest-directory --max-files 65536 <django tree>    # 121.63 s
INGESTION_BUDGET_EXCEEDED: nodes budget exceeded: 65576 > 65536 (fail-closed)
$ know-your-context ... ingest-directory --max-files 65536 <sympy tree>     # 35.38 s
INGESTION_BUDGET_EXCEEDED: refs budget exceeded: 422816 > 420266 (fail-closed)
```

The frozen knowledge verb caps a walk at 1,024 files, a proposal at 65,536 nodes
and refs at one per 64 bytes walked, with no flag to raise any of them, so it
cannot represent any tree in this segment larger than ~1,000 files. The ops verb
`ingest` is the product's own documented whole-repository surface — its
`--help` calls `--apply` "the official ingest → apply → query path" — and it
exposes the caps. The caps used here are fixed, recorded in the manifest, and
identical for every instance. `query`, the node→file mapping, the basename
fallback and the stale-projection refusal are the inherited `KycAdapter` code.
**This is a product-coverage fact, reported as such, not a harness convenience.**

**Equal information.** All three products receive the same **512-character
prefix** of the issue text, because `knowledge.query` caps `purpose` at 512. The
cap is applied to all three, so the comparison is about retrieval and not about
which product accepts a longer prompt. Issue texts average 1,659.7 characters, so
every product loses the same tail.

## Endpoints

Primary: **MRR@10**. Secondary: nDCG@10, Recall@1, Recall@5, Recall@10, MAP@10.
All six reported per product with a 95 % percentile bootstrap CI (10,000
resamples, seed 20261129, `stats.bootstrap_ci`).

## Inference

- **Pairing.** An instance enters every cell only if all three products answered
  it (`OK`). No product is compared on a larger or easier subset (LEDGER L-015).
  An instance where any product fails is excluded from **all** products' cells
  and named in the report.
- **Test.** Two-sided Wilcoxon signed-rank on paired per-instance values
  (`stats.paired_wilcoxon`). Exact p when untied and n ≤ 50, normal
  approximation with tie + continuity correction otherwise — either way the
  method is printed per row.
- **Correction.** Primary family = the **two opponents on MRR@10**, Holm-adjusted
  across opponents (`stats.holm_bonferroni`). Secondary family = the six metrics
  within each opponent, also Holm. Opponents are never pooled into one family.
- **Effect size.** Cliff's delta, reference minus opponent
  (`stats.effect_size_cliffs_delta`).
- **Per-repository breakdown is mandatory**, not optional: point estimates per
  repository per product, so a repository that behaves differently is visible.
  With n = 3 per repository no interval is quoted for those cells and none is
  read as a result.

## Expected effect and minimum detectable effect (declared now)

**Expected direction and size.** kyc should be ahead on MRR@10, and the effect
should be **large**: on 77.0 % of instances no filename or path is available, so
a name matcher has nothing to fire on and only structural evidence (callers,
imports, the defining module) can locate the file. **Target: |Cliff's δ| ≥ 0.5**
against both opponents. Anything below 0.147 — the project's "negligible" floor
(`LEVEL-LOOP-V4.md` §2 condition 3) — is not a difference at all.

**MDE at n = 36.** `stats.min_detectable_effect(36, alpha=0.05, power=0.8)`
= **|dz| ≥ 0.4669**. On the Cliff scale that is **|δ| ≥ 0.2587**
(δ = 2Φ(dz/√2) − 1). Power at the declared target of δ = 0.5 is **0.99992**; at
δ = 0.147 it is only **0.349**, i.e. this design is built to see a *large*
effect and will usually miss a negligible one. That is the correct trade for a
target of 0.5, and it is why the rule below forbids claiming a small effect.

`stats.power_note(36)` returns **ADEQUATE** (its conservative floor is |d| ≥ 0.8
for UNDERPOWERED, so 0.4669 passes). The stricter, pre-registered MDE is the
0.2587 Cliff value above, and the decision rule uses **that**, not the looser
token.

## Decision rule (fixed before measurement)

For each opponent, on MRR@10:

| Observed | Verdict |
|---|---|
| power `ADEQUATE` ∧ Holm p (across opponents) ≤ 0.05 ∧ \|δ\| ≥ max(0.147, 0.2587) | **WIN** |
| significant ∧ \|δ\| < 0.2587 | **SIGNIFICANT-BUT-SMALL** — real, below what this design resolves; not a win |
| not significant ∧ \|δ\| < 0.2587 | **INDETERMINATE** — the sample cannot separate the effect from zero; **the sample must be enlarged.** It is neither a win nor equality |
| otherwise | **NO CLAIM** |

- Only `WIN` is a win. **No winner may be claimed from an `INDETERMINATE`,
  `SIGNIFICANT-BUT-SMALL`, `NO CLAIM`, `UNDERPOWERED` or `REFUSED` row, whatever
  the p-value says.**
- `INDETERMINATE` is handled as blocker class E (`LEVEL-LOOP-V4.md` §4): enlarge
  the sample or declare the axis unresolved. It is never rounded up, and never
  reported as "no difference".
- A `WIN` on a secondary metric is not the endpoint and is labelled as such.

## Coverage and validity

- **Coverage per product per instance** (`accepted`/`total` files) is reported
  next to every metric. A product that indexed fewer files faced a different
  pool, so no metric column is readable without that table.
- A product that fails **any** instance is reported `UNSUPPORTED` for the
  segment with the failure reasons — never scored on its surviving subset, never
  given a zero.
- One automatic retry per (instance, product) on a transport `ERROR`.
  `UNSUPPORTED` is never retried.
- Per-cell telemetry recorded for every cell: **exit code(s), wall ms, CPU s,
  peak aggregate RSS of the process tree, accepted/total files, artifact
  bytes**, plus the pool digest.
- Run classification: `VALID` only if every product answered every instance;
  otherwise `INVALID` and no claim is made.

## Disclosed pre-measurement contact with the data

Timing probes and one adapter smoke test ran before this file was written. **No
retrieval metric (MRR, nDCG, Recall@k, MAP) was computed at any point, and no
design choice above was made from a score.** Named in full:

1. **Claude/GPT-free timing probes** on non-sampled trees (`matplotlib/00afcc0c6d4d`,
   `django/004b4620f6f4`, `sympy/09786a173e7a`, `psf/requests/091991be0da1`):
   wall/CPU/RSS only.
2. **One adapter smoke run on `psf__requests-1963`, which IS in the sample.**
   Its three-way ladder was observed: kyc rank 1, graphify rank 1, codegraph
   rank 2 for the gold `requests/sessions.py`. That is one instance's ranking,
   seen while debugging the adapter; **no aggregate was computed**, and no
   design parameter was chosen from it. It is disclosed rather than silently
   absorbed, exactly as RepoBench Amendment 1 disclosed its debug instance.
3. **One kyc query on `django__django-11049`, also in the sample**, executed to
   size query latency on a 62k-node store (129 result nodes, 35.0 s with a warm
   projection). The returned node list was eyeballed for shape, not scored
   against the gold path.

An independently scored value for these two instances therefore carries a small
contamination risk that the other 34 do not. The report repeats this note.

## What this run will not support

- **Any comparison to published SWE-bench numbers.** The label is derived from
  the patch and the candidate set is the whole tree, not a published filter.
- **Resolution rate / patch generation.** No `FAIL_TO_PASS` execution here;
  localization only.
- **Human-annotated gold.** The gold is the maintainer's file choice; a different
  file could also fix the issue.
- **The full segment.** This is 36 instances of 300, with intervals and a 0.2587
  Cliff MDE. Effects below that are outside the design.
- **Leakage-free measurement.** 23.0 % of the segment's queries name the gold
  basename. The 30-instance no-name subset is reported beside the pooled result,
  as the segment document requires.
- **Semantic retrieval in general.** Issue text is truncated at 512 characters
  for every product.

## Amendments

None before this file was frozen. (An amendment is appended here, dated, with its
reason — never by editing the declarations above.)
### Amendment 1 — 2026-11-29, before any retrieval metric existed

Written after the 108 per-instance cells ran and **before any metric (MRR, nDCG,
Recall@k, MAP), test, interval or aggregate was computed**. No score existed when
this was written; the statements it changes are validity/timing rules, not
endpoints, sample, alpha or the decision rule.

**1. Whole-tree timeouts.** The adapters' default 300 s applies to the small
RepoBench pools. On a whole-repository tree it aborts a *successful* call: kyc's
first query rebuilds the projection (minutes at 2,700 files), and graphify
`update` / codegraph `init` on a 1,555-file tree exceed 300 s. Index/query
timeouts are therefore raised to **7,200 s** for this segment only (identical
for the three products). A timing parameter is not a metric; the cell's wall
time is still recorded and reported.

**2. kyc's refs cap is explicit, not derived.** `--max-refs 0` derives the
allowance from bytes walked (one ref per 64 B), which under-counts dense Python:
`sympy__sympy-24066` needs **496,402** refs against a derived **420,266** and
fails closed. The run passes an explicit **`--max-refs 4,000,000`**, identical
for every instance and recorded in the manifest, alongside the already-declared
`--max-nodes` / `--max-edges` caps. This is the same class of parameter as the
node cap; it does not change what is indexed or ranked.

**3. Validity rule — replacing the "fails any instance" sentence.** The
declarations section said a product that fails *any* instance is `UNSUPPORTED`
for the segment. That rule was untested when written and is wrong for a
whole-repository run: exactly **one** instance (`sympy__sympy-24066`, the densest
tree in the sample) failed on all three products — kyc on the caps above,
graphify and codegraph on the 300 s index timeout — and applying it would have
discarded a 36-instance comparison over 1 instance that failed on *every*
product, which is an instance-level fact, not a product-level one. The rule is
now: a product is `UNSUPPORTED` only below a **95 % answer floor (34.2 of 36)**;
an instance where any product fails is **excluded from all three cells** so the
pairing stays exact, and it is named in the report. The 95 % floor is the one
RepoBench Amendment 1 established for the same reason.

**What did not change:** sample size (36), stratification (3 per repository),
seed (20261129), sample digest (`4bd7e6ae…f9a9b`), candidate pool (`*.py`), the
six metrics, cut-offs 1/5/10, alpha 0.05, the primary Holm family (two
opponents on MRR@10), the MDE (|dz| ≥ 0.4669, |δ| ≥ 0.2587) and the decision rule.

**Pre-amendment contact with results:** the per-cell *statuses* were visible
(35 OK / 1 failure per product) — a coverage fact, not a metric. The two
disclosed contaminated instances (`psf__requests-1963`,
`django__django-11049`) are unchanged and remain flagged in the report.
