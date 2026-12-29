# Task 8 report: MCP and Hermes integration without sampling

Date: 2026-10-25 · Agent: SUB-7 (kimi-k3) · Final gate base: `3a90f51` ("feat: wire
evaluate and review lifecycle into knowledge service") · **Uncommitted by rule** —
the coordinator owns the commit.

## Files (created, uncommitted)

- `src/soul_knowledge/mcp_server.py` — the MCP adapter: one `Server` (mcp 2.3.0
  low-level), ten tools, three sanitized resources, stdio + optional loopback
  HTTP, `main()` entry (`python -m soul_knowledge.mcp_server`).
- `tests/test_mcp_server.py` — 15 in-process tests over real JSON-RPC memory
  streams (no SDK mocks).
- `tests/test_mcp_stdio_e2e.py` — 5 fresh-process tests: SDK-client discovery,
  raw-frame forbidden-method refusal, canonical payload parity, persistence
  across restart, scrubbed-child guard battery.
- `docs/integration/hermes.md` — Hermes connection instructions via
  `hermes mcp add` only (no source edits, no hand-edited config, no `env`,
  no `project_path`, sampling/elicitation optional-off).

## Final gates (fresh, after wiring commit `3a90f51`)

- `pytest tests/test_mcp_server.py tests/test_mcp_stdio_e2e.py -q` → **20 passed**
  (exit 0; one harmless SDK deprecation warning for probing `logging/setLevel`).
- `ruff check` on the three code files: **All checks passed** (exit 0).
- `pyright` on the three code files: **0 errors, 0 warnings** (exit 0).
- Fresh-client stdio discovery asserts **exactly ten tools** and capabilities
  exactly `{"tools", "resources"}` (wire level, not registry introspection).

## Contract coverage (hermes-mcp-contract.md §3.1)

| Item | Where proven |
|---|---|
| Capabilities exactly tools+resources | `test_capabilities_are_exactly_tools_and_resources` (in-proc + `verify_runtime`), `test_fresh_client_discovers_ten_tools`, raw-frame `initialize` |
| No sampling/prompts/logging/completion handlers; `-32601` | `test_no_sampling_prompts_logging_or_completion_handlers` (all four families in-proc), `test_stdio_forbidden_methods_return_method_not_found` (five methods over raw stdio frames) |
| Strict rejection: unknown props / missing keys / wrong types / string booleans / numeric strings / bool-as-int / depth∉[1,6] / budget∉[128,max] / mode enum / relation enum | `test_strict_rejection_matrix` (31 cases) — all `isError:true`, typed `INVALID_ARGUMENTS` envelope, audit id attached, no traceback text |
| No `project_path`; fixed-root containment | schemas carry no path property; every tool rejects `project_path` (`test_fixed_root_containment_rejects_project_path`); root resolved once via `security.resolve_within_root` at `build_server` |
| Sanitized, size-capped resources | `test_resources_are_sanitized_and_size_capped` (ANSI/zero-width injection probe, ≤64 KiB cap, canonical JSON re-serialization equality, content hash present); unknown/foreign/traversal URIs fail closed |
| ToolError → `isError:true` for every validation/business failure | audit test covers success + `NODE_NOT_FOUND` + `INVALID_ARGUMENTS`; store/validation failures map to typed envelopes |
| Exactly one final audit event per invocation (valid, business-failure, and adapter-rejected) | `test_exactly_one_final_audit_event_per_invocation` via `store.audit_event_count()` deltas (+1 each) |
| Canonical payload parity | `test_query_payload_parity_with_service` and e2e `test_canonical_payload_parity` (masked per-invocation fields: `audit_event_id`, recommendation `expiry`) |
| Persistence | e2e `test_persistence_across_server_restart` (write via one server process, read via a fresh one after projection self-repair) |
| Forbidden-import + outbound-socket guards in a scrubbed fresh process | e2e `test_guards_hold_inside_the_scrubbed_server_process` (injected `OPENAI_API_KEY`/`ANTHROPIC_API_KEY` scrubbed, socket probe denied, `graphify.llm` import denied, `verify_runtime(mcp_server=…)` ok) |
| No PR/`gh` surface | `test_no_pr_or_gh_surface` |
| Full Task 5/6 flow through the wire | `test_review_and_improvement_flow`: evaluate → review → propose → apply → rollback, 5 audit events |

## Design decisions

- Tool names render the spec operations with `.` → `_` (`knowledge_query`, …)
  to satisfy the MCP name constraint; Hermes registers
  `mcp__soul-knowledge__<name>`. Documented in `docs/integration/hermes.md`.
- Adapter-level validation failures are audited through `AuditLog` directly
  (one begin + one final failure event), giving CLI parity ("reject invalid
  input with a completion audit record") without touching the service.
- Evidence score fields travel as **decimal strings** (`StrictDecimal` refuses
  binary floats); `at` is parsed ISO-8601 adapter-side because the strict
  request contract rejects string datetimes.
- `main()` runs `verify_runtime(strict_env=True)` (refuses a dirty ambient
  environment) and installs the **socket guard** permanently. The import guard
  is proven at startup but *not* left installed: the pinned Graphify
  distribution lazily probes optional extras (`graspologic_native`) with
  `except ImportError` fallbacks, and `ForbiddenImportError` deliberately is
  not an `ImportError`, so a permanent guard would crash legitimate
  fallback paths (found via the persistence e2e).
- HTTP transport is optional, loopback-default, and gated by
  `security.assert_bind_allowed` (non-loopback bind requires `--api-key`).

## Concerns / follow-ups

1. `runtime_guard.ForbiddenImportError` not subclassing `ImportError` makes the
   import guard unsafe to leave installed alongside the pinned Graphify
   distribution's optional-import fallbacks (see above). Startup verification
   plus the locked environment cover the boundary; a future hardening could
   make the denial an `ImportError` subclass so `except ImportError` fallbacks
   degrade gracefully. Owned by Task 1's module — flagged, not changed.
2. The mcp 2.3.0 SDK validates params for *known* methods before dispatch, so
   a `prompts/get` with malformed params returns `-32602` instead of `-32601`;
   both are refusals with no handler behind them. The e2e asserts
   `{-32601, -32602}` and the absence of a result.
3. `knowledge_rollback`'s wire shape (`node_id` xor `relearn_id`) is enforced
   adapter-side before the service's own check; the two checks agree today.
4. `docs/integration/hermes.md` references `docs/operations.md` (Task 9/SUB-4)
   and the `soul-knowledge` CLI (Task 7/SUB-6); both were still in flight at
   report time, so the doc's canonical entry is `python -m
   soul_knowledge.mcp_server`, which needs neither.
