# Task 2 report — Immutable Event Store and Versioned Domain Schema

Plan: `docs/superpowers/plans/2026-10-24-superpower-knowledge-soul.md:73-98`
Brief: `.superpowers/sdd/2026-10-24-superpower-knowledge-soul/task-2-brief.md`
Baseline commit: `ca2732a` (Task 1 complete) · Branch: `feature/superpower-knowledge-soul`
Spec: `docs/superpowers/specs/2026-10-24-superpower-knowledge-soul-design.md` §4, §6, §7, §9, §13.3

## 1. Outcome

Task 2 is complete. The immutable event store, the versioned domain schema, the
durable invocation-journal/audit path and the hash-based source-version registry
exist. The Task 1 static forbidden-import scan automatically covers the six new
modules, and the full Task 1+2 gate passes.

No spec, plan, research note, ADR, Hermes file or host corpus file was modified.

## 2. Files created

| File | Content |
|---|---|
| `src/soul_knowledge/domain.py` | `PrimaryDomain` (seven stable IDs P1–P7 with titles), `NodeKind`, `LifecycleStatus`, `RelationKind` (the ten allowed relations), `Relation`, `ScoreVector` (P/M/E + uncertainty/confidence/professional level 1–5), `Evidence` (full spec §9 field set), `Node`, `Event`/`EventKind`; Decimal-only validators with `quantize_score` (12 dp, `ROUND_HALF_EVEN`), `canonical_json` |
| `src/soul_knowledge/events.py` | `DomainReceipt`, `AuditReceipt`, `WriteReceipt`, `ChainReport`, `Invocation`, `InvocationOutcome`, `InvocationJournal` |
| `src/soul_knowledge/store.py` | `EventStore`: WAL SQLite, migration runner, `BEGIN IMMEDIATE` write boundary, SHA-256 event chain (`prev_event_hash`/`event_hash`, `verify_chain`), `append_domain` (idempotency + optimistic concurrency + relation integrity), `replay_domain`, `current_node`, `event_high_watermark`/`knowledge_high_watermark`, journal helpers, projection pointer, `commit` → `WriteReceipt` |
| `src/soul_knowledge/audit.py` | `AuditLog.begin`/`complete`/`journal_outcome`/`pending_invocations`/`recover_incomplete`; `UnknownInvocation`. Exactly one final append-only audit event per valid invocation, success or failure |
| `src/soul_knowledge/source_registry.py` | `SourceRegistry.observe`/`active`/`supersede`/`mark_deleted`/`detect_change`/`relearn_state`; `SourceKind`, `SourceState`, `ParserVersions`, `SourceFileEntry`, `SourceVersion`, `Compatibility`, `ManifestDiff`, `RelearnOffer` |
| `src/soul_knowledge/migrations/0001_initial.sql` | Idempotent schema: `schema_migration`, `system_state`, `event_log`, `node_revision`, `evidence`, `node_relation`, `invocation_journal`, `source_version`, `relearn_offer`; append-only triggers; completed-journal immutability trigger |
| `tests/test_domain.py` | 22 tests: seven domains, required `source_version_id`, decimal bounds/quantization, float refusal, relation allowlist, event payload integrity |
| `tests/test_event_store.py` | 36 tests: migrations, watermarks, revisions/replay, optimistic concurrency, invalid relations, idempotency, hash chain, append-only history, exactly-once audit, crash recovery, source versions/relearn, concurrency |

## 3. TDD evidence

1. **Red (before implementation):** `.venv/bin/pytest tests/test_domain.py tests/test_event_store.py -q`
   → exit 2, `ModuleNotFoundError: No module named 'soul_knowledge.domain'` /
   `'soul_knowledge.audit'` (2 collection errors, 0 tests run).
2. **Green (fresh run):**

```
$ .venv/bin/pytest tests/test_domain.py tests/test_event_store.py -q
..........................................................               [100%]
58 passed in 2.65s
PYTEST_EXIT=0

$ .venv/bin/pytest tests/ -q
........................................................................ [ 62%]
............................................                             [100%]
116 passed in 7.86s
PYTEST_EXIT=0            (Task 1: 58 · Task 2: 58)
```

Supporting gates (fresh):

```
$ .venv/bin/ruff check src tests           → All checks passed!               (exit 0)
$ .venv/bin/ruff format --check src tests  → 11 files already formatted       (exit 0)
$ .venv/bin/pyright src tests              → 0 errors, 0 warnings, 0 informations (exit 0)
$ uv lock --check                          → Resolved 73 packages in 2ms      (exit 0)
```

Three defects were found by the tests during implementation and fixed before the
green run:

- **Float validators propagated `TypeError`.** A `BeforeValidator` raising
  `TypeError` is *not* wrapped by Pydantic; `Evidence(correctness=0.9)` escaped as
  a raw `TypeError` instead of a `ValidationError`. Fixed by raising
  `ValueError`, so the binary-float refusal is a normal validation failure
  (`test_decimal_fields_reject_binary_floats`).
- **Byte-copy of a WAL database is not a copy.** The hash-chain tamper probe
  copied `soul.sqlite3` with `write_bytes`; the committed schema/trigger pages
  still lived in the `-wal` file, so the copy had no tables. Fixed by making the
  copy with the SQLite backup API (`source.backup(target)`), which is the honest
  way to clone a live WAL database.
- **`detect_change` was not crash-atomic.** It persisted the new source version
  in one transaction and the offer + `RELEARN_PENDING` in another; a crash
  between them would record the new version as active with no offer, and a retry
  would then report "no change" and never raise the offer. Reworked so the new
  source version, the offer row and `RELEARN_PENDING` are written in one
  transaction (`_build` computes without persisting; `observe`/`detect_change`
  insert only inside their transaction).

## 4. What the store actually guarantees

- **Append-only history.** `event_log`, `node_revision`, `evidence`,
  `node_relation` reject every `UPDATE`/`DELETE` with `RAISE(ABORT)`
  (`sqlite3.IntegrityError`), and a completed `invocation_journal` row is
  immutable. Tested directly against a second raw connection.
- **Hash-chain integrity.** Every event stores `prev_event_hash` and a SHA-256
  `event_hash` over the canonical field set. `verify_chain()` re-derives the
  chain in `event_seq` order and reports `first_bad_seq`. Tampering is detected
  even after the append-only trigger is dropped on a consistent clone.
- **Two watermarks.** `event_seq` is global and monotonic across domain *and*
  audit events; `knowledge_seq` is assigned only to knowledge-affecting events.
  Audit completion advances `event_seq` but never `knowledge_seq`; an
  `ADMIN` domain event with `knowledge_affecting=False` behaves the same way.
- **Domain idempotency.** `append_domain(..., idempotency_key=...)` returns the
  original `domain_event_id`, `event_seq`, `node_version` and `knowledge_seq`
  with `idempotent_replay=True`, appends no second event, and leaves the
  knowledge watermark unchanged.
- **Optimistic concurrency.** `expected_version` is checked against the stored
  node version inside the write transaction; a mismatch raises `VersionConflict`.
  Only `node.upsert`/`node.retire` bump the revision; `evidence.append`/
  `relation.add` record against the current revision.
- **Relation integrity.** A relation whose target node does not exist raises
  `InvalidRelation`; an unknown relation kind is refused at schema level.
- **Exactly-one final audit.** `AuditLog.complete` writes the pre-allocated
  `audit_event_id` as the single audit event and marks the journal complete in
  one transaction; a repeat call returns the stored receipt and writes nothing.
  Validation failure, projection failure and success all produce exactly one
  event. `EventStore.commit` additionally closes the journal with a failure
  audit before re-raising a rejected domain write.
- **Crash recovery.** `recover_incomplete` finds `in_progress` journals, runs the
  projection repair hook once, reconciles the domain record by idempotency key,
  and completes each journal exactly once — `success` when the domain event
  committed, `failure`/`INTERRUPTED_BEFORE_COMMIT` otherwise, and
  `PROJECTION_REPAIR_FAILED`/`projection_outcome=failed` when repair raises. A
  second pass appends nothing.
- **Hash-based source versions.** Version identity is a fingerprint over content
  SHA-256, per-file manifest hash, and parser/normalization/engine/scoring
  versions; re-observing unchanged content returns the same
  `source_version_id`. `detect_change` returns `None` when unchanged and, when
  changed, writes a deterministic `RelearnOffer` (compatibility flags, added/
  changed/removed diff, unchanged count, RESET/ACCUMULATE previews), sets
  `RELEARN_PENDING`, and selects **no mode** (`selected_mode is None`,
  `default_action="NONE"`, `requires_operator_decision=True`).
- **Retention.** `supersede` sets `SUPERSEDED`+`superseded_by`; `mark_deleted`
  sets `DELETED`; both rows remain present and readable.
- **Concurrency.** Four writer threads and two reader threads against one file
  produce 80 contiguous `event_seq` values, a valid chain and a monotonic
  reader watermark (WAL + `BEGIN IMMEDIATE` + `busy_timeout`).

## 5. Verified environment facts

- `.venv` interpreter CPython 3.14.9; SQLite 3.53.1.
- `uv lock --check` still resolves 73 packages; Task 2 added no dependency.
- The static scan in `tests/test_no_ai_runtime.py::test_product_sources_import_no_forbidden_module`
  covers all six new modules (suite passes) and the anti-CLI-scraping scan is
  unaffected.
- The migration SQL contains no provider/model/embedding/vector token, and a
  test asserts that directly (`test_store_persists_no_provider_settings`).

## 6. Concerns

1. **`active()` returns the newest observed version, even before a relearn is
   applied.** Spec §13.3 says supersession is set by an applied relearn, so
   `observe` never demotes the previous version; until Task 6 applies a mode, two
   `CURRENT` rows can coexist for one source and `active()` returns the latest,
   with `RELEARN_PENDING` signalling that reads must not silently mix versions.
   Task 6 owns the operator-gated promotion/demotion.
2. **`projection_version` is `None` until a projection exists.** `WriteReceipt`
   reads the active generation from `system_state.active_projection_version`,
   which Task 3 populates. Until then a mutation receipt truthfully reports no
   active projection rather than inventing one.
3. **`source_knowledge_high_watermark` is the store's current knowledge
   watermark.** Task 3's generation manifest is the authoritative source
   knowledge high-water mark; Task 2 exposes the store-side value that the
   projection must cover.
4. **The hash chain covers `event_log` only.** Node/evidence/relation tables are
   append-only and keyed to `event_seq`, so their content is committed by the
   event row's hash, but a direct re-hash of those tables is not recomputed by
   `verify_chain`. Tamper-evidence for them currently relies on the append-only
   triggers plus the event payload embedded in the chain.
5. **`detect_change` records an offer but does not itself append an audit
   event.** The research contract (§5.2) suggests a non-knowledge audit record of
   old/new source versions. Task 2 keeps `detect_change` free of a per-invocation
   audit (it is not a tool invocation); a service-level read (Task 4/Task 6) can
   wrap it in an invocation and complete a final audit.
6. **Single-writer model.** Concurrency is protected by an in-process
   `RLock` per `EventStore` instance plus SQLite `BEGIN IMMEDIATE`. Two
   *processes* sharing one file serialize through SQLite's own write lock and
   `busy_timeout`, which the tests exercise across instances; the ADR-0002
   open-risk about a measured multi-process limit remains unmeasured.
7. **`commit` catches `Exception`, not `BaseException`.** A hard crash
   (SIGKILL/power loss) mid-`commit` leaves an `in_progress` journal by design,
   which `recover_incomplete` reconciles; a Python-level validation failure is
   closed immediately with a failure audit.

## 7. Handoff notes for later tasks

- Task 3 consumes `EventStore.current_node`, `replay_domain`,
  `knowledge_high_watermark`, `set_projection_version`/`projection_version`, and
  `AuditLog.recover_incomplete(projection_repair=...)` as the projection-repair
  hook.
- Tasks 4/5 consume `Node`, `Evidence`, `ScoreVector`, `Event`, `DomainReceipt`
  and `WriteReceipt`; `EventStore.commit` is the mutation entry point that
  returns a complete `WriteReceipt`.
- Task 6 consumes `SourceRegistry.detect_change`/`active`/`supersede`/
  `mark_deleted`/`relearn_state` and the retained `RelearnOffer` rows for
  operator-gated RESET/ACCUMULATE and rollback.
- Extend, do not replace, the append-only triggers: a new table that must be
  immutable needs its own `BEFORE UPDATE`/`BEFORE DELETE` trigger, and any new
  knowledge-affecting event kind must be added to `_VERSION_BUMPING_KINDS` or
  `_NODE_REQUIRED_KINDS` deliberately.

## Fix round 1

Closed review findings C1 and I1–I5 per the binding controller rulings in
`task-2-findings.md`. TDD: 17 regression probes were written first in
`tests/test_task2_fixes.py` and observed failing (16 failed, 1 accidentally
passed by the old close-everything recovery); all pass after the fix. Recovery
docs: `docs/recovery/task-2-C1.md` … `task-2-I5.md`.

- **C1** — `commit` now asserts the final `AuditReceipt.status` matches the
  requested outcome; on mismatch it raises `AuditOutcomeMismatch(StoreError)`
  carrying both outcomes, chained (`raise ... from ...`) to the domain error on
  the failure path or a `StoreError` wrapping the recorded outcome on the
  success path. A failure-audit write that itself raises is wrapped and chained
  from the original domain error. `commit` gained an optional additive
  `audit_log` parameter so the recovery race is exercisable deterministically
  with a second real `EventStore` (no mocks). `AuditLog.begin` on a duplicate
  `invocation_id` now raises a typed `StoreError` instead of raw
  `sqlite3.IntegrityError` (minor finding, touched code).
- **I1** — migration `0002_journal_heartbeat_and_chain_anchor.sql` adds
  `invocation_journal.heartbeat_at` (seeded from `started_at`); `commit`
  refreshes it around the domain write via `refresh_journal_heartbeat`;
  `recover_incomplete(stale_after_seconds=300.0)` only closes journals whose
  last heartbeat (or `started_at`) is older than the threshold. The "run
  recovery before accepting traffic" contract is documented in the `audit`
  module docstring. Existing crash-recovery tests now pass
  `stale_after_seconds=0` to simulate crashed processes.
- **I2** — migration 0002 adds `invocation_journal.effective_idempotency_key`,
  persisted at `begin` as `idempotency_key or invocation_id`; recovery
  reconciles with the effective key (falling back for pre-0002 rows).
- **I3** — `insert_event` upserts `system_state.chain_head_hash` and
  `chain_event_count` in the same transaction as every append; `event_seq`
  (precomputed) and `recorded_at` are now event-hash inputs; `verify_chain()`
  cross-checks both anchors plus every completed journal's `audit_event_seq`
  against `event_log`. Tail truncation, anchor rewrites and `recorded_at`
  rewrites are all detected.
- **I4** — new `domain.storage_payload` quantizes every Decimal to 12 dp
  `ROUND_HALF_EVEN` at the store serialization boundary
  (`event_log`/`evidence`/`node_revision` payloads and journal `outcome_json`)
  before persistence and hashing; >12 dp values are quantized, not rejected.
- **I5** — `active()` excludes any `CURRENT` version targeted by a relearn
  offer while `relearn_state = 'RELEARN_PENDING'` and returns the newest
  remaining `CURRENT` row (or `None`); `detect_change` compares against the new
  internal `_latest()` so re-detection of unchanged content stays a no-op.
  Promotion/demotion stays with Task 6 (clearing `relearn_state` makes the
  decided version eligible again).

Fresh gate run (this round):

```
$ .venv/bin/pytest tests/ -q            → 133 passed in 7.16s        (exit 0)
$ .venv/bin/ruff check src tests        → All checks passed!         (exit 0)
$ .venv/bin/ruff format --check src tests → 12 files already formatted (exit 0)
$ .venv/bin/pyright src tests           → 0 errors, 0 warnings, 0 informations (exit 0)
$ uv lock --check                       → Resolved 73 packages in 2ms (exit 0)
```

Remaining concerns:

1. The chain anchor lives in mutable `system_state` by design (it must move
   with every append); an attacker who can rewrite both the log and the anchor
   is still caught only by the `invocation_journal` cross-check or an external
   anchor backup. This is the ruling's accepted design.
2. `active()` returns `None` when every `CURRENT` version carries a pending
   offer (e.g. after a revert re-offers the baseline) — a truthful "no approved
   baseline" signal Task 6 must handle.
3. `stale_after_seconds=300` is a wall-clock threshold; a live writer paused
   longer than that can still be recovered underneath, in which case C1's
   outcome assertion is the last line of defense.
4. Earlier concern 4 (chain covers `event_log` only) is narrowed: the anchor
   and journal cross-checks now bind the chain to store-level state, but
   node/evidence/relation tables are still not independently re-hashed.
## Fix round 2 (NB-1)

- Defect: `tests/test_event_store.py::test_concurrent_sqlite_readers_and_writers` was flaky — reader threads asserted a non-empty `replay_domain()` from their first iteration, but an empty log is the correct store state before any writer commits. The Task 2 chain-anchor fix (I3) widened the empty-read window (measured 9/42 module runs failing at 7fad7ef).
- Fix (test-only, `2393048`): seed one committed domain event before spawning threads and include it in the final totals. All reader assertions stay strict; no other assertion weakened.
- Evidence: `pytest tests/test_event_store.py -q` ×20 → 0 failures; `pytest tests/ -q` ×5 → 133 passed, exit 0 every run; `ruff check tests` and `pyright tests` clean.
