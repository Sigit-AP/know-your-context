# L4 external acquisition artifact audit

**Audit target:** `.cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json`  
**Run evidence:** `.cache/competitive-acquisition/20261122-l4/run.log` and the run's
`artifacts/` directory  
**Decision:** `STAGED_NOT_ADMITTED`  
**Benchmark status:** `BELUM TERUKUR`

This is an independent admission audit. A staged corpus is not benchmark input
until every required evidence field is present and the admission decision is
signed. The audit does not treat successful cloning, hashing, or a producer
verifier as admission.

## Admission checklist

| Gate | Required before `ADMITTED` | Current evidence | Result |
|---|---|---|---|
| Per-file list | Non-empty list; each file has path, SHA-256, bytes, and LOC | Manifest has 12,939 entries with per-file fields | PASS |
| Exact requirements | Requested file-count, LOC, and byte requirements recorded, with exact/lower-bound semantics | `minimums` exists; `exact: false`, `admission_mode: lower_bound` | PASS for recording; not an exact contract |
| Observed totals | Non-null computed file-count, LOC, and byte totals | `observed`: 12,939 / 4,698,899 / 219,223,954 | PASS |
| Provenance | Pinned source revision and official remote tied to the artifact | Sidecar evidence records nine remotes and commits; manifest does not carry a complete provenance section | BLOCKED for admission |
| License evidence | License text/identifier, URL or source path, obligations, and independent review decision | `provenance-license.json` says `retrieved_license_text_verified_not_independently_reviewed` | BLOCKED |
| L1–L3 ancestors | Accepted, immutable ancestor manifests for L1, L2, and L3 | No `ancestor_manifests` section; run report explicitly says they are absent | BLOCKED |
| Anti-padding / overlap | Full evidence that all selected content is real, globally unique, and not generated/padded | Producer reports unique hashes and no shortfall; full anti-padding review is listed as blocked | BLOCKED |
| Admission signature | Non-empty owner/admission signature bound to this manifest digest | No `admission_signature` field or signature artifact | BLOCKED |
| Publication | Atomic admitted-generation publication and rollback evidence | Staging exists; no admitted publication was made | BLOCKED |

## Why the current artifact fails closed

The staging summary records `status: STAGED_NOT_ADMITTED`,
`benchmark_authorized: false`, and these blocked gates:

- independent license/security review;
- accepted L1–L3 ancestor manifests;
- full anti-padding review; and
- owner admission signature.

The manifest has useful measurement evidence: the per-file list is non-empty,
observed totals are populated, the lower-bound minima have no shortfall, and two
producer verifier outputs report identical totals and corpus digest. Those facts
show that materialization completed; they do **not** satisfy admission.

In particular, a lower-bound overshoot is not an exact-sized artifact, and a
producer-side license retrieval status is not an independent license decision.
Without ancestor manifests, L4 cannot establish the required level lineage.
Without a signature, no authorized party has admitted this exact digest. The
safe result is therefore to reject admission rather than infer approval from
successful commands or verifier exit code 0.

## Required re-audit inputs

To advance this artifact, attach or publish, without editing the staged
manifest in place:

1. exact requirement records and the explicit lower-bound/exact decision;
2. independently reviewed provenance and license obligations for every source;
3. immutable accepted L1, L2, and L3 manifests plus their digests;
4. a completed anti-padding, global-overlap, and security review;
5. atomic publication/rollback evidence for a fresh generation; and
6. an admission signature covering the final manifest and corpus SHA-256.

Until all six are present, retain `STAGED_NOT_ADMITTED` and `BELUM TERUKUR`.
Do not run or publish benchmark results from this staging generation.
