# External acquisition safety review: L4

**Review date:** 2026-11-22 UTC  
**Review scope:** audit of the observed L4 staging candidate and its reporting. This review does not admit, authorize, or benchmark the candidate.

## Decision

**Decision: `STAGED_NOT_ADMITTED` / `BLOCKED` / `BELUM TERUKUR`.** The observed artifact is a staging candidate only, not an admitted corpus and not L4-ready. No L4 benchmark may run from it.

The staging manifest at `.cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json` reports `benchmark_authorized: false` and `status: STAGED_NOT_ADMITTED`. Its `files`, `totals`, and `requirements` fields are `null`, and `exact: false`. Although it contains an `entries` array, the manifest is incomplete for admission; no authoritative totals are asserted by this review.

Admission is also blocked by the manifest's recorded gates:

- independent license/security review;
- accepted L1–L3 ancestor manifests;
- full anti-padding review;
- owner admission signature.

In particular, accepted L1–L3 ancestor manifests and license-owner admission signoff are missing. A successful checkout, inventory, verifier, or digest command does not substitute for those gates.

## Observed artifact, without fabricated totals

- Manifest status: `STAGED_NOT_ADMITTED`.
- Benchmark authorization: `false`.
- Manifest entries: `12,939` entries are present in the JSON array; this is not an admission total.
- `files`: `null`.
- `totals`: `null`.
- `requirements`: `null`.
- `exact`: `false`.
- Artifact `corpus_sha256`: `42ea401d462ff896a7ad56b29acfaeaeea855385e5f7394561dc4d4300c9263c`.
- Manifest file SHA-256 verified during this audit: `b36b439794e51a398ca4834975f614747b4182fea681a980e26becbfd76c9777`.

The manifest's `minimums`/`observed` fields are not promoted to admitted totals: the required admission fields are null and the candidate remains blocked. No L4 corpus total, readiness percentage, or benchmark result should be inferred from them.

## Exact verification commands and exit codes

Run from `/root/know-your-context`:

```bash
$ test -f .cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json
# exit 0

$ python3 - <<'PY'
import json
p = '.cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json'
d = json.load(open(p))
print('status=', d.get('status'))
print('benchmark_authorized=', d.get('benchmark_authorized'))
print('entries=', len(d.get('entries', [])))
print('files=', d.get('files'))
print('totals=', d.get('totals'))
print('requirements=', d.get('requirements'))
print('exact=', d.get('exact'))
print('blocked_gates=', d.get('blocked_gates'))
PY
# exit 0
# output:
# status= STAGED_NOT_ADMITTED
# benchmark_authorized= False
# entries= 12939
# files= None
# totals= None
# requirements= None
# exact= False
# blocked_gates= ['independent license/security review',
#                 'accepted L1-L3 ancestor manifests',
#                 'full anti-padding review',
#                 'owner admission signature']

$ sha256sum .cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json
# exit 0
# b36b439794e51a398ca4834975f614747b4182fea681a980e26becbfd76c9777  .cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json
```

The underlying run log is `.cache/competitive-acquisition/20261122-l4/run.log`. It records exit `0` for the detached candidate checkout commands, `inventory`, `inventory-regular-only`, both verifier runs, verifier comparison, immutability checks, artifact digest, official-remote equality, and isolated-checkout cleanliness. Those are staging/preflight results only; they do not establish admission or readiness.

## Safety and admission requirements still open

Before any L4 admission decision, the operator must obtain and record all of the following:

1. Accepted, immutable L1–L3 ancestor manifests and their hash-set baseline.
2. Independent license/security review, including license-owner signoff and obligations handling.
3. Complete admission manifest with non-null, reproducible fields and exact verification evidence.
4. Full anti-padding, duplicate, exclusion, and whole-file integrity review.
5. Atomic admitted publication and benchmark-owner admission signature.

Until every gate passes, retain `STAGED_NOT_ADMITTED`, keep L4 **`BELUM TERUKUR`**, and do not describe the candidate as admitted, ready, benchmark-ready, or measured.

## References

- `docs/research/external-corpus-acquisition-run.md` — audited staging-run record and exact verification evidence.
- `docs/research/external-corpus-acquisition-plan.md` — acquisition controls and admission rules.
- `bench/competitive/levels.py` — executable L4 contract and fail-closed admission check.
- `.cache/competitive-acquisition/20261122-l4/run.log` — recorded staging commands and exit codes.
