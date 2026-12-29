# Global Corpus Allocation Optimization

**Status:** design-only; no corpus is admitted by this document.  
**Scope:** deterministic allocation of one globally unique source pool to L1–L6, with L4 protected before L1–L3.

## Problem and non-negotiable constraints

The previous allocator filled L1–L3 first. That makes their local success misleading: the remaining pool can be too small for L4, even though the product target is L1–L6. Allocation must therefore be global, not a sequence of independent per-level selections.

The allocator MUST preserve:

- one immutable source-selection record per file (URL/archive digest or repository revision, subpath, license, and rationale);
- no duplicate canonical content hash anywhere in L1–L6, not merely within a level;
- no empty, generated/vendor/cache/build, copied-snapshot, truncation, or padding files;
- byte-identical input trees for KYC, Graphify, and CodeGraph;
- deterministic output from pinned inputs, policy version, and tie-break rules;
- fail-closed publication when any manifest, tree, or provenance hash disagrees.

The allocator is a planner. It must never make an infeasible level appear feasible by duplicating a file, truncating a source, synthesizing bytes, or silently relaxing a minimum.

## Minimum requirements and allocation order

The current level minima are:

| Level | Files | LOC | Bytes |
|---|---:|---:|---:|
| L1 | 100 | 5,843 | 400,000 |
| L2 | 1,000 | 58,295 | 4,000,000 |
| L3 | 5,000 | 294,082 | 20,000,000 |
| L4 | 5,137 | 2,117,598 | 76,800,000 |
| L5 | 10,274 | 4,235,196 | 153,600,000 |
| L6 | 20,548 | 8,470,392 | 307,200,000 |

These are lower bounds. Whole files are indivisible, so an admitted level may exceed one or more minima. The manifest must report both the requested minimum and the exact observed total; `exact: false` is required when overshoot is caused by whole-file selection.

Allocation priority is:

1. Reserve a feasible L4 candidate set against the global pool.
2. Reserve L5 and L6 capacity when those levels are in scope; otherwise report them as infeasible rather than consuming their evidence.
3. Allocate L1, L2, and L3 from the residual pool, in descending level order (L3, then L2, then L1) so the largest residual demand is tested first.
4. Run a global reconciliation and publish only if every required level passes all dimensions and every hash is unique.

“Reserve” means a provisional, deterministic claim in the allocation ledger, not permission to publish. A reservation is released and recomputed if a later level cannot meet its minima or if any verification gate fails.

## Feasibility assessment for L1–L3 after protecting L4

Let `U` be the set of eligible files after provenance, type, safety, and content deduplication. Let `R4` be the selected L4 reservation and `U' = U - R4` be the residual set. For each level `k`, define actual totals over its selected files:

```
A(k) = (files(k), loc(k), bytes(k))
M(k) = (min_files(k), min_loc(k), min_bytes(k))
pass(k) = A(k) >= M(k) componentwise
```

The allocator must calculate the residual lower-bound capacity before attempting L1–L3:

```
capacity(U') = (sum files, sum loc, sum bytes) over every eligible file in U'
```

This is only a necessary bound: it does not prove that a valid selection exists because files may be rejected by language, source, path, or duplicate policy. The stronger assessment runs the actual deterministic selector on `U'`, then records:

- `available_after_L4`: all three residual totals;
- `selected_actual`: exact totals selected for L1, L2, and L3;
- `headroom`: `available_after_L4 - remaining_minima`, componentwise;
- `binding_dimension`: the dimension with the smallest normalized headroom;
- `status`: `PASS`, `INSUFFICIENT`, or `BLOCKED_BY_POLICY`.

L1–L3 can still meet their minima only when each selected level passes and the union of L1–L3 is globally disjoint from L4 (and from L5/L6 reservations). A positive file-count headroom with negative LOC or byte headroom is insufficient. If the residual aggregate lower bound is below any remaining minimum, the result is immediately `INSUFFICIENT`; do not run a best-effort allocator and call it admission.

Because L4 is reserved first, a failed L1–L3 assessment must not backfill from L4. The report must say which dimension failed and how much is missing. L4 remains protected unless the operator explicitly changes the policy version and starts a new allocation run.

## Deterministic selection algorithm

### 1. Build the eligible candidate ledger

From pinned sources, enumerate candidates with a canonical UTF-8 relative path and these fields:

`source_id`, immutable source revision/archive SHA-256, source subpath, canonical path, language, raw byte SHA-256, byte count, LOC count, provenance/license, and rejection flags.

Reject before ranking any candidate that is unsafe, unlicensed/unknown under policy, generated/vendor/build/cache, empty, padding-like, malformed, or a duplicate raw content hash. Duplicate content is represented once globally; the retained representative is the one with the lexicographically smallest `(source_id, canonical_path)`, while all discarded aliases remain in the audit ledger.

### 2. Score by deterministic marginal utility

For each target level, rank candidates by a policy-versioned tuple, not by filesystem order or discovery order. The default tuple is:

```
(
  source_diversity_need,
  language_diversity_need,
  deficit_coverage,
  marginal_bytes,
  marginal_loc,
  -canonical_path
)
```

The first three fields are computed from the current reservation and deficits; the final tie-break is ascending canonical `(source_id, path)` (written as a negative only to show descending tuple notation). `deficit_coverage` favors a file that advances a currently deficient dimension without sacrificing provenance diversity. No random seed, mtime, inode, or parallel completion order may affect the result. The policy version and selector implementation digest are part of the run identity.

Selection is a constrained greedy pass: repeatedly take the highest-ranked candidate that does not violate uniqueness or source policy, until all three lower bounds are met. Then stop; do not pad to a round number. If a level cannot pass, return its deficit and the remaining candidate ledger rather than relaxing constraints.

For a stronger optimization pass, compare a bounded set of deterministic alternatives (same candidate order, fixed beam width) and choose the feasible plan with the smallest normalized overshoot, then smallest source concentration, then lexicographically smallest plan digest. The bounded search is an optimization, never a correctness requirement: a feasible result must remain reproducible by the greedy fallback.

### 3. Protected L4 transaction

Create `allocation-vN` with a candidate L4 reservation and a frozen reservation digest. Verify L4's actual totals and hashes. Only after that digest passes may the selector compute `U'` and allocate other levels. If L4 has no feasible candidate set, stop the run as `INSUFFICIENT_UNIQUE_CAPACITY`; do not consume the pool for L1–L3.

If L5/L6 are required, they receive the same protected treatment before L1–L3. Their known inventory shortage (3,483 files for L5 and 13,757 for L6 before content deduplication in the materialization review) is a kill-trigger, not an invitation to extrapolate.

## Lower-bound actual totals and manifests

Every level manifest must include:

- `minimum`: requested files/LOC/bytes;
- `actual`: exact selected files/LOC/bytes;
- `exact: false` when whole-file overshoot applies;
- `lower_bound: true` for the admission interpretation;
- `selected_content_hashes` and sorted per-file entries;
- `excluded_duplicate_aliases` with their retained representative;
- `allocation_run_id`, policy/selector version, source ledger digest, and predecessor reservation digest;
- `status` and machine-readable deficits.

“Lower bound” describes the claim, not an estimate: actual totals must be measured from the materialized bytes and must be at least the stated minima. Estimated inventory, repository size, or source declarations cannot satisfy admission.

## Tree-hash and publication gates

Use separate canonical hashes:

1. **Manifest hash:** SHA-256 of canonical JSON (sorted keys, compact separators, UTF-8), excluding the hash field itself.
2. **Tree hash:** SHA-256 over sorted records of `canonical_path`, raw file SHA-256, byte count, and LOC, with an explicit record separator. Hash paths and metadata, not filesystem traversal order.
3. **Global uniqueness hash:** SHA-256 of the sorted union of all selected raw content hashes.
4. **Fan-out hash:** the same tree hash must be observed in the clean KYC, Graphify, and CodeGraph input trees.

Before publication, a fresh-process verifier must prove:

- manifest hash, tree hash, and every per-file hash match;
- actual totals recompute exactly from disk and satisfy minima;
- global content hashes are unique across L1–L6;
- every selected path has a provenance record and every rejected duplicate is explainable;
- no unmanifested file, symlink escape, generated/padding file, or product output exists in an input tree;
- all three product copies have the same manifest/tree/global-uniqueness hashes;
- a failed verification leaves the prior accepted generation untouched.

Only then atomically publish an immutable generation and pointer. A hash mismatch, count mismatch, missing provenance, duplicate, or fan-out drift is fail-closed and invalidates the run; it is never repaired by editing the manifest after the fact.

## Kill criteria and alternatives

Stop and mark the affected levels `BELUM TERUKUR` / `INSUFFICIENT_UNIQUE_CAPACITY` when any of these holds:

- L4 cannot meet all three minima from eligible, globally unique files before L1–L3 allocation;
- after L4 (and required L5/L6) reservation, residual lower-bound capacity is below any L1–L3 minimum;
- deterministic selection cannot satisfy a minimum because policy exclusions, language/source constraints, or deduplication remove the needed files;
- L5/L6 remain below their file/LOC/byte minima after real deduplication;
- any duplicate, padding, truncation, synthetic file, or untracked provenance is detected;
- two fresh-process selections differ for the same source/policy digests;
- any manifest, tree, global uniqueness, or product fan-out hash differs;
- publication or rollback cannot preserve the prior accepted generation.

The only valid alternatives are: add pinned immutable sources and start a new allocation run; explicitly reduce the requested level scope/minima in a new policy decision; or publish only the levels that independently pass while retaining failed levels as blocked. Never borrow L4 files, reuse content under another path, or report a lower-bound shortfall as a benchmark corpus.

## Pre-mortem

- **Tiger — L4 reservation is technically large but source-concentrated.** Mitigation: enforce source and language diversity quotas as hard policy and report the binding quota.
- **Tiger — aggregate residual bytes pass but no whole-file combination passes LOC/files.** Mitigation: run the actual constrained selector and retain the failed deficit certificate; aggregate capacity is only a necessary bound.
- **Elephant — source trees change between inventory and copy.** Mitigation: pin revision/archive digest and rehash every source file immediately before staging.
- **Elephant — product adapters mutate inputs.** Mitigation: hash before and after each adapter and fail closed on any drift.
- **Paper tiger — deterministic overshoot is waste by itself.** Overshoot is acceptable under lower-bound admission when it is measured, explained, and not synthetic; optimize it, but do not trade away provenance or uniqueness.

## Decision record

The allocator must prefer an honest partial result over a complete-looking corpus. The first implementation milestone is not a benchmark run: it is one independently verified L4-first allocation ledger that proves whether L1–L3 remain feasible, with exact actual totals, lower-bound semantics, and matching tree hashes across all product inputs.
