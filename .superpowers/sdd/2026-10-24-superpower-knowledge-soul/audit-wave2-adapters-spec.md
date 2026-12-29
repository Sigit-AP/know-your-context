# SUB-16 — Spec-compliance audit: Task 7+8 adapters and lifecycle e2e @ e1835b8

Scope: committed code only at HEAD `e1835b8`, audited in a pristine git worktree at `/tmp/sub16-head` (working-tree WIP of other agents excluded — note: the uncommitted WIP currently breaks `mcp_server.py` with Py2-style `except TypeError, ValueError` syntax; HEAD itself is clean). Probes: `/tmp/sub16_probe.py` (service-surface lifecycle + relearn), `/tmp/sub16_cli_probe.py` (CLI exit codes/envelopes/journaling).

Gates (fresh, HEAD worktree):
- `pytest tests/test_cli.py tests/test_http_api.py tests/test_mcp_server.py tests/test_mcp_stdio_e2e.py -q` → **54 passed**
- Matrix Task-8 named contract tests → **4/4 passed**
- Lifecycle probe → **35/52 checks pass; all 17 FAILs are the §7.7/§7.9 gaps below** (probe expectations otherwise corrected and verified)

---

## Task 7 (CLI + /v1 API) — COMPLIANT

- Ten operations exposed via both surfaces with identical semantics: CLI subcommands delegate to the shared `dispatch_text` (`cli.py:63-73,131`; `http_api.py:91-103,288-303`); `/v1/knowledge/{operation}` routes (`http_api.py:543-547`). Ops commands (rebuild/backup/restore/health) present.
- IDs/versions/projection metadata/audit receipts preserved end-to-end: `WriteReceipt` carries `domain_event_id`, `event_seq`, `node_version`, `knowledge_seq`, `audit_event_id`, `audit_event_seq`, `projection_version`, `source_knowledge_high_watermark` (`events.py:62-75`) — probed live.
- Consistent error envelopes via shared `error_envelope` (`http_api.py:425-451`); CLI exit codes probed: 0 success, 1 service-rejected typed envelope (`NODE_NOT_FOUND`), 2 adapter-rejected (`VALIDATION_ERROR`), parser rejection for unknown operations.
- Exactly one final audit per valid invocation, including adapter-rejected input (`http_api.py:306-323`); probed: 3 failing CLI invocations → exactly 3 failure audit rows, one each.
- Service-restart survival probed: close/reopen + `recover_incomplete` → node version/content intact, reads not stale (`build_stack` recovery, `http_api.py:145-159`).
- No duplicated business logic: CLI is a thin shell over `http_api.dispatch_text`; adapters only validate and serialize.

## Task 8 (MCP + Hermes) — GAPS (1 minor)

- Exactly ten tools named as the spec operations (`mcp_server.py:91-103`); strict validation of unknown/missing/wrong-type/string-boolean/depth [1,6]/mode/budget [128,max] (`mcp_server.py:135-377`, tests pass); every failure class → `ToolError`/`isError:true` envelope (`mcp_server.py:473-509`); sanitized, 64 KiB-capped resources, no raw Graphify reports, no PR/`gh` surfaces (`mcp_server.py:656-734`); capabilities exactly tools+resources with fail-closed guard (`mcp_server.py:779-790`); stdio e2e green.
- Matrix rows owned/co-owned by Task 8 (A6, 22, 36, 40) all have named passing contract tests (`docs/research/graphify-feature-matrix.md:43,112-118`; verified 4/4 MCP parity tests pass at HEAD).
- **GAP T8-1 (minor)** — `docs/integration/hermes.md:74-75` ships `sampling: {enabled: false}` and `elicitation: {enabled: false}` lines in the reference server entry, while `task-8-brief.md:14` requires the Hermes instructions to carry **no sampling capability/configuration**. Marked optional/belt-and-suspenders, but the literal brief says no sampling config in the instructions. Remove the two lines (and the "Do not pass `--env`" prose already covers the env-key ban, which is otherwise compliant: no env provider keys, no `project_path`).

## Lifecycle e2e (wiring 3a90f51 + fixes) — GAPS (audit completeness)

Walked `n-lc` through the service surface: log_event v1 → record_outcome → evaluate (audit id + projection metadata, domain event bumps v2) → review (persisted transition, v3) → propose_improvement (base pinned to v3, zero knowledge weight) → apply_improvement (v3→v4 exactly one bump) → rollback to v3 (v5, append-only). Byte-exact restore verified two ways: `content_fingerprint` equality and full canonical JSON equality minus volatile fields. Service-restart survival verified. Relearn: offer → `RELEARN_PENDING`, operator-gated (no auto mode) → approved RESET → `evaluate` returns the zero vector **P=M=E=0, U=1, level 1, promotable=false** → relearn rollback restores the byte-exact pre-relearn DB (`verified=true`, restored sha256 == backup manifest sha256).

- **GAP L1 (spec §7.7)** — every mutation-path final audit has `correlation_id: null` and `projection_outcome: null`: `store.py:825` (commit success outcome), `improvement.py:443-447` (`_Audited.run`, also hardcodes `duration_ms=0`), `relearn.py:505-509`. Only read-path audits via `service._finish_success` carry a correlation id (`service.py:249-259`). §7.7 requires outcome/result references, error, projection outcome, duration, and correlation ID in every final audit event. Probed null on all seven lifecycle operations + relearn apply.
- **GAP L2 (spec §7.7 chain link)** — `apply_improvement`'s final audit has `linked_domain_event_id: null` even though it appends a `NODE_UPSERT` domain event (`improvement.py:443-449`); sibling mutations (`log_event`, `record_outcome`, `review`, `propose_improvement`, `rollback`) all link theirs via `store.py:825`. The lifecycle audit chain breaks at the apply step.
- **GAP L3 (spec §7.9)** — lifecycle mutation responses lack fields §7.9 requires of every mutation response: `ProposalResponse`/`ImprovementResponse`/`RollbackResponse` (`contracts.py:621-700`) carry no `domain_event_id`, no final-audit `event_seq`, no `node_version`/`knowledge_seq` (WriteReceipt ops have all of them). Adapters inherit the gap since they serialize these models verbatim.

## Ten-operation surface — COMPLIANT

Exactly ten, no more, no fewer, on all three surfaces; names match spec §8 (`query, get_node, get_subtree, log_event, record_outcome, evaluate, review, propose_improvement, apply_improvement, rollback`); MCP renders `.`→`_` for the MCP name regex and documents the mapping (`mcp_server.py:88-103`, `docs/integration/hermes.md:51-57`).

---

## Overall readiness

Task 7 adapters and the ten-operation surface are spec-compliant. Task 8 is compliant except T8-1 (one-line doc fix). The lifecycle walk is functionally correct end-to-end (version bumps, byte-exact rollbacks, restart survival, RESET zero vector), but the final-audit completeness gaps L1–L3 violate spec §7.7/§7.9 and should close before release. Independent of this report, SUB-15's three launch-blocking security findings (loopback CSRF + arbitrary-path backup/restore, world-writable Unix socket, unenforced MCP `--api-key`) remain open and also gate release.
