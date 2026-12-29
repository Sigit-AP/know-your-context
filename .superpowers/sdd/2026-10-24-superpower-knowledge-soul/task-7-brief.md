### Task 7: CLI and Persistent Local API

**Files:**
- Create: `src/soul_knowledge/cli.py`
- Create: `src/soul_knowledge/http_api.py`
- Create: `src/soul_knowledge/__main__.py`
- Test: `tests/test_cli.py`
- Test: `tests/test_http_api.py`

**Interfaces:**
- Consumes: Task 4–6 `KnowledgeService` methods only.
- Produces: `soul-knowledge` commands for all ten tool operations plus projection rebuild, backup, restore, and health.
- Produces: versioned `/v1` JSON API, Unix-socket default, optional loopback HTTP, health, and consistent error envelopes.

- [ ] Write failing contract tests proving CLI/API expose all ten knowledge operations through the same service, preserve IDs/versions/projection metadata/audit receipts/errors, produce exactly one final audit event per valid invocation, reject invalid input with a completion audit record, enforce loopback/socket boundaries, and survive service restart.
- [ ] Run both modules; expect FAIL.
- [ ] Implement thin CLI and Starlette/Uvicorn adapters with no duplicated business logic, request size limits, timeouts, structured errors, and graceful shutdown.
- [ ] Run `pytest tests/test_cli.py tests/test_http_api.py -q`; expect PASS.
- [ ] Commit `feat: expose direct cli and local api access`.

