# Pre-registration — lever H: promote only labels that identify ONE file

**Frozen:** 2026-12-28T09:30:00Z, before any replay or new measurement.

## Diagnosis it comes from (measured)

Lever G (F cap 1 + test-path prior) fails G1 on the 67 replay cells with 2 recall losses.
Both losses come from a label that does not identify a file:

| cell | label promoted | files carrying that label |
|---|---|---|
| mwaskom__seaborn-3190 | `_plot` | **9** (seaborn/_marks/{area,bar,line,text,dot,base}.py, _core/plot.py, tests/...) |
| matplotlib__matplotlib-26011 | `_base` | multi-file (same class) |

A label that names many files cannot identify which file the query wants.

## Change (one condition added to lever G)

Promote a node only when its label appears as a label in **exactly one** `source_file`
in this snapshot (`label_file_counts[label] == 1`), in addition to lever G's conditions
(exact-case identifier from the query, "CamelCase or underscore" specificity, at most one
promotion, never a test path, query-time only, no candidate removal, 0 artifact bytes).

## Two-stage evaluation

**Stage 1 — diagnostic replay, 91 existing cells** (35 selection + 32 held-out + 24 G sample).
No ingest. This is diagnostic: it tests whether the mechanism explains the failures.
It is NOT confirmatory because I have now tried several levers on these cells.

**Stage 2 — confirmation on a fresh sample**, only if stage 1 shows zero recall losses.
Population: the remaining untouched instances (seed 20261129, 24 instances by the same
stratified draw as the G sample — 8 django, then 4 each of matplotlib, scikit-learn,
pytest, sphinx; sympy excluded a priori on the measured producer limit).

## Gates (identical to the previous pre-registrations)

| # | Gate | Requirement |
|---|---|---|
| G1 | recall@10 | never falls on any instance |
| G2 | pooled MRR@10 | strictly increases |
| G3 | artifact bytes | delta exactly 0 |
| G4 | determinism | identical top-10 across 3 reads on 2 cells |
| G5 | no truncation introduced | no cell truncated in lever and not in baseline |

## Prediction

Stage 1: zero recall losses and a smaller MRR gain than lever G on the same cells
(G gained by promoting; restricting to unique labels removes promotions).
Stage 2: MRR gain +10% to +30% relative, zero recall losses.

## Kill criteria

If stage 1 still shows any recall loss, H is dead and no stage 2 is run.
If stage 2 shows any recall loss, H is KILLED — the same fate as F and G.
