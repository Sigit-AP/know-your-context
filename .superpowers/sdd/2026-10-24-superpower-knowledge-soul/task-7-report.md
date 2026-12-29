# Task 7 Core Report — CLI and Persistent Local API (SUB-6)

Date: 2026-10-25 · Agent: SUB-6 (kimi-k3) · **Uncommitted by rule** — coordinator owns `feat: expose direct cli and local api access`.

## Outcome

GREEN. Both adapters pass all gates against the working-tree wiring of the
ten-operation `KnowledgeService`. Caveat: Agent-2's wiring **commit**
(`feat: wire evaluate and review lifecycle into knowledge service`) had not
landed after 15×120 s of polling (HEAD stayed `3e60a2b`); the wired service is
present, consistent and green in the working tree (Agent-2's
`test_service_lifecycle.py` + `test_service.py`: 43 passed), and every gate
below ran against it. A final re-run after the commit lands is advised.

## Fresh gate evidence (exit codes)

| Gate | Result | Exit |
|---|---|---|
| `pytest tests/test_cli.py tests/test_http_api.py -q` | **34 passed** (4.2 s) | 0 |
| `ruff check` (the 5 files) | All checks passed | 0 |
| `pyright` (the 5 files) | 0 errors, 0 warnings | 0 |
| `python -m soul_knowledge --help` (entry-point smoke) | usage printed | 0 |

## Files created (mine only; no existing file touched, no git mutation)

- `src/soul_knowledge/http_api.py` — shared operation dispatch (the single code path for both surfaces) + Starlette/ASGI app + `serve`.
- `src/soul_knowledge/cli.py` — argparse CLI (`soul-knowledge` / `python -m soul_knowledge`) over the shared dispatch.
- `src/soul_knowledge/__main__.py` — module entry point.
- `tests/test_cli.py` — 13 CLI contract tests.
- `tests/test_http_api.py` — 17 HTTP contract tests (dependency-free in-process ASGI client; httpx is not installed).

## Design

- **Thin adapters, zero business logic**: both surfaces call `dispatch_text(stack, operation, text)` → per-op payload schema (pydantic, `extra="forbid"`; reuses frozen `QueryRequest`/`EvaluateRequest`/`Node`/`Evidence` where they exist) → one `KnowledgeService` call. Ops commands map to `projector.rebuild`, `backup_store`/`restore_store`, `check_readiness`.
- **Ten knowledge operations**: `query, get_node, get_subtree, log_event, record_outcome, evaluate, review, propose_improvement, apply_improvement, rollback` — CLI as hyphenated commands (`get-node`, …), HTTP as `POST /v1/knowledge/<operation>`. Ops: `rebuild`, `backup`, `restore`, `health` (CLI commands; HTTP `POST /v1/ops/<op>` + `GET /v1/health`).
- **Audit discipline**: the service journals every invocation it receives; the adapters never journal on the service path (no double-journaling — verified by `test_service_rejection_is_not_double_journaled`). Input rejected by the adapter (malformed JSON, unknown fields, wrong shapes) never reaches the service, so the adapter journals exactly one completion audit (`status=failure`, `VALIDATION_ERROR`) via `AuditLog.begin/complete`, and the envelope carries its `audit_event_id`. Tested: exactly one final audit event per valid invocation (`SELECT COUNT(*) FROM event_log WHERE kind='audit'` delta == +1, single event per `audit_event_id`).
- **Boundaries** (from SUB-4's `security.py` — importable, used directly, no duplication): `authorize_request` per request (Host allowlist enforced always; loopback/unix-socket peers need no key; beyond-loopback requires `X-Api-Key`), `assert_bind_allowed` before any bind, `redact_text` on every error message. Default allowlist `localhost,127.0.0.1,::1`; unix-socket peers (no client address) are local.
- **Request size limits**: `Content-Length` checked pre-read (413 without reading), actual body re-checked post-read; cap defaults to `security.DEFAULT_MAX_PAYLOAD_BYTES` (1 MiB), overridable per app/serve.
- **Error envelopes**: `{"error": {code, message, retryable, audit_event_id}}` on every failure surface; HTTP status mapped from typed codes (`NODE_NOT_FOUND`→404, `STALE_PROJECTION`→503, `NOT_IMPLEMENTED`→501, `VALIDATION_ERROR`→400, `PAYLOAD_TOO_LARGE`→413, unknown→500 `INTERNAL`). CLI exit codes: 0 success (health also requires `ok`), 1 typed service error, 2 adapter validation error.
- **Recovery/restart**: `build_stack` runs `AuditLog.recover_incomplete` (with projection repair) before traffic; CLI is a fresh stack per invocation, so restart survival is inherent (tested: sequential invocations + store reopen after close; restored-backup store serves reads).
- **Serve**: Unix socket default (`soul-knowledge.sock`), opt-in `--http HOST:PORT` loopback, wildcard bind refused without `--api-key` (`BIND_POLICY` envelope, exit 1, before uvicorn starts). Uvicorn owns SIGINT/SIGTERM graceful shutdown; `timeout_keep_alive=5`. Live unix-socket test drives real HTTP through `socket.AF_UNIX` and verifies clean shutdown.

## TDD evidence

- RED: `pytest tests/test_cli.py tests/test_http_api.py -q` → 2 collection errors (`ModuleNotFoundError: soul_knowledge.cli/http_api`), exit 2 (board RED 11:52 UTC).
- Mid-flight: one suite run caught Agent-2's in-progress edit (`NameError: OperationNotImplemented` in `service.py`); re-ran after the tree settled — not a defect in my files.
- Two real defects found and fixed by the tests: (1) the wired lifecycle ops take contracts request *models* (`ReviewRequest`, `ProposeImprovementRequest`, `ApplyImprovementRequest`, `RollbackRequest`), not kwargs — the adapter now parses payloads directly into those frozen strict models, so my four draft payload schemas were deleted rather than duplicated; (2) strict pydantic models reject JSON arrays for tuple fields in python mode — payload parsing validates raw JSON text via `model_validate_json`, with decoded-dict fallback.
- GREEN gates: see the evidence table above.

## Concerns

1. **Wiring commit pending**: gates ran against Agent-2's complete-but-uncommitted wiring; if the landed commit differs, re-run the three gates. The adapter binds to the contracts request models (`ReviewRequest`/`ProposeImprovementRequest`/`ApplyImprovementRequest`/`RollbackRequest`), so any signature drift will surface as loud test failures, never silent mismatch.
2. **Timeouts**: per-request cancellation can't kill a threadpool sqlite call; timeouts are enforced at the uvicorn layer (`timeout_keep_alive`) — documented, not a dispatch timeout.
3. **`serve` untested as a blocking call**: bind-policy refusal is tested through `main(["serve", ...])`; the live server test uses `create_app` + uvicorn directly.
4. **Relearn rollback path** (`rollback` with `relearn_id`) is plumbed through to `RollbackRequest` but not exercised here (needs a relearn fixture).
