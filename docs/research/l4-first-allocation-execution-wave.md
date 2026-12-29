# L4-First Global Allocation Execution Wave

**Run:** `20261123-l4-first`  
**Decision:** `BLOCKED` / `STAGED_NOT_ADMITTED`  
**Benchmark:** not run; authorization remains `false`.

## Inputs and repeat proof

- Canonical inventory: `bench/competitive/corpus/canonical-inventory.json`
- Inventory SHA-256: `0fa06d9f7fe26425a83e2bf0b27fa6c93cfa7d3b8dd7d23ab4aa8ac619b1e18e`
- Canonical source validation: PASS for all 7 pinned commits/tree hashes.
- Fresh planning/verifier passes: both exit `2` (fail closed), JSON outputs byte-identical.
- Pass digest: `42e3587147b0f141f1d8455c4247eaf4353fab759b760b01dc2d79e64a18bc87`.
- No materializer was invoked. The existing `admitted/SENTINEL` was preserved byte-for-byte.

## Exact blockers

1. **L4 requirements are absent from the canonical inventory.** The allocator rejects the input with `requirements missing for L4`; no L4 reservation can be created honestly.
2. **Per-source provenance is incomplete.** Each of the seven source records lacks the required `url`, `license`, `rationale`, and `eligibility_policy` fields. Pinned commit/tree evidence alone is not complete admission provenance.
3. **No admitted ancestor lineage or approval record is present.** Therefore no atomic admitted generation may be published, even though source pin verification passes.
4. **Empty files are excluded:** 20 tracked empty files were reported by the verifier (3 graphify, 15 headroom, 1 rtk, 1 superpowers). They cannot count toward minima.

## Capacity and deficits

The deduplicated, non-empty inventory provides only an **unfiltered upper bound** of 6,484 unique content hashes, 4,831,244 LOC, and 288,570,840 bytes. It is not admitted capacity because eligibility/license/provenance review is incomplete.

| Contract | Required files | Required LOC | Required bytes |
|---|---:|---:|---:|
| L1–L3 total | 6,100 | 358,220 | 24,400,000 |
| L4 | 5,137 | 2,117,598 | 76,800,000 |
| L1–L4 total | 11,237 | 2,475,818 | 100,800,000 |
| Unfiltered unique upper bound | 6,484 | 4,831,244 | 288,570,840 |
| Global shortfall | **4,753** | 0 | 0 |

Because L4 requirements are absent, the L4 reservation and residual L1–L3 selection are deliberately **not computed**. The file-count shortfall alone proves the current pool cannot satisfy the global L1–L4 no-reuse contract; no padding, duplication, truncation, synthetic content, or best-effort admission was attempted.

## Publication result

- Plan: structured BLOCKED report only.
- L4: `NOT_CREATED_REQUIREMENTS_ABSENT`.
- Residual L1–L3: `NOT_COMPUTABLE_WITHOUT_VALID_L4_RESERVATION`.
- Destination: sentinel preserved; no manifest or admitted files created.
- Required next inputs: add the reviewed L4 minimum contract, complete per-source provenance/license/eligibility records, provide immutable L1–L3 ancestor/approval lineage, then rerun two fresh identical passes. Do not benchmark staging.

Artifacts are under `.cache/competitive-acquisition/20261123-l4-first/`.
