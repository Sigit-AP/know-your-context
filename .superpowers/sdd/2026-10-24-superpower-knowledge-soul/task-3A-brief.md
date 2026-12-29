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

