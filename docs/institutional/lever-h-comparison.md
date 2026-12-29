# Lever H sample (n=24) — paired comparison vs both opponents

Same 24 instances as `lever-h-results.md`. Opponents run with the unchanged drivver
`bench/institutional/swebench.py::run_instance` on the same trees
(`scratch/heldout-h/results/opponents/`). Paired, **per opponent, never combined**.

Scorer: `scratch/l1-cycle4/compare_h.py`.

## MRR@10 on the 24 H-sample cells

| product | MRR@10 | recall@10 |
|---|---|---|
| KYC baseline | 0.2309 | 0.6250 |
| **KYC + lever H** | **0.3424** | **0.6667** |
| graphify | 0.3341 | 0.6250 |
| codegraph | 0.3098 | 0.4583 |

KYC+H is nominally ahead on MRR@10 by +0.008 over graphify and +0.033 over codegraph.

## Per opponent, paired (n=24)

**vs graphify** — Cliff +0.0191, p 0.925 → not significant, effect negligible.
Recall: KYC+H 0.6667 vs graphify 0.6250 (KYC ahead here).

**vs codegraph** — Cliff +0.1372, p 0.706 → not significant.
Recall: KYC+H 0.6667 vs codegraph 0.4583.

## Combined with the 35-cell run-1 sample (n=59, same opponents, same protocol)

| | KYC+H | graphify | codegraph |
|---|---|---|---|
| MRR@10 | 0.3118 | **0.3592** | 0.3134 |

- vs graphify: Cliff −0.0937, p 0.390 → **behind, not significant**
- vs codegraph: Cliff +0.0652, p 0.993 → equal

So the lead on the 24-cell sample does not hold on the combined 59: KYC+H is still
behind graphify there. The 24-cell lead (+0.008) is inside noise.

## Verdict on the L1 closing conditions

| condition | state |
|---|---|
| ahead_of_both_opponents | **no** — ahead only on the 24-cell sample, behind graphify on the 59-cell combined |
| statistically_significant | **no** (p 0.39 / 0.99 combined; 0.92 / 0.71 on 24) |
| effect_size_adequate (|Cliff| ≥ 0.5) | **no** (|Cliff| ≤ 0.14) |
| power_adequate | n=59 → ADEQUATE for |d| ≥ 0.36 only |
| no_open_minus | **no** |

Lever H is a **confirmed improvement over the baseline** and passes its own gates on the
fresh sample. It does **not** close L1.
