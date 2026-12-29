# Levers C, D, E, F — measured results (cycle 4, 35 cells each)

Same frozen sample (N=36, seed 20261129, exclusion `sympy__sympy-24066`).
Every lever is query-time only: index and artifact untouched, so artifact delta = 0.
Harnesses: `scratch/l1-cycle4/run_lever_{c,d,e,f}.py`.
Per-cell: `scratch/l1-cycle4/results/lever-{c,d,e,f}/`.

---

## The diagnostic that drove C → F

| measurement | value |
|---|---|
| queries that name the gold **file** basename | 6 / 35 |
| of those, gold still missed in top-10 | 3 |
| queries that name **no** file | 30 |
| of those, query names a **symbol in the gold file** | **26 / 30 (86.7%)** |

So the gold file is almost always *named indirectly*: the query contains an identifier that
lives inside it (django-11049 names `DurationField`; requests-2674 names `exceptions`).
The index finds those nodes (django-11049: `DurationField` is hit #6) — but the **file**
lands at rank 12, because the shipped aggregation **sums** node scores per file and a test
file with many weak `duration` hits outranks the one file holding the exactly-named symbol.

## Lever C — index `source_file` into the summary slot

| metric | baseline | C |
|---|---|---|
| MRR@10 | 0.2133 | **0.3281** (+53.7%) |
| recall@10 | 0.4857 | 0.5429 |
| recall lost | — | **4** |

**KILLED** by the pre-registered gate (`no_recall_regression`). Mechanism: `source_file` is a
global index field, path tokens are common (`src`, `sphinx`, `ext`) → IDF dilution breaks
queries that name no file (pylint-7228 9→107, pytest-5692 7→miss, sphinx-8595 6→13,
sphinx-8801 1→miss).

## Lever D — query-time basename boost (index untouched)

5 probes only: astropy-12907 17→**2**, flask-5063 3→4, requests-2674 1→4, pylint-7228 9→10,
seaborn-3190 10→11. **KILLED** — helps only when the query names a file, hurts when it does not.

## Lever E — length-normalised aggregation (density, then max)

- density `sum / sqrt(nodes)`: django-11049 12→11, pylint-5859 19→30, xarray-5131 83→81.
- max (`best single hit`): django-11049 12→6, but pylint-5859 19→57, astropy-12907 17→9,
  and on the 4 hard cells: pytest-5692 7→**1** (big win) while sphinx-8801 1→35,
  requests-2674 1→30, flask-5063 3→12.
**KILLED** — both normalisations destroy other instances; `max` is far too noisy on big files.

## Lever F — exact label-in-query promotion

Promote nodes whose label appears **verbatim** in the query (case-sensitive, and only
"specific" labels: CamelCase / snake_case / not a common English word).

| variant | MRR@10 | recall@10 | improved | regressed | recall lost |
|---|---|---|---|---|---|
| unlimited | 0.2452 | 0.4857 | 5 | 8 | 3 |
| **cap 1** (promote at most one node) | **0.2572** (+20.6%) | **0.5143** | 3 | 7 | **1** |

`cap 1` gains: astropy-12907 17→**1**, django-11049 12→**1**, flask-4992 7→**1**.
One recall loss: seaborn-3190 10→**11** (promoted `tests/_core/test_plot.py`, gold slipped
one position).

**Gate verdict: KILLED strictly** (recall must never fall). Recorded as a *near miss*: +20.6%
MRR, recall up, one off-by-one loss — a candidate for a decision, not an automatic ship.

---

## Honest state of L1 after cycle 4

No pre-registered lever passed. Best measured movement on the primary metric:

| | MRR@10 |
|---|---|
| KYC baseline | 0.2133 |
| KYC + lever F cap1 | **0.2572** |
| codegraph | 0.3158 |
| graphify | 0.3765 |

Still short of both opponents. The mechanism is now precisely located: the gap is in
**file-level aggregation of node evidence**, not in the index (C/D proved index-side path
tokens dilute IDF; E proved naive normalisation is too noisy; F showed per-query symbol
matching works but must be bounded).
