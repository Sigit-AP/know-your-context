### Task 9: Operations, Security, Backup, and Recovery

**Files:**
- Create: `src/soul_knowledge/observability.py`
- Create: `src/soul_knowledge/backup.py`
- Create: `src/soul_knowledge/security.py`
- Create: `deploy/Dockerfile`
- Create: `docs/operations.md`
- Test: `tests/test_operations.py`
- Test: `tests/test_security.py`

**Interfaces:**
- Produces: structured metrics/logs, health/readiness, secret redaction on every surface, fixed-root/symlink-safe path resolution, bounded resource sizes, backup/restore, stale projection repair, and optional container packaging.
- Produces: Unix-socket default, loopback-only optional HTTP, API key required beyond loopback, Host allowlisting even on wildcard binds, TLS/reverse-proxy requirement, and no outbound/provider requirement.

- [ ] Write failing tests for secret/PII redaction on write and every read surface, control/bidi/zero-width sanitization, path traversal and symlink escape, cross-tree root rejection, oversized payload/resource, unauthorized or non-loopback bind without key, host allowlist, audit correlation, backup/restore equivalence, migration, concurrent read/write, and corrupt/stale/torn projection recovery.
- [ ] Run both modules; expect FAIL.
- [ ] Implement operational controls, least-privilege defaults, atomic backups, health metrics, deterministic source watch/incremental rebuild, query-audit export, and container packaging without changing the three access-path contracts. Implement every matrix feature assigned to this task and pass its named contract test.
- [ ] Run `pytest tests/test_operations.py tests/test_security.py -q`; expect PASS.
- [ ] Commit `feat: add secure recoverable operations`.

