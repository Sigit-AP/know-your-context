# Zero-byte reranker over KYC's own candidate set — prototype and out-of-fold measurement

Status: **prototype, measured, NEGATIVE against codegraph.** No `src/` change, no
commit. Everything below comes from `scratch/rerank-proto/**` and the published
run-1 artifacts; the commands are in §12 so the numbers can be reproduced.

Level: L1 (RepoBench v1.1 python). Segment `repobench-v1.1-python`, sample N = 500,
seed `20261129`, sample digest `fb91791e711a421d`. Loop steps 3-5 (research →
plan → prototype). This is **not** a merge proposal.

---

## 1. The opening, restated as a measurement problem

KYC retrieves the gold document in the top 10 for 83% of queries but ranks it
first only 16% of the time. Since MRR@10 ≤ Recall@10, at most `Recall@10` of MRR
is reachable by reordering alone — 0.8347 here against a current 0.3535.

Two consequences that decide the whole prototype:

* **Every gain available to a reranker is bounded by 0.4812.** A reranker cannot
  reach a document the candidate list never contained: 80 of 484 queries
  (16.5%) are unrecoverable misses.
* **The candidate list is small.** KYC returns 6.72 candidates per query on
  average (3,253 candidate rows over 484 queries); 8 queries return nothing and
  6 return a single candidate. "Rerank the top 10" is, in practice, "reorder
  about five documents".

---

## 2. Reproduction of the baseline, before any change

Recomputed from the published raw rows, not from the report:

```text
$ .venv/bin/python scratch/rerank-proto/build_data.py
paired n = 484
metric             kyc    graphify   codegraph
mrr@10          0.3535      0.3532      0.3626
ndcg@10         0.4676      0.4465      0.4623
recall@1        0.1612      0.1715      0.1694
recall@5        0.6198      0.6074      0.6405
recall@10       0.8347      0.7397      0.7769
map@10          0.3535      0.3532      0.3626
```

Identical to `docs/institutional/repobench-run1.md` §Results on all six metrics
and all three products. The evaluation harness re-checks it a second time by
scoring the product's original order through the same code path
(`harness identity check: mrr@10 0.3535 ndcg@10 0.4676 recall@10 0.8347`).
No baseline number in this document is retyped from a report.

Coverage of the prototype: 484 paired queries, 3,253 candidate rows, 362
repositories.

---

## 3. What the reranker is allowed to see

### 3.1 Features and the store surface each one reads

The pool directory for each query was materialised with the benchmark's own
`runner.materialise()` and ingested with the same CLI the `kyc` adapter uses
(`ingest-directory` → `apply-ingest --no-rebuild`), so the store inspected here
is the store the product built for that query. Every feature is a pure function
of (query text, candidate's position in KYC's own answer, rows that store
already has).

| # | Feature | Definition | Source (table.column) | Status |
|---|---|---|---|---|
| 1 | `name_exact_in_query` | symbol name appears word-bounded in the query | `symbols.name` | **constant 1.0** |
| 2 | `name_token_cov` | share of name tokens present in the query | `symbols.name` | **constant 1.0** |
| 3 | `name_len` | `len(symbols.name)` | `symbols.name` | varies |
| 4 | `body_use` | count of identifier uses in the masked file body (import lines stripped), capped at 5 | query text only (`QueryRequest.purpose`) | varies |
| 5 | `body_call` | identifier followed by `(` in the body | query text only | varies |
| 6 | `body_attr` | identifier followed by `.` in the body | query text only | varies |
| 7 | `import_pos` | 1/(index of the import line naming it) | query text only | varies |
| 8 | `seg_token_cov` | share of path tokens present in the query | `paths.path` | varies |
| 9 | `stem_in_query` | file basename appears in the query | `paths.path` | varies |
| 10 | `module_imported` | candidate's module path is an import line's target | `paths.path` + query | varies |
| 11 | `path_depth` | number of path segments | `paths.path` | varies |
| 12 | `syms_in_file` | symbols extracted from the candidate's file | `symbols` GROUP BY `path_id` | varies |
| 13 | `kind_bonus` | codegraph's kindBonus table at `retrieval_v2/scoring.py` | `kinds.kind` | varies |
| 14-17 | `is_class`, `is_function`, `is_method`, `is_constant` | one-hot of `kinds.kind` | `kinds.kind` | `is_method` **constant 0** |
| 18 | `degree_norm` | node degree (in + out) over `max` in pool | `graph_edges.source_pk/target_pk` | varies |
| 19 | `indeg_norm` | in-degree over `max` in pool | `graph_edges.target_pk` | varies |
| 20 | `rank_inv` | 1/(position in KYC's own answer) | the product's answer, no storage | varies |
| 21 | `in_pool` | candidate's (path, name) joins a `symbols` row | `symbols` join | varies (95.05% true) |

Nothing is invented: there is no new column, no new table, no new index and no
persisted score. Feature 18/19 are the only ones that cost work at query time
(a `COUNT(*) ... GROUP BY` over `graph_edges`), which is CPU, not bytes.

**Three features are dead on this segment, and that is a finding, not a bug:**

* `name_exact_in_query` and `name_token_cov` are **1.0 for every candidate of
  every query**. RepoBench's query is the import block plus the masked file, and
  the candidate set *is* that import list — so every candidate's name is, by
  construction, present in the query. Query-token ↔ symbol-name overlap cannot
  discriminate here.
* `is_method` is **0 for every candidate** (kinds observed: `class` 53.6%,
  `function` 34.1%, `constant` 7.4%, unknown 4.9%). The pool's snippets are
  top-level symbols; methods never enter the candidate set.

### 3.2 Cross-validation design

* 5 folds, **grouped by repository** (362 repos): a repo's queries are wholly in
  one fold. Verified: 0 queries appear in both train and test; 0 repos span
  folds (`verify.py`).
* Model: L2-penalised logistic regression on binary relevance, fitted with
  Newton-Raphson on the training folds only, features standardised on training
  statistics. Held-out folds see predictions, never labels.
* Metric computed on the held-out fold's **out-of-fold** scores only, for all
  484 queries; the 8 empty candidate lists stay in the denominator as misses.
* Intervals: percentile bootstrap, 10,000 resamples, seed `20261129`, over the
  484 paired per-query values (`bench/institutional/stats.py`, unchanged).
* Tests: paired Wilcoxon signed-rank, Cliff's delta, Holm — the same instrument
  the run-1 report used, so the effect-size gate (|Cliff| ≥ 0.147) is the same
  gate.

Feature sets were declared before evaluation and all are reported:

| set | contents |
|---|---|
| `rank_prior_only` | `rank_inv` (control: must reproduce the baseline exactly) |
| `store_only` | the 15 store-derived features: 1-3 and 8-19 |
| `query_only` | features 1-10 (name, query-body and path-overlap, no graph/kind) |
| `all_no_rank_prior` | every non-prior feature |
| `all` | all 21 |

---

## 4. Out-of-fold results

### 4.1 Per fold — `store_only`, pointwise logistic

| fold | train rows | test rows | repos | positives | rerank MRR@10 | kyc MRR@10 | delta |
|---|---|---|---|---|---|---|---|
| 0 | 2602 | 651 | 72 | 87 | 0.3619 | 0.3770 | −0.0151 |
| 1 | 2602 | 651 | 73 | 83 | 0.4729 | 0.3644 | **+0.1085** |
| 2 | 2602 | 651 | 73 | 74 | 0.3193 | 0.3041 | +0.0152 |
| 3 | 2603 | 650 | 72 | 82 | 0.4261 | 0.3810 | +0.0451 |
| 4 | 2603 | 650 | 72 | 78 | 0.3635 | 0.3702 | −0.0067 |

The fold deltas range over **0.1236** (fold sd 0.0500) against a pooled effect of
+0.0294. Two folds lose. This is the single most important table in the
document: whatever the pooled number says, the effect is not uniform.

### 4.2 Pooled, all feature sets (out-of-fold, 484 queries)

| feature set | MRR@10 [95% CI] | nDCG@10 | Recall@10 | delta vs kyc [95% CI] |
|---|---|---|---|---|
| `rank_prior_only` (control) | 0.3535 [0.3250, 0.3833] | 0.4676 | 0.8347 | +0.0000 [+0.0000, +0.0000] |
| `store_only` | **0.3829** [0.3525, 0.4138] | 0.4909 | 0.8347 | **+0.0294** [−0.0005, +0.0587] |
| `query_only` | 0.3817 [0.3521, 0.4126] | 0.4896 | 0.8347 | +0.0282 [−0.0034, +0.0606] |
| `all_no_rank_prior` | 0.3817 [0.3519, 0.4126] | 0.4897 | 0.8347 | +0.0282 [−0.0010, +0.0573] |
| `all` (21 features) | 0.3670 [0.3378, 0.3972] | 0.4780 | 0.8347 | +0.0135 [−0.0085, +0.0359] |

The control set reproduces the baseline to four decimals, which is what makes
the rest of the column trustworthy. Recall@10 is identical in every row, as it
must be — a reranker reorders the set, it cannot change it (verified for all
2,420 scored lists: 2,420/2,420 identical).

**Adding features hurts.** `all` (21 features) is worse than `store_only` (15) and
`all_no_rank_prior` (20). The pooled `store_only` delta CI includes zero at
95%.

### 4.3 A second model class, because one loss is not the last word

Pointwise log-loss is not MRR. A pairwise (RankNet-style) logistic fit — each
relevant/non-relevant pair inside a query is one example on the feature
difference — was run through the identical folds:

| model | set | MRR@10 [95% CI] | delta vs kyc [95% CI] | recall@1 |
|---|---|---|---|---|
| pointwise | `store_only` | 0.3829 [0.3525, 0.4138] | +0.0294 [−0.0005, +0.0587] | 0.1880 |
| pairwise | `store_only` | 0.3861 [0.3556, 0.4167] | +0.0326 [+0.0025, +0.0634] | 0.2004 |
| pairwise | `all_no_rank_prior` | 0.3870 [0.3562, 0.4175] | +0.0334 [+0.0016, +0.0640] | 0.2004 |

The pairwise `store_only` delta is the only cell in the whole grid whose 95% CI
excludes zero — and §4.4 shows why it must not be quoted as the result.

### 4.4 Fold-seed sensitivity — the number that decides what may be claimed

Five different grouped fold assignments (same data, same model, seeds
`20261129, 7, 13, 101, 2024`), delta in MRR@10 vs the fixed baseline:

| set | pointwise deltas | spread | pairwise deltas | spread |
|---|---|---|---|---|
| `store_only` | +0.0294 +0.0324 +0.0324 +0.0330 +0.0308 | **0.0036** | +0.0326 +0.0191 +0.0144 +0.0022 +0.0067 | **0.0304** |
| `query_only` | +0.0282 +0.0265 +0.0311 +0.0216 +0.0321 | 0.0106 | +0.0265 +0.0400 +0.0104 +0.0215 +0.0238 | 0.0296 |
| `all_no_rank_prior` | +0.0282 +0.0212 +0.0246 +0.0242 +0.0266 | 0.0070 | +0.0334 +0.0543 +0.0153 +0.0256 +0.0275 | 0.0390 |
| `all` | +0.0135 +0.0064 +0.0197 +0.0103 +0.0203 | 0.0139 | +0.0285 +0.0570 +0.0117 +0.0338 +0.0187 | 0.0453 |

Read plainly: the pointwise `store_only` effect is **stable at +0.029…+0.033
whatever the fold split**; the pairwise `store_only` effect, the one whose CI
looked clean, swings from +0.002 to +0.033 and its best seed is the one that was
declared. **The clean-looking CI was fold luck.** Quoting the pairwise cell as
the result would be exactly the error this prototype exists to avoid.

L2 had no material effect (0.1 / 1 / 10 all within 0.0015 MRR).

### 4.5 In-sample vs out-of-fold

`all`, fitted and scored on every row: **MRR@10 0.3788**. Out-of-fold: **0.3670**.
The model memorises about 0.012 of MRR — small, because 21 features over 2,602
rows is not a wide model. The gap is not the problem here; the ceiling of the
features is.

---

## 5. The ceiling, and how much of the gap is actually closed

| quantity | value |
|---|---|
| kyc baseline MRR@10 | 0.3535 |
| perfect rerank inside the retrieved set (= Recall@10, exactly) | 0.8347 |
| headroom | 0.4812 |
| best stable OOF (pointwise `store_only`) | 0.3829 → closes **+0.0294 = 6.1%** |
| best unstable OOF (pairwise `store_only`) | 0.3861 → closes +0.0326 = 6.8% |

**The reranker closes about 6% of the headroom, and 94% of the gap survives.**
The 80 queries whose gold is absent from the candidate list are untouched, and
the 84 queries where gold sits at rank 2 are the ones a reranker should be able
to fix — and the reranker moves 13 of them to the top (recall@1 0.1612 →
0.1880 on 484 queries, i.e. 78 → 91).

---

## 6. Head-to-head against both opponents, on the same 484 queries

`store_only`, pointwise, out-of-fold. Holm across the four cells.

| opponent | metric | kyc+rerank | opponent | delta | Cliff's d | p | p (Holm) | reject |
|---|---|---|---|---|---|---|---|---|
| `codegraph` | mrr@10 | 0.3829 | 0.3626 | +0.0203 | **+0.0365** | 0.268 | 0.268 | no |
| `codegraph` | ndcg@10 | 0.4909 | 0.4623 | +0.0285 | +0.0365 | 0.0794 | 0.159 | no |
| `graphify` | mrr@10 | 0.3829 | 0.3532 | +0.0296 | +0.0619 | 0.0508 | 0.152 | no |
| `graphify` | ndcg@10 | 0.4909 | 0.4465 | +0.0443 | +0.0619 | 0.00433 | **0.0173** | yes |

Power: `ADEQUATE — 484 paired samples support claims about |d| >= 0.13 at 80% power`.

**Against codegraph: NO CLAIM.** The point estimate favours the reranked
product by +0.0203 MRR, but Cliff's d is **+0.0365** — a quarter of the 0.147
gate — and Holm p is 0.268. This is not a win, and it is not a tie either: it is
a difference this design cannot defend, which is the same verdict run 1 reached
for the unreranked product.

**Against graphify** one cell clears Holm (nDCG@10, p = 0.0173) but its Cliff's d
is +0.0619, well under the 0.147 effect-size gate. Under the repository's own
decision rule (`ADEQUATE` power **and** Holm-significant **and** |d| ≥ 0.147)
that is **not a WIN**.

The mission's question — does KYC+rerank beat codegraph's 0.3626 with
|Cliff| ≥ 0.147 and Holm-corrected p — is **no** on both halves.

---

## 7. Diagnosis: why reranking does not close the gap

Three measurements explain the shortfall, and they point at a different fix than
"better reranker".

**(a) KYC's ordering inside its own list carries no signal — it is slightly
worse than random.** Mean normalised gold position (rank/(n+1)) over the 404
queries where gold was retrieved:

| product | mean normalised gold position | reading |
|---|---|---|
| `kyc` | **0.521** | ordering is anti-informative |
| `graphify` | 0.505 | ~random |
| `codegraph` | 0.492 | ~random |

A ranker that simply **reverses** KYC's order scores MRR@10 0.3820 — better than
the product's own 0.3535 and about equal to the fitted reranker's 0.3829. The
reranker is not adding understanding; it is replacing a near-random order with a
weakly informative one.

**(b) The best single feature matches or beats the fitted model.**

| reference ranker (no fitting at all) | MRR@10 |
|---|---|
| `syms_in_file` descending (prefer candidates from symbol-dense files) | 0.3889 |
| `body_use` descending (identifier used more in the masked body) | 0.3858 |
| `degree_norm` descending (higher-degree candidate) | 0.3824 |
| reverse original order | 0.3820 |
| fitted pointwise `store_only` (15 features) | 0.3829 |

A 15-feature model lands between one-feature rules. That is the signature of a
feature set that has one usable dimension (file/candidate "size and centrality")
and no second one. Note also that these single-feature numbers are **post-hoc
selections from 42 (feature × direction) alternatives** — they are upper bounds,
not results, and are reported only as a ceiling on what these columns contain.

**(c) The identifier-overlap features are degenerate by construction.** Every
candidate is an imported name, so name↔query overlap is 1.0 everywhere (§3.1).
The only query-side signal with real variance is whether the identifier is *also
used* in the masked body (`body_use`), and it is worth about +0.03 MRR on its
own — the same as the whole model.

**Consequence for the loop.** The minus is not "we lack a reranker"; it is
"the candidate list is ordered by a lexical index whose order does not survive
the node→file collapse, and the store holds nothing more about a candidate than
its name, kind, path and edge degree". A fix in the reranker cannot manufacture
the missing signal. It has to come from the retrieval side (order by the symbol
that matched, not by whichever node of that file happened to score highest).

Re-running one query against the same store shows the mechanism directly: the ranked node list opens
with `method:` and `module:` nodes (`method:9ec74ee1…`, `module:1184ce25…`), and
the adapter collapses nodes to files keeping the first occurrence — so a file's
position is set by a module or method node's lexical score, not by the candidate
symbol the benchmark asks about. That is a real product observation, reported as
such, and it is where the 0.48 of headroom actually lives.

---

## 8. Artifact cost

| item | cost |
|---|---|
| new store column / table / index | **none** |
| persisted embeddings or vectors | **none** |
| feature values | computed at query time from rows already in `symbols`/`kinds`/`paths`/`graph_edges` |
| fitted weights, if persisted as JSON | **858 bytes** (470 compressed) for 21 features + 21 means + 21 stds |
| if instead compiled in as constants | 0 bytes of store |

The 0-byte claim therefore holds for the features. It holds for the weights only
if they are source constants; persisting them as a table row would add 858 bytes
once, which is negligible but not zero and should not be called zero.

The one honest cost is CPU: `degree_norm`/`indeg_norm` need `COUNT(*) ... GROUP
BY` over `graph_edges` per query unless a degree column is maintained. That is
time, not bytes — and it is why a set carrying no graph feature at all
(`query_only`) is reported beside it, so a reader can see the gain without them.

---

## 9. The smallest product change it would require (named, not implemented)

Not proposed for merge — recorded so the next cycle knows the shape.

| # | File | Change |
|---|---|---|
| 1 | `src/know_your_context/retrieval_v2/rerank.py` *(new, ~60 lines)* | pure function `rerank(query_text, candidates, store_counts) -> list[node_id]`; the 21 coefficients as module constants |
| 2 | `src/know_your_context/service.py` `_ordered_candidates` (L1038) | apply the reranker to `ordered_ids` before returning, keeping the existing `(rank_order, node_id)` tie-break as the fallback |
| 3 | `src/know_your_context/service.py` `_rank_code_index_symbols` (≈L948) | same ordering applied to the code-index fallback list, so both routing paths agree |
| 4 | `tests/` *(new)* | pin: permutation-only (never invent a node), determinism, empty-list behaviour, and the golden order for one pool |

No schema change, no migration, no new artifact. `store.py` and
`migrations/versions/` are untouched, so the schema-parity invariant is not
engaged.

**Do not do this on the strength of this prototype.** The expected gain is
+0.03 MRR (6% of the gap), it is invisible against codegraph, and the per-fold
spread (sd 0.050) is larger than the pooled effect itself.

---

## 10. What would change the verdict

The negative result is specific, not general. These are the untested
hypotheses the loop should pick up next, in order of expected value:

1. **Order by the matched symbol, not the matched file.** The mechanism in §7(a)
   says the current order is dominated by module/method nodes. Re-ordering *at
   node level* (before the node→file collapse the adapter performs) is a
   different experiment from this one and is the one the diagnosis supports.
   **Tested in cycle 3 — see `ordering-fix.md`.** The ordering defect was real
   (86.7 % of candidate nodes fell to an ascending-`node_id` tie-break) and was
   fixed with a data-derived key; measured on the same 484 pairs it moves MRR@10
   by −0.0007 (Cliff −0.0019, p 0.833). Recomputed here: `mean normalised gold
   position` is **0.5212, not 0.521** as a 0-to-1 ratio — the two agree once the
   1-based `rank/(n+1)` convention is applied, and the "worse than random"
   reading was an artefact of mixing the conventions. The order is uninformative,
   not anti-informative.
2. **A candidate-set feature the store does not have: import-graph distance**
   from the query's import block to the candidate's module. `graph_edges` holds
   `calls`/`contains` today; an import/`refs` edge would give the reranker the
   second dimension it is missing.
   **Tested in cycle 3 — see `ordering-fix.md`.** 226 `imports` edges exist across
   491 pools (5,134 files), and 95 % of candidate documents carry no import
   statement at all: the edge cannot be minted on this segment because the
   importing file is the query and is never in the pool. Dead as a fix; the
   relation lives in the query text instead.
3. **Use the snippet body as text, not as an identifier count.** The pool is
   indexed by KYC and the bodies are on disk at ingest; a body-vs-body lexical
   score (BM25 over the same bytes) would cost an index, so it is out of the
   zero-byte scope — but it is the obvious next measurement.

Cycle 3 also found the cause §7(a) missed, recorded in `ordering-fix.md` §4: the
query tokenizer deletes newlines (`retrieval.tokenize` → `sanitize_text` strips
`Cc`), welding each import line's last word to the next line's `from`, so
`PathConfig` reaches the index as `pathconfigfrom` and the candidate's own name
can never match. Prototyping line-aware terms moved MRR@10 to 0.3761 (+0.0226,
still 6.5× under the 0.147 gate) and *lowered* recall@10 by 0.0103, so it was not
shipped. That is the query-terms axis, and it belongs to its own cycle.

---

## 11. Limits (stated, not excused)

* Sample: 484 of 15,636 queries, one seed. Every interval is a sample interval.
* The reranker was evaluated **inside** KYC's candidate set. It cannot recover
  the 80 unrecoverable queries and does not try; its ceiling is 0.8347.
* The candidate set here averages 6.72 documents, not 10 — the benchmark's
  `retrieval_depth` is a maximum, not a guarantee.
* 4.9% of candidates do not join a `symbols` row by (path, name); they receive
  `kind = unknown`, degree 0. This is a property of the shipped snippets, not a
  bug introduced here, but it flattens three features for those rows.
* Gold is the definition site of the identifier in the removed line, so
  identifier-shaped signals score above chance for a reason that is not semantic
  retrieval (same limit as run 1).
* Fold-seed sensitivity is reported for exactly this reason: at n = 484 the
  standard error of a paired MRR difference is ≈ 0.015, so anything below 0.03 is
  noise in this design.

---

## 12. Reproduce

```bash
cd /root/know-your-context
.venv/bin/python scratch/rerank-proto/build_data.py       # extraction + baseline reproduction
.venv/bin/python scratch/rerank-proto/build_features.py   # ingests 484 pools, writes features.json (~8 min)
.venv/bin/python scratch/rerank-proto/eval_rerank.py      # out-of-fold grid, CIs, head-to-head
.venv/bin/python scratch/rerank-proto/eval_pairwise.py    # second model class
.venv/bin/python scratch/rerank-proto/seed_delta.py       # fold-seed sensitivity
.venv/bin/python scratch/rerank-proto/feature_audit.py    # per-feature variance + single-feature rankers
.venv/bin/python scratch/rerank-proto/order_check.py      # normalised gold position per product
.venv/bin/python scratch/rerank-proto/diagnostics.py      # seeds, L2, coefficients, one-feature rules
.venv/bin/python scratch/rerank-proto/final_tables.py     # the markdown tables above
.venv/bin/python scratch/rerank-proto/final_numbers.py    # single-feature CIs, weight bytes
.venv/bin/python scratch/rerank-proto/verify.py           # permutation / leakage / determinism checks
```

Artifacts: `scratch/rerank-proto/data/{queries,features,oof,pairwise}.json`,
pool corpora under `scratch/rerank-proto/pool/`, per-query stores under
`/tmp/rerank-stores/` (regenerable by `build_features.py`).

Verification pass, quoted:

```text
1. reranked lists are permutations of the source list: 2420 lists checked, OK
2. recall@10 unchanged by reranking: 2420/2420 identical
3. repositories split across folds: 362 repos, sizes [72, 73, 73, 72, 72], overlap=False
4. queries seen in both train and test: 0
5. fold map reproducible from seed: True
```

---

## 13. Verdict

**The reranker does not close the gap.** Out-of-fold, grouped by repository, the
most stable configuration moves MRR@10 from 0.3535 to 0.3829 (+0.0294, 95% CI
[−0.0005, +0.0587]) — 6.1% of the 0.4812 headroom — and against codegraph's
0.3626 it is +0.0203 with Cliff's d +0.0365 and Holm p 0.268. That is not a
significant effect, is not within a factor of four of the 0.147 effect-size gate,
and would not change the run-1 decision rule's answer.

Negative, and specific: the features the store can supply reduce to one usable
dimension, name-overlap is degenerate by construction on this segment, and the
order being reranked is itself uninformative (mean normalised gold position
0.521). The next cycle should attack the ordering at node level and the missing
import-graph edge, not the reranker.
