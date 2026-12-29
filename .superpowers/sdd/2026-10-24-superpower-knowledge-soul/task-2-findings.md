# Task 2 fix round 1 — open findings (verbatim from reviewer, deleg_27413051)

Fix base (commit the review saw): c686faa
Brief: .superpowers/sdd/2026-10-24-superpower-knowledge-soul/task-2-brief.md
Report: .superpowers/sdd/2026-10-24-superpower-knowledge-soul/task-2-report.md (append fix report)

## Controller rulings (binding for this fix round)

- Ruling I4: the store serialization boundary owns quantization. Before persisting
  any payload (event_log.payload_json, evidence.payload_json, node_revision) and
  before computing event hashes, quantize every Decimal score field to 12 decimal
  places with ROUND_HALF_EVEN (domain.quantize_score). Values with more than 12
  decimal places are quantized, not rejected. Spec §9: "serialized scores are
  quantized to 12 decimal places with ROUND_HALF_EVEN".
- Ruling I5: `SourceRegistry.active()` must never return a version while that
  source has an outstanding RELEARN_PENDING offer targeting it. It returns the
  newest CURRENT version with no pending relearn offer (the operator-approved
  baseline). Promotion/demotion of the new version stays with Task 6.
- Ruling I3: anchor the hash chain at the store level: persist expected chain
  head hash and expected event count in `system_state`, updated in the same
  transaction as every event append; `verify_chain()` cross-checks both and also
  cross-checks `invocation_journal.audit_event_seq` against `event_log`.
  Additionally include `recorded_at` and `event_seq` in the event hash input.
  Pre-release database: no backward-compatibility constraint on existing hashes.
- Ruling I1: journals get a heartbeat. `AuditLog.begin` records `started_at`;
  `EventStore.commit` refreshes `heartbeat_at` around the domain write;
  `recover_incomplete(stale_after_seconds=...)` only closes journals whose last
  heartbeat (or started_at) is older than the threshold (default 300 s), and the
  recovery contract "run recovery before accepting traffic" is documented.
- Ruling C1: `EventStore.commit` asserts the final `AuditReceipt.status` matches
  the outcome it requested; on mismatch it raises a typed `StoreError` carrying
  both outcomes and chains the original error (`raise ... from ...`).

## CRITICAL — C1 (store.py:641-655, audit.py:70-81)

commit() never inspects the AuditReceipt returned by AuditLog.complete(), so it
can return a success WriteReceipt for an invocation whose single final audit
event records failure. audit.py:70-81 returns the STORED receipt (status from
the journal) when the journal is already complete, and commit() ignores
receipt.status and builds WriteReceipt unconditionally. Deterministic repro:
(1) a_live.begin(inv) -> journal in_progress; (2) a second EventStore/process
calls recover_incomplete() -> journal closed as failure/INTERRUPTED_BEFORE_COMMIT;
(3) append_domain(..., idempotency_key=inv.idempotency_key) commits the
node.upsert (domain events=1, knowledge_seq=1); (4) a_live.complete(inv_id,
success) returns status=failure with event_seq=1. Result: the knowledge event is
durable and visible, but the invocation's only audit payload is
{"error":"INTERRUPTED_BEFORE_COMMIT","recovered":true,"status":"failure"} while
the caller receives a WriteReceipt claiming success and no error. The racy window
in commit() is between audit.begin (store.py:629) and audit.complete
(store.py:641), i.e. it spans the whole domain write, and the only prerequisite
is that recover_incomplete() runs concurrently — which is exactly what happens
when a service process starts or runs recovery while a CLI/MCP process (spec §5:
three access paths over one database) has a mutation in flight. Violates spec
§4.4/§7.7/§7.8 and acceptance criterion 2 (exactly one final audit event with
the correct outcome). Minimal fixes: have commit() assert
receipt.status == 'success' (or cross-check the receipt against the outcome it
asked for and raise a StoreError on mismatch), and gate recover_incomplete() on
a staleness threshold/heartbeat so it cannot close a live invocation.

## IMPORTANT — I1 (audit.py:124-172, store.py:629-641)

recover_incomplete() has no liveness or staleness guard: it selects every
status='in_progress' journal (audit.py:130) regardless of started_at and closes
each one. There is no threshold, lease or heartbeat, so a recovery pass in one
process silently finalises an invocation that is still executing in another (the
interleaving proven in the Critical finding). Spec §7.8 assumes reconciliation
of crashed invocations; as shipped, a live mutation can be audited as
INTERRUPTED_BEFORE_COMMIT. Recommend a configurable minimum age/lease plus a
documented 'recovery runs before traffic is accepted' contract.

## IMPORTANT — I2 (store.py:630, audit.py:144-149)

Crash recovery cannot reconcile an invocation that has no idempotency key.
commit() deliberately falls back to invocation_id as the domain idempotency key
(store.py:630), but the journal stores the raw NULL idempotency_key;
recover_incomplete() only looks up
domain_event_by_idempotency(row['idempotency_key']) and, finding none, records
failure/INTERRUPTED_BEFORE_COMMIT. Repro: begin(inv with idempotency_key=None)
-> append_domain(..., idempotency_key=inv.invocation_id) ->
recover_incomplete() reports ('failure','INTERRUPTED_BEFORE_COMMIT') although
the knowledge event is committed and the node is current. The invocation
receives exactly one audit event, but its outcome is false. Fix: persist the
effective key (invocation.idempotency_key or invocation.invocation_id) in the
journal, or fall back to the invocation_key in recovery.

## IMPORTANT — I3 (store.py:315-326, store.py:107-123)

The hash chain has no anchor, so tail truncation is undetectable: on a
consistent clone with the append-only DELETE trigger dropped, deleting the last
event (an audit event whose journal still claims audit_event_seq=4 and
status=complete) leaves verify_chain() reporting ok=True, checked=3,
first_bad_seq=None. Nothing cross-checks invocation_journal.audit_event_seq
against event_log, and no expected length/head hash is persisted (system_state
holds no chain state; probe confirmed 0 rows). recorded_at and event_seq are not
inputs to _hash_input, so rewriting recorded_at also verifies clean (probe:
ok=True after setting it to 1900-01-01). The chain detects content rewrites,
middle deletions, prev-hash rewrites and seq swaps, but the store needs a
persisted expected event count/high watermark or head hash for
deletion-of-tail evidence.

## IMPORTANT — I4 (store.py:380, store.py:416, domain.py:205-213)

Spec §9's serialization rule is not enforced at the persistence boundary: the
store writes event.model_dump(mode='json') / canonical_json(evidence.model_dump
(mode='json')) with full Decimal precision, and ScoreVector.quantized()/
quantize_score() are never called by the store. Probe:
Evidence(correctness='0.1234567890123456789') is stored literally as
0.1234567890123456789 in evidence.payload_json (12-dp value would be
0.123456789012). Round-trips are currently exact so no data is corrupted, but
any later task or hash that assumes 'serialized scores' are already 12-dp will
diverge, and the event hash is computed over the unquantized payload. Task 5
owns the scoring formulas; Task 2 owns the stored representation — the ruling
above assigns quantization to the store boundary.

## IMPORTANT — I5 (source_registry.py:297-310)

active() returns the highest-rowid CURRENT row rather than the version bound to
an operator decision. After detect_change on changed content, two rows are
CURRENT for one source (probe: both v1 and v2 CURRENT) and active() returns the
new, unapproved version; after the source content is reverted to v1, active()
still returns the stale v2 row while detect_change correctly offers v1 (offer
previous=v2, current=v1). Spec §13.3 says 'No operator decision means no change'
and default scoring must exclude evidence incompatible with the active source
manifest, so a downstream consumer using active() can silently bind to a version
no operator approved or one that no longer matches the source. Fix per ruling:
active() excludes any version with an outstanding RELEARN_PENDING offer and
returns the newest approved CURRENT row.

## Minor findings (fix only if touched by the above; otherwise leave deferred)

- store.py:633-640: if the failure-audit write raises, the original domain error
  is replaced; chain it (raise ... from error). (Covered by Ruling C1 chaining.)
- audit.py:49-50: AuditLog.begin() on duplicate invocation_id raises raw
  sqlite3.IntegrityError; wrap in a typed StoreError if convenient.
- store.py:107-123: recorded_at/event_seq not in hash input (covered by Ruling I3).

All other minors stay deferred to the final review; do NOT expand scope.
