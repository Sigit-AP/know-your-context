# T2 lineage closure audit

**Observed:** 2026-11-23 UTC  
**Repository:** `/root/know-your-context`  
**HEAD:** `4064f32e9e79abe3ca0e9195f4373511894faf60`  
**Scope:** T2 admission-lineage audit only. No source, corpus, or benchmark dispatch was performed.

## Decision

**BLOCKED / L4-first allocation not admissible.** The current canonical state is PASS/0 for the prerequisite pin gate, but no L1–L3 ancestor is admitted and L4 remains staged only. PASS/0 is not an admission decision.

The exact required ancestor set for an L4 admission is three immutable, accepted manifests:

| Required ancestor | Required evidence | Current state |
|---|---|---|
| L1 | admitted manifest, digest-linked to its files and source revisions | **ABSENT** |
| L2 | admitted manifest, digest-linked to its files and source revisions | **ABSENT** |
| L3 | admitted manifest, digest-linked to its files and source revisions | **ABSENT** |

Each manifest must be an admitted (not proposal or staging) record containing the declared requirements, observed totals, per-file SHA-256 and provenance, verified source revision(s), global uniqueness membership, and its immutable manifest/corpus digest. The three records must be accepted ancestors, not the historical L1–L3 allocation projection or a research note. The L4 manifest must reference exactly `L1`, `L2`, and `L3` by immutable digest; `null`, omitted, or a decision-document reference is a blocker.

## Reservation lineage for L4-first allocation

L4-first means reserving L4 content before allocating residual L1–L3 content, while preserving a replayable reservation ledger. It does not waive admission gates or permit reuse. A valid run must retain, outside the published corpus, an immutable run directory with:

```text
.cache/competitive-acquisition/<run-id>/
  inputs/          # HEAD, source commits/tree digests, inventory digest, minima
  reservations/    # free-space observations and reservation calculation
  allocation/      # append-only candidate ledger and overlap/exclusion reports
  manifests/      # candidate manifests; never edited in place
  artifacts/      # provenance, license/security, verifier, approval, rollback proof
  logs/            # exact commands, exit codes, and state transitions
  staging/L4/      # quarantine only; never benchmark input
  admitted/       # generation-published only after all gates pass
```

Every reservation/allocation row must preserve source ID and revision, path, content SHA-256, bytes, LOC, eligibility/rejection reason, and the allocation generation. The L4 record must bind the inventory, allocation, manifest, corpus, reservation, verifier, approval, and rollback digests. Later L1–L3 allocation must cite that exact L4 generation and exclude every L4 content hash; it must never select from a mutable directory, append order, or `tail -1`. A failed or projected reservation is not an admitted ancestor.

## Current absence, verified

The checked-in/cache evidence shows:

- `.cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json` has `status: STAGED_NOT_ADMITTED`, `benchmark_authorized: false`, and `ancestor_manifest_evidence.accepted_manifest_refs.L1/L2/L3 = null`.
- Its `ancestor_manifests` value is `null`; its blocked gates include accepted L1–L3 ancestors, independent license/security review, anti-padding review, and owner signature.
- The staged L4 totals are 12,939 files / 4,698,899 LOC / 219,223,954 bytes, but observed totals do not establish admission.
- No canonical `bench/competitive/corpus/L1`, `L2`, `L3`, or `L4` admitted generation exists. The historical 6,100-file L1–L3 selection is a reservation projection, not accepted lineage.
- The current global pool was previously measured at 6,484 unique hashes versus 11,237 L1–L4 minimum files. That shortfall independently blocks a no-reuse global admission; it must not be repaired with reuse, padding, truncation, or synthetic files.

## Atomic publication and rollback contract

Publication is allowed only after the three accepted ancestor digests, all independent reviews, and owner approval are bound to the final manifest and corpus digest. The publisher must:

1. Build a new generation in a temporary sibling; never edit an admitted/staged manifest in place.
2. Verify per-file hashes, observed totals, manifest/corpus digests, reservation evidence, and independent verifier outputs before publication.
3. Fsync required files/directories, then atomically switch the generation pointer (or atomically install the first generation when no pointer exists).
4. Keep the previous accepted generation and its evidence until publication and a rollback exercise are verified.
5. Set authorization false and stop readers/benchmark workers on failure; retain the failed generation and logs.
6. Atomically restore the prior pointer and verify its manifest, corpus, and reservation digests. If no prior generation exists, leave the destination absent/blocked—never synthesize a fallback.
7. Record operator, timestamp, reason, recovered bytes, and the exact exit-coded rollback result.

The existing transaction-like materializer's temporary sibling/backup behavior is only partial evidence: no admitted L4 generation, generation pointer, injected-failure proof, or admitted rollback artifact exists. Therefore atomic publication/rollback is **required but currently unproven**.

## Benchmark boundary

No benchmark dispatch is authorized. `STAGED_NOT_ADMITTED`, missing L1–L3 ancestor digests, missing approval/review evidence, or an incomplete rollback proof must leave the level `BELUM TERUKUR`. A verifier pass, numeric threshold, or PASS/0 prerequisite cannot authorize KYC, Graphify, or CodeGraph execution.

**T2 result:** `BLOCKED / missing L1-L3 admitted manifests and reservation lineage / L4 STAGED_NOT_ADMITTED / benchmark dispatch = none`.
