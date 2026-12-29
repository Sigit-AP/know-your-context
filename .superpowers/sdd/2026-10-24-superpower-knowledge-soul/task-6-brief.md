### Task 6: Review State Machine and Reversible Improvements

**Files:**
- Create: `src/soul_knowledge/review.py`
- Create: `src/soul_knowledge/improvement.py`
- Create: `src/soul_knowledge/scheduler.py`
- Create: `src/soul_knowledge/relearn.py`
- Test: `tests/test_review.py`
- Test: `tests/test_improvement.py`
- Test: `tests/test_relearn.py`

**Interfaces:**
- Produces: review statuses and deterministic transition policy with minimum evidence, cooldown, and hysteresis.
- Produces: `KnowledgeService.review`, `propose_improvement`, `apply_improvement`, and `rollback` from the spec.
- Produces: structured diff proposals, expected-version checks, approval records, immutable revisions, due-review scans without model calls, and source-version/relearn offers attached to existing review operations.
- Produces: `RelearnEngine.offer(change) -> RelearnOffer`, `preview(mode) -> RelearnPreview`, `apply(mode, approval) -> RelearnReceipt`, and `rollback(relearn_id)` with verified atomic backup and exact pre-relearn restoration. RESET and ACCUMULATE are operator-gated; mixed-source reads are refused unless explicitly approved.

- [ ] Write failing tests for every status, insufficient evidence, oscillation prevention, proposal validation, high-impact approval, regression-gate failure, apply, retain, deprecate, merge, exact rollback, `RELEARN_PENDING` without auto mode, RESET zero evidence/level 1, ACCUMULATE anchor mapping and quarantine, supersede/contradiction retention, no stale mixing, mixed-source approval, zero evidence weight for relearn, no promotion from relearn, verified backup, and byte-exact rollback with one linked audit event.
- [ ] Run the task modules; expect FAIL.
- [ ] Implement state machine, due scheduler, explicit proposal/diff pipeline, immutable version handling, regression hooks, rollback, and hash-scoped RESET/ACCUMULATE relearn with quarantine and atomic verified backups. Do not implement autonomous semantic rewriting.
- [ ] Run `pytest tests/test_review.py tests/test_improvement.py tests/test_relearn.py -q`; expect PASS.
- [ ] Commit `feat: add controlled knowledge improvement lifecycle`.

