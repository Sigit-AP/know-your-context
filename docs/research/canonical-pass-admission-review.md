# Canonical PASS is necessary, not sufficient: admission review

**Review decision: `STAGED_NOT_ADMITTED`; benchmark status: `BELUM TERUKUR`.**

This review is intentionally consumer-side. It does not change the verifier,
allocator, controller, or any source artifact.

## Actual status evidence

| Evidence | Observed status | Consequence |
|---|---|---|
| `bench/competitive/corpus/canonical-inventory.json` | independent validation: `PASS`, process exit `0` (all 7 pinned source trees match); L1-L6 minima are present and bound to `bench/competitive/levels.py` | this clears the canonical prerequisite only; requirements metadata declares the workload contract and is explicitly not an admission record |
| `bench/competitive/corpus/source-selection.json` | `status: admission_pending`, `executable: false` | source selection is a proposal, not an admitted corpus |
| source-selection admission record | `admitted_levels: []`, `materialized_levels: []` | no selected level is authorized for materialization |
| staged L4 closure artifact | `STAGED_NOT_ADMITTED`, `benchmark_authorized: false` | staging evidence cannot become benchmark input |
| benchmark readiness | `BELUM TERUKUR` | no benchmark dispatch or result is claimable |

A canonical verifier `PASS` with process exit `0` is therefore necessary but
not sufficient. Admission additionally requires complete level requirements, materialized whole-file manifests, duplicate/no-reuse and provenance review,
accepted ancestor manifests for L1–L3, preflight, a valid admission signature,
and the recorded approval boundary. Requirements metadata is necessary for
planning but cannot supply any of that evidence. Missing ancestors cannot be
inferred from an L4 proposal.

## Independent checks added

`tests/competitive/test_canonical_pass_admission.py` records four cheap,
read-only controls:

1. The current source-selection proposal remains `admission_pending` and has
   no admitted or materialized levels.
2. L4-first planning rejects an inventory with missing L4 requirements before
   it traverses sources.
3. An L4 entry marked `admitted` still cannot materialize when the proposal's
   admission record has no admitted levels (the absent ancestor manifests do
   not get inferred).
4. A canonical diagnostic `FAIL` with process exit `0` is recorded as blocked;
   attempting to dispatch the next wave raises `ControllerError`, and the
   benchmark callback receives no dispatch.

The temporary materialization case is deliberately pointed at a nonexistent
source and is expected to stop at the admission boundary. No output directory
is published.

## Conclusion

`PASS/0` is a gate prerequisite, not an admission grant. The current evidence
remains fail-closed: L4-first allocation refuses incomplete requirements and
ancestor-free proposals, and no benchmark dispatch occurs.
