### Task 4: Primary-Root Retrieval and Token-Bounded Query Service

**Files:**
- Create: `src/soul_knowledge/retrieval.py`
- Create: `src/soul_knowledge/contracts.py`
- Create: `src/soul_knowledge/service.py`
- Test: `tests/test_retrieval.py`
- Test: `tests/test_service.py`

**Interfaces:**
- Produces: `QueryRequest(purpose, domain, context_tags, token_budget, access_only, depth in [1,6], mode, relation_allowlist, max_nodes, max_edges)` and `QueryResponse` with nodes, provenance, versions, confidence, `audit_event_id`, `required_knowledge_watermark`, `source_knowledge_high_watermark`, `projection_version`, `stale`, `truncation`, and the exact three-list recommendation block.
- Produces: `AccessPolicy.decide(task_surface, context) -> NO_CALL | ACCESS_ONLY | QUERY` from the hash-pinned local artifact, plus `RecommendationBlock` items carrying source IDs/versions, evidence IDs, learned class, reason codes, and expiry.
- Produces: `KnowledgeService.query`, `get_node`, `get_subtree`, `log_event`, and `record_outcome`; Task 5 adds `evaluate`, and Task 6 adds `review`, `propose_improvement`, `apply_improvement`, and `rollback` for exactly ten public knowledge operations.
- Produces: deterministic `PrimaryRouter`, `BudgetedTraversal` with explicit node/edge/depth/relation guards, and `EvaluateRequest`/`EvaluateResponse` service contracts; the scoring implementation arrives in Task 5.

- [ ] Write failing tests for direct domain routing, missing-root failure without keyword fallback, ambiguous domain rejection, bilingual aliases, relation allowlist, max node/edge/depth guards, cross-edge inclusion, deduplication, ranking with zero provenance relevance, field-complete IDF, canonical complete-payload budget with `access_only` zero payload and 160-token cap, budgets below 128, metadata overflow, exactly three recommendation lists and item fields, no raw SOUL text, one-observation-no-promotion, audit IDs on every operation, self-auditing reads that do not self-stale, concurrent reader/writer snapshot freshness, stale retry/error, no-match behavior, and no raw-corpus reads.
- [ ] Run both modules; expect FAIL.
- [ ] Implement fixed contracts, hash-pinned access policy, primary-root routing, bounded Graphify traversal, warm content-hash indexes, field-complete deterministic ranking, recommendation block generation without raw text, canonical JSON budget compaction, and audit recording for all service operations. Implement the matrix retrieval features assigned to this task and their named contract tests.
- [ ] Run `pytest tests/test_retrieval.py tests/test_service.py -q`; expect PASS.
- [ ] Commit `feat: add direct primary-node knowledge retrieval`.

