# Canonical inventory validation and L4-first recovery wave

**Run:** 2026-11-22 UTC  
**Scope:** canonical source pin validation and read-only L4-first diagnostics. No competitor repository was modified; no corpus was materialized or admitted.

## Implementation

`bench/competitive/corpus/allocate_admitted.py` now exposes:

- `validate_source_inventory(path)`, which checks every source independently and returns all computed canonical hashes instead of stopping at the first mismatch;
- `--validate` CLI mode, which performs the same non-mutating validation and emits JSON;
- an executable `__main__` entry point (the prior module invocation silently did nothing).

The validation uses the existing canonical `git-blob-path-sha256-v1` implementation: pinned commit, clean checkout, Git tree blob bytes, exact UTF-8 path-byte ordering, and complete-tree hashing. It reports empty/rejected-file counts without treating them as admission.

## RED/GREEN evidence

A focused regression test was added for successful validation of a complete pin and no destination creation. **RED was not executed before implementation; this wave does not satisfy the requested RED/GREEN workflow.** The focused test passed after implementation:

```text
.venv/bin/pytest tests/competitive/test_allocate_admitted.py::test_validates_all_real_pins_without_allocating -q
1 passed in 0.70s
```

Focused allocator suite:

```text
.venv/bin/pytest tests/competitive/test_allocate_admitted.py tests/competitive/test_allocate_global.py -q
12 passed in 1.74s
```

Quality gates:

```text
.venv/bin/ruff check ...
All checks passed!
.venv/bin/pyright ...
0 errors, 0 warnings, 0 informations
```

## Real pinned-source validation

Command:

```bash
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate
```

Observed results:

| Source | Expected pin | Computed canonical hash | Result |
|---|---|---|---|
| graphify | `fb80f2b6…05095b` | `fb80f2b6…05095b` | PASS |
| codegraph | `ea01726c…71876` | `fe5f1c91…bbabe6` | FAIL: ordering-era pin |
| headroom | `08d0bfcb…f8f93` | `ca626a2c…11686` | FAIL: ordering-era pin |
| pm-skills | 63 hex chars | `37fbe6a5…3247f` | FAIL: invalid pin length |
| rtk | `6dd36414…c59cb` | `e9bc5cf7…da084` | FAIL: ordering-era pin |
| skills | `ba52ef95…5d410` | `459b8bc8…4af11` | FAIL: ordering/symlink-era pin |
| superpowers | `263eec65…f156a` | `51ba2f36…f3e6b8` | FAIL: ordering-era pin |

The command exits 0 because validation is a diagnostic report; its machine-readable top-level status is `FAIL`. It does not rewrite pins or allocate files.

## L4-first diagnostic outcome

The existing global allocator was invoked against the real admission inventory. It failed closed before allocation with:

```text
AllocationError: requirements missing for L4
```

This inventory declares only L1–L3 requirements, so it cannot run an L4-first plan. The staged L4 candidate manifest separately records a requirement of 5,137 files / 2,117,598 LOC / 76,800,000 bytes, but it is a candidate artifact, not an executable global inventory and remains `STAGED_NOT_ADMITTED`. No workaround was applied, because importing staged claims into the inventory would be an unreviewed policy/source change.

## Decision

- Canonical validation is now executable and durable.
- The real inventory remains blocked by six invalid canonical pins; only graphify passes.
- L4-first allocation did not reach capacity selection because the real inventory lacks L4 requirements, and the source pins fail before any honest selection.
- No L1–L3 or L4 admission claim is made. No benchmark was run.

## Modified files

- `bench/competitive/corpus/allocate_admitted.py`
- `tests/competitive/test_allocate_admitted.py`
- this report
