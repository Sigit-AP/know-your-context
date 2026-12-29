# L4 manifest-admission candidate run

**Run date:** 2026-11-22 UTC  
**Decision:** `STAGED_NOT_ADMITTED`  
**Benchmark status:** `BELUM TERUKUR`  
**Candidate:** `.cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json`

## Observed staged corpus

The staged tree was independently rehashed from
`.cache/competitive-acquisition/20261122-l4/staging/L4/files/`; producer totals
were not trusted for these observations.

| Metric | Observed | Required minimum | Shortfall |
|---|---:|---:|---:|
| Files | 12,939 | 5,137 | 0 |
| LOC (newline count) | 4,698,899 | 2,117,598 | 0 |
| Bytes | 219,223,954 | 76,800,000 | 0 |
| Unique SHA-256 hashes | 12,939 | — | — |

Corpus digest (sorted `corpus_path` + NUL + SHA-256 records):
`42ea401d462ff896a7ad56b29acfaeaeea855385e5f7394561dc4d4300c9263c`.
The candidate preserves all 12,939 per-file paths, SHA-256 hashes, byte counts,
LOC counts, source labels, revisions, and overlap/classification evidence from
the staged manifest.

## Double verification

`.cache/competitive-acquisition/20261122-l4/verify.py` was run twice against
the staged L4 tree. Both runs exited 0 and returned byte-identical results:
`errors: []`, `thresholds_met: true`, `file_count: 12939`, `loc: 4698899`,
`bytes: 219223954`, `unique_hashes: 12939`, and the digest above. This verifies
the digest twice; it does not waive admission gates.

## Evidence references

- Staged source manifest and per-file evidence: `.cache/.../staging/L4/manifest.json`
- Source remotes, pinned commits, license identifiers, license paths and license
  hashes: `.cache/.../artifacts/provenance-license.json`
- Source/file baseline and overlap evidence: `.cache/.../artifacts/baseline-hashes.json`,
  `.cache/.../artifacts/overlap-summary.json`
- Independent verifier outputs: `.cache/.../artifacts/verifier-1.json` and
  `verifier-2.json`
- Exact observed totals/status record: `.cache/.../artifacts/staging-summary.json`

The provenance sidecar records retrieved license text, but explicitly says it
was **not independently reviewed**. It is evidence to review, not a completed
license/security gate.

## Admission gates

The candidate records these gates as blocked:

1. Independent license/security review is absent.
2. Accepted immutable L1, L2, and L3 ancestor manifests are absent; research
   notes are not substituted for ancestor manifest artifacts.
3. Full anti-padding/security review is absent.
4. Owner admission signature bound to this candidate and corpus digest is absent.

`admission_signature` is therefore explicitly `null`, with an
`admission_signature_placeholder` explaining that the placeholder is not a
signature. No signature was invented. The candidate is not an admitted-schema
record and must not authorize benchmarking. Do not change the status to
`ADMITTED` until every gate is supplied and independently verified.
