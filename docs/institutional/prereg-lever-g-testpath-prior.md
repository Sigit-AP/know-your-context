# Pre-registration — lever G: lever F cap 1 + a test-path prior

**Frozen:** 2026-12-28T05:10:00Z, before any cell of this sample is ingested or scored.

## Why

Lever F cap 1 gained MRR in both samples but lost recall exactly twice, and both losses
have the same shape: the promoted node lived in a **test** file.

| cell | promoted file | baseline rank → lever rank |
|---|---|---|
| mwaskom__seaborn-3190 | `tests/_core/test_plot.py` | 10 → 11 |
| matplotlib__matplotlib-26011 | `galleries/examples/misc/custom_projection.py` | 10 → 11 |

And across every instance of this benchmark family, the gold file is **never** a test
file: 0/300 in the segment, 0/32 in the held-out cells. So promoting a test file is a
prior error, not a trade-off.

## Change (one condition added to lever F cap 1)

Do not promote a node whose `source_file` is a test path:

```
path in tests/testing/  OR  basename starts with test_  OR  basename == conftest.py
```

Everything else is identical to F cap 1: query-time only, exact-case identifier match,
"CamelCase or underscore" specificity filter, at most one promotion, no candidate removal,
no index change, 0 artifact bytes.

## Sample (third, disjoint)

The 228 unused instances minus sympy. **sympy is excluded a priori on a measured producer
limit, not on a result**: all 5 sympy cells attempted so far (1 in the selection sample,
4 in the held-out sample) were refused by `INGESTION_BUDGET_EXCEEDED: refs budget`, 0 OK.
Recorded here before drawing.

Draw: stratified by repo, **N = 24** — 8 django, 4 matplotlib, 4 scikit-learn, 4 pytest,
4 sphinx — seed **20261130**, sorted qid list per repo, `random.Random(20261130)`.
None of these instances was ever scored by any variant.

## Gates (same as the held-out pre-registration; any failure = KILLED)

| # | Gate | Requirement |
|---|---|---|
| G1 | recall@10 | never falls on any instance |
| G2 | pooled MRR@10 | strictly increases |
| G3 | artifact bytes | delta exactly 0 |
| G4 | determinism | identical top-10 across 3 reads (2 cells spot-checked) |
| G5 | no truncation | `truncated` never true |

## Prediction

F cap 1 gained +20.6% and +72.1% MRR on the two earlier samples with 1 recall loss each.
With the test-path prior removing the mechanism of both losses, I predict **MRR gain
+25% to +50% relative with zero recall loss**. If the gain collapses to ~0, the prior was
doing the work, not the promotion.
