# Canonical inventory sync wave

**Run:** 2026-11-23 UTC  
**Scope:** inventory generation/sync and allocation documentation only. No source repository, benchmark, or source/benchmark commit was changed.

## Authority and mismatch

`bench/competitive/corpus/canonical-inventory.json` is the canonical source of
truth. It contains the reviewed source records, exact pinned Git commits, and
canonical `git-blob-path-sha256-v1` tree hashes. The allocation cache
`.cache/competitive-acquisition/20261122-admission/inventory.json` was stale:
its source commits matched, but six of its seven tree hashes did not match the
actual pinned Git trees. The cache was therefore not authoritative.

The cache was regenerated only after validating every source's actual checked-
out `HEAD`, clean status, committed tree, and pinned tree hash:

```bash
.venv/bin/python -m bench.competitive.corpus.sync_inventory \
  bench/competitive/corpus/canonical-inventory.json \
  .cache/competitive-acquisition/20261122-admission/inventory.json
```

The sync is atomic and preserves:

- `inventory.json.before.json`: SHA-256
  `579251e78efb5822f7a1963618eef6678bcec9c5259582cbc1acdb4726071cd7`
- `inventory.json.after.json`: SHA-256
  `0fa06d9f7fe26425a83e2bf0b27fa6c93cfa7d3b8dd7d23ab4aa8ac619b1e18e`
- verified cache `inventory.json`: the same after SHA-256

## Verification

The allocation verifier was run twice against the regenerated cache:

```bash
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate
```

Both runs returned exit `0`, top-level `status: PASS`, and byte-identical
reports. All seven pinned commits and tree hashes passed. Per-source empty
tracked files remain explicit rejected provenance (graphify 3, headroom 15,
rtk 1, superpowers 1); these are not pin failures and were not hidden or
replaced.

Allocation was exercised with the verified cache and returned exit `0`.
The allocation command in the runbook and admission flow uses this verified
cache path, not the stale canonical-copy predecessor.

## Files

- Added `bench/competitive/corpus/sync_inventory.py`.
- Added this record.
- Updated the untracked cache inventory and preserved before/after artifacts.
- No source repositories were modified.
