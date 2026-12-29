# L4 external acquisition audit — 2026-11-22 UTC

## Disposition

**`STAGED_NOT_ADMITTED`; benchmark authorization: false.** This is a staging candidate only. It is not an admitted L4 corpus, is not L4-ready, and must not be used for benchmarking.

The manifest is incomplete for admission: `files`, `totals`, and `requirements` are `null`; `exact` is `false`; and no accepted L1–L3 ancestor manifests or license-owner admission signoff are present. The manifest contains an `entries` array, but that does not by itself establish an admitted corpus or authoritative totals. No totals are asserted here.

Blocked gates recorded by the manifest:

- independent license/security review;
- accepted L1–L3 ancestor manifests;
- full anti-padding review;
- owner admission signature.

The staging manifest records `corpus_sha256` `42ea401d462ff896a7ad56b29acfaeaeea855385e5f7394561dc4d4300c9263c`. This is an artifact digest only, not an admission or readiness claim.

## What was actually verified

The acquisition run log records successful commands for the nine detached checkouts and the inventory/verifier steps. Every listed command below exited `0`:

- `git clone`, `git fetch`, `git checkout`, and `git remote` for each candidate;
- `inventory`;
- `inventory-regular-only`;
- `verifier-1`;
- `verifier-2`;
- `cmp-verifiers`;
- `chmod-readonly-manifest-tree`;
- `chmod-immutable-manifest`;
- `artifact-sha256`;
- `official-remote-equality`;
- `isolated-checkout-cleanliness`.

These exit codes prove that those staging/preflight commands completed. They do **not** prove admission, ancestor completeness, license-owner approval, or L4 readiness.

## Exact verification commands and exit codes

Run from the repository root (`/root/know-your-context`):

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

The source run log is `.cache/competitive-acquisition/20261122-l4/run.log`; its recorded command lines end in `exit=0`, including both verifier passes and their comparison. No command in that log constitutes admission.

## Required next state

Do not label this candidate `L4 admitted`, `L4 ready`, `benchmark-ready`, or `measured`. Admission remains blocked until the L1–L3 ancestor manifests are accepted, license/security review and anti-padding review are complete, the manifest is complete and admission-backed, and the benchmark owner records signoff. Until then the L4 cell remains **`BELUM TERUKUR`**.
