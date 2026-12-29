# Candidate aggregation (lever H) — implementation, tests, and what is still not measured

Status: **implemented in product code, tested, not benchmarked.** No commit, no
threshold moved, no 36-instance run.
Binding: `docs/plans/LEVEL-LOOP-V4.md` §3 (steps 2–4) and §5;
`docs/frameworks/records/decision-candidate-aggregation.json` (written first, at
2026-11-30T03:53:04Z, before `src/` changed);
evidence: `docs/institutional/candidate-generation-cycle2.md` §3–§5; ledger
L-017…L-021; `.superpowers/finish-loop/LOOP-V4-STATE.json`.

## §1. What changed, and what deliberately did not

| file | change |
|---|---|
| `src/know_your_context/service.py:1253-1276` (`_ordered_candidates`) | keeps the candidate set exactly as shipped (same window, same `max_nodes` seed budget, same `primary_root_of` skip) and replaces only the *ordering*: admitted ranked nodes are grouped by their `code://` path, each file is scored by the **sum** of its nodes' idf scores, and **one node per file** is emitted |
| `src/know_your_context/service.py:1158-1229` (`_aggregate_candidates`) | new, ~70 lines: the grouping, the sum, the representative choice, the tail |
| `src/know_your_context/service.py:1143-1156` (`_code_location`) | new, one parser for `code://<path>#L<n>`, shared by the aggregation and `_candidate_sort_key` (which previously parsed the same string inline) |
| `src/know_your_context/service.py:1405-1547` (`_fit_results_to_budget` / `_build_query_response`, plus `trim_builds` at 436 and `_TRIM_VERIFY_STEPS` at 268) | the trim-loop cost fix (§3) |
| `tests/test_candidate_aggregation.py` | 12 tests, one per claim |
| `docs/frameworks/records/decision-candidate-aggregation.json` | the §5 decision block, timestamped before the code change |

Not touched, by instruction and by evidence: `max_nodes`, `max_edges`,
`max_refs` (L-021), the `primary_root_of` gate (measured inert — 0 blocked hits
in five instances), ingest, projection, artifact layout, the token estimator,
`QueryRequest`, every threshold, and anything persisted.

### The ordering rule, precisely

1. Every admitted candidate that the lexical index ranked contributes
   `hit.score` (a `Decimal`) to its file's total. Nodes are summed in rank
   order, so the sum is exact and order-free.
2. Files are ordered by `(-sum, -earliest hit rank, path)` — a total order.
   A ranked node with no `code://` path is its own singleton group, so a
   knowledge node is never merged with anything and never silently dropped.
3. One node per file is emitted: the file's best-**symbol** node. A `module:`
   branch node carries the file's own label and can outscore the class inside
   it, but the response's unit is a symbol, so any scored non-branch node takes
   the slot.
4. The unranked tail keeps the evidence order it already had
   (`_candidate_sort_key`), minus nodes whose file is already represented.

The prototype scored nodes whose admitted set it had already widened; the port
does not widen anything. That is the whole difference between the killed `G`
lever and this one (§4.4 of the cycle-2 evidence).

## §2. Tests — what each one pins

`tests/test_candidate_aggregation.py`, 12 passed:

| test | claim |
|---|---|
| `test_one_node_per_file_is_emitted` | two scored nodes in one file collapse to one entry; the sibling file still appears |
| `test_one_node_per_file_applies_to_the_unranked_tail_too` | a tail node whose file is already represented is not re-emitted |
| `test_a_branch_node_never_represents_its_file_when_a_symbol_does` | a `module:` node scoring 9.0 loses the slot to a `class:` at 2.0 |
| `test_a_node_without_a_source_path_is_never_grouped` | `context://` knowledge nodes keep their own slot |
| `test_two_mediocre_matches_outrank_one_slightly_better_match` | 3.9 + 3.9 = 7.8 beats 7.7 — the sum is real, not the max |
| `test_sum_uses_only_admitted_nodes` | a 100.0 hit outside the candidate set cannot raise a file's score |
| `test_aggregation_is_order_independent` | forward, reversed and repeat runs give the same list |
| `test_tiebreak_is_deterministic_across_runs` | five runs, one answer; ties break on earliest hit rank |
| `test_path_breaks_a_tie_between_equal_rank_and_equal_sum` | the path is the last key, so the order is total |
| `test_trim_search_is_skipped_when_the_payload_fits` | `trim_builds == 1` when the untrimmed payload fits |
| `test_trim_search_costs_logarithmically_in_payload_builds` | 48 results, over budget: builds ≤ `1 + ceil(log2 48) + 4`, trimmed |
| `test_trim_keeps_the_longest_fitting_prefix` | the search keeps exactly the prefix the shipped drop-one-at-a-time loop kept |

The work counter is `KnowledgeService.trim_builds`: full canonical payload
builds spent fitting the last response. It is a count, not a clock, so the test
cannot flake on a loaded host.

### Reproducibility on the five recorded instances (product path, no metric)

`scratch/candidate-proto/determinism_port.py` runs the same query twice per
instance and hashes the canonical payload with only invocation-time fields
masked (`audit_event_id`, recommendation `expiry` — the mask
`tests/test_l1_latency.py` already uses):

| qid | results | tokens (budget 8,192) | trim builds | two runs identical |
|---|---|---|---|---|
| pallets/flask | 58 | 3,761 | 1 | yes |
| psf/requests | 41 | 2,935 | 1 | yes |
| pydata/xarray | 80 | 4,938 | 1 | yes |
| sphinx-doc/sphinx | 104 | 6,215 | 1 | yes |
| mwaskom/seaborn | 85 | 5,259 | 1 | yes |

All five fit the shipped budget, so the trim search is never entered on them —
the skip is not a micro-optimisation, it is the common case.

## §3. The trim-loop defect — before and after

`service.py:1321-1353` (pre-change) dropped one result per iteration and
re-serialised the whole canonical payload each time. On the 330-result
prototype case that was 2,478 ms against 82 ms untrimmed
(`candidate-generation-cycle2.md` §4.5).

The port replaces the loop with `_fit_results_to_budget`:

* **build once**; if the payload fits, that build is the answer (0 search
  builds) — the case the mission asked to skip;
* otherwise **binary search** the largest fitting prefix (≈log2 n builds),
* then a **bounded upward check** (`_TRIM_VERIFY_STEPS = 4`) because the
  `truncated` flag and the recommendation block make the size function only
  practically monotone.

Measured with `scratch/candidate-proto/trim_cost_port.py`, which runs the
shipped linear strategy and the ported search over the *same* candidate list and
the *same* builder, so only the search strategy differs:

| qid | budget | results | linear builds → ms | search builds → ms | same prefix kept |
|---|---|---|---|---|---|
| sphinx | 4,096 | 104 | 44 → 160.7 ms | 9 → 25.4 ms | yes (61) |
| sphinx | 2,048 | 104 | 93 → 302.0 ms | 8 → 15.7 ms | yes (12) |
| xarray | 2,048 | 80 | 63 → 191.6 ms | 9 → 25.1 ms | yes (18) |
| xarray | 4,096 | 80 | 14 → 46.5 ms | 9 → 33.2 ms | yes (67) |
| flask | 2,048 | 58 | 35 → 80.9 ms | 8 → 13.6 ms | yes (24) |
| requests | 2,048 | 41 | 13 → 47.7 ms | 8 → 38.4 ms | yes (29) |

At the shipped 8,192-token budget every one of these instances fits untrimmed
and both strategies spend exactly one build (4.0–4.7 ms). Worst measured case
improved from 302.0 ms / 93 builds to 15.7 ms / 8 builds on the same answer.
The 2,478 ms / 82 ms pair is quoted from the recorded prototype run, not
re-measured here — the instance that produced it (`G`, 330 results) no longer
exists in the product path, because H emits one node per file.

The `code_index_fallback` lane (`_finalize_code_index_query`) has the same
loop shape and was **left alone**: no evidence implicates it, and it is capped
at `_CODE_INDEX_FALLBACK_MAX_RESULTS = 16`, where a linear trim is ≤16 builds.
Recorded here so the next reader does not mistake the omission for an oversight.

## §4. Regression sweep — exact counts

### What was run to completion

The named wide sweep, **before** the change and **after** it, same command:

```
.venv/bin/pytest -q tests/test_retrieval*.py tests/test_service*.py \
    tests/test_webview*.py tests/test_candidate_ordering.py \
    tests/test_projection_dangling_edges.py \
    bench/institutional/test_runner.py bench/institutional/test_swebench.py

before: 1065 passed in 82.68s   (exit 0)
after:  1065 passed in 84.63s   (exit 0)
```

Note: `tests/test_ordering*.py` does not exist in this repo — the file is
`tests/test_candidate_ordering.py`, which is included above.

Focused suites, after the change:

```
.venv/bin/pytest -q tests/test_candidate_aggregation.py tests/test_service.py \
    tests/test_service_lifecycle.py tests/test_service_relearn_api.py \
    tests/test_candidate_ordering.py
64 passed in 12.37s   (exit 0)
```

12 of those 64 are the new file; the other 52 are the pre-existing service and
ordering suites. Named-suite total across the two runs: **1,065 + 12 = 1,077
passed, 0 failed.**

### What was NOT run to completion

`pytest -q tests/` (the whole tree) was started and **did not finish**; it was
killed after ~55 minutes of wall time, stuck inside
`tests/test_ingest_retry_sweep.py::test_l1_ingest_wall_and_artifact_gates`,
which whole-tree-ingests `django__django` and had already produced 9 failures
in other, unrelated files (`bandit`/`bench`-sweep style tests outside this
change's scope) before reaching the stuck test. **No count from that run is
quoted anywhere as a result.** It is reported here as an unfinished run, and the
full `tests/` sweep remains the parent's to commission.

The RepoBench-facing tests are `tests/test_projection_dangling_edges.py`,
`tests/test_candidate_ordering.py`, `bench/institutional/test_runner.py` and
`bench/institutional/test_swebench.py` — all included above, all green.
`.venv/bin/python bench/institutional/repobench.py --render-only` exits 0.

Engineering gates, exit codes quoted:

| command | exit |
|---|---|
| `ruff check src tests` | **0** — "All checks passed!" |
| `ruff check src/know_your_context/service.py tests/test_candidate_aggregation.py` | **0** |
| `pyright src/know_your_context/service.py tests/test_candidate_aggregation.py` | **0** — "0 errors, 0 warnings, 0 informations" |
| `python tools/framework_gate.py --sweep` | **1** — one pre-existing failure, stated below |

`ruff check src tests tools bench` (the wider glob) exits **1** on 30 findings,
**all pre-existing and outside this scope**: `bench/final_manifest.py`,
`bench/institutional/swebench.py`, `bench/institutional/verify_swebench.py`,
`bench/institutional/test_swebench.py`, `bench/institutional/runner.py`,
`tools/level_gate.py`. None is a file this change touched; none is fixed here,
because widening the diff would break the "changes only what it should" claim.

`python tools/framework_gate.py --sweep` exits **1** with exactly one problem:
`decision-l1-primary-metric.json: present ... but undeclared in expected.json`.
That is pre-existing (verified before any edit, same exit, same message). This
change declares its own new record in `expected.json::non_records` so it adds no
second problem, and it does **not** declare the older one, because that record
belongs to a different decision and editing its declaration is not this task's
scope.

## §5. What is still NOT measured

This section exists so nothing below can be read as a result.

- **No 36-instance number exists.** The lever's only measurement is the
  five-instance subset in the cycle-2 evidence, and those five were chosen
  because they were run-1 misses. That is a worst-case selection; +0.400
  recall@10 there is an upper bound, not an estimate.
- **RepoBench was not re-run.** Its recorded MRR@10 (0.3535, three-way tie) is
  the cell most exposed by an ordering change, because the ordering now varies
  for *every* query. The mission's rule — "if MRR drops by more than 0.01, report
  H as a trade-off with that number" — **cannot be evaluated from the rows on
  disk**: `bench/institutional/results/repobench-run1/raw/*.jsonl` stores only
  the final ranked list, with no scores and no candidate set, so the rows cannot
  be re-ordered offline. Settling it needs a run.
- **L1 SWE-bench pairs were not re-measured.** MRR@10 0.2004 vs graphify 0.3765
  stands as recorded; H's effect on it is unknown.
- **The port is not bit-identical to the prototype.** It resolves a node's file
  from its own `code://` provenance, so a `module:` branch node counts toward
  its file; the prototype's mapper used the `nodes ⋈ symbols ⋈ paths` join with
  a basename fallback and dropped those nodes. Measured consequence on the five
  recorded instances (`scratch/candidate-proto/port_fidelity.py`):

  | qid | gold rank, prototype H | gold rank, port | file order identical |
  |---|---|---|---|
  | pallets/flask | 2 | 3 | no |
  | psf/requests | 1 | 1 | no |
  | mwaskom/seaborn | absent | absent | no |
  | pydata/xarray | absent | absent | no |
  | sphinx-doc/sphinx | absent | absent | no |

  So the port preserves 2/5 top-10 on this subset (flask 3, requests 1) but
  **flask's MRR would be 0.333, not 0.500** — the recorded `0.300` pooled MRR
  (0.500 + 1.000 over five) is therefore not the port's number either. The file
  order differs on all five instances for the same reason. Until a run settles
  it, treat `0.400 / 0.300` as the prototype's number and the port's as unknown.
- **Symbol-level quality is unmeasured.** One node per file hides multi-symbol
  context: a file whose answer is its second-best symbol now emits the best one.
  No symbol-level or "gold anywhere in the response" metric was computed.
- **The trim fix's effect on real payloads at scale is unmeasured** beyond the
  six rows in §3, all of which are single-instance, in-process, warm.
- **`pytest -q tests/` was not completed** (see §4). Everything quoted here comes
  from the named suites in §4, not from the whole tree.
- **No benchmark was run.** `bench/institutional/repobench.py --render-only`
  exits 0 and only re-renders the existing report from rows on disk; it is not a
  re-measurement of this change.

## §6. Reproduction

```bash
cd /root/know-your-context
.venv/bin/pytest -q tests/test_candidate_aggregation.py
.venv/bin/pytest -q tests/test_retrieval*.py tests/test_service*.py \
    tests/test_webview*.py tests/test_candidate_ordering.py \
    tests/test_projection_dangling_edges.py \
    bench/institutional/test_runner.py bench/institutional/test_swebench.py
.venv/bin/python scratch/candidate-proto/port_fidelity.py        # port vs prototype H
.venv/bin/python scratch/candidate-proto/trim_cost_port.py sphinx-doc__sphinx-8273 8192 4096 2048
.venv/bin/python scratch/candidate-proto/determinism_port.py     # byte-stable payloads
```