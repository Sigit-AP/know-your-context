# W-C Diagnosis — query_peak_agg_rss_mb (KYC 51.6 vs graphify 47.0)

**Date:** 2026-11-25
**Finding:** `F-run3-graphify-query_peak_agg_rss_mb` (run3 ledger)
**Author:** subagent `query-rss-diagnosis`
**Method:** real subprocess VmHWM sampling (harness-equivalent), `-X importtime`, `tracemalloc`, per-query cold/warm reproductions. All numbers are medians of ≥2–3 runs on the same 2-core host.
**Scope honored:** read-only + probes; no source edits, no commits; probe stores under `scratch/w-c/` only.

## 1. The metric is a max, and the max is one special query

Harness scorer (`bench/competitive/runners/l1_baseline.py:574`):

```
peak_agg_rss_mb = max(per-query peak_rss_mb)
```

Run3 KYC per-query peaks (all 3 reps identical within ±0.1 MB):

| query | peak MB | wall ms |
|---|---|---|
| L1-W1-1..6 (codeintel callers-of) | 32.4–34.5 | 378–528 |
| **L1-W2-1 "agent cost benchmark report"** | **51.6** | **1063–1194** |
| L1-W2-2/3/4 | 38.8–39.0 | 530–878 |

Graphify W2 peaks are flat: 46.3–47.0 MB for every query, any order. Graphify loads its whole `graph.json` into memory per query — 47 MB is its **steady state**. KYC's steady state is **39 MB — 8 MB lighter than graphify** — and KYC only loses this metric because its *first* query against a fresh store pays a one-time cost.

## 2. Reproduction: the 51.6 MB is the first-query projection rebuild

Harness-equivalent repro (fresh rep dir, staged input copy, ingest, then queries in run3 order, tree VmHWM sampled every 20 ms — `scratch/w-c/all_queries_rss.py` and the inline repro in `scratch/w-c/report.md`):

```
ingest                    79.43 MB
W1 ×6                     34.4–35.5 MB
W2-1 (first query verb)   51.58 MB  1198 ms   ← matches run3's 51.6 MB
W2-2/3/4                  38.9–39.1 MB
```

Control — same store, one discarded warm-up query first, then W2-1:

```
warmup query   51.54 MB  1285 ms
W2-1 (warm)    38.90 MB   846 ms
```

The 51.6 MB is **order-dependent, not content-dependent**: whichever query runs first against a freshly ingested store pays it. The mechanism: `ingest-directory` is proposal-only (contract v3) and does **not** publish a projection; the first `query` verb calls `GraphProjector.repair_if_stale()` → full `rebuild()` (event fold → graph build → generation artifact write) in-process (`src/know_your_context/projection.py:1753`).

## 3. Attribution of the 51.6 MB

Measured RSS ladder (medians, `scratch/w-c/` scripts; standalone import probes):

| stage | peak RSS | delta |
|---|---|---|
| Python 3.14 interpreter floor (`-c pass`) | 10.5 MB | — |
| + `import pydantic` alone | 19.7 MB | +9.2 |
| + `import networkx` alone | 31.9 MB | +21.4 over floor |
| + `import know_your_context.store` (pulls pydantic + events + domain) | 30.6–30.7 MB | +20 over floor |
| + `import networkx` after kyc.store | 43.7 MB | +13.0 |
| W1 warm (codeintel callers-of, no networkx) | 34.5 MB | |
| W2 warm (query verb, projection already published) | 39.0 MB | |
| W2 cold (first query: rebuild + networkx load) | 51.6 MB | **+12.6 over warm** |

tracemalloc on the cold first query (Python-heap only; excludes interpreter arena/C ext/sqlite pages): 286 networkx submodules loaded; top frames are module code objects (`importlib._bootstrap_external` 14.9 MB cumulative), networkx `utils/decorators.py` + `utils/backends.py` ~2.7 MB, pydantic internals ~1.4 MB. On the **warm** W2 query, `networkx` is **not** in `sys.modules` at all — it is a rebuild-time-only dependency (lazy import inside the projector/read-model path).

Import-time evidence (`-X importtime`, both verbs): pydantic is on the read path for **both** verbs — W1 pulls it via `codeintel_cli → domain → pydantic` (cumulative 81 ms), W2 via `http_api → audit/contracts → domain → pydantic` (65 ms within a 536 ms `http_api` subtree). `.venv/bin/python -c "import sys, know_your_context.store; print('pydantic' in sys.modules)"` → `True`.

### Attribution of the 4.6 MB gap (51.6 KYC vs 47.0 graphify)

1. **Projection-rebuild working set on the first query (b): +12.6 MB over KYC's own warm state.** This is the entire reason the max lands above graphify. Dominated by the networkx load (~13 MB RSS when imported after kyc.store, 286 submodules) plus the event-fold/graph-build/artifact-write transient. Without it, KYC's max is 39.0 MB and the cell is MENANG by 8 MB.
2. **Pydantic on the read path (a): real but already priced into both warm and cold numbers** (~9 MB standalone; inside the 30.7 MB `kyc.store` import state). Removing it would lower warm W2 below 39 MB but is *not* what puts the max over 47 — the rebuild alone does that.
3. **Per-query buffers (c): small.** Warm W2 minus W1 ≈ +4.5 MB (query service, purpose matching, payload assembly) — still 8 MB under graphify.
4. **Interpreter floor (d): 10.5 MB** — irreducible, common to both products (graphify is Python too).

## 4. Build-vs-accept recommendation: **BUILD — move the projection publish off the first query**

The smallest change that closes the gap: make the projection current **at ingest time** (or equivalently, have the harness-visible ingest path publish), so no query ever pays the cold rebuild. The `ingest-directory` CLI already has an `--apply` flag ("apply the code index to the knowledge graph and rebuild the projection", `cli.py:947`); the rebuild machinery exists and is exercised — it is simply not run by the default ingest path. Options, smallest first:

- **Option 1 (smallest, predicted ≤ −12.6 MB on the metric):** publish/repair the projection at the end of `ingest-directory` (default on; the write path already owns the rebuild lock discipline). The first query then reads the published generation like every other query → query max ≈ 39 MB → cell flips to **MENANG by ~8 MB** (39.0 vs 47.0). Cost: ingest wall/RSS absorbs the rebuild (ingest peak 79.4 MB; rebuild transient ~+13 MB on a phase with 81 MB guard headroom — must be re-measured against the `ingest_wall_s ≤ 3.29 s` and `ingest_peak_rss_mb ≤ 81 MB` protected guards).
- **Option 2 (zero product change):** add `--apply` to the harness KYC ingest argv. Rejected by the standing rule "an optimisation gated behind an opt-in flag does not exist as far as the benchmark is concerned" in spirit — but here the flag exists precisely for this; still, the honest product fix is Option 1 because any real user's first query pays the same 12.6 MB + ~400 ms today.

This is **not** a candidate for ACCEPT-as-structural: the gap is not interpreter floor or pydantic structural cost — it is a lazy-publish design choice whose fix is a reordering of work KYC already does, with a predicted 8 MB margin past the opponent rather than a squeak under it.

Risks to guard at build time (run4): `ingest_wall_s` ≤ 3.29 s (rebuild adds ~0.4–0.5 s of the query's 1.2 s cold wall to ingest; current ingest 2.65 s median → tight, measure), `ingest_peak_rss_mb` ≤ 81 MB (79.4 + rebuild transient — measure; if it breaches, the alternative is publishing on first *read of any verb* is what we have — no), hit rates and contract pins unchanged (read path untouched).

Anti-overfit check: the fix is general (any corpus, any first query), drops no content, displaces cost only into the measured ingest guards (which is the honest place for it — ingest is a batch phase, query is the latency surface), and improves *every* first query, not just W2-1.

## 5. Evidence index

- `scratch/w-c/report.md` — full procedure, all raw outputs, commands.
- `scratch/w-c/subprocess_rss.py`, `all_queries_rss.py`, `measure.py` — measurement scripts (harness-equivalent tree VmHWM sampling).
- `scratch/w-c/w1.importtime.txt`, `w2.importtime.txt` — import profiles.
- Probe stores: `scratch/w-c/probe.sqlite3` (2.2 MB, matches run3's 2,355,200 B class), `scratch/w-c/rep*/` repro trees.
