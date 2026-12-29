# Ruling: fair-share source interleave for nested corpus levels

Authority: `docs/plans/FINISH-COORDINATOR.md` (Work selection and execution) and the
coordinator's measured finding on the L1/L2 plan. This ruling precedes implementation.

## Problem, measured not assumed

`bench/competitive/corpus/nested_plan.py` selects the canonical `(source_id, path)`
sorted prefix. `codegraph` sorts before `graphify` and `headroom`, so the prefix is
dominated by one source. Coordinator measurement on the real 4,641-record pool with the
unmodified L1/L2 contract:

| Level | files | loc | bytes | sources represented |
|---|---:|---:|---:|---|
| L1 | 100 | 22,642 | 1,550,454 | codegraph 100 / 100 |
| L2 | 1,000 | 272,603 | 11,859,667 | codegraph 1,000 / 1,000 |

A corpus drawn entirely from one of the three benchmarked products confounds any
comparison with that product's own source. The bytes are real and honestly counted;
the *selection* is the defect.

## Ruling

Level selection MUST distribute eligible files across all available sources rather than
consuming one source's prefix. Concretely:

1. Sources are taken in a deterministic order (sorted `source_id`).
2. Selection proceeds in rounds. In each round, each source with remaining unique content
   contributes its next file in canonical `(source_id, path)` order.
3. Within a level, a content hash is still consumed at most once (unchanged from the
   existing policy). Between levels, nesting still applies: level N+1 contains level N.
4. A source that is genuinely exhausted contributes nothing further and the round
   continues with the remaining sources. Single-source output is therefore still
   *possible*, but only as an observed consequence of exhaustion — never as the default
   behaviour of alphabetical ordering.
5. Each level's result MUST report per-source file counts, loc and bytes, so a level that
   degenerates to one source is visible in the artifact instead of being inferred later.

Whole-file semantics, the raw-newline `loc` convention, dedup-by-SHA-256, honest
overshoot reporting and "planning is never admission" all remain exactly as ruled in
`wave1/nested-methodology.md`. This ruling changes ordering only; it does not reinterpret
any historical measurement, migrate the pinned contract, admit or materialize a corpus.

## Why not reweight by bytes or LOC

Equal file-count shares are the defensible default because they are independent of the
metric being measured. Weighting the corpus by bytes would bias any byte-throughput or
latency-per-byte comparison toward the largest source; weighting by LOC would bias
LOC-normalised metrics the same way. Equal files per source keeps the corpus
construction metric-neutral, and the reported per-source totals let a reviewer detect any
level where equal shares were impossible.

## Consequences to accept explicitly

- Byte overshoot at L1 will be larger than the single-source prefix, because interleaving
  mixes small and large files instead of packing one source densely. The overshoot is
  reported as observed, never disguised as exactness.
- If one source's eligible pool is much smaller than the others, the deep levels (L3-L6)
  will legitimately converge toward the larger sources. That is exhaustion, and must be
  reported as such per level, not hidden.
- Existing selector behaviour stays available for historical reproduction; this is an
  additive selector, not a silent rewrite of `plan_nested`.
