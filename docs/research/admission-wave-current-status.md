# Current Admission Status

**Decision:** `STAGED_NOT_ADMITTED` — no current competitive benchmark may start.

## Independent checks

- **Pinned source trees:** blocked. The current L1–L3 inventory includes an empty tracked file (`graphify/tests/__init__.py`); source-tree identity is independently checked before allocation. A tree digest mismatch is also a hard failure.
- **Empty files:** rejected from allocation and retained as rejection provenance (`reason: empty_file`). The failed allocation preserved the pre-existing destination sentinel and did not publish an admitted manifest.
- **Global capacity:** blocked. The independently rehashed current source pool has fewer unique file contents than the combined L1–L4 minimum (`100 + 1,000 + 5,000 + 5,137` files), so a global no-reuse allocation cannot complete honestly.
- **L4:** remains `STAGED_NOT_ADMITTED`; observed staged totals meet the numeric minimum, but this does not waive admission gates. Ancestor manifests and the owner admission signature are absent, license/security review is incomplete, and `benchmark_authorized` is `false`.
- **Benchmark start:** prohibited when ancestors or the admission signature are missing. The runner must fail before product adapters are invoked.

## Evidence

- Current L1–L3 run: `.cache/competitive-acquisition/20261122-admission/run.log`
- L1–L3 inventory: `.cache/competitive-acquisition/20261122-admission/inventory.json`
- L4 candidate: `.cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json`
- L4 staged manifest: `.cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json`
- Independent regression checks: `tests/competitive/test_admission_diagnostics.py`

These checks establish status only; they do not constitute benchmark results.
