# Task 9 core report — operations, security, backup (SUB-4)

## Outcome

GREEN. All Task 9 core deliverables implemented minus the HTTP/CLI server
binding (owned by Task 7); the deferred Task 3 symlink finding is closed.

## TDD evidence

- RED: tests written first; `pytest tests/test_operations.py tests/test_security.py -q`
  failed at collection with `ModuleNotFoundError: soul_knowledge.security /
  .backup / .observability` (exit=2), board-logged.
- GREEN (fresh runs):
  - `.venv/bin/pytest tests/test_operations.py tests/test_security.py -q` → **48 passed** (exit 0)
  - `.venv/bin/ruff check` on the 5 files → All checks passed (exit 0)
  - `.venv/bin/pyright` on the 5 files → 0 errors, 0 warnings (exit 0)
- `git status --porcelain`: only new untracked files; zero existing files modified. No commits made (by rule).

## Files created

- `src/soul_knowledge/security.py` — `sanitize_text` (Cf/Cc stripping incl. bidi
  and zero-width, length cap, fail closed); `redact_text`/`redact_value`
  (secret shapes + email PII, credential-key wholesale redaction, non-mutating);
  `ensure_payload_size`/`ensure_text_size` (default 1 MiB);
  `resolve_within_root` (fixed-root, symlink-resolving containment — rejects
  `..`, absolute-outside, cross-tree, and symlink escapes; **closes the
  deferred Task 3 symlink finding**); bind/authZ policy:
  `assert_bind_allowed`, `is_loopback_host`, `host_allowed` (empty allowlist
  fails closed), `RequestView` + `authorize_request` (Host allowlist enforced
  even on loopback/wildcard; key mandatory beyond loopback; SHA-256
  `hmac.compare_digest`), and the `make_host_allowlist` /
  `make_request_authorizer` middleware factories.
- `src/soul_knowledge/observability.py` — `MetricsRegistry` (thread-safe
  counters/gauges, deterministic snapshot + Prometheus-style text),
  `collect_store_metrics`, `StructuredLogger` (JSON-lines, every field
  redacted, `correlation_id` joins to the invocation's final audit event),
  `check_health` (select + full hash-chain verify + migrations applied ==
  on-disk), `check_readiness` (health + no stale journals + projection
  presence/watermark when a projector is attached). Probes never raise.
- `src/soul_knowledge/backup.py` — `backup_store` (SQLite online backup API →
  temp file → quick_check + event-count + chain-head verification →
  `os.replace` + fsync), `inspect_backup` (read-only), `restore_store`
  (atomic, refuses overwrite without flag); `ProjectionState` /
  `ProjectionDiagnosis` / `diagnose_projection` (CURRENT/STALE/TORN/CORRUPT/
  MISSING) and `recover_projection` driving `GraphProjector.repair_if_stale`,
  composing with `AuditLog.recover_incomplete(projection_repair=...)`, and
  asserting CURRENT afterwards.
- `tests/test_security.py` (23 tests) — sanitization, redaction on a real
  store write surface and read surfaces (`current_node`, `replay_domain`),
  size guards, path/symlink/cross-tree containment, bind policy, host
  allowlist, request authorization, middleware factories.
- `tests/test_operations.py` (25 tests) — metrics determinism/rendering, store
  metrics gauges, redacted correlated logs tied to a real commit's audit
  receipt, health (ok / tampered chain anchor / unapplied migration),
  readiness (projection absent→present, stale journals), backup/restore
  row-for-row + `verify_chain` equivalence, in-memory backup, restore
  overwrite refusal, concurrent read/write over two `EventStore` connections
  (append-only counts never regress), and stale/torn/corrupt projection
  recovery incl. the audit-log recovery hook.
- `docs/operations.md` — security posture, observability, health/readiness,
  backup/restore runbook, projection recovery, container notes.
- `deploy/Dockerfile` — two-stage `python:3.14-slim`, locked build-time
  install, non-root `soul` user, `/data` volume, no runtime network.

## What remains for the Task 7 wiring pass

1. HTTP server (Starlette/uvicorn per pyproject): call `assert_bind_allowed`
   at startup; build `RequestView` per request and run the
   `make_request_authorizer` factory as middleware; enforce
   `ensure_payload_size` on request bodies; sanitize + redact response
   payloads via `sanitize_text`/`redact_value`.
2. Unix-socket default + loopback-only optional HTTP + TLS/reverse-proxy
   documentation are policy-only here; the socket server itself is Task 7.
3. `deploy/Dockerfile` entrypoint is the `soul-knowledge` console script →
   `soul_knowledge.cli:main`, which does not exist until Task 7's `cli.py`
   (documented in the Dockerfile comment and docs/operations.md).
4. No migration file was needed (0003 not added): all Task 9 state is
   in-process or derivable from existing tables.

## Concerns

- `diagnose_projection` reads the projector's `_output_root` (private) to
  distinguish MISSING from a dangling CURRENT; if Task 7/8 touch
  `GraphProjector`, exposing a public `output_root` property would remove
  that. Low risk — same codebase, covered by tests.
- Unbracketed IPv6-with-port (`::1:8080`) is treated as a bare IPv6 literal
  (it *is* a valid address); v6 bind strings must use `[::1]:8080` form. This
  is pinned by tests and documented behavior.
- `redact_value` wholesale-redacts mapping keys matching a credential regex —
  intentional fail-safe, but callers should not persist redacted copies over
  fields that legitimately carry words like "token" (e.g. a token *count*).
  Currently only applied to operator payloads and log lines.
- Full-suite run deliberately skipped (Task 4 mid-flight per instructions);
  my two modules are green in isolation.
