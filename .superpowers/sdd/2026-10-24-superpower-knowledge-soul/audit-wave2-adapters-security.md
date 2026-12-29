# SUB-15 — Adversarial security audit: Task 7+8 access-path adapters

Scope: committed code only at HEAD `e1835b8` (Task 7 `d1b3e6f`: `cli.py`, `http_api.py`, `__main__.py`; Task 8 `ed53aba`: `mcp_server.py`; plus `security.py`, `runtime_guard.py` as wired). Audited from a pristine `git archive` tree at `/tmp/sub15_tree`; live probes in `/tmp/sub15_audit/` (no repo files touched). Uncommitted working-tree edits by other agents were deliberately excluded.

Gates (fresh, pristine tree):
- `pytest tests/test_cli.py tests/test_http_api.py tests/test_mcp_server.py tests/test_mcp_stdio_e2e.py -q` → **54 passed** (19.3s)
- `ruff check` on the four adapter files → **All checks passed**
- `pyright` on the four adapter files → **0 errors, 0 warnings**

---

## Findings

### F1 — LAUNCH-BLOCKING — Unauthenticated CSRF drive-by against the loopback HTTP API, including arbitrary-path file write
`src/soul_knowledge/http_api.py:301-320` (`authorize_request` returns early for loopback), `:545-549` (routes), `:556-570` (no Content-Type check).
Any local process — including a web page in the operator's browser — can POST to `http://127.0.0.1:<port>/v1/ops/*`. Loopback requests need no API key even when one is configured, and the body is parsed as JSON regardless of Content-Type, so a cross-origin HTML form (`enctype=text/plain`) reaches the handlers. `ops/backup` and `ops/restore` accept **arbitrary caller-supplied paths with no containment** (`_BackupPayload.dest_path`, `_RestorePayload.{backup_path,dest_path}`, `http_api.py:191-198`).
Evidence (`probe_http2.py`, exit 0):
```
POST /v1/ops/backup text/plain -> 200; file written: True
```
i.e. a malicious page wrote a copy of the live store to an attacker-chosen path; `restore` with `overwrite=true` is an arbitrary file overwrite as the service user. DNS-rebinding variant is mitigated by the Host allowlist (foreign Host → 403, verified), but direct `Host: 127.0.0.1` browser POSTs are not.
Suggested fix: require the API key (or a random per-instance bearer token) on loopback too, and/or reject non-`application/json` Content-Types; confine backup/restore paths to a configured root.

### F2 — LAUNCH-BLOCKING — Unix socket created world-writable (mode 0666)
`src/soul_knowledge/http_api.py:598-599` (`uvicorn.Config(app, uds=...)`; no mode/umask handling, no post-bind `chmod`).
The default-socket deployment is the *recommended* path (`cli.py:96-97`). The socket inherits the ambient umask; uvicorn creates it 0666 & ~umask. Any local user can connect and invoke all 14 operations unauthenticated — including `restore` with arbitrary `dest_path` (file overwrite) and full knowledge reads.
Evidence (`probe_http2.py`, exit 0):
```
socket mode: 0o666 (ambient umask 0o22); group/world accessible: True
anonymous local connect -> b'HTTP/1.1 200 OK'
```
Suggested fix: `os.chmod(socket_path, 0o600)` immediately after bind (or set a restrictive umask around `Server.run`), and document socket-directory permissions.

### F3 — LAUNCH-BLOCKING — MCP `--transport http --api-key` never authenticates requests
`src/soul_knowledge/mcp_server.py:853-861`.
`assert_bind_allowed(f"{host}:{port}", api_key=args.api_key)` gates only the *bind decision*; `uvicorn.run(server.streamable_http_app(), ...)` installs **no auth middleware and no Host allowlist** — the API key is never checked per request. A non-loopback bind started with `--api-key` serves every remote caller without it.
Evidence (`probe_fresh.py`, exit 0): static check of the http branch — `per-request auth middleware present in http branch: False`; no `x-api-key`/`authorize` wiring anywhere in the branch (confirmed by reading the committed source).
Suggested fix: wrap `streamable_http_app()` in the same `_BoundaryMiddleware`/`authorize_request` used by the Task 7 API, or drop the HTTP transport until it is wired.

### F4 — FAST-FOLLOW — Body size cap enforced only after full in-memory buffering; chunked bodies bypass the early check; no request-body timeout (slow-loris)
`src/soul_knowledge/http_api.py:504-516` (middleware trusts declared `Content-Length` only), `:556-558` (`await request.body()` buffers everything, *then* `len(body) > max_body_bytes`).
Evidence:
- `probe_http2.py`: 3 MiB chunked body with **no Content-Length** — `server consumed full body before 413: True` (message is the handler's `"request body exceeds the size cap"`, proving the middleware check was skipped).
- `probe_slowloris.py`: body dribbled at 1 chunk/sec — `connection closed by server during body dribble: False (held 8.0s with keep-alive timeout 5s)`. `timeout_keep_alive` does not cover body reads; nothing else does. (Server is async and kept answering health with 20 stalled sockets, so impact is memory/fd pressure, not instant outage.)
Suggested fix: stream the body in the middleware and cut the connection at cap+1; add a body-read timeout.

### F5 — FAST-FOLLOW — INTERNAL/StoreError envelopes carry raw exception text (absolute paths, OS errors)
`src/soul_knowledge/http_api.py:443-445` (`else: code="INTERNAL"`, `message = redact_text(str(error))`). `redact_text` strips secrets/PII but not filesystem paths or internal detail.
Evidence (`probe_http.py`, exit 0):
```
backup to /proc -> 500 "[Errno 2] No such file or directory: '/proc/1/no-dir'"
```
Any unexpected server-side error (SQLite, projection, OSError) is reflected verbatim, leaking server-side paths and internals. Suggested fix: fixed `"internal error"` message for the INTERNAL branch (log the detail server-side); the MCP adapter already does this (`mcp_server.py:499-500`).

### F6 — FAST-FOLLOW — Secrets and payloads exposed via process argv
`src/soul_knowledge/cli.py:79` (`--api-key` argparse option), `:68-73` (JSON payload as a positional argv element).
`soul-knowledge serve --api-key hunter2 ...` and `soul-knowledge log-event '{"payload": ...}'` are visible to every local user via `ps`/procfs. No `--api-key-env`/stdin alternative exists (payload *can* use `-`/stdin; the API key cannot). Error paths do not echo argv (verified by code read; `_print_error` only prints the redacted envelope).
Suggested fix: support `--api-key-env NAME`/prompt; document the exposure.

### F7 — TRACK — Secret-shaped content is a read-poisoning vector; error leaks an 8-char secret prefix
Write path accepts a node whose summary contains a secret-shaped string; the read-model validator then fails the **entire** projection rebuild, so *all* reads (`get_node`, `query`, …) raise `ProjectionValidationError` until the node is removed — one `log_event` call becomes a full read outage. The validator message also embeds the first 8 characters of the matched secret (`AKIAIOSF…`).
Evidence (`probe_http2.py`, exit 0):
```
log_event ok: 1
get_node BLOCKED by publish gate: ProjectionValidationError: 'generation failed the read-model validator: artifact graph.json contains a secret-shaped string AKIAIOSF…; ...'
```
(The gate itself is a good control — secrets never reach read surfaces — but the blast radius and the prefix leak should be tracked.)

### F8 — TRACK — Pydantic validation messages echo attacker input values
`http_api.py:346-350` (`str(ValidationError)` into the envelope). Evidence: `bad types -> 400 '... Input should be a valid string [type=string_type, input_value=1, ...]'`. Reflected only to the caller who sent it, but values can be large/sensitive; the MCP adapter's `_validation_summary` deliberately strips values — HTTP should match.

### F9 — TRACK — Boundary rejections and disconnects leave no audit trail; `ClientDisconnect` crashes the handler with a traceback log
`_BoundaryMiddleware` (host/auth/413) rejects before any journaling — acceptable per spec 7.7 (not invocations), but security-relevant denials (401/403) are invisible to the audit log. Separately, a client disconnecting mid-body raises `starlette.requests.ClientDisconnect` uncaught out of `_handle` (`http_api.py:557`), producing a full uvicorn traceback per dropped connection (observed in `probe_slowloris.py` output) — log-noise/DoS-adjacent.

### Notes (checked, not vulnerabilities)
- Duplicate `Host` headers: middleware keeps the **last** occurrence; both orders enforce consistently (evil-last → 403). No bypass. (`probe_http.py` P1b.)
- `X-Forwarded-For` spoofing gains nothing: uvicorn's proxy-headers middleware only trusts loopback peers, and spoofing can only make a loopback client look *remote* (fail closed).
- `serve()` IPv6: `[::1]:8080` splits to host `[::1]` which uvicorn rejects — a config-time crash, not a security issue (fail closed).

---

## Clean areas (attacked, held)

- **Host allowlist** (`security.py:273-284` + middleware): 22 bypass vectors — trailing dot, case, port suffixes, `@` userinfo, decimal/hex/octal IPv4 (`2130706433`, `0x7f000001`, `0177.0.0.1`, `127.1`), v4-mapped v6, embedded tab/NUL/space, empty — all fail closed (403); legitimate loopback forms pass. (`probe_http.py` P1a.)
- **Loopback policy**: remote clients without a key → 401; `::ffff:127.0.0.1` correctly treated as loopback (it is loopback traffic); unix-socket peers treated as local. Constant-time key compare via `hmac.compare_digest` on SHA-256 digests (`security.py:316-319`).
- **MCP schema validation**: 30 adversarial cases all rejected with `INVALID_ARGUMENTS` — string booleans, numeric strings, bool-as-int, floats, depth `0/-1/7`, token_budget `0/127/8193/2**40/-1`, unknown/unicode-lookalike keys, wrong-case enum, invalid relation enum, null/empty/oversized strings, non-object arguments, nested unknown props in `diff`/`approval`/`node`, bad diff ops, bad approval decision, missing rollback id, `expected_version` 0/-1. (`probe_mcp.py` P3b/P3c.)
- **Resource containment**: fixed 3-URI set; `..` traversal, `file://`, case variants, trailing slash/query all rejected with `MCPError`; no path ever reaches the filesystem from a URI. (`probe_mcp.py` P3d.)
- **Audit parity**: exactly +1 final audit event for each of: adapter-rejected call, unknown tool, service-typed-failure (`store.audit_event_count` deltas 1/1/1). No double-journaling. (`probe_mcp.py` P3e.)
- **Capability surface**: exactly 10 tools (`EXPECTED_TOOLS`, verified); handler registry = `{ping, server/discover, resources/list, resources/read, tools/list, tools/call}` — no sampling/prompts/logging/completions/elicitation; advertised capabilities exactly `['resources','tools']`; `assert_no_sampling_handler` passes. (`probe_mcp.py` P3f, `probe_fresh.py` P4a.)
- **Fresh-process guards** (scrubbed env, `PYTHONPATH` at pristine tree): `verify_runtime(strict_env=True)` passes clean and refuses with `ProviderCredentialError` when `OPENAI_API_KEY` is injected; socket guard denies outbound connects (`OutboundSocketDenied`); import guard blocks `openai`, `anthropic`, `graphify.llm`, `transformers` with `ForbiddenImportError`. (`probe_fresh.py` P4a–d.)
- **Read-surface secrets**: publish gate blocks secret-bearing artifacts from ever reaching query/get_node/resource outputs (see F7 for the availability side effect).
- **CLI**: no shell invocation anywhere (pure argparse → `dispatch_text`); error envelopes redacted via `redact_text`; exit codes 0/1/2 consistent; `__main__.py` trivial.
- **Error sanitization on MCP**: `_error_text` sanitizes message (control/bidi stripping, 512-char cap) and the blanket `except Exception` returns a fixed string — no raw exception leakage (`mcp_server.py:499-500`).

## Overall verdict

**NOT launch-ready as-is.** Three launch-blocking findings, all in deployment surfaces rather than the validation core: unauthenticated loopback HTTP with arbitrary-path ops (F1), world-writable unix socket (F2), and the MCP HTTP transport's dead `--api-key` (F3). The adversarial core — Host allowlist, MCP schema validation, audit parity, capability exactness, runtime guards — withstood every probe; the fixes for F1–F3 are small and localized (authz on loopback + content-type check, `chmod 0600` on the socket, boundary middleware on the MCP http app).
