# Pre-registration — per-file score aggregation (lever H), L1 cycle 2

**Written:** 2026-11-30T04:30:33Z, before any H measurement exists in this repository.
**Author:** parent agent (the gate-keeper), not the builder that implements H.
**Status:** frozen. Amendments must be dated and must state they preceded the metric they affect.

## 1. What is being tested

Lever **H**: order candidates by the **sum of idf over all nodes of a file**, and emit **one
node per file**, keeping the shipped 128-node seed budget. Nothing else changes — no
`max_nodes` / `max_edges` / `max_refs` change, no schema change, no artifact change (the lever
is query-time only).

Prototype evidence that licenses this measurement (5 instances, all run-1 misses):
R@10 0.000→0.400, MRR@10 0.000→0.300, tokens 7,067→4,668 (−34%), median 27.0→21.0 ms.
Prototype fidelity: baseline variant reproduced run-1's recorded top-10 **10/10 identical on
all 5 instances**.

Prototype numbers are **not** a result. They are the reason to spend the measurement.

## 2. Sample — identical to run 1, not re-drawn

- N = 36 (3 per repo × 12 repos), seed **20261129**, sample digest `4bd7e6ae…f9a9b`.
- Paired **n = 35**: `sympy__sympy-24066` stays excluded for the reason recorded in run 1
  (kyc refs cap; graphify `update` stuck >2,000 s in networkx betweenness centrality).
- k ∈ {1, 5, 10}; same instance set, same gold files, same queries.

## 3. Opponents are NOT re-run — and the risk is stated

KYC is re-measured; `graphify.jsonl` and `codegraph.jsonl` from run 1 are reused
(md5 `d89be47d…` / `914387a5…`). Justification: neither opponent's code changed, so their
scores on the same instances are the same quantity. Risk this introduces: host conditions
differ between runs, so the paired statistics borrow the opponents' numbers from a different
moment. Mitigation: pairing is per instance, and every aggregate below is reported as a
paired difference, not as two independent means. If a result lands within one MDE of the
decision boundary, the opponents must be re-run before the verdict is used.

## 4. Metrics and tests — unchanged from run 1

Primary: **MRR@10**. Secondary: nDCG@10, Recall@1, Recall@5, Recall@10, MAP@10.
Paired Wilcoxon signed-rank vs each opponent separately; **never pooled**. α = 0.05; Holm
across the two opponents on MRR@10 (primary family), Holm within opponent for the secondary
family. Cliff's delta with bootstrap CI. Per-repo breakdown and the 231-instance no-name
subset reported as secondary views, never as substitutes.

## 5. Power — the same bar as run 1, so H is judged by the same rule

MDE at n = 35 (from run 1's own power analysis): |dz| ≥ 0.4736 ↔ |δ| ≥ 0.2623, power 0.9999
at δ = 0.5, 0.349 at δ = 0.147.

**Decision rule (fail-closed, identical to run 1):**

1. If the observed effect vs an opponent is **below** MDE and not significant → **INDETERMINATE**.
   INDETERMINATE is never a win. The sample must be enlarged, and the enlargement is its own
   pre-registration.
2. If KYC is **ahead** of both opponents with Holm p < 0.05 and effect ≥ MDE → the L1 condition
   `ahead_of_both_opponents` may be marked met **for this metric only**, and the remaining L1
   conditions must then be checked one by one.
3. If KYC is **behind** an opponent with Holm p < 0.05 and effect ≥ MDE → **KALAH**, recorded
   with the same rigour as a win, and the cycle continues with a new research step.
4. Under no circumstance may a threshold, a k, the sample, or the metric be changed after
   seeing the result.

## 6. Secondary claims that must be reported with the verdict

- **Artifact bytes:** must be unchanged by H. If they move, H is not query-time-only and the
  artifact cell must be recomputed — a correctness claim would be unearned otherwise.
- **Tokens and latency:** before/after per instance. H's prototype cut tokens 34 %; if the
  measured version does not, the prototype's mechanism did not survive the port.
- **RepoBench:** if the existing measured rows can be recomputed with H, report the MRR@10
  delta. A drop larger than 0.01 is a trade-off that must appear in the verdict line, not in
  a footnote.
- **Trim-loop defect:** the cost fix (`service.py` trim loop skipped when the projection
  already fits) is reported separately and is not allowed to be counted as H's gain.

## 7. Kill criteria for the whole cycle

- If H fails to improve **recall@10** by at least the amount that makes the MRR gap closable,
  H is recorded as insufficient and the next research step starts from the measured misses.
- If H improves accuracy but **costs more** tokens or latency than baseline, H is a regression
  dressed as a gain and is reverted.
- If H's port does not reproduce the prototype's direction on ≥ 3 of 5 instances, the port is
  the defect and is fixed before any full run — the prototype is not evidence about the port.

## 8. What this pre-registration does NOT license

- No claim about L2–L6.
- No claim that L1 is closed, even if this metric passes: `statistically_significant`,
  `effect_size_adequate` and `no_open_minus` are separate conditions.
- No claim that a projection from 5 instances became a measurement. Projections stay labelled
  as projections, in the same table, with the sample size attached.