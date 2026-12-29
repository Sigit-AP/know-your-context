# Task 3A Report — Frozen Mathematical and Measurement Contracts

Date: 2026-10-25
Commit: `5f279763c9aebe36f85ac503b117fd0fd930a17f` — `docs: freeze mathematical and measurement contracts`
Outcome: **COMPLETE**. All contract documents and fixtures frozen; contract tests green; all repo gates green.

## Deliverables

Contract documents (all marked `Status: FROZEN`, `Contract version: 1.0.0`, with
the change-control clause "requires a new contract version and operator
approval"):

- `docs/mathematics/evidence-schema.md`
- `docs/mathematics/scoring-contract.md`
- `docs/mathematics/token-budget-contract.md`
- `docs/contracts/access-policy.md`
- `docs/contracts/recommendation-contract.md`
- `docs/contracts/relearn-contract.md`

Fixtures:

- `tests/fixtures/scoring_cases.json` — **37 scoring cases** (spec requires >=30),
  13 marked `hand_calculated` with written derivations, each independently
  verified with closed-form arithmetic at generation time (exact rational/decimal
  anchors: P=0.89, P=2/3, E=200/321, P=0.75, E=75/107, P=2/3 at the 90-day
  half-life, P=0.95, M=0.4/0.5/0.4-tie, E=1/3, P=0.85, P=0.69, plus the
  dedup-equality case).
- `tests/fixtures/token_budget_cases.json` — **13 token cases** (spec requires
  >=12 complete-payload), plus the frozen baselines block.
- `tests/fixtures/access_recommendation_relearn_cases.json` — **8 access + 3
  recommendation + 9 relearn cases**.

Tests: `tests/test_measurement_contracts.py` — 23 tests, including a test-only
pure-`Decimal` (precision 34) reference implementation of spec section 9 used to
recompute every fixture and to replay seeded permutations byte-identically.

## TDD sequence observed

1. Test module written first; `pytest tests/test_measurement_contracts.py -q`
   → **8 failed, 15 errors** (all artifacts missing). RED confirmed.
2. Fixtures generated and docs written.
3. `pytest tests/test_measurement_contracts.py -q` → **23 passed**. GREEN.

## Gate results (fresh, this working tree)

| Gate | Command | Result | Exit |
|---|---|---|---|
| Contract tests | `.venv/bin/pytest tests/test_measurement_contracts.py -q` | 23 passed | 0 |
| Full suite | `.venv/bin/pytest tests/ -q` | 217 passed (194 pre-existing + 23 new) | 0 |
| Ruff lint | `.venv/bin/ruff check .` | All checks passed | 0 |
| Ruff format | `.venv/bin/ruff format --check .` | 50 files already formatted | 0 |
| Pyright | `.venv/bin/pyright` | 0 errors, 0 warnings | 0 |
| Lockfile | `uv lock --check` | Resolved 73 packages | 0 |

## Fixture counts per category

Scoring (37): hand_calculated 13; bounds 3; deterministic_replay 2;
recency 1; context_relevance 2; duplicate_resistance 1; correlated_groups 3;
contradiction 1; zero_evidence 2; disjoint_context 3; all_zero_reliability 2;
depth_discount 1; m_bin_local_denominator 3; bin_boundary 6; null_m_bin 3;
zero_total_weight 6; e_units 2; level_caps 8; p_gate 4; permutation_replay 1;
one_observation_no_promotion 1. Required spec-§9 categories all present:
correlated groups, bin boundaries (Q exactly 0.70 eligible, 0.69 ineligible,
level thresholds 0.30/0.50/0.70/0.85 exact), zero-total-weight reasons
(missing provenance / disjoint context / zero reliability / other, each counted
separately), null M bin, permutation replay (every case replayed under 4 seeded
permutations, byte-identical 12-decimal output), E unit saturation at the
`min(2,…)` caps, level caps (group-count and U_P), P gate (G=0 below 0.70,
boundary at exactly 0.70).

Token (13): complete_payload 6; budget_too_small 2 (127 and 0);
truncation 1; metadata_exceeds_budget 1 (error, never over-budget success);
multibyte_utf8 1; transport_parity 1 (CLI/API/MCP same canonical payload,
envelopes excluded); frozen_baseline 2 (SOUL.md 31,279 B → 7,820 tokens;
corpus 52,604 B → 13,151 tokens); paired_quality_gate 2 (accept + reject);
access_only 1 (zero knowledge payload, ≤160 tokens, payload 63 tokens).

Access (8): all five L1 classes never-call with zero model/graph calls; two
ambiguous cases at exactly the 160-token cap with `access_only=true` and zero
knowledge payload; one required case.

Recommendation (3): well-formed query block; one-observation-no-promotion
rejection (`ONE_OBSERVATION_NO_PROMOTION`); review block with identical shape.
All blocks have exactly `best_actions`/`recommendations`/`unnecessary_actions`
and items carry node IDs+versions, evidence IDs, learned class, reason codes,
expiry; raw-SOUL forbidden fragments asserted absent.

Relearn (9): RelearnOffer + RELEARN_PENDING with no automatic mode; RESET
(P=M=E=0, U=1, level 1, promotion blocked, zero old evidence); ACCUMULATE with
unmapped-evidence quarantine (quarantined ∩ scored = ∅ asserted);
MIXED_SOURCE_VERSIONS refusal; approved mixed response
(`mixed_source_versions=true` + operator approval); zero-evidence-weight events
(relearn/source_version/backup/rollback; only log_event/record_outcome/evaluate
move P/M/E); rollback (restores hashes/graph bytes/P/M/E, exactly 1 linked audit
event); supersession (valid-from/valid-to, no deletion, tie →
needs_improvement); source-version registry fields (hash identity, mtime never
a correctness gate).

## Spec section → contract file mapping

| Spec section | Contract file(s) | Fixture file |
|---|---|---|
| §9 evidence item fields, validity, units | `docs/mathematics/evidence-schema.md` | `scoring_cases.json` (evidence objects) |
| §9 q/P/M/E formulas, half-lives, zero-weight, uncertainty, levels, G, promotion, replay | `docs/mathematics/scoring-contract.md` | `scoring_cases.json` |
| §8 budget algorithm, §13.1 budget range, §13.4 estimator + baselines + paired quality gate | `docs/mathematics/token-budget-contract.md` | `token_budget_cases.json` |
| §13.2 conditional access (L1/ambiguous/required, 160 cap, no eleventh tool) | `docs/contracts/access-policy.md` | `access_recommendation_relearn_cases.json` → `access_cases` |
| §13.2 recommendation block, item fields, no raw SOUL, one-observation rule | `docs/contracts/recommendation-contract.md` | → `recommendation_cases` |
| §13.3 source versions, RESET/ACCUMULATE, quarantine, mixed-source, zero-weight events, backup/rollback | `docs/contracts/relearn-contract.md` | → `relearn_cases` |

## Ambiguities found and literal readings chosen (flagged)

1. **Exact-zero serialization.** The store convention
   (`storage_payload`/`quantize_score`) renders an exact zero Decimal as
   `0E-12`; fixtures render it as `0.000000000000`. Same value, same quantum
   (1E-12), same ROUND_HALF_EVEN rounding — only the string form differs.
   Chosen: fixed-point form in fixtures for readability; documented in
   `evidence-schema.md`. Task 4/5 implementations must treat both as identical.
2. **Exclusion-count precedence.** Spec §9 lists the four exclusion counts
   without a precedence for items matching several. Chosen order: missing
   provenance → invalid (other) → zero reliability → disjoint context; each
   submitted item counted once. Documented in `evidence-schema.md`.
3. **Dedup hash scope.** "Canonical content hash" does not name the hashed
   fields. Chosen: canonical JSON (sorted keys, compact separators, UTF-8) over
   all evidence fields except `evidence_id`. Documented in `evidence-schema.md`.
4. **Depth is scoring context, not an evidence field.** §9's evidence field list
   omits `depth_j` (it is relative to the scored node). Fixtures carry depth in
   `node_depths` per case. Documented in `scoring-contract.md`.
5. **`selected_m_bin`/`m_bin_evidence_count` when no bin is eligible.** Chosen:
   both `null` (bin) / `null` (count). Evidence count = post-dedup items in the
   selected bin with `q_j,M>0`. Documented in `scoring-contract.md`.
6. **Promotion quality gate value.** §9 says promotion "additionally requires"
   10 groups and `U_P<=0.50` without restating the gate; §4.6 references a
   "configured professional-quality gate". Chosen literal reading: gate =
   `P>=0.70` (the same 0.70 as the G gate). Documented in `scoring-contract.md`.
7. **Empty task denominator representation.** Chosen: `"task_coverage": null` in
   fixtures marks the invalid item (counted under other exclusions).
8. **M=0 with an eligible bin.** A bin can be eligible while `u*S(u)=0`
   (score-024: `successful_use=0`). Literal reading: `M=0` with
   `selected_m_bin` set, since only "no bin eligible" forces null.
9. **Tie-break ordering note.** The lexicographic evidence-ID tiebreak can only
   bind within a single `u` (one bin per `u`), so in practice the smaller-`u`
   rule decides cross-bin ties; the ID-list rule is encoded as written.
10. **`e_j` "zero if both are zero" is unreachable** for valid evidence
    (`latency_ms>0` ⇒ `cost_j>0`); encoded as written (defensive branch kept).

## Concerns

- Fixtures are produced by a generator sharing the test module's reference
  implementation; independence comes from the 13 hand-calculated anchors with
  closed-form derivations asserted at generation time. Task 4/5 implementations
  must be written from the spec/docs, not by copying the test reference code,
  or the contract's independence is weakened.
- Decimal `exp/ln/sqrt` results are correctly rounded at precision 34 in
  CPython 3.14 (libmpdec); fixtures are frozen to 12 decimals, leaving ~22
  digits of margin. Any future runtime must keep `prec=34` to reproduce the
  fixtures bit-for-bit.
- The reference implementation fixes one association order for the `q_j,d`
  product (the spec's written left-to-right order). A different but
  algebraically equal evaluation order could differ in the 34th digit and, in
  principle, flip a 12th-digit rounding. This is inherent to a decimal contract;
  the frozen fixtures define the expected outputs.

## Handoff notes for Tasks 4/5/6

- **Task 4 (scoring implementation)**: implement from
  `docs/mathematics/scoring-contract.md` + `evidence-schema.md`; the 37 fixtures
  in `tests/fixtures/scoring_cases.json` are the acceptance set — recompute and
  match every `expected` block exactly (12-decimal strings). Respect the flagged
  readings above (zero rendering, exclusion precedence, dedup hash scope,
  depth-as-context, null bin/count, promotion gate 0.70).
- **Task 5 (retrieval/token budget)**: estimator is exactly
  `ceil(utf8_byte_length / 4)` over the canonical JSON (sorted keys, compact
  separators, `ensure_ascii=False`); budgets <128 → `BUDGET_TOO_SMALL`;
  metadata overflow → error, never over-budget success; `access_only` ≤160
  tokens with zero knowledge payload; transport parity holds the canonical
  payload identical across CLI/API/MCP.
- **Task 6 (improvement/relearn)**: recommendation responses contain exactly
  the three frozen lists with the frozen item fields and never raw SOUL text;
  one observation never promotes; RESET/ACCUMULATE semantics, quarantine,
  `MIXED_SOURCE_VERSIONS` refusal, zero-weight lifecycle events, and
  single-audit-event rollback are pinned by the relearn fixtures.
- Any formula, parameter, or M-definition change requires a new contract version
  and operator approval — do not edit these frozen files silently.
