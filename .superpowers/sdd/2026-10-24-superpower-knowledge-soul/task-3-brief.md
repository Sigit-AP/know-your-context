### Task 3: Deterministic Seed Import and Atomic Graph Projection

**Files:**
- Create: `src/soul_knowledge/importer.py`
- Create: `src/soul_knowledge/projection.py`
- Create: `src/soul_knowledge/graphify_adapter.py`
- Create: `src/soul_knowledge/fragment_generator.py`
- Create: `src/soul_knowledge/read_model_validator.py`
- Create: `src/soul_knowledge/source_watcher.py`
- Test: `tests/test_importer.py`
- Test: `tests/test_projection.py`
- Test: `tests/test_fragment_generator.py`
- Test: `tests/test_read_model_validator.py`

**Interfaces:**
- Consumes: Task 2 models/store and read-only structured source files.
- Produces: `SeedImporter.import_file(path: Path, *, domain: PrimaryDomain, source_uri: str) -> ImportReceipt`.
- Produces: `GraphProjector.rebuild() -> ProjectionReceipt` and `GraphProjector.repair_if_stale() -> ProjectionReceipt`.
- Produces: `GraphifyAdapter.generate_fragment(nodes, edges) -> ExtractionFragment` through the deterministic local generator plus Graphify validate/sanitize schema; no model backend is importable or reachable.
- Produces: `ReadModelValidator.validate(generation_dir, manifest) -> ValidationReport` failing closed on endpoints, file types, confidence, junk nodes, absolute paths, secrets, unknown schema, and hash mismatch.
- Produces: `SourceWatcher.poll() -> list[SourceChange]` and deterministic doc-change update triggering rather than Graphify's flag-only behavior.
- Produces: `ProjectionReceipt(projection_version, source_knowledge_high_watermark, content_hash)` and an atomically activated generation manifest.
- Produces: Graphify adapter functions and contract tests for assigned provenance/confidence, validation, cache/incremental update, merge, JSON/HTML/report export, query, explain, path, god-nodes, communities, and reflection semantics.

- [ ] Write failing tests for explicit domain mapping, provenance/source-version preservation, deterministic fragment generation with no model import, canonical Graphify schema/sanitization, duplicate import idempotency, parent/relation integrity, seven primary roots, stable file-scoped IDs, schema/version acceptance, content-hash validation, read-model endpoint/confidence/junk/absolute-path/secret failures, interrupted activation, paused/competing projectors, rejection of older knowledge watermarks, audit-only events leaving the projection target unchanged, doc-change update triggering, stale-read repair, and deterministic rebuild from replay at a fixed knowledge high-water mark.
- [ ] Run the task modules; expect FAIL.
- [ ] Implement deterministic structured import and fragment generation, Graphify schema/validate/sanitize adapters, read-model validator and junk classifier, doc-change watcher, single serialized projector, monotonic high-water publication guard, content-addressed generations, durable manifest, atomic `CURRENT` activation, stale detection/repair, and adapter boundaries. Implement or wrap every matrix feature assigned to this task and name its passing contract test in the matrix. Never invoke Graphify semantic extraction, provider backends, or AI.
- [ ] Run `pytest tests/test_importer.py tests/test_projection.py tests/test_fragment_generator.py tests/test_read_model_validator.py -q`; expect PASS, including crash, torn-publication, and out-of-order publication probes.
- [ ] Commit `feat: project versioned knowledge into graphify`.

### Task 3A: Frozen Mathematical and Measurement Contracts

**Files:**
- Create: `docs/mathematics/evidence-schema.md`
- Create: `docs/mathematics/scoring-contract.md`
- Create: `docs/contracts/access-policy.md`
- Create: `docs/contracts/recommendation-contract.md`
- Create: `docs/contracts/relearn-contract.md`
- Create: `docs/mathematics/token-budget-contract.md`
- Create: `tests/fixtures/scoring_cases.json`
- Create: `tests/fixtures/token_budget_cases.json`
- Create: `tests/fixtures/access_recommendation_relearn_cases.json`
- Test: `tests/test_measurement_contracts.py`

**Interfaces:**
- Consumes: the exact formulas, parameters, units, numeric semantics, M definition, token algorithm, conditional-access policy, recommendation shape, and relearn rules in spec sections 8, 9, and 13.
- Produces: machine-readable evidence schema, access/recommendation/relearn contracts, independent scoring fixtures, cross-adapter token fixtures, and an approval checkpoint. No feature implementation starts until this contract passes review.

- [ ] Write failing contract tests validating evidence fields/units, Decimal ordering, access L1/ambiguous/required classes, `access_only` zero-payload budget, exactly three recommendation lists and item fields, no raw SOUL text, one-observation-no-promotion, source-version scoping, RESET/ACCUMULATE boundaries, mixed-source refusal, zero evidence weight for relearn, canonical fixtures, and paired token/quality measurement.
- [ ] Run `pytest tests/test_measurement_contracts.py -q`; expect FAIL until the contracts and fixtures exist.
- [ ] Encode the spec contracts without changing them, including at least 30 scoring fixtures, 12 complete-payload token fixtures, and access/recommendation/relearn fixtures. Include correlated groups, bin boundaries, zero-total-weight reasons, null M bin, permutation replay, L1 no-call, ambiguous cap, unmapped evidence quarantine, and rollback cases.
- [ ] Run `pytest tests/test_measurement_contracts.py -q`; expect PASS. Any later formula or M-definition change requires a new contract version and operator approval.
- [ ] Commit `docs: freeze mathematical and measurement contracts`.

