# Lever G sample (n=24) — paired comparison vs both opponents

Sample: 24 instances never scored before (seed 20261130). Opponents run with the
unchanged driver `bench/institutional/swebench.py::run_instance` on the same trees
(`scratch/heldout-g/results/opponents/`). Paired, per opponent, **never combined**.

Scorer: `scratch/l1-cycle4/compare_g.py` → `scratch/heldout-g/results/comparison.json`.

## MRR@10 (primary)

| product | MRR@10 | recall@10 |
|---|---|---|
| KYC baseline | 0.2407 | 0.4583 |
| **KYC + lever G** | **0.4330** | 0.5833 |
| graphify | 0.3838 | **0.6667** |
| codegraph | 0.2338 | 0.4583 |

KYC+G is the highest point estimate on MRR@10 — first time in this project.

## Per opponent (paired, n=24)

**vs graphify**
- Cliff's delta (base) −0.2257, p 0.0749
- Cliff's delta (+G) **+0.0208**, p **0.7108** → not significant, effect negligible
- recall: KYC+G 0.5833 vs graphify 0.6667 → **graphify still ahead**

**vs codegraph**
- Cliff's delta (base) +0.0139, p 1.000
- Cliff's delta (+G) **+0.2170**, p **0.0682** → not significant at 0.05
- recall: equal (0.5833)

## Status correction (after the replay)

Lever G passes its gates on this 24-cell sample but **fails G1 on the 67 earlier cells**
(2 recall losses, `matplotlib-26011` and `mwaskom-3190`, both baseline rank 10 — a boundary
this sample contains zero of). Combined n=91: MRR 0.1906 → 0.2914, 2 recall lost.
The figures below are measurements on these 24 cells, not a confirmed result.
See `lever-g-results.md` §Replay.

## What this does and does not support

- **Does**: lever G raises KYC's MRR@10 from 0.2407 to 0.4330 on an unseen sample and
  removes the recall regressions (all gates passed).
- **Does not**: establish that KYC beats either opponent. p = 0.71 vs graphify and
  0.068 vs codegraph; the pre-registered effect-size floor (|Cliff| ≥ 0.5) is not met
  (0.021 and 0.217). And graphify still has higher recall@10.
- Not adjusted for multiple comparisons across the levers tried in this campaign.

## State against the L1 closing conditions

| condition | state |
|---|---|
| ahead_of_both_opponents | **point estimate yes** (0.4330 > 0.3838 > 0.2338) — not yet proven |
| statistically_significant | **no** (p 0.71 / 0.068) |
| effect_size_adequate (|Cliff| ≥ 0.5) | **no** (0.021 / 0.217) |
| no_open_minus | **no** — graphify still ahead on recall@10 |

L1 remains open. The gap is now in reach though: a larger sample at this effect size
would be needed to test significance.
