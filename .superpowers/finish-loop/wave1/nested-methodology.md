# Nested workload methodology ruling (wave 1)

Authority: `docs/plans/FINISH-COORDINATOR.md`, Work selection and execution,
and the explicit delegated task. This ruling precedes selector implementation.

The user permits reuse of real source files BETWEEN workload levels. The
historical global-no-reuse policy was an engineering addition, not the user's
prohibition against fake data. New plans may therefore use nested workloads:
L1 ⊆ L2 ⊆ L3 ⊆ L4 ⊆ L5 ⊆ L6. Equal adjacent sets are possible when capacity
is exhausted or whole-file overshoot already satisfies the next minimum.

Within EACH level, identical bytes count only once, deduplicated by SHA-256.
All products (KYC, Graphify, CodeGraph) must receive identical bytes for that
level, not independently selected product-specific inputs. Only whole,
nonempty real files qualify: no generated filler, padding, truncation, or
multiplication of aliases to meet a requirement. Whole-file overshoot is
reported as observed totals, never disguised as exact equality. LOC follows
the allocator convention (raw newline count), so nonempty files may have zero
LOC. Deficits are componentwise minimum minus observed, clamped at zero.

Historical global-no-reuse plans, results, policies, contracts, and manifests
remain historical and unchanged. This additive selector does not reinterpret
old measurements, migrate contracts, admit a corpus, or authorize escalation.
A later coordinator-owned integration must version/reconcile applicable gates
and independently verify materialized bytes and equal product inputs.

## Small API decision

After inspecting `bench/competitive/levels.py` (`CorpusRequirement` has
file_count/loc/bytes plus publication metadata) and both `allocate_global.py`
and `allocate_admitted.py`, retain their public file record fields:
`source_id`, `path`, `sha256`, `bytes`, `loc`. Accept explicit eligible records
and an explicit mapping of L1–L6 IDs to nonnegative integer minima with exactly
`file_count`, `loc`, `bytes`. Callers extract numeric minima from existing
contracts; this module never changes or implicitly imports those contracts.

Use canonical `(source_id, path)` order; retain the first provenance alias per
hash, rejecting conflicting hash totals or path identities. Select a prefix
of the unique pool, extending the prior level until all minima hold or the
pool is exhausted. Return every requested level in ascending numeric order,
with observed totals, deficits, exactness, files and a planning-only status.
This is a deterministic prefix selector, not an optimal/minimum-size allocator
or a representative-language sampling policy.

Eligibility is supplied by the caller, not discovered or granted here. The
planner does not read files, verify provenance/licenses/hashes, materialize,
execute corpus data, or prove byte equality across products. Its metadata
validation is not content verification. Missing capacity stays explicit;
planning success is never automatic admission or a benchmark result.
