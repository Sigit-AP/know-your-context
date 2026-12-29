# Audit Wave 1 — Spec Compliance (SUB-9)

Date: 2026-10-25 · Auditor: SUB-9 (kimi-k3) · Audit point: commit `3e60a2b` (extracted via `git archive`, read-only)
References: `docs/superpowers/specs/2026-10-24-superpower-knowledge-soul-design.md` (binding), task briefs 4/5/6/9/10, frozen contracts in `docs/contracts/` + `docs/mathematics/`, `docs/research/graphify-feature-matrix.md`.

Scope note: repo HEAD moved to `3a90f51` ("wire evaluate and review lifecycle into knowledge service") during this audit. That commit is **above the assigned audit point and is not verified here**; findings below are against `3e60a2b` exactly. Uncommitted files (cli.py, http_api.py, mcp_server.py, bench ledgers) were treated as nonexistent.

Test execution: 230 passed / 0 failed at `3e60a2b` across tests/test_{retrieval,service,scoring,scoring_properties,measurement_contracts,review,improvement,relearn,operations,security}.py (pytest, repo venv, `PYTHONPATH` on the archived tree).

---

## Task 4 (a1497d4) — Primary-root retrieval & token-bounded query — **COMPLIANT**

Verified against task-4-brief lines 11–18 and spec 8/13.1/13.2:

- QueryRequest/QueryResponse field completeness: `contracts.py:159-178` (purpose, domain, context_tags, token_budget, access_only, depth `[1,6]`, mode `{bfs,dfs}`, relation_allowlist, max_nodes, max_edges; `extra="forbid"`, strict) and `contracts.py:300-364` (audit_event_id, required_knowledge_watermark, source_knowledge_high_watermark, projection_version, stale, truncated, three-list recommendation block).
- Access policy: L1 no-call / ambiguous access_only / required call from the hash-pinned artifact (`contracts.py:457-494`); artifact SHA-256 matches the code pin (`300e094d…`, verified by recomputation); unknown surface defaults to access_only (fail-cheap).
- access_only zero-payload 160 cap: `service.py:441-461` — zero payload, cap `min(budget, 160)`, overflow → `MetadataExceedsBudget`.
- Recommendation block exactly three lists with contract item fields incl. same-length ID/version validator and one-observation promotion refusal (`contracts.py:209-262`, `service.py:305-353`; `ONE_OBSERVATION_NO_PROMOTION` fail-closed at the model boundary `contracts.py:230-236` and `attempt_promotion` `:248-252`).
- No raw SOUL/corpus text: responses carry sanitized summaries + structured references only (`service.py:252-262`, tests `test_response_never_contains_raw_corpus_text`, `test_reads_never_touch_the_raw_corpus`).
- Bounded traversal: depth `[1,6]`, mode, relation allowlist, max nodes/edges, cross-edge reporting, deterministic neighbour order (`retrieval.py:454-531`); no keyword fallback on missing root (`retrieval.py:369-375` → `PrimaryRootMissing`).
- Ranking determinism: field-complete IDF over node_id/aliases/summary/context_tags, provenance/source paths contribute zero relevance (`retrieval.py:63-65`, `:196-223`), ties break on node ID never graph order (`:282-295`).
- Canonical token budget: `ceil(utf8/4)` over the complete canonical payload with fixed-point self-reference resolution (`service.py:376-387`); `BUDGET_TOO_SMALL` < 128 (`service.py:423-426`), `METADATA_EXCEEDS_BUDGET` as error never over-budget success (`:556-563`).
- Audit IDs on every op; self-auditing reads non-knowledge-affecting; stale read → one repair + one retry → typed retryable `STALE_PROJECTION` (`service.py:222-236`); cache keys on `(graph_content_hash, projection_version)` never `(mtime, size)` (`service.py:203`).
- Matrix rows 37/38 named contract tests exist and pass: `tests/test_retrieval.py::test_bounded_traversal_and_typed_ambiguity` (:239), `tests/test_service.py::test_canonical_token_parity` (:395).

Minor observations (non-blocking): `QueryRequest.token_budget` is `ge=0` with the `[128, configured_max]` window enforced in the service layer (`service.py:423-428`); the contract's "tool schemas enforce [128, configured_max]" (token-budget-contract L25) can only be fully verified when Task 8 schemas land.

## Task 5 (724843c) — P/M/E scoring — **COMPLIANT (core) / GAP (service wiring at audit point)**

Every frozen formula maps to scoring-contract 1.0.0 clauses, all parameters pinned in `scoring_config.toml` (values verified equal to contract: h_P/M/E=90/30/7, P weights 0.30/0.25/0.20/0.15/0.10, M gate 0.70 + ≥3 groups, E 0.4/0.4/0.2 with cap 2 and baselines 1000/4000/1000, levels 0.30/0.50/0.70/0.85 with group caps [5→2,10→3,20→4] and U caps [0.70→2,0.50→3,0.30→4], promotion P≥0.70 + ≥10 groups + U_P≤0.50, G exponents 0.50/0.30/0.20):

- Weight `q_j,d` formula incl. microsecond age, future-evidence invalid, independence `1/sqrt(group)`, Jaccard context relevance, depth discount: `scoring.py:370-430`, `:501-519`.
- Dedup by canonical content hash, retain lexicographically smallest evidence_id, single ascending UTF-8 order: `scoring.py:433-448`.
- P weighted mean: `:521-527`; M per-bin local normalization, eligibility, tie→smaller u then smallest ID list, null bin when ineligible: `:557-625`; E benefit/cost with caps: `:528-537`.
- Zero total weight → score 0, U_d=1, `ZERO_TOTAL_WEIGHT`, separate exclusion counts; P-zero forces level 1; overall U = max: `:540-555`, `:609-617`, `:631-644`, `:667`.
- Aggregation recomputes over primary+descendants with depth factor, never averages child scores: `:774-815`.
- G gate (`G=0` when P<0.70; extra `p/m/e == 0` guards are mathematically redundant, protect `Decimal(0) ** fractional`): `:653-665`.
- Fixture reproduction: 37 cases in `tests/fixtures/scoring_cases.json` verified via `test_measurement_contracts.py` (pass); all 13 brief-named properties have dedicated tests in `test_scoring_properties.py` (21 tests, pass).
- Uncertainty `U_d=1/sqrt(1+sum q_d)` full precision, serialized 12-decimal ROUND_HALF_EVEN: `:554`, `domain.py:80-82`.

GAP (audit-point only): brief line 19 requires `KnowledgeService.evaluate` to append its audit event and return the full assessment. At `3e60a2b` `service.py:764-777` still raises the audited typed `NOT_IMPLEMENTED` stub. The wiring exists in commit `3a90f51` (above audit point, unverified by this audit).

## Task 6 (de0956e) — Review state machine & reversible improvements — **GAPS**

Compliant core:

- All seven spec statuses reachable + transitions with cooldown (safety demotions exempt), hysteresis (entry 0.75 / exit 0.70; improvement 0.30 / exit 0.35), minimum evidence, one-event-cannot-promote (min 2 qualifying reviews), RELEARN_PENDING promotion gate: `review.py:73-211`; tests `test_review.py` :111-304 (32 tests, pass).
- Scheduler is read-only metadata scan, no model calls, emits candidates: `scheduler.py:100-132`.
- Proposals: structured diff with closed op allowlist, protected-field refusal (scores/identity never writable), expected-version checks, deterministic proposal IDs, high-impact approval, regression gate before write, immutable revisions: `improvement.py:96-535`.
- Rollback restores exact pre-apply content (byte-identical fingerprint) as a new revision with `rollback` status: `improvement.py:672-737` (`test_rollback_restores_exact_pre_apply_content`).
- Relearn: deterministic offer + `RELEARN_PENDING`, never auto-mode (`relearn.py:267-276`, `:297-301`); RESET → zero vector P=M=E=0/U=1/level 1 + promotion blocked (`:74-81`, `:505-522`); ACCUMULATE anchor mapping by identical path+SHA-256, unmapped quarantined (`:330-352`); verified atomic backup (WAL checkpoint, hash-verified staging, single rename) before any write (`:376-430`, `:474-491`); byte-exact rollback restoring DB + generation with per-artifact hash verification and exactly one linked audit event (`:599-673`); relearn record zero-weight admin (`:567-587`, `evidence_weight=0`).
- Tests cover every brief-named behavior (20 relearn + 23 improvement + 32 review tests, pass).

GAPS:

1. **Mixed-source / quarantine exclusion not enforced on default scoring, recommendation, or promotion paths** (relearn-contract L37-42, spec 13.3: "Default scoring, recommendation, and promotion exclude evidence incompatible with the active source manifest… otherwise it fails with MIXED_SOURCE_VERSIONS"). At `3e60a2b`: `assert_source_compatible` (`relearn.py:699-710`) is called **only from tests**; `ScoreEngine._snapshot` (`scoring.py:817-834`) replays all evidence with no source-version or quarantine filter; `KnowledgeService.query`/`_recommendations` never consult `quarantined_evidence_ids`; `ReviewEngine.evidence_scope` hook (`review.py:229-252`) exists but no coordinator wires it at this commit. The quarantine is recorded but does not actually exclude evidence from scoring by default. Severity: launch-blocking against contract 13.3.
2. Minor: relearn backup covers SQLite + generation directory + scoring-contract version (`relearn.py:376-430`) but the contract (L50-53) also names the `CURRENT` pointer as a protected artifact; it is not copied (mitigated in practice: the store-side projection pointer is restored with the DB and `backup.py:242-304` re-diagnoses CURRENT). Flag for explicit closure or documented rationale.

## Task 9 core (2b6b873) — Operations/security/backup/recovery — **GAPS**

Compliant core:

- Redaction on write and read surfaces incl. credential-key wholesale redaction: `security.py:118-172` (tests :120-180).
- Control/bidi/zero-width sanitization with fail-closed length cap: `security.py:99-113`.
- Fixed-root path resolution: `..`, absolute-outside, cross-tree rejection; **symlink escape closed** (`Path.resolve` follows all existing components, `security.py:197-220`; test :237) — the deferred Task 3 finding is closed.
- Bounded payload/text sizes: `security.py:178-191`.
- Least-privilege bind policy (unix/loopback free, beyond-loopback requires key, Host allowlist enforced even on loopback/wildcard, constant-time key compare): `security.py:225-336`. HTTP binding itself is Task 7 scope, correctly absent.
- Verified atomic backup/restore (online backup API, quick_check + chain-head anchor, os.replace + fsync file and dir): `backup.py:96-237`; projection diagnosis CURRENT/STALE/TORN/CORRUPT/MISSING + recovery composing journal reconciliation: `backup.py:242-338`.
- Health/readiness probes, structured redacted logs with correlation IDs, deterministic metrics: `observability.py`.
- Container packaging present (`deploy/Dockerfile`); `docs/operations.md` present.

GAPS:

1. **All three matrix-named Task 9 contract tests are missing at `3e60a2b`** (spec §2: a feature counts as adopted only when its named contract test passes):
   - Row 25: `tests/test_operations.py::test_pre_apply_backup_is_verified` — absent (functionality exists via `relearn._verified_backup` and is tested in `test_relearn.py::test_apply_takes_verified_atomic_backup`, but the named test in the named file does not exist).
   - Row 36: `tests/test_security.py::test_no_db_sink_and_no_credentials_on_argv` — absent.
   - Row 40: `tests/test_security.py::test_containment_caps_and_generation_secret_scan` — absent (containment and caps are tested separately; no generation secret-scan test).
   Consequence: rows 25/36/40 cannot be counted as verified-adopted; the 92.5% coverage claim is not currently provable from committed tests.
2. **Query-audit export not implemented** (task-9-brief L18: "query-audit export"): no export surface found in committed src or `docs/operations.md`.
3. Row 23 residual (whole-set durability / power-loss recovery, residual owner Task 9): no dedicated test at `3e60a2b` (backup fsyncs exist in code, but the residual remains formally open per the matrix rule).

## Cross-cutting

- Append-only / versioned / idempotent mutations: satisfied via `store.commit` + idempotency keys (Task 1/2 lineage; improvement/relearn flows pass idempotency through, `improvement.py:502-521`, `relearn.py:461-492`).
- Audit event per operation: every committed service op and every review/improvement/relearn entry point runs the journal + exactly-one-final-audit flow, including failure paths (`service.py:398-420`, `improvement.py:425-449`, `relearn.py:493-504`).
- No provider anything: committed src contains no provider imports/calls; `runtime_guard.py` (Task 2) forbids provider import roots, credentials, sampling handlers. Clean.
- Matrix Task 8 rows (`test_mcp_server.py` named tests) and row-22/23/38 partial residuals: **not verifiable** — Task 8 files are uncommitted at the audit point; Task 10 benchmark residuals pending.

## Verdicts

| Task | Commit | Verdict |
|---|---|---|
| 4 — retrieval/query | a1497d4 | **COMPLIANT** |
| 5 — scoring | 724843c | **COMPLIANT core**; evaluate service wiring absent at audit point (lands in `3a90f51`, unverified here) |
| 6 — lifecycle/relearn | de0956e | **GAPS**: mixed-source/quarantine exclusion not enforced on default paths (contract 13.3); CURRENT pointer not in backup set (minor) |
| 9 — ops/security | 2b6b873 | **GAPS**: 3 matrix-named contract tests missing (rows 25/36/40); query-audit export missing; row 23 residual open |

## Readiness for release — honest assessment

**Not release-ready.** Blocking: (1) relearn-contract mixed-source exclusion is implemented as primitives but not enforced where the contract requires it (default scoring/recommendation/promotion); (2) three named matrix contract tests for Task 9 do not exist, so feature-coverage accounting cannot reach its own evidentiary bar. Cannot yet be verified at all: the full ten-operation surface on `KnowledgeService` (only in `3a90f51`, above audit point), Tasks 7/8 access paths and MCP parity tests (uncommitted at audit point), end-to-end acceptance and benchmark evidence (Task 10 scaffolding only), and the three matrix partial residuals. Wave 2 should re-audit at a HEAD that includes the wiring commit plus Tasks 7/8, and require either the named Task 9 tests or a matrix re-anchor with operator sign-off.
