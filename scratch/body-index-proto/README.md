# body-index-proto — throwaway prototype

Does a body-text channel close the RepoBench MRR tie, and what does it cost in
artifact bytes? Answer and tables: `docs/institutional/body-index-tradeoff.md`.

Nothing here touches `src/` or the product store. The only artifact it writes
outside this directory is the report above.

| file | what it does |
|---|---|
| `proto.py` | rebuilds the pre-registered 500-query sample (seed 20261129, digest `fb91791e…`), ranks each pool with FTS5/BM25 over three text views, scores with `bench.institutional.metrics`, runs paired Wilcoxon/Cliff's d and Holm. ~90 s. |
| `artifacts.py` | copies the published L1 store (729,088 B), adds one contentless FTS5 table per variant, `VACUUM`s, and reports the byte delta; also measures bytes/doc on the 4,309 RepoBench snippets. |
| `compare_opponent.py` | paired tests of every variant against codegraph and graphify raw records. Validates the pipeline by reproducing the published Cliff's d −0.0123 for `current`. |
| `analyse.py` | bootstrap CIs from the stored per-query rows, per-query win/loss counts, the artifact-cell thresholds, the L2 projection. |
| `live_repro.py [n]` | re-ingests and re-queries n pools through the real `KycAdapter` and compares to the run-1 raw rankings (40/40 identical at n=40, ~2 min). |

```bash
cd /root/know-your-context
.venv/bin/python -W ignore scratch/body-index-proto/proto.py
.venv/bin/python -W ignore scratch/body-index-proto/artifacts.py
.venv/bin/python -W ignore scratch/body-index-proto/compare_opponent.py
.venv/bin/python -W ignore scratch/body-index-proto/analyse.py
.venv/bin/python -W ignore scratch/body-index-proto/live_repro.py 40
```

`results/*.json` are the raw outputs the report quotes. Delete the directory and
nothing in the product changes.

Assumptions worth re-reading before quoting a number:

- `sim_base` (name/kind/path at weights 20/5/1 inside one FTS5 table) is a model of
  the real channel, not the channel: 0.3455 vs the measured 0.3535. Blend deltas are
  relative to that control.
- The docstring view is `ast`-derived signature + docstring; snippets that do not
  parse contribute an empty document.
- Body bytes are measured as a *separate* contentless FTS5 table. Adding a body
  column to the existing `retrieval_v2_symbols_fts` instead carries the same token
  index plus a small per-row overhead, so the delta is a lower bound by a few
  hundred bytes.
- The L2 figure is a projection from the measured index-to-text ratio and the real
  L2 text volume; no L2 store was built.
