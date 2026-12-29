# Ancestor lineage construction plan

**Observed:** 2026-11-23 UTC  
**Scope:** contract design and temporary-fixture tests only. No corpus generation, source download, admission, or benchmark dispatch is authorized.

## Current decision

**BLOCKED.** L4 depends on three accepted, immutable ancestors: L1, L2, and L3. The current L4 artifact remains `STAGED_NOT_ADMITTED` with `benchmark_authorized: false` and no accepted L1/L2/L3 manifest digests. The contract tests must preserve this state; they are not evidence that any level is admitted.

## Construction contract

A generation is an immutable publication unit. `generation_id` is a non-empty opaque ID and is never reused or edited in place. A manifest records its `generation_id`, `level`, `parent_manifests`, source allocation/reservation lineage, per-file SHA-256 values, and a deterministic global content-hash set. A manifest digest covers the canonical manifest bytes; changing any lineage, allocation, reservation, entry, or parent reference creates a new generation.

### Required lineage

- L1, L2, and L3 are accepted before L4 can be admitted.
- L4 must reference exactly one accepted manifest digest for each of L1, L2, and L3.
- A parent reference is valid only if the referenced generation exists, its digest matches, and its status is `ADMITTED`.
- The L4 global hash set must be disjoint from every accepted ancestor's global hash set; duplicate content is rejected globally, not merely within a level.
- A later generation may supersede an earlier one only by publishing a new immutable record. Existing records remain readable for audit and rollback.

### Source allocation and reservation lineage

Every selected file carries `source_id`, source revision, source path, content hash, and allocation generation. Reservations bind the source revision and candidate hash set to a reservation ID and allocation generation. Allocation may consume only the reservation it names; a changed source revision, reservation digest, or allocation generation invalidates the candidate. Reservation and allocation records are append-only evidence, not mutable directories or implicit append order.

### Publication and rollback

Build into a temporary sibling, verify canonical manifest/corpus digests and all parent/hash/allocation constraints, then atomically publish a generation pointer. On any injected or verifier failure, publish nothing, retain the failed evidence, and leave the prior accepted pointer unchanged. Rollback atomically restores the prior pointer and verifies its digest. With no prior accepted generation, the destination remains absent/blocked; no synthetic fallback is allowed.

## Test boundary

`tests/competitive/test_ancestor_lineage_contract.py` uses only `tmp_path` fixtures containing tiny control bytes. Those bytes are contract controls, never corpus data and never benchmark input. Tests cover immutable generation IDs, allocation/reservation lineage, global hash exclusion, exact parent manifests, atomic publication, rollback, and L4 dependency. The current checked-in/cache state is separately asserted as blocked.

Passing these tests proves only the contract model and failure-closed behavior. It does not create an ancestor, authorize L4, or change `BELUM TERUKUR`.

## Next action

Recover and independently admit L1, L2, and L3 from real pinned sources, then construct L4 against their immutable digests. Until those artifacts, independent review, and rollback proof exist, keep the state `BLOCKED`, keep benchmark dispatch disabled, and do not generate a corpus.
