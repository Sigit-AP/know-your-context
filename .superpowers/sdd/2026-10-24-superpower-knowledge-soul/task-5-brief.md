### Task 5: Calibrated P/M/E Scoring and Professional Levels

**Files:**
- Create: `src/soul_knowledge/scoring.py`
- Create: `src/soul_knowledge/scoring_config.toml`
- Create: `docs/mathematics/scoring.md`
- Test: `tests/test_scoring.py`
- Test: `tests/test_scoring_properties.py`
- Modify: `tests/fixtures/scoring_cases.json`

**Interfaces:**
- Consumes: immutable evidence, outcomes, context, timestamps, subtree relations, and the frozen Task 3A contract/fixtures; no formula or threshold may be chosen during implementation.
- Produces: `ScoreEngine.score_node(node_id: str, context: Context, at: datetime) -> ScoreAssessment`.
- Produces: `ScoreEngine.aggregate_primary(primary_id: str, context: Context, at: datetime) -> ScoreAssessment`.
- Produces: `KnowledgeService.evaluate(request: EvaluateRequest) -> EvaluateResponse`, containing P/M/E, uncertainty, level 1–5, evidence-weight explanations, selected M bin, promotion eligibility, `audit_event_id`, and projection metadata.

- [ ] Write failing fixtures and properties for `[0,1]` bounds, deterministic replay under evidence permutation, recency decay, reliability/context weighting, diminishing returns, duplicate/correlated-group resistance, contradiction/staleness, zero total weight from disjoint context or zero reliability, null M bin, depth discount, P quality gate, M not equal to frequency, and E never rescuing low P.
- [ ] Run all scoring tests; expect FAIL.
- [ ] Implement exactly the frozen Decimal formulas, evidence schema, recency/context/independence/depth weights, M-bin eligibility and coverage denominator, E units/baselines, uncertainty, primary aggregation, level caps, and gated composite. `KnowledgeService.evaluate` appends its audit event and returns the complete assessment contract.
- [ ] Run `pytest tests/test_measurement_contracts.py tests/test_scoring.py tests/test_scoring_properties.py -q`; expect PASS against all frozen decimal fixtures and properties.
- [ ] Commit `feat: add explainable dynamic knowledge scoring`.

