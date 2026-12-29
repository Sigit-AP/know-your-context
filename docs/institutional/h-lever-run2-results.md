# Lever H on the pre-registered sample — final measurement

**Run:** `bench/institutional/results/swebench-run2` (kyc only; opponents reused from run 1
per pre-registration §3). 36 cells, 35 OK, paired n = 35.
**Preregistration:** `docs/institutional/preregistration-candidate-aggregation.md`, frozen
2026-11-30T04:30:33Z — before this run existed.
**Analysis:** `scratch/candidate-proto/cross_run_analysis.py` (recomputes metrics from raw
rows; does not import the harness's scoring path).

## 1. Verdict

**H is a small, statistically insignificant improvement, and KYC remains behind graphify.**
It does not close L1.

| pair | MRR@10 | recall@10 | Wilcoxon p | Cliff's δ |
|---|---|---|---|---|
| kyc run-1 → run-2 (H) | 0.2004 → **0.2137** (+0.0133) | 0.4286 → **0.4857** (+0.0571) | **0.93055** | — |
| kyc(run-2) vs graphify | 0.2137 vs **0.3765** (−0.1628) | 0.4857 vs **0.6857** | 0.04967 | **−0.2841** |
| kyc(run-2) vs codegraph | 0.2137 vs 0.3158 (−0.1022) | 0.4857 vs 0.4857 | 0.22420 | −0.0694 |

Reading, in order:

1. **H's own effect is noise.** Paired Wilcoxon p = 0.93055. Recall rose by 0.057 and MRR by
   0.013, both far below the pre-registered MDE (|δ| ≥ 0.2587). Under the rule frozen in
   §5 of the pre-registration this is **INDETERMINATE as a win** — the lever moved in the
   right direction and the movement is not distinguishable from chance.
2. **KYC still loses to graphify.** After H, the gap widened on MRR (0.2004 → 0.2137 is
   +0.0133, while graphify sits at 0.3765). p = 0.04967 and δ = −0.2841 clears the MDE, so
   this is a **KALAH** that the sample can support.
3. **vs codegraph it stays INDETERMINATE.** δ = −0.0694 is far below the MDE; p = 0.224.
   Reporting this as a loss would be exactly the over-claim the MDE bar exists to stop.
4. **Recall@10 vs codegraph is now equal** (0.4857 each) while MRR still trails, which means
   KYC finds the file as often but ranks it lower when it does.

## 2. What actually changed, case by case

| | instances |
|---|---|
| gold **gained** in top-10 (H) | 5 — `pallets__flask-5063`, `psf__requests-2674`, `pylint-dev__pylint-7228`, `sphinx-doc__sphinx-8801`, `sympy__sympy-11897` |
| gold **lost** from top-10 (H) | 3 — `astropy__astropy-12907`, `django__django-11049`, `mwaskom__seaborn-3010` |

So H is a reshuffle with a small positive net (+5 / −3), not a fix. The three losses are the
reason a per-instance check matters: an aggregate of +0.057 recall hides them.

## 3. Speed — a separate result, and not a clean win

| | value |
|---|---|
| median speedup per cell | **0.88×** |
| min / max | 0.55× / 2.09× |
| total wall | 20,996 s → 15,587 s (**1.35×**, 5,409 s saved) |

The total improves while the median cell gets *slower*. Both are true because the wins are
concentrated in the large trees (django 1.70× and 2.09×) where the `nodes.node_id` index
dominates, while small trees pay a fixed extra cost. Any claim of "H made KYC faster" would be
false; the speed comes from schema v10 (L-026), not from H.

**Caveat on this comparison:** run-1 and run-2 ran at different times on a shared 2-core host,
so per-cell wall is not a controlled measurement. The schema-level A/B (5,417 s → 1,453.68 s on
one tree, identical row counts) is the controlled one; this table is indicative only.

## 4. Decision

Per the kill criterion recorded in `decision-candidate-aggregation.json` — "reported as a
trade-off, not as a win, unless the 36-instance run shows MRR@10 up by ≥ 0.10 with no RepoBench
drop > 0.01" — H **fails that bar by a wide margin** (+0.0133 against a required +0.10).

H stays in the code but is **not** a level-closing lever, and it is not allowed to appear in
any verdict as an improvement without this record attached. The honest one-line status:
*H is neutral-to-marginally-positive, costs nothing measurable, and does not close the gap.*

**RepoBench is still unmeasured under H** (the rows store only final ranked lists, no scores),
so the second half of the kill criterion cannot be evaluated at all. That check remains open
and must not be assumed satisfied.

## 5. What this licenses

- L1 remains **OPEN**. `ahead_of_both_opponents`, `statistically_significant`,
  `effect_size_adequate`, `no_open_minus` are all still false.
- The next cycle must start from this: KYC now matches codegraph on recall@10 and loses on
  ranking position, and loses to graphify on both. The remaining gap is ranking quality on
  files it already finds, plus the 51% of instances where it finds nothing.