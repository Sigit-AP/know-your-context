# Dangling-edge `ProjectionValidationError` — mechanism, fix, measured skips

Segment `repobench-v1.1-python`, institutional run 1 (`bench/institutional/results/repobench-run1/`).
Two of the 500 sampled queries failed for `kyc` with `ProjectionValidationError`; both are in the
run's excluded table and in `raw/kyc.jsonl`.

| qid | pool files | status | detail (raw jsonl) |
|---|---|---|---|
| `rb-cross_file_first-00000-00064` | 3 | ERROR | `Edge 23 target 'variable:1b7d2c75…' does not match any node id; the pinned loader lost nodes on the round trip` |
| `rb-cross_file_first-00000-02603` | 3 | ERROR | `Edge 9 target 'module:784cb90c…' does not match any node id; Edge 20 source 'module:784cb90c…'` |

The runner truncates the detail to 300 characters; the real validator report is longer (see counts below).

## 1. Reproducer

The runner's candidate pools are reproducible from the pinned normalized dataset; the reproducer
materialises the exact bytes, then runs the same three CLI verbs `bench/institutional/runner.py`
(KycAdapter) runs. It is a local harness (`scratch/` is git-ignored); the durable, checked-in form of
the same reproducer is the two-file corpus in `tests/test_projection_dangling_edges.py`
(`sub/variable.py` + `sub/consumer.py`), whose failure and fix are identical.

```
.venv/bin/python scratch/repro_dangling_edge.py rb-cross_file_first-00000-00064
```

Before the fix (exit 1):

```
qid=rb-cross_file_first-00000-00064 files=3 digest=e6d66ca8f8e97b97
ingest-directory rc=0
apply-ingest rc=0
apply-ingest: files 3 | file nodes 3 | symbol nodes 24 | replayed 0 | watermark 42 | projection - | duration 76 ms
query rc=1
{"error":{"audit_event_id":null,"code":"ProjectionValidationError","message":
"generation failed the read-model validator: extraction schema: Edge 23 target
'variable:1b7d2c757040d646f73352399cf853e4' does not match any node id;
the pinned loader lost nodes on the round trip","retryable":false}}
```

Identical code and message to `raw/kyc.jsonl`; `rb-cross_file_first-00000-02603` reproduces the
second failure the same way.

A two-file minimum (no dataset needed) shows the same shape: `sub/variable.py` plus
`sub/consumer.py`, ingested with `ingest-directory corpus && apply-ingest --no-rebuild`:

```
{"error":{"code":"ProjectionValidationError","message":"generation failed the read-model validator:
extraction schema: Edge 13 target 'variable:fd3b67815402d775cdfc1f765b2cc3bd' does not match any node id;
the pinned loader lost nodes on the round trip","retryable":false}}
```

That two-file corpus is the regression fixture in `tests/test_projection_dangling_edges.py`.

## 2. Mechanism

Not an extractor emitting an edge to a symbol that failed to extract: the store holds every node and
every relation the queries needed (`nodes` count 35, `edges` 34 for `…00064`; 38/37 for `…02603`), and
the extraction passes the build gate (`validate_extraction_strict` returns no errors). The node is lost
**between the build gate and the artifact write**, by the node-id migration inside Graphify's builder.

Chain, with the two lines that disagree:

1. `src/know_your_context/projection.py:1090` (pre-fix) stamped **every** node `_origin: "semantic"`, including
   the deterministic code-index nodes (`module:`, `class:`, `method:`, `variable:`, `constant:` …),
   whose ids come from `src/know_your_context/ingest/apply.py` (`node_id` = `<kind>:<sha256[:32]>`).
2. `GraphifyAdapter.build_graph` (`src/know_your_context/graphify_adapter.py:322-326`) hands the
   extraction to `graphify.build.build_from_json`, which runs its legacy-id migration
   `_semantic_id_remap` (graphify #1504) on every non-AST node: it re-derives the id from
   `source_file` and treats an id that starts with a *bare legacy file stem* as pre-migration drift.
   A file whose stem equals a node kind — `PotatoWidgets/Variable/_Variable.py` (bare stem
   `variable`), `magia/module.py` (bare stem `module`) — makes `variable:1b7d2c75…` look like a
   legacy id for that file, and it is re-keyed to
   `potatowidgets_variable_variable_1b7d2c757040d646f73352399cf853e4`.
3. `src/know_your_context/projection.py:1213` (pre-fix) built `node_list` from the **rebuilt graph** (re-keyed
   id) but `link_list` from the **pre-build extraction** (`extraction["edges"]`, old id). The
   published `graph.json` therefore carried a link whose target was not a published node.
4. `read_model_validator.py` rejects that: `validate_extraction` reports `does not match any node id`,
   and the pinned NetworkX loader materialises the absent endpoint as a phantom node, so
   `loaded.number_of_nodes() != len(nodes)` trips "the pinned loader lost nodes on the round trip".

Measured on the two real pools (replaying the store, stamping nodes `semantic` as before):

| qid | re-keyed node ids | dangling links in `graph.json` |
|---|---|---|
| `…00064` | 1 (`variable:1b7d2c75…`) | 1 |
| `…02603` | 1 (`module:784cb90c…`) | 18 (the whole `module.py` subtree hangs off that module node) |

This is a silent identity drift, not just a validation error: the re-keyed node id no longer matches
the store's `nodes.node_id`, so a query that returned it could not resolve its file. The validator
caught the loud case; the same re-key without an incident edge would have published quietly.

## 3. Fix (three parts, one cause)

`src/know_your_context/projection.py`:

1. **Canonical ids are declared canonical** (`_extraction`, lines 1098-1104). Code-tier nodes
   (`payload.node_kind` present — tree-sitter output from the ingest lane) are stamped
   `_origin: "ast"`, the same marker Graphify's own deterministic extractor uses
   (`graphify/extract.py`). `_semantic_id_remap` skips AST-tier nodes, so a `<kind>:<digest>` id is
   never re-derived from a file name. Knowledge-tier ids stay `semantic`.
2. **Links are filtered against the published node set** (lines 1246-1259). `link_list` keeps only
   edges whose both endpoints are ids published in the same generation; the rest are counted in
   `skipped_links`, logged with up to three examples, and published in
   `analysis.json` (`counts.edges_skipped_dangling`) and `GRAPH_REPORT.md`
   (`edges skipped (endpoint not published): N`). This is the backstop for any builder-side rewrite
   that still drops or re-keys an endpoint (ghost merge, doc-twin merge, external stub): the
   generation publishes, the loss is counted, and it is never silent.
3. **Replay skips are counted too, and unknown endpoints fail closed** (`_extraction`, lines
   1122-1182). A relation whose endpoint is not a live node (retired, or quarantined for a secret)
   is skipped and logged with a count. If the endpoint is an id the store **never held**
   (`store.node_version(id) == 0` — a retired node keeps its revision, so it stays known), the
   projector raises `ProjectionValidationError` naming the relation. A corrupted event log is
   therefore refused, not filtered into a plausible-looking graph.

Fail-closed is unchanged where it matters: `_build_generation` still runs
`validate_extraction_strict` first, so an extraction with a dangling endpoint never reaches an
artifact; and the read-model validator (hash + schema + loader round trip) still refuses a tampered
generation.

## 4. Verification

* Reproducer, after the fix: both queries exit 0.
  `…00064` → `query rc=0`, 28 results, `routing: ranked`, top `valuechanged`, `Listener`, `Poll`;
  `…02603` → 31 results, top `_MOD_DECL_TEMPLATE`, `Constant`, `core__1.py`.
* Through the benchmark adapter (`runner.KycAdapter.query`, same mapping/metrics layer), each query
  now returns a ranked doc list of 3 and **contains a gold doc**:
  `…00064` → `…/Variable/_Variable.py::Variable::711e44e63f` first, gold hit `True`;
  `…02603` → `magia/module.py::Module::2604a8406c` first, gold hit `True`.
* Published generations: `…00064` 35 nodes / 34 links, `…02603` 38 nodes / 37 links, **0 dangling
  links**, `edges_skipped_dangling: 0` on both — the root-cause fix means no edge has to be dropped.
  Before the fix the same two pools would have skipped 1 and 18 links respectively.
* `pytest tests/test_projection_dangling_edges.py` → `4 passed`. It pins: (a) the
  `sub/variable.py` collision ingests, publishes and queries; (b) a builder-side node drop is
  published with `edges_skipped_dangling >= 1` and the count in `GRAPH_REPORT.md`; (c) the build gate
  still refuses an extraction with a dangling endpoint; (d) a store whose event log references an id
  it never held is refused by the replay.
* Adjacent suites, all green in one run: `2301 passed in 139.25s` — projection (base, incremental,
  exports, race, empty fast path, scan cache, probe anchor, property), read-model validator, ingest
  (apply capacity, apply/query, pipeline, files, extractor, languages), event store, store v7-v9,
  wave-2 security, wave-3 lifecycle, final-flow, adapter fixes, plus the new regression file.
  `ruff check` clean on the touched files; `pyright` **0 errors** on `projection.py` and the new test.

## 5. Not this bug: the empty rankings

The same run booked empty rankings on `OK` rows (`kyc` 8, `codegraph` 11 in the report's coverage
table). They are not projection failures and not caused by this defect: a query can publish a healthy
generation and still return nothing when the router finds no candidate. Spot-checked, the smallest of
them — `rb-cross_file_first-00000-01533` (2 files) — reproduces as `query rc=0`,
`routing: "no_match"`, `results: []` over a fully published 8-node generation. That is a retrieval
decision on a two-snippet pool, a separate question from endpoint integrity, and it is left alone here.

## 6. Residual risk

Only knowledge-tier ids (`_origin: "semantic"`) can still be re-keyed by Graphify's migration: their
ids are store-generated digests, not file-derived, so a collision needs a store id that literally
begins with a file stem. If it happened, fix part 2 counts and reports the affected links instead of
failing the build — the read model would lose those edges (visibly, in `analysis.json`) but never
publish an inconsistent `graph.json`. The two failure modes are covered by tests; nothing here
loosens the build gate or the read-model validator.
