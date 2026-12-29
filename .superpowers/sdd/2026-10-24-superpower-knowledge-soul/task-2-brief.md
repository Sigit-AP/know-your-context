### Task 2: Immutable Event Store and Versioned Domain Schema

**Files:**
- Create: `src/soul_knowledge/domain.py`
- Create: `src/soul_knowledge/events.py`
- Create: `src/soul_knowledge/store.py`
- Create: `src/soul_knowledge/audit.py`
- Create: `src/soul_knowledge/source_registry.py`
- Create: `src/soul_knowledge/migrations/0001_initial.sql`
- Test: `tests/test_domain.py`
- Test: `tests/test_event_store.py`

**Interfaces:**
- Produces: `PrimaryDomain` enum with seven stable IDs; `Node`, `Evidence`, `Event`, and `ScoreVector` Pydantic models.
- Produces: `EventStore.append_domain(event: Event, *, idempotency_key: str, expected_version: int | None) -> DomainReceipt`.
- Produces: `DomainReceipt(domain_event_id, event_seq, node_version, knowledge_seq, idempotent_replay)`; domain replay preserves these original values and never advances `knowledge_seq`.
- Produces: `AuditLog.begin(invocation: Invocation) -> InvocationJournal` and `AuditLog.complete(invocation_id: str, outcome: InvocationOutcome) -> AuditReceipt`, writing exactly one final append-only audit event for success or failure.
- Produces: `WriteReceipt` with the original domain fields, a new per-invocation `audit_event_id`/final audit `event_seq`, active `projection_version`, and `source_knowledge_high_watermark`.
- Produces: `SourceRegistry.observe(path, kind, parser_versions) -> SourceVersion` with SHA-256/manifest hash/counts, `active()`, `supersede()`, `mark_deleted()`, and `detect_change() -> RelearnOffer | None`; sets `RELEARN_PENDING` and never selects a mode.
- Produces: `EventStore.replay_domain() -> Iterator[Event]`, `current_node(node_id: str) -> Node`, `event_high_watermark() -> int`, and `knowledge_high_watermark() -> int`.

- [ ] Write failing tests for seven domains, required node/evidence `source_version_id`, hash-based source versions, manifest hash/count drift detection, `RelearnOffer` on change with `RELEARN_PENDING` and unchanged data, supersede/delete retention, decimal bounds, invalid relations, append-only domain/final-audit history, separate event/knowledge watermarks, one final audit per success/validation failure/projection failure, idempotent domain replay with a new linked audit ID per retry, expected-version conflict, hash-chain integrity, incomplete-journal crash recovery, and concurrent SQLite writers/readers.
- [ ] Run the two test modules; expect FAIL on missing domain/store/audit interfaces.
- [ ] Implement schemas, SQLite WAL migration, immutable domain revisions, durable invocation journals, exactly-once final audit completion, previous-event hashes, hash-based source-version registry with relearn detection, domain idempotency, optimistic concurrency, and transaction boundaries. Store no provider settings.
- [ ] Run `pytest tests/test_domain.py tests/test_event_store.py -q`; expect PASS.
- [ ] Commit `feat: add auditable event and revision store`.

