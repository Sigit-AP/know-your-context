# Candidate ordering: is the missing `imports` edge why the order is noise?

Cycle 3 of the L1 institutional loop. **Hypothesis measured, and the causal chain
it named is refuted.** One genuine defect was fixed (the alphabetical
`node_id` fallback) and it is measurably inert: MRR@10 moves by −0.0007 with
Cliff's d −0.0019. The axis is exhausted; L1 institutional retrieval stays a
**TIE**.

No commits. Everything below is reproducible from `scratch/ordering-proto/`.

---

## The verdict in one paragraph

The premise of the hypothesis is **true**: KYC's pool stores carry almost no
`imports` edges (226 across 491 pools / 5,134 files — 0.5 % of all edges). But
the conclusion drawn from it is **false in both halves**. (1) Nothing is missing
from the *resolver*: candidate documents are shipped as single-symbol snippets
with their import lines removed, so 95 % of candidate files contain no import
statement at all — there is no import to resolve, and the query's own file is not
in the pool, which is where the edge would have to originate. (2) The
alphabetical fallback is real (86.7 % of candidate *nodes* are unranked by the
lexical index) but it does not decide the answer: because the node→file collapse
takes each file's first node, and 54.9 % of candidate *files* carry at least one
ranked node, the fallback sets only 22.8 % of gold files' positions. Replacing it
with a data-derived order changes 16.1 % of the returned top-10 lists and moves
MRR@10 by **−0.0007** (95 % CI [−0.0025, +0.0010], Cliff **−0.0019**, Holm
p 0.833). The kill criterion — |Cliff| ≥ 0.147 with Holm — is not met by two
orders of magnitude.

**Step A did not merely fail to confirm the hypothesis; it located the defect
somewhere else.** The order is noise because 86.7 % of candidate nodes never get
a lexical score at all, and the reason is one layer above the ordering: the
query tokenizer welds each import line's last word to the next line's keyword
(`from a import PathConfig\nfrom b import …` → the token `pathconfigfrom`). The
name the query asks for is destroyed at the tokenizer, before any ranker or
ordering key sees it. Measured: fixing that moves MRR@10 to 0.3761 (+0.0226) —
still under the 0.147 gate — and **costs** recall@10 (0.8347 → 0.8244), which is
the only cell KYC wins Holm-significantly against both opponents. It is recorded
here as a prototype and deliberately **not shipped**.

---

## 1. Step A — what the stores actually hold

Built with the benchmark's own adapter (`runner.KycAdapter.index`, the same
`ingest-directory` + `apply-ingest` the `kyc` adapter uses), 491 of the 500
pre-registered pools (9 are `UNSUPPORTED`, all of them inside the published
run-1 exclusion set). Stores kept under
`scratch/ordering-proto/full/pools/<qid>/kyc.sqlite3`.

| quantity | value |
|---|---|
| pools built | 491 (500 sampled, seed `20261129`, digest `fb91791e…`) |
| accepted files | 5,134 |
| symbols | 33,322 |
| edges: `contains` | 33,322 |
| edges: `calls` | 12,811 |
| edges: **`imports`** | **226** |
| edges: `references` | 0 |
| pools with ≥ 1 `imports` edge | 93 / 491 (18.9 %) |
| import refs resolved | 226 |
| import refs failed | 305 |

A first probe over 12 pools saw **zero** `imports` edges and one unresolved
import ref (`import torch`), which is why the scale-up matters: 226 edges do
exist, they are simply one per 22 files and never the edge the task needs.

### 1.1 Why the import refs that fail, fail

`unresolved_refs` where `kind = 'imports'`:

| failure reason | count | reading |
|---|---|---|
| `no_resolution` | 126 | target module is not in the pool — a third-party import (`torch`, `numpy`, `transformers`), or a sibling file the pool did not ship |
| `ambiguous_tail:2` | 69 | two symbols share the imported name's tail; the resolver refuses to guess |
| `ambiguous_exact:2` | 35 | two equal-name definitions |
| `ambiguous_exact:7` | 21 | seven equal-name definitions |
| `ambiguous_exact:6` | 18 | six |
| `ambiguous_exact:3` | 15 | three |
| `ambiguous_tail:6` / `:4` / `:3` / `:2` | 6 / 8 / 5 / 2 | tail ambiguity |
| `ambiguous_module:2` | 2 | two files claim the module path |

Every one of these is the **documented, deterministic fail-closed behaviour** of
`resolve/resolver.py` (ambiguity never guesses). None is a bug, and none is what
the hypothesis needs. The decisive fact is upstream:

| fact | value |
|---|---|
| candidate documents in the sample | 4,309 |
| documents containing **any** import statement | 214 (**5.0 %**) |
| total import lines across all candidates | 460 |
| the query's own file present in its pool | **no** — the pool is the candidate set |

RepoBench-R ships each candidate as an extracted symbol body; the file's import
block is the *query*, not a corpus file. An `imports` edge would have to run
from the querying file's import node to the candidate, and the querying file is
never in the store. **The edge the hypothesis wants is not missing because the
resolver failed; it cannot exist in this segment's corpus.** That is a property
of the segment, not a fixable defect. No resolver change was made.

## 2. Step B — the ordering defect, fixed

### 2.1 What was wrong

`_ordered_candidates` (now `service.py:1141`) ended with

```python
return sorted(candidate_ids, key=lambda node_id: (rank_order.get(node_id, len(rank_order)), node_id))
```

Every node the lexical index did not rank tied on the constant `len(rank_order)`
and fell to `node_id`, whose body is a SHA-256 digest. Measured on the 491
pools: **86.7 % of candidate nodes (33,324 / 38,456) are unranked** — only 5,132
carry a lexical score — so for most of the answer the "relevance order" was a
hash order.

### 2.2 What it is now

Ranked candidates keep the index order, unchanged. The unranked tail is ordered
by evidence, every component naming its source column:

| # | key component | source column |
|---|---|---|
| 1 | is the node's label an imported name? | `symbols.name` (projection `label`) vs the query's `from … import` / `import …` names |
| 2 | is the node's path an imported module? | `paths.path` (the `code://<path>#L<line>` provenance) vs the imported module paths |
| 3 | definition kind first | `kinds.kind` via the `symbols.kind` context tag — `class`/`function` > `method` > `constant`/`variable` > the extractor's `import:` bookkeeping |
| 4 | earlier definition first | `symbols.line` via the `#L` provenance suffix |
| 5 | stable tie-break | `node_id` — last, only ever disambiguating nodes that agree on 1–4 |

The import evidence is the Python import grammar applied to the query text, not
a heuristic: `from a.b import C, D` binds `C`/`D` from `a/b.py`; `import a.b`
binds `a/b.py` and the name `b`. No new column, no new table, no index, no
persisted score.

### 2.3 The collapse keeps the best rank

The adapter collapses node→file keeping the first occurrence, so "first
occurrence" must be "best-ranked node". That holds by construction: ranked
candidates are emitted before unranked ones, so a file's first appearance is its
best-ranked node. Verified on the pools — first-occurrence order equals
best-rank order in **60/60** probe pools — and pinned by
`tests/test_candidate_ordering.py::test_file_keeps_its_best_node_rank`.

### 2.4 Tests (TDD)

`tests/test_candidate_ordering.py`, 4 tests, RED before the change, GREEN after:

| test | pins |
|---|---|
| `test_unranked_candidates_are_not_ordered_by_node_id` | the imported name leads although its id sorts last |
| `test_imported_module_path_outranks_an_unimported_one` | `paths.path` evidence when no name matches |
| `test_unranked_tail_is_deterministic_and_a_permutation` | content-only order; never an invented or dropped node |
| `test_file_keeps_its_best_node_rank` | the collapse property the adapter relies on |

```
$ .venv/bin/pytest tests/test_candidate_ordering.py -q
4 passed in 0.74s
$ .venv/bin/ruff check src/know_your_context/service.py tests/test_candidate_ordering.py
All checks passed!
$ .venv/bin/pyright src/know_your_context/service.py
0 errors, 0 warnings, 0 informations
```

Neighbouring suites: `tests/test_candidate_ordering.py` + `test_property_retrieval.py`
+ every `tests/*retriev*`/`*rank*` suite → **509 passed**. `test_acceptance_e2e.py`
→ **48 passed, 1 deselected**.

Full suite (the Hermes-install test deselected, see below): **17,495 passed,
6 failed, 1 skipped, 1 deselected** in 54:44. All 6 are pre-existing and external
— verified by stashing this change and re-running them, with identical failures:

- `test_rss_read_path.py::test_query_knowledge_payload_is_byte_identical`
- `test_power_of_ten.py::TestRepoGate::test_real_repo_has_no_unjustified_violations`
- `tests/competitive/test_verify_materialized.py::test_real_l1_corpus_if_present`
- `test_audit_wave2_residual.py::test_production_relearn_backup_covers_generation`
- `test_hardware_stress.py::TestHardwareStress::test_scaling_up_1_to_10_agents`
- `test_sub35_redaction_residuals.py::test_redact_text_leaves_every_repo_doc_entropy_run_alone`

Separately, `test_acceptance_e2e.py::TestNoHermesSourceModification::test_hermes_source_tree_is_unmodified`
is deselected from the full run and also fails on the unmodified tree: the host
Hermes install at `/root/.hermes/hermes-agent` is at `9b203a66…`, not the pinned
tag `v0.22.5` (`bf0203a7…`). That is the host, not this repository.

## 3. Step C — measured on the published sample

Sample: N = 500, seed `20261129`, digest `fb91791e711a421dceff06cc40b4802cbc4d71259df7083845c842c813a2d513`
(recomputed, matches the manifest). Paired denominator **484**, the published
run-1 set. Instrument unchanged: `bench.institutional.metrics` + `stats`,
percentile bootstrap 10,000 resamples, seed `20261129`.

**Harness identity.** The rebuilt "before" arm reproduces the published baseline
to four decimals on every metric (`maxdiff 0.0000` per query), so the A/B is on
the product, not on a model of it.

### 3.1 Before/after on the same 484 queries

| metric | published | before (rebuilt) | after (ordering fix) | Δ | 95 % CI | Cliff's d | p |
|---|---|---|---|---|---|---|---|
| MRR@10 | 0.3535 | 0.3535 | **0.3529** | **−0.0007** | [−0.0025, +0.0010] | **−0.0019** | 0.833 |
| nDCG@10 | 0.4676 | 0.4676 | 0.4670 | −0.0006 | [−0.0044, +0.0032] | −0.0019 | 0.909 |
| Recall@10 | 0.8347 | 0.8347 | 0.8347 | +0.0000 | [−0.0124, +0.0124] | +0.0000 | 1.000 |
| Recall@1 | 0.1612 | 0.1612 | 0.1612 | +0.0000 | — | +0.0000 | 1.000 |
| mean normalised gold position | 0.5212 | 0.5212 | 0.5227 | +0.0015 | — | — | — |

The change is **real but inert**. 78 of the 484 top-10 lists change (16.1 %), and
per query the gold document moves **up 8 times, down 6, unchanged 388** (over the
402 queries where it is retrieved) — a coin flip, not a direction. The net is a
0.0007 MRR *decrease* well inside the CI: reordering the tail redistributes
position among documents already in the list without making the list better.

This is the number that settles the hypothesis. The tail key *does* decide which
file occupies a position in 22.8 % of pools (112 / 491 — the pools where the gold
file has no ranked node at all), so the mechanism the diagnosis suspected is
present. It simply has no net value: the evidence the key adds (is this the
imported name / imported module) is sparse — only 6.0 % of candidate symbol nodes
are literally imported names — so at the tail the key mostly ties and falls
through to kind and line, which carry no query signal.

### 3.2 Head-to-head (after-scores, Holm within opponent, 484 pairs)

| opponent | metric | KYC | opponent | Δ | Cliff's d | p | p (Holm) | reject |
|---|---|---|---|---|---|---|---|---|
| `codegraph` | MRR@10 | 0.3529 | 0.3626 | −0.0097 | −0.0140 | 0.517 | 1.000 | no |
| `codegraph` | nDCG@10 | 0.4670 | 0.4623 | +0.0047 | −0.0140 | 0.855 | 1.000 | no |
| `codegraph` | Recall@10 | 0.8347 | 0.7769 | +0.0579 | **+0.0579** | 0.00286 | **0.00858** | **yes** |
| `graphify` | MRR@10 | 0.3529 | 0.3532 | −0.0004 | +0.0139 | 0.726 | 0.726 | no |
| `graphify` | nDCG@10 | 0.4670 | 0.4465 | +0.0205 | +0.0139 | 0.143 | 0.286 | no |
| `graphify` | Recall@10 | 0.8347 | 0.7397 | +0.0950 | **+0.0950** | 9.52e-07 | **2.86e-06** | **yes** |

Power: `ADEQUATE — 484 paired samples support claims about |d| >= 0.13 at 80%
power`. The only rejections are Recall@10, exactly as in run 1 — that cell was
already won before this change and is untouched by it (+0.0000). **No new cell
is won.** MRR@10 against codegraph goes from −0.0123 to −0.0140 Cliff — i.e.
still a tie, if anything a hair worse.

### 3.3 Kill criterion, stated before the measurement

Declared in the brief and applied verbatim: *if the MRR gain does not clear
|Cliff| ≥ 0.147 with Holm, the axis is exhausted and L1 institutional is a TIE.*

| gate | required | measured | verdict |
|---|---|---|---|
| \|Cliff's d\| | ≥ 0.147 | **0.0019** | fail by 77× |
| Holm-adjusted p | ≤ 0.05 | 0.833 | fail |
| 95 % CI excludes 0 | yes | [−0.0025, +0.0010] | fail |

### 3.4 Artifact cost — 0 bytes

No schema change, no migration, no new column, index or table, no persisted
score. Verified by building the same pool store with and without the change:
`380,928 B` both ways (the sha differs between *any* two builds, including two
builds of the unmodified tree, because the event log carries ids/timestamps —
byte count is the artifact-cell quantity and it is identical). Against the
MENANG headroom of +28,808 B, the cost is 0 and the artifact cell stays
**MENANG**.

## 4. The prototype that explains the noise (not shipped)

The diagnosis pointed at the ordering. Measurement says the ordering is
downstream of the real cause.

`retrieval.tokenize` calls `sanitize_text`, which strips every `Cc` character —
including `\n` — instead of treating it as a separator. A query that is an
import block therefore welds each line's last word to the next line's keyword:

```
tokenize("from a import PathConfig\nfrom b import BaseProcessor")
  ['from','a','import','pathconfigfrom','b','import','baseprocessor']   ← today
  ['from','a','import','pathconfig','from','b','import','baseprocessor'] ← line-aware
```

`PathConfig` — the exact name the query asks for — never exists as a token, so
the candidate's own `symbols.name` cannot match it. That is why only 13.3 % of
candidate nodes get any lexical score, and why the candidate set is effectively
blind to the imported names the task is built on.

Measured as a prototype (one-line change to the term list in
`_ordered_candidates`, reverted):

| metric | before | line-terms | Δ | Cliff's d | p | 95 % CI on Δ |
|---|---|---|---|---|---|---|
| MRR@10 | 0.3535 | **0.3761** | **+0.0226** | +0.0274 | 0.148 | [+0.0040, +0.0417] |
| nDCG@10 | 0.4676 | 0.4827 | +0.0151 | +0.0274 | 0.241 | — |
| Recall@10 | 0.8347 | **0.8244** | **−0.0103** | −0.0103 | 0.261 | — |
| Recall@1 | 0.1612 | 0.1921 | +0.0310 | +0.0310 | 0.033 | — |
| mean normalised gold position | 0.5212 | **0.4956** | −0.0256 | — | — | — |

**Not shipped, for two reasons.** (1) Its MRR gain (+0.0226) is still 6.5×
under the 0.147 effect-size gate — the same order as the reranker (+0.029) and
the body index (+0.027) the loop has already rejected; three independent levers
landing at +0.02–0.03 on the same segment is the segment's ceiling, not a
coincidence. (2) It **costs** recall@10 (0.8347 → 0.8244), which is the one cell
KYC wins Holm-significantly against both opponents, and it leaves the
`retrieval.py` boundary the mission did not authorise. The honest record is that
the mechanism is now named and measured, and that it belongs to the query-terms
axis, not the ordering axis.

## 5. What this cycle establishes

1. **`imports` edges are absent by corpus construction, not by resolver failure.**
   226 edges over 5,134 files; 305 unresolved import refs, every one a documented
   fail-closed reason (`no_resolution` 126, the rest `ambiguous_*`). 95 % of
   candidate documents contain no import statement at all, and the querying file
   — the only place the wanted edge could start — is never in the pool.
2. **The alphabetical fallback was a real defect and is now fixed**, fully
   determined by named store columns, with the collapse's best-rank property
   pinned. Its measured effect is −0.0007 MRR (Cliff −0.0019, p 0.833): it
   redistributes the answer without improving it.
3. **The order is noise one layer above the ordering.** Only 13.3 % of candidate
   nodes receive a lexical score; the query tokenizer deletes newlines and welds
   `PathConfig` to `from`. Fixing that is worth +0.0226 MRR and −0.0103
   recall@10 — not a win under the decision rule, and a regression on the one
   cell the product wins.
4. **The L1 institutional retrieval axis is exhausted.** Three levers, all
   independently measured on the same 484 paired queries, all land at
   +0.02…+0.03 MRR with |Cliff| ≤ 0.04 against a required 0.147: reranker
   +0.0294, body index +0.0267, line-aware query terms +0.0226. Nothing in the
   store's columns closes a 0.48 headroom. **Verdict: TIE, not a win.**

## 6. Limits

- **One seed, one sample.** N = 500 of 15,636 queries, 484 paired. Every interval
  is a sample interval; at n = 484 the design resolves |d| ≥ 0.13 at 80 % power,
  so a true effect of +0.02 is invisible *by construction*, not shown absent.
- **The 9 `UNSUPPORTED` pools** are kyc's own `apply-ingest` failures ("no
  ingested files") on corpora whose only paths sit under a site-packages tree.
  All 9 are inside the published exclusion set, so the 484 denominator is
  unaffected; they are a product defect reported in run 1, not introduced here.
- **The line-term prototype is a prototype.** It ran through the real CLI and the
  real adapter on the real pools, but it is not shipped and the `retrieval.py`
  fix it implies needs its own cycle, its own tests, and a decision about the
  recall@10 cost.
- **Import evidence covers 6.0 % of candidate symbol nodes** (2,012 / 33,322 are
  literally imported names). Where the pool's snippets are bodies whose names the
  query never states, key 1 is uniform and the order falls through to keys 3–5.
  That is why the fallback fix is inert: the evidence it adds is real but sparse.
- **Gold is the definition site of the identifier in the removed line**, so
  identifier-shaped matching scores above chance for a reason that is not
  semantic retrieval — the same limit run 1 recorded.

## 7. Reproduce

```bash
cd /root/know-your-context
.venv/bin/pytest tests/test_candidate_ordering.py -q          # 4 passed

# Step A: build the 491 pool stores (keeps them), count edges by kind
.venv/bin/python scratch/ordering-proto/build_pools_full.py   # ~9 min, 8 workers
.venv/bin/python scratch/ordering-proto/step_a.py             # 12-pool probe

# Step C: the A/B (each arm ~4 min)
.venv/bin/python scratch/ordering-proto/measure_full.py before
.venv/bin/python scratch/ordering-proto/measure_full.py after
.venv/bin/python scratch/ordering-proto/final_tables.py
```

Artifacts: `scratch/ordering-proto/full/pools.json` (491 pool records),
`full/measure-{before,after,terms}.json`, `step_a.json`, `pools.json` (60-pool
probe set). Stores under `scratch/ordering-proto/full/pools/<qid>/`.

Note on `measure-before.json`: produced by reverting **only** the ordering hunk
in `service.py` and re-running the identical harness on the identical stores,
then restoring it — so the two arms differ by exactly the change under test.
