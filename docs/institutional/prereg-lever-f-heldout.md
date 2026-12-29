# Pre-registration — lever F (cap 1) confirmed on a held-out sample

**Frozen:** 2026-12-28T03:30:00Z, before any held-out ingestion or query exists.
**Sample:** the 264 SWE-bench-Lite `split: test` instances that are NOT in the cycle 1–4
sample (the 36 already used are excluded, so nothing here has ever been measured).

## Why this exists

Lever F (cap 1) was selected after ~8 variants on the SAME 35 cells. That is a
multiple-comparison risk: a positive number there is not evidence of generalisation.
This pre-registration tests F cap 1 on data no variant was ever scored on, and asks the
same pre-registered gates. If it passes, the selection is confirmed; if it fails, F is dead
and the selection was selection, not discovery.

## Sample and draw

- Population: the 264 unused instances (all `split: test`).
- Draw: stratified by repo, **N = 48** (4 per repo where available), seed **20261128**,
  drawn with `random.Random(20261128)` over the sorted qid list per repo.
- Paired baseline vs lever on the same store, same snapshot, same query.
- No cell dropped after seeing a result. Ingest refusals are recorded as `UNSUPPORTED`
  (measured cells), not silent skips.

## Variant under test (exactly as measured on the 35 cells)

1. query-time only: `KnowledgeService._ordered_candidates` patched, index untouched;
2. identifiers extracted from `request.purpose` with `[A-Za-z_][A-Za-z0-9_]{3,}`,
   exact case, and "specific" = CamelCase (an upper char after the first) or `_` present;
3. promote at most **one** matching node, in its existing rank order;
4. no candidate is removed; no index/artifact change.

## Metrics (identical to the 36-cell specification)

MRR@10 (primary), recall@10, MRR|found, per-instance improved/regressed, per-repo,
name-hint subset, artifact bytes, latency, tokens.

## Gates (all must pass; any failure = KILLED)

| # | Gate | Requirement |
|---|---|---|
| G1 | recall@10 | must **never fall** on any instance (strict, per the pre-registration) |
| G2 | pooled MRR@10 | strictly **increases** |
| G3 | artifact bytes | delta exactly **0** |
| G4 | determinism | identical top-10 across 3 reads |
| G5 | no truncation | `truncated` never true |

## Prediction (pre-registered, to be scored)

On the 35-cell sample F cap 1 gave MRR 0.2133 → 0.2572 (+20.6%) with 1 recall loss.
**Base rate** for a post-selection effect surviving a fresh sample: regression to the mean
is the norm, so I predict the gain shrinks. **Point prediction: MRR gain 0 to +8% relative,
and at least one recall loss.** If the held-out gain exceeds +15% relative with zero recall
loss, that would be a genuine surprise and worth a second sample.

## What it would take to close L1

Even a confirmed +20% MRR would leave KYC at 0.2133·1.2 ≈ 0.256 against codegraph 0.3158 and
graphify 0.3765. So this pre-registration decides whether F is real, not whether L1 closes.
