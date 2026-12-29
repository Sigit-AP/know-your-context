# Institutional graph benchmark

Graph-algorithm benchmark in the style of the two institutional standards,
[LDBC Graphalytics](https://ldbcouncil.org/benchmarks/graphalytics/) and the
[GAP Benchmark Suite](https://github.com/sbeamer/gapbs) — kernels, matchers,
and methodology verified from the official sources. Deterministic, no-AI:
every kernel runs against a reference implementation and the verdict is
PASS/FAIL on correctness plus a measured performance ratio.

## Run it

```bash
uv run python bench/institutional/run.py              # full report, writes results/
uv run python bench/institutional/run.py --strict     # exit 1 if any kernel FAILs
uv run python bench/institutional/run.py --repeats 5  # more timing repeats
```

## What it measures

Eight kernels, each validated against a reference (networkx / numpy
self-validated implementations) on eleven datasets with known-correct answers:

| Kernel | What it checks |
|---|---|
| `pagerank` | epsilon tolerance vs converged reference |
| `wcc` | weakly connected components, set equivalence |
| `cdlp` | community detection via label propagation, exact cover + equivalence |
| `lcc` | local clustering coefficient, epsilon tolerance |
| `tc` | triangle count, exact integer match |
| `louvain` | partition validity + modularity cross-validation |
| `bc` | betweenness centrality, exact vs Brandes reference |
| `cycles` | cycle set equality vs reference enumeration |

Kernels the product does not expose (BFS, SSSP) are reported as honest skips.

## Latest results

**8/8 kernels PASS** (verdicts from real runs, `--strict` exit 0). Full
per-dataset detail: `results/institutional-latest.{json,md}`.

Datasets are generated deterministically (seeded, no network) so the benchmark
runs anywhere offline. See `docs/recovery/institutional-benchmark.md` for the
full methodology and source citations.

---

# Measurement layer — retrieval metrics and inference

`metrics.py` and `stats.py` are the instruments the retrieval stress test is
scored with. They are **pure functions over a ranking and a gold set**: no
dataset, no adapter, no I/O, no product import. A metric you cannot recompute
from two lists is not a measurement, it is a claim.

```bash
.venv/bin/pytest -q tests/test_institutional_metrics.py tests/test_institutional_stats.py
.venv/bin/ruff check bench/institutional/metrics.py bench/institutional/stats.py
.venv/bin/pyright bench/institutional/metrics.py bench/institutional/stats.py
```

Everything a caller could disagree about is decided once below and pinned by a
test. If a convention is not written here, it is not a convention.

## Cut-offs

The benchmark reports `k ∈ {1, 5, 10}` plus full-depth:

| `k` | What it answers |
|---|---|
| 1 | does the system put the right document first |
| 5 | what a reader sees above the fold |
| 10 | the retrieval budget the harness grants |
| full depth | whether ordering still matters past the budget |

`k` is always an `int >= 1`. `k=0`, negative `k`, and floats raise: a cut-off of
zero is an empty question, not a score of zero.

## Ranking conventions

A ranking is a sequence of ids ordered **best first**. The metrics consume that
order as given.

| Situation | Behaviour |
|---|---|
| **Ties** | Never broken by the metrics. Equal scores mean the order handed over is the order scored. Systems must pass raw scores through `rank_by_score(ids, scores)`, which sorts by score descending then id ascending — a total, reproducible order. A test shows two orderings of a tied pair give different MRR, so the tie rule is load-bearing, not cosmetic. |
| **Duplicate ids** | Collapsed, keeping the **first** (best-ranked) occurrence. `["a", "a", "b"]` is scored as `["a", "b"]`. A duplicate is never a second slot and never a second hit. |
| **`k` larger than the ranking** | `precision_at_k` divides by `k`, not by what was returned (trec_eval / ir_measures convention): a system that returns 3 results where 10 were requested has failed to fill the list and the score says so. Recall, MRR, nDCG, MAP and hit rate need no rule — a missing result is a miss. |
| **Empty ranking** | `0.0` on every metric. Never `None`, never a raise, provided gold is non-empty. |
| **Gold ids missing from the ranking** | Misses, counted in every denominator. `recall_at_k` can never exceed `len(ranking) / len(gold)`. |
| **Empty gold** | `0/0` for recall, MRR, MAP and nDCG → `ValueError`, because a fabricated `0.0` would be averaged into a report. `precision_at_k` and `hit_rate_at_k` return `0.0`: nothing relevant was retrieved, which is a true answer. |
| **All-zero grades** | nDCG ideal DCG is `0` → `0.0`; negative or non-finite grades raise. |

## Metric definitions

`relevant` means grade `> 0`. Binary gold is a collection (gain 1.0); graded
gold is a mapping `id -> grade`.

| Metric | Definition | Range |
|---|---|---|
| `recall_at_k` | `|relevant ∩ top_k| / |gold|` | 0–1 |
| `precision_at_k` | `|relevant ∩ top_k| / k` | 0–1 |
| `mrr_at_k` | `1 / rank` of the first relevant hit, else 0 | 0–1 |
| `ndcg_at_k` | `DCG@k / IDCG@k`, gain `2**grade - 1`, discount `1 / log2(rank + 1)`, rank 1-based | 0–1 |
| `map_at_k` | `(1 / |gold|) * Σ_{i<=k, rel_i} precision_at_i` | 0–1 |
| `hit_rate_at_k` | `1.0` if any relevant hit in `top_k` | {0, 1} |

MAP is normalised by the **full** gold size, so cutting `k` below `|gold|`
lowers the score instead of rescaling the miss away. Gains in nDCG are
exponential so a grade-3 document is worth seven grade-1 documents — that is
what grading is for.

## Reading a confidence interval

`bootstrap_ci(values, statistic=np.mean, n=10_000, alpha=0.05, seed=0)` is a
percentile bootstrap: resample the observed values with replacement `n` times,
take the `alpha/2` and `1 - alpha/2` quantiles of the resampled statistic.

- **It carries its seed.** Same values + same seed → byte-identical bounds. That
  is reproducibility, not stability: the numbers can move between numpy
  versions, so a reported interval quotes its seed and resample count.
- **Width is noise, not quality.** It scales as `1/sqrt(n)`; a narrow interval
  from 8 cells is not more certain than a wide one from 200, it is only narrower
  because the data is quieter. Eight samples give roughly 2.8× wider intervals
  than 64 (`sqrt(64/8) = 2.83`; measured 2.76× on a uniform sample, tested).
- **Overlap is not "no difference".** Two intervals can overlap while the paired
  difference is significant, because overlap ignores the pairing. Decide with
  `paired_wilcoxon(a, b)` on the same cells, never by eyeballing two bars.
- **Never compare intervals across cells or opponents.** Each interval belongs
  to one (cell, metric, opponent) triple.

## Inference and fail-closed claims

| Function | What it does |
|---|---|
| `paired_wilcoxon(a, b)` | two-sided signed-rank test on `a - b`; exact null distribution by subset-sum DP when there are no tied absolute differences and `n <= 50`, tie-corrected normal approximation otherwise. Scipy is not a dependency, so the exact test is implemented here and checked against brute-force enumeration. |
| `effect_size_cliffs_delta(a, b)` | `(#a>b - #a<b) / (n_a * n_b)` in `[-1, 1]`; 0 = stochastically indistinguishable |
| `cohens_d(a, b)` | `(mean_a - mean_b) / s_pooled`; refuses when pooled SD is 0 |
| `min_detectable_effect(n, alpha, power)` | `(z_{1-alpha/2} + z_power) / sqrt(n)` in Cohen's dz units |
| `power_note(n_pairs)` | prose verdict, see below |
| `holm_bonferroni(pvalues, alpha)` | step-down family-wise correction, returned in input order |

`power_note` returns a token first: `REFUSED`, `UNDERPOWERED` or `ADEQUATE`.

- `REFUSED` (n < 6) is a hard stop, not a warning. Below 6 pairs the exact test
  cannot return `p <= 0.05` for any data (`2 / 2**6 = 0.03125` is the smallest
  attainable value), so the cell is arithmetically incapable of evidence.
  Nothing may be claimed from it.
- `UNDERPOWERED` (6 ≤ n ≤ 12) means the design can only see `|d| >= ~0.8`:
  report the point estimate with its interval, not a win.
- `ADEQUATE` permits claims about effects at or above the printed MDE, and says
  plainly that smaller effects remain untested.

Every comparison family is corrected with **Holm-Bonferroni**, because the test
compares against two opponents across many cells. Holm controls the
family-wise error rate under arbitrary dependence between the cells (unlike
Bonferroni it is uniformly at least as powerful) and never depends on the order
the p-values arrive in. Opponents are never pooled: one family per opponent.


---

# Runner layer — product adapters and the RepoBench run

`runner.py` is the only module that executes a product. It holds one interface
and three adapters, so every product is judged on the same bytes, the same query
text and the same metric code.

```python
class ProductAdapter(Protocol):
    name: str
    def version(self) -> str: ...
    def index(self, corpus: Corpus, workdir: Path) -> Handle: ...
    def query(self, handle: Handle, query_text: str, k: int) -> list[str]: ...
```

| Adapter | Index | Query | Honest limit |
|---|---|---|---|
| `kyc` | `ingest-directory` + `apply-ingest` | `query` JSON | answers knowledge nodes, not a scored list; node→file read from the product's own store; `purpose` ≤ 512 chars, `token_budget` ≤ 8192 |
| `graphify` | `update` (AST only) | `query --graph` | answers a BFS neighbourhood; exit 3 = ambiguous, exit 4 = no match; skips vendor dir names (`venv`, `site-packages`) |
| `codegraph` | `init` | `query --json` | symbol search; returns symbol scores, files ranked by best symbol score |

`index` returns `UNSUPPORTED` (never a zero) when the product cannot express the
task, with the structural reason attached to that query's record.

## The run

```bash
# timing-only probe on 11 queries, no metric computed
.venv/bin/python bench/institutional/repobench.py --pilot 8

# the pre-registered run
.venv/bin/python bench/institutional/repobench.py --workers 2

# re-render the report from an existing summary.json — no product runs, no re-scoring
.venv/bin/python bench/institutional/repobench.py --render-only

# pure contract tests (no product binary needed)
.venv/bin/pytest -q bench/institutional/test_runner.py
```

`enforce_preregistration` refuses to start unless
`docs/institutional/preregistration-repobench.md` exists and declares the same
`sample_size`, `seed` and (if present) `sample_digest` this run would use. The
sample is drawn once; changing it means appending a dated amendment to that
file, not editing the declarations.

Artifacts land in `results/repobench-run1/`: `manifest.json` (dataset sha256,
sample digest, pool digest, adapter versions, git HEAD, seed),
`raw/<product>.jsonl` (one record per query: ranked ids, accepted/offered files,
status, elapsed), `summary.json` (the table) and `report.md` (the same table
rendered). `docs/institutional/repobench-run1.md` is written from `summary.json`
by the runner, so no number is retyped.
