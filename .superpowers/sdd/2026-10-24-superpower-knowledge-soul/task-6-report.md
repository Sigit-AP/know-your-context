# Task 6 Core Report — Review State Machine, Reversible Improvements, Relearn (SUB-3)

Date: 2026-10-25 · Agent: SUB-3 (kimi-k3) · Base: `a1497d4` (Task 4 committed) · **Uncommitted by rule** — coordinator owns the commit and the `service.py` wiring.

## Outcome

GREEN. Created 4 source modules + 3 test modules; no existing file edited; no git mutation.

| File | Lines | Role |
|---|---|---|
| `src/soul_knowledge/review.py` | ~410 | Pure `decide()` transition policy + store-backed `ReviewEngine` |
| `src/soul_knowledge/improvement.py` | ~560 | Proposal/diff pipeline, approval, regression gate, merge, rollback |
| `src/soul_knowledge/scheduler.py` | ~140 | Read-only due-review scan (no model calls, no writes) |
| `src/soul_knowledge/relearn.py` | ~640 | Operator-gated RESET/ACCUMULATE, verified atomic backup, byte-exact rollback |
| `tests/test_review.py` | ~500 | 27 tests |
| `tests/test_improvement.py` | ~430 | 22 tests |
| `tests/test_relearn.py` | ~500 | 26 tests |

## Fresh gate evidence (exit codes)

| Gate | Result | Exit |
|---|---|---|
| `pytest tests/test_review.py tests/test_improvement.py tests/test_relearn.py -q` | **75 passed** (1.8 s) | 0 |
| `ruff check` (the 7 files) | All checks passed | 0 |
| `pyright` (the 7 files) | 0 errors, 0 warnings | 0 |

Full suite intentionally not run (SUB-2's `scoring.py` mid-flight; its failures are not mine). No `store.py`/`domain.py` change was needed — the shared board's "SUB-3 needs" section stays empty.

## TDD evidence

- RED: `pytest` on the three test modules → exit 2, 3 collection errors (`ModuleNotFoundError: soul_knowledge.review / .improvement / .relearn`). Logged on subagent-board.
- GREEN: 74/74 after implementation; two mid-flight defect classes found and fixed by the tests: (1) `validate_proposal` shadowing the store's `VersionConflict` and breaking idempotent replay — split into `check_version` at propose vs `expected_version` at apply; (2) relearn backup originally hashed the DB *after* the journal insert — reordered so the verified backup precedes every write of the invocation.

## State-machine transition table (review.py, policy `review-policy-1.0.0`)

Priority-ordered, deterministic. Cooldown = 24 h between transitions; **safety demotions bypass cooldown**; hysteresis: promotion entry P≥0.75 / exit P<0.70, improvement entry P<0.30 / exit P≥0.35.

| Current | Condition (signal) | Target | Blockers |
|---|---|---|---|
| any | retired (superseded) | `deprecate` | none |
| any | duplicate relations present | `merge_or_deduplicate` | none |
| any | contradiction tie (frozen signed recency) | `needs_improvement` | none |
| any | latest mutation is an unreviewed rollback | `rollback` | cooldown |
| any | P < 0.30 (stay: P < 0.35) | `needs_improvement` | none (safety) |
| any | evidence 0 or U > 0.70 | `observe` | cooldown |
| maintain/observe | P ≥ 0.75, U ≤ 0.50 | `ready_to_promote` | cooldown, `relearn-pending`, `insufficient-evidence` (<2), `one-event-cannot-promote` (<2 consecutive qualifying reviews) |
| ready_to_promote | P ≥ 0.70, U ≤ 0.50 | stays | — |
| ready_to_promote | criteria lost | `maintain` | cooldown |
| else | — | `maintain` | cooldown |

Transitions persist as new immutable `node.upsert` revisions; non-transition reviews persist as zero-weight `admin` records (knowledge watermark unmoved). History is read back from the event log, making streak/cooldown replayable.

## Relearn semantics → frozen contract mapping

| Contract clause (relearn-contract.md) | Implementation | Test |
|---|---|---|
| Offer + RELEARN_PENDING, never auto mode | `RelearnEngine.offer` → `SourceRegistry.detect_change`; `apply` without matching `RelearnApproval` → `OperatorDecisionRequired`; baseline unchanged | `test_offer_sets_relearn_pending_and_never_chooses_a_mode`, `test_apply_requires_operator_decision` |
| RESET: P=M=E=0, U=1, level 1, promotion blocked, zero carried | Receipt `scores_after` = fixture rl-002 strings; all old evidence quarantined; promotion_blocked=True | `test_reset_zeroes_evidence_and_blocks_promotion` |
| ACCUMULATE: deterministic anchor mapping, quarantine unmapped | Path+SHA-256 manifest match (rl-003 shape: carried e1/e2, quarantined e3/e4); quarantine recorded in `system_state.relearn_quarantine` | `test_accumulate_maps_anchors_and_quarantines_unmapped` |
| Supersession/contradiction retention, never deletion | `source_version` rows SUPERSEDED with `superseded_by`; evidence rows untouched; CONTRADICTS relations retained both directions | `test_supersession_and_contradictions_are_retained` |
| Mixed-source refusal / approval | `assert_source_compatible` → `MIXED_SOURCE_VERSIONS` unless `mixed_source_versions=True` **and** `operator_approval=True`; compatible set = active ∪ ACCUMULATE-carried predecessor | 4 mixed-source tests incl. pending ("no stale mixing") and RESET break |
| Zero evidence weight; no promotion from relearn | Relearn record is `admin` domain event, `knowledge_affecting=False`, `knowledge_seq=None`; watermark unchanged; review promotion blocked while pending | `test_relearn_carries_zero_evidence_weight_and_no_promotion`, `test_engine_review_blocks_promotion_while_relearn_pending` |
| Verified atomic backup | WAL checkpoint → stage dir → per-artifact SHA-256 verify → manifest.json → single `os.replace` activate; in-memory store → `BackupUnavailable` | `test_apply_takes_verified_atomic_backup`, `test_memory_store_cannot_backup` |
| Byte-exact rollback, one linked audit event | Restore staged DB (hash-verified pre/post rename) + generation tree (per-file hashes); reopen; exactly one `knowledge.relearn_rollback` audit linking `relearn_id`; ROLLED_BACK marker prevents double rollback | `test_rollback_restores_exact_pre_relearn_state` (db hash, graph bytes, P/M/E, audit count+1), `test_rollback_twice_refused` |

`registry.active()` returning `None` (all CURRENT pending) is handled: `compatible_source_version_ids()` returns `frozenset()` and reads fail closed.

## Concerns

1. ~~**Relearn `domain` column / replay**~~ **RESOLVED**: the first draft inserted a nodeless record that crashed `replay_domain` (verified empirically). The relearn record is now a full `Event` dump (`ADMIN`, `knowledge_affecting=False`, placeholder `domain=P1` marked `system_record: true` — the frozen Event schema mandates node_id+domain), so rebuild-from-events (spec 7.10) survives. Regression test: `test_relearn_record_keeps_domain_replay_parseable`.
2. **Quarantine is recorded, not enforced in scoring**: `quarantined_evidence_ids()` and `compatible_source_version_ids()` are exposed; `ReviewEngine` already consumes them via the `evidence_scope` hook. Coordinator must wire the same hook into SUB-2's scoring path (evidence exclusion) — I could not touch scoring.py by rule.
3. **Crash window**: relearn apply = backup → (journal) → one mutation tx → audit. A crash between tx and audit leaves an in-progress journal; `recover_incomplete` closes it by idempotency key — consistent with Task 2 semantics.
4. **Rollback audit breaks db-byte identity afterwards**: byte-exactness is verified *before* the one linked audit event is appended (contract order). Documented in test.
5. Review-layer `min_evidence_for_promotion=2` is distinct from (and weaker than) the frozen scoring promotion gate (≥10 independence groups, U_P≤0.50) — review emits `ready_to_promote`; the scoring gate still owns actual promotion. No conflict, but the two thresholds should stay clearly separated in docs.

## Handoff: exact service wiring for the coordinator

```python
# service.py additions (coordinator only; all types already exported)
from soul_knowledge.review import ReviewEngine
from soul_knowledge.scheduler import DueReviewScheduler
from soul_knowledge.improvement import (
    apply_improvement, merge_nodes, propose, retain_improvement, rollback_improvement,
)
from soul_knowledge.relearn import RelearnEngine

# in KnowledgeService.__init__:
self._relearn_engine = RelearnEngine(store, registry, backup_root=..., generation_dir=..., scoring_contract_version="1.0.0")
self._review_engine = ReviewEngine(
    store, registry=registry,
    evidence_scope=lambda: (self._review_engine_relearn.compatible_source_version_ids(),
                            self._review_engine_relearn.quarantined_evidence_ids()),
)
self._scheduler = DueReviewScheduler(store, self._review_engine)

# knowledge.review(request): self._review_engine.review(request.node_id, actor=..., idempotency_key=...)
#   + due scan: self._scheduler.scan_due() if the request asks for due reviews
#   + attach: {"relearn_pending": registry.relearn_state(), "offer": engine.pending offer if any}
# knowledge.propose_improvement(request): propose(store, node_id=..., diff=[DiffOperation(...)...], rationale=..., ...)
# knowledge.apply_improvement(request): apply_improvement(store, proposal, approval=..., gate=default_regression_gate + scoring regression hook from Task 5)
# knowledge.rollback(request): rollback_improvement(store, node_id=..., to_version=request.to_version) for improvements;
#   self._relearn_engine.rollback(request.relearn_id) for relearn rollbacks (same tool, distinguished by request shape)
```

Regression hook composition: pass `gate=lambda before, after: (*default_regression_gate(before, after), *scoring_regression(before, after))` once Task 5's scoring lands.
