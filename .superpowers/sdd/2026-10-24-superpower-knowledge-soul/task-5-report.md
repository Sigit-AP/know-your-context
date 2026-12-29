# Task 5 Core Report — Calibrated P/M/E Scoring (SUB-2)

Date: 2026-10-24. Status: DONE (files ready, uncommitted by rule).

## Outcome

The P/M/E scoring engine is implemented as feature code from the FROZEN
scoring contract 1.0.0 and evidence schema 1.0.0 (docs built from — the
reference implementation in `tests/test_measurement_contracts.py` was never
imported or copied). All 37 frozen fixtures in
`tests/fixtures/scoring_cases.json` (13 hand-calculated anchors included)
reproduce **byte-identically** at the 12-decimal `ROUND_HALF_EVEN`
serialization boundary, computed under a single `localcontext` at precision
34.

## Files created (mine only; no existing file was touched)

- `src/soul_knowledge/scoring.py` — `ScoringConfig` (TOML loader, fails
  closed on unknown version/keys/inconsistent weights), `score_items` (pure
  deterministic core over frozen-schema evidence dicts),
  `ScoreEngine.score_node` / `ScoreEngine.aggregate_primary` (read-only, via
  `EventStore.replay_domain`), `ScoreAssessment` (+ `to_contract_dict()` in
  the exact frozen fixture shape), `evidence_item` (domain → schema
  adapter), `UnknownNodeError`.
- `src/soul_knowledge/scoring_config.toml` — every frozen parameter
  (half-lives 90/30/7, P weights, M gate 0.70 + ≥3 groups, E cost
  weights/baselines/cap, level thresholds + group/uncertainty caps,
  promotion gate, composite exponents). Decimals as strings; no binary
  float can enter.
- `docs/mathematics/scoring.md` — formula-to-code map for every frozen
  clause, full-precision gate semantics, engine surface.
- `tests/test_scoring.py` — fixture reproduction (all 37), zero-evidence
  case, config loading/rejection, engine vs. store (score_node matches
  frozen fixture; aggregate_primary == score_items over union with depths
  0/1; unknown node raises; replay determinism), explanations surface.
- `tests/test_scoring_properties.py` — properties per the brief: [0,1]
  bounds (hypothesis, derandomized), permutation replay byte-identity,
  recency decay, staleness → uncertainty, reliability/context weighting,
  zero-reliability exclusion, diminishing returns for correlated groups,
  exact-duplicate resistance, contradiction term, disjoint-context and
  all-zero-reliability zero-total-weight, null M bin (< 3 groups, below
  quality gate), bin selection, depth discount, P gate blocks G/promotion,
  M ≠ frequency, E never rescues low P, uncertainty falls with weight.

## TDD evidence

- RED: `pytest tests/test_scoring.py tests/test_scoring_properties.py -q`
  → 2 collection errors, `ModuleNotFoundError: soul_knowledge.scoring`
  (board: RED 09:55 UTC).
- One test-authoring bug found during GREEN: a property test expected
  G > 0 for p_j exactly 0.70 with three equal weights; at full precision
  34 the normalized weights divide inexactly, so the score renders
  `0.700000000000` yet sits below the gate. The frozen fixtures confirm
  full-precision comparison is the intended semantic; the test was
  corrected (now uses p_j = 0.73) with a comment documenting the subtlety.
- GREEN gates (fresh, this tree):
  - `.venv/bin/pytest tests/test_scoring.py tests/test_scoring_properties.py tests/test_measurement_contracts.py -q` → **56 passed, exit 0**
  - `.venv/bin/ruff check src/soul_knowledge/scoring.py tests/test_scoring.py tests/test_scoring_properties.py` → **All checks passed, exit 0**
  - `.venv/bin/pyright src/soul_knowledge/scoring.py` → **0 errors, exit 0**
  - Full suite minus SUB-3's RED file: **301 passed** (`tests/test_review.py`
    fails collection on missing `soul_knowledge.review` — SUB-3's pending
    TDD target, not my scope).

## Frozen formula → code map

See `docs/mathematics/scoring.md` for the clause-by-clause table. Key
points:

- Exclusion precedence, canonical-hash dedup (retain smallest UTF-8
  `evidence_id`), ascending-UTF-8 canonical sort driving every sum —
  `scoring.py::_classify`, `_dedup_key`, `_dedup`.
- `q_j,d` with microsecond age, `Decimal(2).ln()` decay, Jaccard relevance,
  `1/sqrt(group_size)` independence, `1/(1+depth)` — enrichment loop in
  `score_items`.
- P/E as normalized weighted means; M via per-bin local normalization with
  Q(u)/S(u), eligibility (≥3 groups, Q≥0.70), max of `u*S(u)`, ties to
  smaller u then lexicographic id list; `selected_m_bin`/
  `m_bin_evidence_count` null when ineligible.
- Zero total weight → score 0, U=1, `ZERO_TOTAL_WEIGHT`; P forces level 1.
- Level thresholds/caps, promotion (P≥0.70, ≥10 groups, U_P≤0.50), gated
  composite `G=P^0.5*M^0.3*E^0.2` — all constants from config.

## Concerns

- **Full-precision gates**: scores that serialize to exactly a gate value
  (e.g. `0.700000000000`) may compare below the gate at precision 34 when
  weights divide inexactly. This matches the frozen reference and fixtures,
  but the coordinator's `service.evaluate` must never gate on quantized
  strings.
- **`aggregate_primary` cost**: replays the full domain history per call
  (O(events)). Deterministic and correct for current scale; if profiling
  hurts, add a read-side index without changing semantics.
- **Domain adapter**: domain `Evidence` validates most exclusion classes at
  the model boundary (provenance, ranges, bins), so store-sourced items
  mostly exercise zero-reliability/disjoint/future paths; the full
  precedence chain is exercised by fixture-level tests.
- `Evidence.source_version_id` is not part of the frozen evidence-schema
  dedup content hash (fixtures carry no such field); the adapter mirrors
  the fixture field set exactly, so fixture and domain paths hash the same
  shape.

## Handoff — exact `KnowledgeService.evaluate` wiring for the coordinator

In `src/soul_knowledge/service.py` (Agent-2's file; do not let me touch it):

1. Construct once: `self._score_engine = ScoreEngine(store)` (or per-call;
   engine is stateless besides the store reference).
2. In `evaluate(request: EvaluateRequest)`:
   - `at = request.at or datetime.now(UTC)`; `context = request.context_tags`.
   - `assessment = (engine.aggregate_primary if request.include_descendants
     else engine.score_node)(request.node_id, context=context, at=at)`.
   - Map `UnknownNodeError` → `contracts.NodeNotFound` (typed, audit-carrying
     per the service's existing error path).
   - Build `EvaluateResponse` fields from `assessment.to_contract_dict()`:
     `p/m/e/u_p/u_m/u_e/overall_uncertainty/g` are the 12-dp strings,
     `professional_level`, `selected_m_bin`, `m_bin_evidence_count`,
     `promotable` map 1:1; `explanations = assessment.explanations`.
     `confidence` per dimension = `1 - u_d` strings (`confidence_p/m/e` in
     the dict) if the response needs them.
   - Append the audit event through the service's existing commit/audit
     machinery (score-moving tool per the relearn contract: only
     `log_event`, `record_outcome`, `evaluate` move P/M/E) and set
     `audit_event_id` + projection metadata as in the other read endpoints.
3. Node score persistence: if `evaluate` writes the assessment back onto the
   node revision, use `ScoreVector(p=..., m=..., e=..., uncertainty=overall,
   confidence=1-overall, professional_level=..., selected_m_bin=...)` with
   full-precision Decimals — the store boundary quantizes on write.
