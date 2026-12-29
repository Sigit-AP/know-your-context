# L1–L3 global admitted allocation run

**Run date:** 2026-11-22 UTC  
**Repository:** `/root/know-your-context`  
**HEAD verified:** `4064f32e9e79abe3ca0e9195f4373511894faf60`

## Status

**BLOCKED / NOT ADMITTED.** No admitted `manifest.json` was published. Allocation failed closed because the first pinned source contains an empty tracked file:

`graphify/tests/__init__.py`

The allocator rejects empty files before selecting candidates. The destination was pre-seeded with a sentinel and remained unchanged after the failed allocation, demonstrating destination preservation on failure. No benchmark was run.

## Exact commands and exit codes

Commands were run from `/root/know-your-context`.

```text
$ git rev-parse HEAD
4064f32e9e79abe3ca0e9195f4373511894faf60
exit=0

$ git status --short
exit=0

$ python -
# Generated .cache/competitive-acquisition/20261122-admission/inventory.json
# from bench/competitive/corpus/source-selection.json provenance and L1-L3 minima.
exit=0

$ python bench/competitive/corpus/allocate_admitted.py .cache/competitive-acquisition/20261122-admission/inventory.json .cache/competitive-acquisition/20261122-admission/admitted
# failed closed: empty file in pinned source: graphify/tests/__init__.py
exit=2

$ python -c 'from bench.competitive.corpus.allocate_admitted import allocate_admitted; allocate_admitted(...)'
# failed closed: empty file in pinned source: graphify/tests/__init__.py
exit=1
```

The complete command/output record is `.cache/competitive-acquisition/20261122-admission/run.log`.

## Verification result

- Pinned source HEAD/tree validation: **not completed**, because allocation stops at the first empty-file blocker; no source tree hash was accepted.
- Global deduplication: **not applicable**; no candidate allocation was published.
- Actual L1/L2/L3 totals: **not available**; no levels were selected or materialized.
- Per-file hashes: **not available**; no admitted manifest exists.
- Atomic publication: **failure path verified**. A pre-existing destination containing `SENTINEL` remained intact after allocator failure; no replacement directory or admitted manifest was created.
- Destination: `.cache/competitive-acquisition/20261122-admission/admitted/` contains only the preservation sentinel, not an admitted corpus.

## Artifacts

Created under the permitted execution scope:

- `.cache/competitive-acquisition/20261122-admission/inventory.json`
- `.cache/competitive-acquisition/20261122-admission/run.log`
- `.cache/competitive-acquisition/20261122-admission/admitted/SENTINEL`
- this run record

No product source, competitor repository, or admitted manifest was modified.
