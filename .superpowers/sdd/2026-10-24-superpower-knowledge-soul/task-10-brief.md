### Task 10: End-to-End Benchmark, Audit, and Release Candidate

**Files:**
- Create: `bench/run.py`
- Create: `bench/cases.json`
- Create: `docs/verification.md`
- Create: `docs/audit-release.md`
- Create: `README.md`
- Test: `tests/test_acceptance_e2e.py`
- Modify: `tests/test_no_ai_runtime.py`

**Interfaces:**
- Consumes: all prior interfaces and the spec acceptance criteria.
- Produces: reproducible benchmark/verification evidence and release candidate, not an unverified completion claim.

- [ ] Write failing acceptance tests for all seven domains, exactly ten audited tools, three access paths, exactly one final audit per valid invocation including recovered failures, idempotent retry linkage, deterministic scoring, rollback, locked no-provider environment, scrubbed runtime, forbidden imports/entry points, denied outbound sockets, absent sampling handlers/capabilities, strict MCP root/schema/range/capability contract, conditional access, recommendation shape, RESET/ACCUMULATE/rollback, no stale mixing, and no Hermes source modification.
- [ ] Extend the benchmark suite with a frozen SOUL corpus, frozen questions, N repeats, p50/p95 latency, token-estimator parity, quality rubric, paired raw-SOUL vs system comparison, and a machine-readable result ledger. Keep the quality gate: token savings never excuse quality regression.
- [ ] Calculate Graphify coverage only from matrix rows whose owning contract tests pass and require at least 90% of the applicable 40-feature inventory; report the three partial residuals explicitly.
- [ ] Run the complete suite with `pytest -q`, type checking, lint, dependency audit, and `python bench/run.py`; record actual outputs and exit codes.
- [ ] Implement only the missing acceptance fixtures, benchmark harness, and user/operations documentation; keep product fixes in the owning task with a regression probe.
- [ ] Run an independent build-audit-review pass. Classify findings as launch-blocking, fast-follow, or track.
- [ ] For every launch blocker, write `docs/recovery/<finding-id>.md` with evidence, root cause, affected global criterion, smallest fix, regression probe, and rollback; rebuild and rerun the full gate without replacing the global plan. Require a fresh independent reviewer to verify both the regression probe and finding closure before marking it closed.
- [ ] Stop and report if three recovery iterations show no verified improvement or a fix violates a global constraint.
- [ ] Release only when the full gate passes and no launch blocker remains; report fast-follow/track items and all unmeasured claims explicitly.
- [ ] Commit `docs: publish verified release evidence` only after the final fresh verification run.
