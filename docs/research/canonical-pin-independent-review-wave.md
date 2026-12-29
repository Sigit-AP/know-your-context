# Canonical pin independent review wave

**Review date:** 2026-11-23 UTC  
**Scope:** read-only independent review of canonical pin migration and inventory synchronization.  
**Boundary:** no implementation, source repository, benchmark, or allocation output was changed.

## Review result

The canonical migration is synchronized across the two active inventory representations:

- `bench/competitive/corpus/canonical-inventory.json` — executable inventory;
- `bench/competitive/corpus/source-selection.json` — non-executable selection/provenance copy.

Their seven `source_id`/commit/path/pin records match, and every canonical pin is exactly 64 lowercase hexadecimal characters. The migration evidence also records the same seven computed canonical pins.

The historical acquisition snapshot, `.cache/competitive-acquisition/20261122-admission/inventory.json`, is intentionally **not** synchronized: it retains the pre-migration pins for the six failing sources. It remains a negative control and must stay blocked; it is not an alternate canonical inventory.

## Inventory comparison

| Copy | Role | Pin state | Decision |
|---|---|---|---|
| `bench/competitive/corpus/canonical-inventory.json` | executable canonical inventory | seven canonical pins | current reference |
| `bench/competitive/corpus/source-selection.json` | non-executable provenance copy | same seven pins | synchronized |
| `bench/competitive/corpus/canonical-pin-migration-evidence.json` | migration evidence | `computed_tree_sha256` matches canonical pins | synchronized evidence |
| `.cache/competitive-acquisition/20261122-admission/inventory.json` | pre-migration acquisition snapshot | six legacy pins, one canonical pin | negative control; blocked |

## Independent digest recomputation

At least two source trees were recomputed independently of the allocator's `_tree_hash` helper. For each source, this review enumerated the pinned Git commit with `git ls-tree -rz --full-tree`, read blob bytes with `git cat-file blob`, sorted raw UTF-8 path bytes, and hashed `path + NUL + SHA256(blob).digest()` with SHA-256.

| Source | Pinned commit | Independent digest | Canonical inventory pin | Match |
|---|---|---|---|---|
| `graphify` | `10130e79ed9caf8f60d998073e097531eaa1a395` | `fb80f2b6d33d8dc3657c6991db1b281b9ae426b93fee863df560b6509105095b` | same | yes |
| `codegraph` | `c30696703dcc01814d2531e24481fcbdd33572f7` | `fe5f1c917e9bf4da6d5f620b36d43519a013cdb9e07770c42a6405c44cbbabe6` | same | yes |

The independent test recomputes both digests from Git objects rather than importing or calling the implementation hash helper. It also checks all seven pin lengths and the complete inventory-copy equality.

## Fail/exit-2 allocation boundary

The historical snapshot was run through the canonical verifier:

```text
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate
```

Observed contract: top-level `status: FAIL`, process exit `2`, and six source failures. The independent regression test then attempts allocation from that failing inventory and asserts `AllocationError` plus no destination directory. Therefore a `FAIL`/exit-2 result cannot materialize an allocation. No partial allocation is acceptable merely because `graphify` passes.

The canonical inventory itself is a separate integrity result: its pins are synchronized and canonical, but admission/allocation still requires the separate empty-file, requirements, duplicate, capacity, and publication gates. A matching pin is not an admission claim.

## Exact next action

**Do not allocate or benchmark yet.** The next action is for the authorized inventory owner to run the canonical inventory through the remaining admission gates using the current canonical file:

```bash
.venv/bin/python - <<'PY'
from bench.competitive.corpus.allocate_global import plan_global_allocation
report = plan_global_allocation(
    "bench/competitive/corpus/canonical-inventory.json",
    requested_levels=("L1", "L2", "L3", "L4"),
)
print(report)
assert report["status"] == "ADMITTED"
PY
```

If the plan is `BLOCKED` (including empty tracked files, missing L4 requirements, or unmet capacity), preserve the failure report, keep allocation blocked, and create a reviewed recovery plan. Only after the plan is admitted may the operator materialize and publish an allocation atomically, then verify its manifest and provenance. The legacy `.cache/.../inventory.json` must never be used as a workaround.

## Modified files

- `docs/research/canonical-pin-independent-review-wave.md`
- `tests/competitive/test_canonical_pin_independent_review.py`

No source or benchmark implementation was modified.
