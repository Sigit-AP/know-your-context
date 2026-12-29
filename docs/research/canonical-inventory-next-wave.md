# Canonical inventory next wave

**Run:** 2026-11-23 UTC  
**Scope:** two fresh read-only canonical inventory verifier runs against all seven pinned Git sources. No pin, source repository, corpus, or allocation destination was modified. No benchmark was run.

## Exact command and exit status

Both runs used the same command from `/root/know-your-context`:

```bash
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate
```

| Run | Process exit code | JSON top-level status | Sources checked | stderr |
|---:|---:|---|---:|---|
| 1 | `0` | `FAIL` | 7 | empty |
| 2 | `0` | `FAIL` | 7 | empty |

Exit code `0` is the verifier's diagnostic-report contract; the machine-readable result is `status: FAIL`. The verifier does not rewrite pins or allocate files.

## Exact per-source results

The two runs produced byte-identical per-source results:

| Source | Expected pin | Computed canonical hash | Result / classification |
|---|---|---|---|
| `graphify` | `fb80f2b6d33d8dc3657c6991db1b281b9ae426b93fee863df560b6509105095b` | `fb80f2b6d33d8dc3657c6991db1b281b9ae426b93fee863df560b65095b` | **PASS**; exact canonical pin |
| `codegraph` | `ea01726c3ced24d63bef810e5951e405caa33eeed6eff4202435a4c607171876` | `fe5f1c917e9bf4da6d5f620b36d43519a013cdb9e07770c42a6405c44cbbabe6` | **FAIL**; path-component ordering-era pin |
| `headroom` | `08d0bfcb59db06cc6b4a5acd5047203a6b4901003cb7497e64d31282735f8f93` | `ca626a2c9bc75293323e3a6cfaff4217c60fbf7d32a7e889da93b3d85c911686` | **FAIL**; path-component ordering-era pin |
| `pm-skills` | `37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247` (63 hex chars) | `37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247f` | **FAIL**; malformed/truncated inventory pin (length 63) |
| `rtk` | `6dd36414ca75bcb65061e1cea88626e934366b0a91489863e5ac938874ac59cb` | `e9bc5cf7ac94840bb03acbff6fc4182ec26925d93dc719f8132e0c2a3b9da084` | **FAIL**; path-component ordering-era pin |
| `skills` | `ba52ef953d3612a0ea196fdd6ca20bea4471deca685077640f09bce12755d410` | `459b8bc8586552eae5b3a35be36d8d5f80be06ef805fc1a297f012916574af11` | **FAIL**; ordering plus worktree symlink-dereference-era pin |
| `superpowers` | `263eec65c2a6625a5c336b466e3fc0c545d38b99be09a404f59c6a2469df156a` | `51ba2f3624dc2b71f31bbc58104daf2d413d3faf43dde9eaae7fd096fbf3e6b8` | **FAIL**; path-component ordering-era pin |

The six invalid pins are therefore: `codegraph`, `headroom`, `pm-skills`, `rtk`, `skills`, and `superpowers`. The classifications follow `tree-hash-mismatch-root-cause.md`; they are pin/report defects, not evidence of current source mutation.

## Allocation eligibility decision

- **Integrity-eligible individually:** `graphify` only. Its commit, clean checkout, complete-tree canonical hash, and 64-character pin pass.
- **Eligible for allocation from the current canonical inventory:** **none**. Allocation validates every source in the inventory before selecting files; the six invalid pins fail closed, so no source may be used to publish an admitted allocation from this inventory. `graphify` passing alone does not authorize partial allocation.
- The staged L4 candidate remains `STAGED_NOT_ADMITTED`; it is not an input to this verifier or an allocation workaround.

## Precise next action

1. An authorized inventory owner must review and explicitly correct the six recorded pins—without rewriting any source repository or accepting a legacy hash algorithm.
2. Re-run this exact verifier twice against the corrected inventory and require exit code `0`, top-level `PASS`, and all seven per-source results `PASS` with byte-identical reports.
3. Only after that integrity gate passes may the operator run the allocator's separate requirements/capacity checks. Do not allocate, materialize, admit L4, or benchmark before those checks pass.
