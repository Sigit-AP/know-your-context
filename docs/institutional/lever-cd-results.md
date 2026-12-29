# Lever C and D — measurement results (cycle 4, all 35 evaluated cells)

Pre-registration for lever C: `docs/institutional/prereg-lever-c-source-file.md`.
Harness: `scratch/l1-cycle4/run_lever_c.py` / `run_lever_d.py`.
Cells: `scratch/l1-cycle4/results/lever-c/` (35). Scoring: `score_lever_c.py`.

---

## Lever C — index `source_file` into the existing summary slot

Change: fold `source_file` tokens into the *existing* `summary` field (0 artifact
bytes, no schema change, no new field).

| metric | baseline | lever C |
|---|---|---|
| MRR@10 | 0.2133 | **0.3281** (+53.7%) |
| recall@10 | 0.4857 | 0.5429 |
| improved | — | 13 |
| regressed | — | 8 |
| recall lost | — | **4** |

**Verdict: KILLED by the pre-registered gate.** `no_recall_regression` failed: recall@10
fell on 4 instances whose query names **no** file:

| qid | baseline | lever C |
|---|---|---|
| pylint-dev__pylint-7228 | 9 | 107 |
| pytest-dev__pytest-5692 | 7 | — |
| sphinx-doc__sphinx-8595 | 6 | 13 |
| sphinx-doc__sphinx-8801 | 1 | — |

**Mechanism (measured, not guessed).** `source_file` is a *global* index field, so adding it
changes the IDF of every term. Path tokens are common (`src`, `sphinx`, `ext`, `lib`), so
they gain many postings and push down the discriminative tokens in queries that do not name
a file. Where the query *does* name a file (6 of 35), the lever helps a lot
(astropy-12907 17→2, pylint-7228 9→1 before dilution, xarray-5131 83→1).

## Lever D — query-time basename boost, index untouched

Hypothesis: get the gain without touching IDF. Keep the shipped index exactly; reorder only
the candidates the query already produced, promoting those whose **basename** shares a query
token.

| metric | baseline | lever D (5 probes) |
|---|---|---|
| flask-5063 | 3 | 4 |
| requests-2674 | 1 | 4 |
| pylint-7228 | 9 | 10 |
| astropy-12907 | 17 | **2** |
| seaborn-3190 | 10 | 11 |

**Verdict: KILLED on the first samples.** It helps the "query names the file" case
(astropy-12907 17→2) and *hurts* every query that names nothing (flask, requests, pylint,
seaborn), because promoting by basename token also promotes the wrong files that share the
token. Not run to 35: the direction is already negative on the non-name cases, and the
pre-registered gate forbids any recall loss.

---

## What the two failures establish

Both failures point at the same root: **the score is per-node, and a file path is a
file-level fact.** Injecting path tokens at node level either dilutes IDF (lever C) or
promotes the wrong sibling nodes (lever D). Any further attempt should therefore change
**candidate aggregation** (how node scores collapse to one file), not the node-level index.

## State of L1 after cycle 4

- Levers A, B: KILLED (`cycle4-results.md`).
- Levers C, D: KILLED (`this file`).
- No pre-registered lever remains open.
- Remaining gap: MRR@10 0.2137 vs graphify 0.3765 and codegraph 0.3158 (run 1, n=35).
