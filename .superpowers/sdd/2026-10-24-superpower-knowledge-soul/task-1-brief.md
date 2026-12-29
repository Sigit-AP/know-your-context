### Task 1: Reference Matrix and Architecture Contracts

**Files:**
- Create: `docs/research/graphify-feature-matrix.md`
- Create: `docs/research/hermes-mcp-contract.md`
- Create: `docs/adr/0001-standalone-deterministic-monolith.md`
- Create: `docs/adr/0002-sqlite-events-graphify-read-model.md`
- Create: `pyproject.toml`
- Create: `uv.lock`
- Create: `src/soul_knowledge/runtime_guard.py`
- Test: `tests/test_dependency_policy.py`
- Test: `tests/test_no_ai_runtime.py`

**Interfaces:**
- Consumes: the four cited artifacts in `docs/research/`, inspected Graphify commit `92741d162b2094ffc2fed58cfbd8ee823e9da62c`, and Hermes commit `a480a27e76dcad8da7665408e54c6ec270c10f14`.
- Produces: approved 40-feature inventory, applicable-feature denominator of 40, mandatory adapter list, dependency policy, and exact project packaging used by all tasks.

- [ ] Write failing dependency-policy and runtime-guard tests asserting Python 3.14, the pinned locked transitive environment, absent provider/vector/model packages and credentials, forbidden provider imports/entry points, scrubbed process environments, denied outbound sockets, and absent MCP sampling handlers/capabilities.
- [ ] Run `pytest tests/test_dependency_policy.py tests/test_no_ai_runtime.py -q`; expect FAIL because packaging and guards do not exist.
- [ ] Create packaging, lock the transitive environment, and implement the fail-closed runtime guards before any feature adapter is enabled.
- [ ] Create `docs/research/graphify-feature-matrix.md` from the 40-feature inventory: 37 fully covered after mandatory adapters, 3 partial with residual owners, explicit exclusions (code AST beyond markdown, model semantic extraction, DB sinks, PR/gh, hooks/install, code-navigation exports), and per-row contract-test ownership.
- [ ] Record that research depth is 100% on the eight-area rubric and that adoption coverage may not be claimed above the verified contract-test total. Assign every applicable row to Tasks 3, 4, 8, or 9.
- [ ] Record the no-model boundary, Python selection, alternatives rejected, rollback, and Hermes MCP no-sampling contract in the ADRs.
- [ ] Run `pytest tests/test_dependency_policy.py tests/test_no_ai_runtime.py -q`; expect PASS. Do not claim implemented Graphify coverage in this task.
- [ ] Commit `docs: lock reference coverage and deterministic architecture`.

