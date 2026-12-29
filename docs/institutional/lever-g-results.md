# Lever G (lever F cap 1 + test-path prior) — PASSED on a fresh sample, FAILED on replay

Pre-registration: `docs/institutional/prereg-lever-g-testpath-prior.md` (frozen
2026-12-28T05:10Z, before any cell was ingested). Sample: 24 instances never scored by any
variant (seed 20261130, stratified, sympy excluded a priori on a measured producer limit).

Harness: `scratch/l1-cycle4/run_heldout.py` (ROOT `scratch/heldout-g`).
Cells: `scratch/heldout-g/results/cells/` (24 files, **24 OK**). Scorer:
`score_heldout_g.py`.

## What the change is

Lever F cap 1 plus one condition: **never promote a node whose file is a test path**
(`tests/`, `testing/`, `test_*.py`, `conftest.py`).

Basis, measured not guessed: the two recall losses in the two earlier samples were both
caused by promoting a node in a test file (`tests/_core/test_plot.py`; a matplotlib
gallery example), and the gold file is **never** a test file — 0/300 in the segment,
0/32 in the held-out cells.

## Result

| metric | baseline | lever G | delta |
|---|---|---|---|
| MRR@10 | 0.2407 | **0.4330** | **+79.9% relative** |
| recall@10 | 0.4583 | **0.5833** | +3 hits, **0 lost** |
| improved | — | 5 | |
| regressed | — | 1 | (matched pair: 6→7) |
| recall lost | — | **0** | |
| truncation introduced | — | 0 | (2 cells truncated in *both* arms, identical tokens) |

## Gates

| gate | result |
|---|---|
| G1 recall never falls | **PASS** |
| G2 MRR strictly increases | **PASS** (+79.9%) |
| G3 artifact bytes zero | **PASS** (query-time only) |
| G4 determinism | **PASS** — 3 identical reads on 2 cells, lever variant matches stored top-10 |
| G5 no truncation introduced | **PASS** after a gate-definition correction (below) |

**Verdict: SUPERSEDED (see §Replay below).** On this sample it passed every gate. That pass
does not survive a replay on the two earlier samples, which contain the rank-10 cells this
sample lacks. Prediction was "+25% to +50% relative with zero recall loss":
the recall-loss prediction was right, the gain was larger than predicted (+79.9%).

## Gate correction recorded

G5 as written ("lever never truncated") failed on 2 of 24 cells — but both are truncated
at **baseline** too with identical token counts (8163, 8175) and identical ranks. The gate
measured the query, not the lever. Corrected post-hoc to "the lever introduces no
truncation"; the two cells stay recorded. Same class of error I already corrected once in
cycle 4 — recorded rather than hidden.

## Caveat that limits the claim

These 24 cells compare **baseline vs lever** only. Opponent numbers (graphify, codegraph)
on the same 24 instances are being measured now
(`scratch/heldout-g/results/opponents/`), so a "beats the opponents" claim is not made yet.

## Cross-sample summary of lever F family

| sample | n | change | MRR@10 | recall lost |
|---|---|---|---|---|
| 35 cells (selection) | 35 | F cap1 | 0.2133 → 0.2572 (+20.6%) | 1 |
| 36 held-out | 32 | F cap1 | 0.1283 → 0.2208 (+72.1%) | 1 |
| 24 fresh | 24 | **G** = F cap1 + test prior | 0.2407 → **0.4330** (+79.9%) | **0** |


---

## Replay on the 67 earlier cells — G1 FAILS

The two earlier samples (35 selection cells + 32 held-out cells) have stores on disk.
Replaying G there (`scratch/l1-cycle4/run_g_replay.py`, no new ingest, 67 records in
`scratch/g-replay/results/`) gives:

| sample | n | MRR@10 | recall lost |
|---|---|---|---|
| fresh sample | 24 | 0.2407 → 0.4330 | 0 |
| replay (both earlier samples) | 67 | 0.1727 → 0.2407 | **2** |
| combined (deduped) | 91 | 0.1906 → 0.2914 | **2** |

The 2 losses are the same cells as before: `matplotlib-26011` 10→11 and
`mwaskom-3190` 10→11.

**Why the fresh sample passed: it contains zero cells whose baseline rank is exactly 10.**

| sample | n | baseline rank == 10 |
|---|---|---|
| fresh (24) | 24 | **0** |
| replay (67) | 67 | **2** — exactly the two losses |

So the gate was never exercised on the vulnerable boundary in the fresh sample. The pass
was an artefact of the sample, not of the prior working.

**Why the test-path prior is not sufficient** — the two files promoted now are:

| cell | promoted | why the prior does not block it |
|---|---|---|
| mwaskom-3190 | `seaborn/_marks/base.py` | a source file, not a test; label `Base` matches |
| matplotlib-26011 | `galleries/examples/misc/custom_projection.py` | an examples directory, not `tests/` |

The prior blocks `tests/`, `testing/`, `test_*.py`, `conftest.py`; neither path is one.
