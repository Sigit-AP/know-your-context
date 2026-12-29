### Task 8: MCP and Hermes Integration Without Sampling

**Files:**
- Create: `src/soul_knowledge/mcp_server.py`
- Create: `docs/integration/hermes.md`
- Test: `tests/test_mcp_server.py`
- Test: `tests/test_mcp_stdio_e2e.py`

**Interfaces:**
- Consumes: the same `KnowledgeService` contracts.
- Produces: MCP tools named as the ten spec operations over stdio and optional Streamable HTTP, bound to one startup allowlisted graph root; tools+resources-only capabilities and no sampling/prompts/logging/completion registration.
- Produces: strict validation for unknown properties, missing keys, wrong types, string booleans, depth `[1,6]`, mode enum, and budget `[128,max]`; every validation/business failure uses `ToolError` with `isError:true`.
- Produces: sanitized, size-capped resources; raw Graphify reports and PR/`gh` surfaces are absent.
- Produces: Hermes connection instructions with no `env` provider keys, no `project_path`, and no sampling capability/configuration.

- [ ] Write failing MCP discovery/call tests for schemas, exactly ten tools, strict unknown/missing/type/range rejection, absence of `project_path`, fixed-root path/symlink containment, sanitized resources, exact capability equality, tools+resources only, no sampling/prompts/logging/completions/PR/gh, errors, persistence, audit and exactly-one-final-audit-per-valid-invocation parity with CLI/API, canonical payload parity, and forbidden-import/outbound-socket guards in a scrubbed fresh process.
- [ ] Run both MCP modules; expect FAIL.
- [ ] Implement the MCP adapter with a fixed allowlisted root, strict schema/range validation, sanitized resources, exact capability surface, and Hermes setup documentation using the external MCP connection only; never edit Hermes source or hand-edit its config.
- [ ] Run `pytest tests/test_mcp_server.py tests/test_mcp_stdio_e2e.py -q`; expect PASS and verify discovered tools in a fresh MCP client process.
- [ ] Commit `feat: add deterministic hermes mcp integration`.

