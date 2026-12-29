# Lever H — CONFIRMED on a fresh sample (24 cells)

Pre-registration: `docs/institutional/prereg-lever-h-label-unique.md`
(frozen 2026-12-28T09:30Z, before replay or new measurement).

Harness: `scratch/l1-cycle4/run_heldout.py` → `scratch/heldout-h/`.
Scorer: `scratch/l1-cycle4/score_heldout_h.py`.

## The change

Lever G (exact-case identifier in the query, CamelCase/snake_case specificity, at most one
promotion, never a test path) **plus**: a node may be promoted only when its label appears
as a label in **exactly one `source_file`** in this snapshot.

Basis, measured: lever G's two remaining recall losses came from labels that identify
nothing. On `mwaskom__seaborn-3190` the promoted label `_plot` exists in **9 files**
(seaborn/_marks/{area,bar,line,text,dot,base}.py, _core/plot.py, tests/_core/test_plot.py);
on `matplotlib__matplotlib-26011` the label `_base` is equally distributed.

## Stage 1 — diagnostic replay, 91 existing cells

`scratch/l1-cycle4/run_lever_h_replay.py` → `scratch/h-replay/results/` (91 records, no ingest).

| metric | baseline | lever H |
|---|---|---|
| MRR@10 | 0.1895 | **0.3140** |
| recall lost | — | **0** (lever G lost 2) |
| recall gained | — | 6 |
| improved / regressed | — | 14 / 3 |

Stage 1 is **diagnostic only** — by then 8 levers had been tried on these cells.

## Stage 2 — fresh sample, 24 cells (seed 20261129)

Population: 204 untouched instances; stratified draw 8 django + 4 each matplotlib,
scikit-learn, pytest, sphinx; sympy excluded a priori (measured producer limit).
All 24 cells ingested and scored: **24 OK**.

| metric | baseline | lever H |
|---|---|---|
| MRR@10 | 0.2309 | **0.3424** (+48.3%) |
| recall@10 | 0.6250 | **0.6667** (+1 hit, **0 lost**) |
| improved / regressed | — | 4 / 3 |

| gate | result |
|---|---|
| G1 recall never falls | **PASS** |
| G2 MRR strictly increases | **PASS** |
| G3 artifact bytes zero | **PASS** (query-time only) |
| G4 determinism | **PASS** — 3 identical reads on 2 cells, lever matches stored top-10 |
| G5 no truncation introduced | **PASS** |

**Verdict: CONFIRMED.**

## What the two stages together say

| sample | n | baseline | lever H | recall lost |
|---|---|---|---|---|
| stage 1 (3 earlier samples) | 91 | 0.1895 | 0.3140 | 0 |
| stage 2 (fresh) | 24 | 0.2309 | 0.3424 | 0 |

Two independent sets, same direction, no recall loss in either. This is the first lever in
the campaign to pass its gates on data it had not seen.

## Limits, stated plainly

- **No opponent comparison yet.** graphify and codegraph are being measured on the same 24
  instances (`run_opponents_h.py`). Until they land, no "ahead of both opponents" claim.
- Stage 1 was a diagnostic (8 levers tried on those 91 cells); only stage 2 is confirmatory.
- Not adjusted for multiple comparisons across the campaign.
- The pre-registered primary metric (MRR@10) moved; the effect size against the opponents
  (|Cliff| ≥ 0.5) is untested here.
