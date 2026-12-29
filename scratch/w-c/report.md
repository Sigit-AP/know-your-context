# W-C scratch report — raw evidence

All commands run from `/root/know-your-context` with `.venv/bin/python` / `.venv/bin/know-your-context`. Host: 2-core, 4 GB, Linux 5.15.

## Probe store

```
.venv/bin/know-your-context --store scratch/w-c/probe.sqlite3 ingest-directory \
  .cache/competitive-acquisition/admitted/L1 --max-files 1024
# → 2.2 MB (2,355,200 B class, matches run3 store bytes)
```

## Exact run3 argv (from bench/competitive/runners/l1_baseline.py query_argv + query-manifest-L1.json)

- W1: `know-your-context --store <store> codeintel callers-of <target> --depth 1`, targets: run_test, AdversarialResult, CostAnalysis, benchmark_rag_scaling, generate_scenarios, format_terminal_report
- W2: `know-your-context --store <store> query '{"purpose":"<q>","token_budget":1024}'`, q ∈ {"agent cost benchmark report", "adversarial cache test error detection", "latency benchmark percentile report", "concurrent store evict feedback"}

## Run3 ledger per-query peaks (ledger-kyc.jsonl, all reps)

```
rep0: W1 32.37 34.55 32.58 34.43 34.20 34.30 | W2-1 51.63 (1063ms) W2-2 39.02 W2-3 38.95 W2-4 38.79
rep1: W2-1 51.60 (1162ms) W2-2 38.83 W2-3 38.90 W2-4 38.84
rep2: W2-1 51.52 (1194ms) W2-2 38.96 W2-3 39.02 W2-4 39.01
graphify rep0: W2-1 46.90 W2-2 47.00 W2-3 46.27 W2-4 46.35  (flat, order-independent)
```

Scorer: `peak_agg_rss_mb = max(per-query peak_rss_mb)` (l1_baseline.py:574).

## Harness-equivalent reproduction (fresh rep dir, staged input, run3 order)

```
ingest                    79.43 MB 2929 ms
W1 run_test               35.22 / W1 AdversarialResult 34.56 / CostAnalysis 34.42 /
  benchmark_rag_scaling 34.43 / generate_scenarios 34.37 / format_terminal_report 34.50
W2-1 agent cost benchmark report   51.58 MB 1198 ms   ← reproduces run3
W2-2 adversarial cache...          39.00 MB  793 ms
W2-3 latency benchmark...          39.08 MB  892 ms
W2-4 concurrent store...           38.89 MB  880 ms
```

## Warm-up control (proves order effect, not content)

Same fresh store; one discarded `query` first, then W2-1:

```
warmup query   51.54 MB 1285 ms
W2-1 warm      38.90 MB  846 ms
```

Also: cold store, W2-2 run first → 39.14 MB; W2-1 second → 38.88 MB. The first `query` verb pays it, whichever query that is.

## Mechanism

- `ingest-directory` is proposal-only (contract v3) — does not publish a projection.
- First `query` → `service.py` read path → `GraphProjector.repair_if_stale()` (projection.py:1753) → full `rebuild()`: event fold + graph build (networkx) + generation artifact write, in-process, no subprocess.
- Cold first query loads networkx: 286 submodules in sys.modules; warm W2 query: networkx NOT in sys.modules.
- CLI already has `ingest --apply` flag (cli.py:947: "apply the code index to the knowledge graph and rebuild the projection") — the harness does not pass it.

## RSS ladder (medians of 3, standalone processes)

```
python -c pass                     10.52 MB   (interpreter floor)
python -c "import pydantic"        19.67 MB   (+9.2)
python -c "import networkx"        31.89 MB   (+21.4 over floor)
python -c "import know_your_context.store"  30.59 MB
in-process: baseline 11.4 → +kyc.store 30.7 → +networkx 43.7 (+13.0)
CLI --version                      18.52 MB
W1 warm subprocess                 34.48 MB
W2 warm subprocess                 38.96 MB
W2 cold first-query subprocess     51.6 MB    (+12.6 over warm)
```

## tracemalloc (cold first query, 25-frame)

traced Python heap peak 28.5 MB (excludes interpreter arena, C ext, sqlite pages; ru_maxrss inflated to 254 MB by tracemalloc's own tracing buffers — used only for site attribution):
- `<frozen importlib._bootstrap_external>` 14.88 MB (module code objects; networkx = 286 submodules)
- networkx/utils/decorators.py 1.57 MB, networkx/utils/backends.py 1.14 MB
- pydantic: fields.py 0.48 + core_schema 0.25 + _generate_schema 0.19 + _model_construction 0.19 + types 0.13 ≈ 1.4 MB

## -X importtime (top cumulative, both verbs)

W2 (`query`): `know_your_context.http_api` 536 ms cumulative (pulls audit → contracts → domain → pydantic 65 ms; projection 48 ms; logging 48 ms). W1 (`codeintel callers-of`): `ops.codeintel_cli` 327 ms cumulative (domain 252 ms → pydantic 81 ms; hardware.tiers 39 ms; store 30 ms).

pydantic read-path proof: `.venv/bin/python -c "import sys, know_your_context.store; print('pydantic' in sys.modules)"` → True.

## Scripts

- `scratch/w-c/subprocess_rss.py` — harness-equivalent tree VmHWM sampler (20 ms poll), W1/W2/--version.
- `scratch/w-c/all_queries_rss.py` — all 10 run3 queries in order.
- `scratch/w-c/measure.py` — in-process tracemalloc + getrusage + /proc status per verb.
- Raw outputs: `scratch/w-c/measure-{noop,w1,w2}-{1,2,3}.txt`, `w1.importtime.txt`, `w2.importtime.txt`, `w1.stdout`, `w2.stdout`.

## W-C FIX (2026-11-25, built + verified)

**Root cause refined at build time:** the 12.6 MB transient is NOT the projection rebuild itself — the rebuild of an empty knowledge graph already takes the SUB-215 empty fast path (no graphify import, `repair_if_stale` on the probe store: 0 networkx modules). The transient is the READER-side deep validation in `service._try_snapshot` → `ReadModelValidator._validate_uncached` → `GraphifyAdapter.load_graph` (`graphify.affected` → networkx, 286 submodules, +13 MB). The pinned-loader round trip ran unconditionally — even over a generation with 0 nodes / 0 links, where every check it feeds (direction restore, node/edge count agreement) is vacuous. The first query process pays it once and persists `validation-verdict.json`; later query processes read the disk verdict and stay at 39 MB.

**Fix (one hunk, `src/know_your_context/read_model_validator.py`):** skip the pinned-loader round trip when `nodes` and `links` are both empty — the mirror of the SUB-215 build-side empty fast path. Fail-closed is preserved: the artifact sha256 check above binds graph.json's exact bytes, and a tampered empty graph.json fails the hash check before the gate is reached. No ingest-path change, no contract-v3 change (the projection is untouched by `ingest-directory`; the first reader still repairs/publishes it, now cheaply).

**RED → GREEN:** `tests/test_first_query_projection_warm.py` (fresh subprocess = harness shape):
- RED (pre-fix): `networkx_loaded: True` on the first query after a plain ingest — both tests failed.
- GREEN (post-fix): `networkx_loaded: False`, `routing: code_index_fallback`, results > 0, `stale: False`; the second query also clean (the repair path still publishes + persists the verdict).

**Same-window before/after (`scratch/w-c/verify_fix.py`, fresh rep dir, staged L1, run3 order, tree VmHWM):**

| metric | before | after (run1) | after (run2) |
|---|---|---|---|
| ingest peak / wall | 81.52 MB / 2538 ms | 79.54 MB / 3021 ms | 79.57 MB / 3613 ms |
| L1-W2-1 (first query) | **51.72 MB** / 1225 ms | **39.00 MB** / 757 ms | 39.03 MB / 689 ms |
| L1-W2-2 | 38.61 MB | 38.98 MB | 38.88 MB |
| L1-W2-3 | 38.91 MB | 38.83 MB | 38.96 MB |
| L1-W2-4 | 38.93 MB | 38.91 MB | 38.79 MB |
| query_peak_agg_rss_mb (max) | **51.72** | **39.03** | **39.03** |

- Guards: ingest_peak_rss 79.5–81.5 MB ≤ 81 MB ✓; ingest_wall 2.54–3.61 s straddles 3.29 s (host noise — 2-core band measured 2.87–4.73 s across 5 samples pre- and post-fix; the fix does not touch the ingest path: ingest never runs the validator).
- Verdict vs graphify 47.0 MB flat: **MENANG by ~8 MB** (39.0 vs 47.0).
- Test commands: `.venv/bin/pytest tests/test_first_query_projection_warm.py -q` (2 passed); regression slice: test_read_model_validator + test_validator_cache + test_validator_secret_prefilter + test_projection_empty_fast_path + test_query_code_index_fallback + test_ingest_apply_query (44 passed); test_projection + test_projection_exports + test_service + test_retrieval_v2_query + test_meta_after_fastpath (121 passed); test_cli_lazy_startup (4 passed). pyright: 0 errors on touched files.
- Note: ingest directory payload, contract-v3 proposal semantics, and the W2 hit path (`code_index_fallback`) are all unchanged — the diff is 1 hunk in the validator + 1 new test file.
