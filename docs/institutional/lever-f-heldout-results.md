# Held-out confirmation of lever F (cap 1) — result

Pre-registration: `docs/institutional/prereg-lever-f-heldout.md` (frozen 2026-12-28T03:30Z,
before any cell was ingested or scored). Sample: 36 instances drawn from the 264
SWE-bench-Lite `split: test` instances that no earlier variant had ever scored
(seed 20261128, stratified by repo, draw frozen in `scratch/heldout/results/sample.json`).

Harness: `scratch/l1-cycle4/run_heldout.py`. Cells:
`scratch/heldout/results/cells/` (36 files). Scorer: `score_heldout.py`.

## Outcome

| | value |
|---|---|
| cells attempted | 36 |
| `OK` | **32** |
| `UNSUPPORTED` | **4** — all sympy, all `INGESTION_BUDGET_EXCEEDED: refs budget` (producer limit, same class as the excluded `sympy-24066` in the 36-cell sample) |
| evaluated n | **32** |

| metric | baseline | lever F cap1 | delta |
|---|---|---|---|
| MRR@10 | 0.1283 | **0.2208** | **+72.1% relative** |
| recall@10 | 0.4062 | 0.4062 | flat |
| improved | — | 4 | |
| regressed | — | 3 | |
| recall lost | — | **1** | `matplotlib__matplotlib-26011` 10 → 11 |
| recall gained | — | 1 | |
| truncated | — | 0 | |

## Gates (pre-registered)

| gate | result |
|---|---|
| G1 recall never falls | **FAIL** — matplotlib-26011 10→11 |
| G2 MRR strictly increases | PASS (+72.1%) |
| G3 artifact bytes zero | PASS (query-time only) |
| G4 determinism | PASS — verified on 3 cells, 3 identical reads each, lever variant matches stored top-10 |
| G5 no truncation | PASS |

**Verdict: KILLED** by the pre-registered gate, same failure mode as the 35-cell sample
(there: seaborn-3190 10→11). The gain is real and large (+72%), but the gate that was
registered before the run — "recall may never fall on any instance" — is not met, and it
failed in exactly the same way twice in two independent samples.

## Pre-registered prediction scored

Predicted: "MRR gain 0 to +8% relative, and at least one recall loss."
Actual: +72.1% and 1 recall loss. **The gain prediction was wrong — the gain did not
shrink.** The recall-loss prediction was correct. A larger-than-predicted gain that
replicates across an independent sample is noteworthy, but it does not convert into a
ship: the gate says KILLED.

## What the two samples together show

| sample | n | MRR gain | recall lost |
|---|---|---|---|
| 35 cells (selection sample) | 35 | +20.6% | 1 |
| 32 held-out cells | 32 | +72.1% | 1 |

Both samples show the same shape: a real ranking gain, always bought with a small number
of off-by-one recall losses where a same-named symbol in a test file is promoted above
the gold file. The mechanism is stable and now measured twice.

## Where L1 stands

Levers A, B, C, D, E, F: all KILLED by their own pre-registered gates.
Best measured KYC MRR@10: 0.2572 (F cap1 on the 35-cell sample) vs codegraph 0.3158 and
graphify 0.3765. L1 is **not** closed.
