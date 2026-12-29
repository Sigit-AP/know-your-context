# Task 1 report — Reference Matrix and Architecture Contracts

Plan: `docs/superpowers/plans/2026-10-24-superpower-knowledge-soul.md:47-71`
Brief: `.superpowers/sdd/2026-10-24-superpower-knowledge-soul/task-1-brief.md`
Baseline commit: `70004f4` · Branch: `feature/superpower-knowledge-soul`

## 1. Outcome

Task 1 is complete. Packaging, the pinned transitive lock, the fail-closed runtime guards, the
40-row feature matrix, the Hermes MCP contract and the two ADRs exist and the Task 1 gate passes.

**Coverage claim discipline:** this task implements **no** Graphify capability. Verified adopted
coverage is `0/40`. The matrix records a ceiling of `37/40 = 92.5%` and states that no coverage may
be claimed above the verified contract-test total (matrix §1 rules 1–2).

## 2. Files created

| File | Content |
|---|---|
| `pyproject.toml` | Python `>=3.14,<3.15`; `graphifyy[mcp]==0.9.95` (only enabled extra) plus `mcp==2.3.0`, `networkx==3.7`, `numpy==2.5.4`, `pydantic==2.14.1`, `starlette==1.10.0`, `uvicorn==0.54.0`; dev group `pytest==9.1.1`, `hypothesis==6.170.9`, `pyright==1.1.414`, `ruff==0.17.2`; `soul-knowledge = soul_knowledge.cli:main`; pytest/ruff/pyright config |
| `uv.lock` | uv lock v1, `requires-python ==3.14.*`, 73 packages (72 registry, all artifact-hashed) |
| `src/soul_knowledge/__init__.py` | package marker, version `0.1.0` |
| `src/soul_knowledge/runtime_guard.py` | fail-closed guards (imports, distributions/entry points, credentials/model assets, scrubbed + deterministic env, outbound sockets, MCP capabilities/sampling handlers, `verify_runtime()`) |
| `tests/test_dependency_policy.py` | 19 tests: Python 3.14, exact Graphify pin, lock hygiene, no forbidden distribution in lock/reachable/installed, marker-aware reachability walk, entry-point policy |
| `tests/test_no_ai_runtime.py` | 28 tests: guard declarations, credential detection/scrubbing, import guard, socket denial (AF_UNIX still allowed), MCP capability equality + no sampling handler, static source scan, scrubbed child process, `verify_runtime` |
| `docs/research/graphify-feature-matrix.md` | approved 40-row inventory, denominator 40, 37 covered / 3 partial, mandatory adapter list A1–A7, per-row owner (Tasks 3/4/8/9) and named contract test, exclusions, coverage math |
| `docs/research/hermes-mcp-contract.md` | Hermes commit `a480a27e…` config/transport/env/sampling evidence and the binding no-sampling contract |
| `docs/adr/0001-standalone-deterministic-monolith.md` | no-model boundary, Python selection, alternatives rejected, rollback, review triggers, Hermes no-sampling summary |
| `docs/adr/0002-sqlite-events-graphify-read-model.md` | SQLite WAL source of truth, wrapped Graphify projection, manifest/CAS publication, alternatives rejected, rollback |

No research report, plan, spec or Hermes/host file was modified. `docs/research/` gained two new
files; the four existing reports were left byte-identical.

## 3. TDD evidence

1. **Red (before implementation):** `pytest tests/test_dependency_policy.py tests/test_no_ai_runtime.py -q`
   → exit 2, `ModuleNotFoundError: No module named 'soul_knowledge'` (1 collection error, 0 tests run).
2. **Green (after implementation), fresh run:**

```
$ .venv/bin/pytest tests/test_dependency_policy.py tests/test_no_ai_runtime.py -q
...............................................                          [100%]
47 passed in 4.52s
PYTEST_EXIT=0
```

Supporting gates (fresh):

```
$ .venv/bin/ruff check src tests        → All checks passed!
$ .venv/bin/ruff format --check src tests → (clean after `ruff format`)
$ .venv/bin/pyright src tests           → 0 errors, 0 warnings, 0 informations
$ uv lock --check                       → Resolved 73 packages in 2ms (exit 0)
```

Two defects were found by the tests during implementation and fixed before the green run:

- **Socket guard signature bug.** Patching `socket.socket.connect` with a bound method made the
  socket instance bind to the wrong parameter (`TypeError: … missing 1 required positional
  argument: 'address'`). Fixed by patching with module-level plain functions
  (`_denied_connect`, …) over a module-level `_SOCKET_ORIGINALS` map; AF_UNIX stays allowed.
- **Probe false negative.** `find_spec()` on a dotted blocked root whose parent package is absent
  (`azure.ai`) raises `ModuleNotFoundError` before any meta-path finder runs, which made
  `assert_clean()` report a violation. Fixed by treating an absent parent package as blocked and
  documenting the reason.

## 4. What the guards actually enforce

- `assert_supported_python()` — Python 3.14 only, fail closed otherwise.
- `assert_no_forbidden_distributions()` / `assert_no_forbidden_entry_points()` — no provider/vector/
  model package installed and no provider entry-point target exposed. Graphify's own dormant
  `graphify-mcp` console script is excluded from this check by design (it is not on the product
  surface) and is instead unreachable through the import guard and the static source scan.
- `import_guard()` / `assert_no_forbidden_imports()` — `graphify.llm`, `graphify.serve`,
  `graphify.prs`, `graphify.transcribe`, `graphify.ingest`, `graphify.mcp_ingest`,
  `graphify.exporters*` and provider/vector module roots raise `ForbiddenImportError`.
- `scrubbed_env()` / `deterministic_env()` — allowlisted process environment, credential- and
  model-asset-free, `PYTHONHASHSEED=0`.
- `deny_outbound_sockets()` — AF_INET/AF_INET6 `connect`, `connect_ex`, `sendto`, `sendmsg`,
  `create_connection` raise `OutboundSocketDenied`; AF_UNIX remains usable.
- `assert_mcp_capabilities()` / `assert_no_sampling_handler()` — capabilities exactly
  `{tools, resources}`; any registered `sampling/createMessage`, `prompts/*`, `logging/*`,
  `completion/*` handler raises `CapabilityViolation`; a server with no verifiable handler registry
  is also refused (fail closed). Verified against a fresh `mcp.server.lowlevel.Server`.
- `verify_runtime()` — runs all of the above plus a live socket-denial probe and import-block probe,
  returns a JSON-serializable report, and supports `strict_env=True` (dirty ambient environment is
  refused) and `dirty_distributions=` for injected-state verification.

## 5. Verified environment facts

- `.venv` interpreter: CPython **3.14.9**; `graphifyy==0.9.95` installed from PyPI.
- Lock reachability: walking `dependencies` + the single enabled extra (`graphifyy[mcp]`) with
  package environment markers yields only non-forbidden packages; `openai`, `tiktoken`, `anthropic`,
  `boto3`, `graspologic-native`, `neo4j`, `falkordb`, `faster-whisper`, `yt-dlp` are **absent from
  `uv.lock` entirely** (uv resolved only the enabled extra).
- 72 registry distributions are locked and installed at identical versions; the only lock entries
  not installed are `colorama`, `httpx2-jsfetch` and `pywin32` (`sys_platform == 'win32'` /
  `'emscripten'` markers, skipped by marker evaluation exactly as uv skips them here).

## 6. Concerns

1. **Ambient host credential.** The Hermes host process exports `HERMES_CUSTOM_API_SURPLUSINTELLIGENCE_AI_API_KEY`
   (and Hermes may hold other provider keys). The product therefore never asserts the *ambient*
   environment is clean by default — that assertion would be untrue and test-fragile. Instead the
   suite asserts the scrubbed runtime surface is credential-free and that the live environment's
   credential is removed by `scrubbed_env()`; `verify_runtime(strict_env=True)` refuses a dirty
   ambient environment when the product controls it. Operators must not pass provider keys into the
   MCP `env` block.
2. **Dormant `graphify-mcp` console script.** The pinned Graphify distribution ships a
   `graphify-mcp = graphify.serve:_main` console script. It is not on the product surface, is
   unreachable through the import guard, and is excluded from the entry-point rule by design (the
   rule targets provider entry points). Residual risk: an operator could invoke it manually. This is
   recorded rather than hidden; if the reviewer prefers fail-closed on that script too, the change is
   a one-line policy decision.
3. **`soul-knowledge = soul_knowledge.cli:main` is declared now, implemented in Task 7.** The entry
   point exists in packaging metadata (as the plan requires) but the module does not exist yet, so
   invoking the console script fails until Task 7. No guard or test depends on importing it.
4. **Guard lists are hand-maintained.** `FORBIDDEN_DISTRIBUTIONS` / `FORBIDDEN_IMPORT_ROOTS` are
   explicit sets; one test self-maintains coverage of Graphify's current provider extras (≥6
   asserted), but a future Graphify extra with a new provider name would need a deliberate addition.
5. **AF_UNIX is intentionally allowed** by the socket guard because the local API uses a Unix socket
   by default. That means the guard denies *outbound* network, not all sockets; Task 9 must still
   test loopback/Unix-socket boundaries for the API surface.
6. **Feature-matrix contract-test names are forward declarations.** The named tests for rows 1–40 do
   not exist yet; the matrix marks every row `Covered? = no` and the 92.5% figure as a ceiling only.
7. **`docs/research/graphify-feature-matrix.md` and `docs/research/hermes-mcp-contract.md` are new
   files inside `docs/research/`.** Existing research reports were not edited, but reviewers who
   treat the whole directory as frozen should note these are Task 1 deliverables required by the
   brief's file list.

## 7. Handoff notes for later tasks

- `runtime_guard.verify_runtime()` is the single verification entry point; Tasks 8 and 10 must call
  it and extend `tests/test_no_ai_runtime.py` (plan Task 10 already lists it as `Modify`).
- The static source scan in `tests/test_no_ai_runtime.py::test_product_sources_import_no_forbidden_module`
  automatically covers every module added under `src/soul_knowledge` in later tasks.
- The reachability walk in `tests/test_dependency_policy.py` follows enabled extras only; enabling a
  new extra (for example a Graphify `watch` extra) requires updating `ENABLED_EXTRAS` deliberately,
  which is the intended review checkpoint.
## 8. Fix round — review findings C1 / I1 / I2 + shared-policy divergence

Baseline for the fix round: `9d8be5d` (Task 1). Files changed: `src/soul_knowledge/runtime_guard.py`,
`tests/test_no_ai_runtime.py`, `tests/test_dependency_policy.py`, `docs/adr/0001-standalone-deterministic-monolith.md`,
`docs/research/graphify-feature-matrix.md`. No spec, plan or research report was edited.

### 8.1 C1 — `SocketGuard` is not re-entrant (Critical)

**Defect.** `install()` captured `_SOCKET_ORIGINALS` and patched the class unconditionally; `uninstall()`
restored its own `_previous` and cleared the module map. A nested guard (the one `_probe_outbound_denied`
builds inside `verify_runtime`) therefore captured the *already-denied* functions as its "originals" and,
on exit, left `socket.socket.connect` patched with `_SOCKET_ORIGINALS == {}` — so an *allowed* AF_UNIX
connect raised `KeyError: 'connect'`.

**RED (before the fix):**
```
$ .venv/bin/python red_probe.py
after verify_runtime: originals empty? True
AF_UNIX connect raised KeyError: 'connect'
```

**Fix.** `SocketGuard` is now reference counted via a module-level `_SOCKET_GUARD_DEPTH`. Only a
`0 -> 1` install captures the real originals and patches; every nested install bumps the count; only the
last uninstall restores and clears. Per-instance double-uninstall is still a no-op.

**Regression probes (new, in `tests/test_no_ai_runtime.py`):**
`test_socket_guard_install_is_reference_counted_and_reentrant`,
`test_verify_runtime_is_safe_inside_an_active_socket_guard`,
`test_af_unix_sockets_still_work_after_install_verify_uninstall`. Each performs an AF_UNIX round trip while
the guard is active and asserts the API is byte-identical after the last uninstall.

### 8.2 I1 — `verify_runtime` MCP capability check could not fail (Important)

**Defect.** `assert_mcp_capabilities({capability: {} for capability in sorted(ALLOWED_MCP_CAPABILITIES)})`
compared the allowlist against a dict derived from itself — a tautology that always passed and reported
`mcp_capabilities == ["resources", "tools"]` no matter what the server exposed.

**Fix.** Capability evidence is now required and observed:
* `observed_mcp_capabilities(server)` derives capability families from the server's **real request-handler
  registry** (never from `ALLOWED_MCP_CAPABILITIES`); a server with no verifiable registry is refused.
* `verify_runtime(mcp_server=...)` observes the live server (and runs `assert_no_sampling_handler`);
  `verify_runtime(mcp_capabilities=...)` accepts an explicit snapshot. With **no** evidence it raises
  `CapabilityViolation`. When both are supplied the snapshot is checked *and* the server's handlers are
  vetted.
* The report now carries `mcp_capability_evidence` (`server_registry` / `capability_snapshot`).

**Regression probes (new):** `test_verify_runtime_fails_closed_without_capability_evidence`,
`test_verify_runtime_fails_closed_when_a_server_exposes_sampling`,
`test_verify_runtime_fails_closed_on_a_capability_snapshot_with_extras`,
`test_observed_capabilities_come_from_the_server_registry_not_the_allowlist`,
`test_empty_server_advertises_no_allowed_capability`, `test_verify_runtime_accepts_an_explicit_capability_snapshot`.
The pre-fix probe returned `status=ok` with no snapshot; it now raises.

### 8.3 I2 — dormant `graphify-mcp` entry point was excluded (Important)

**Defect.** `forbidden_entry_points()` only rejected `PROVIDER_IMPORT_ROOTS` targets, so the pinned wheel's
`graphify-mcp = graphify.serve:_main` console script was excluded, and a test asserted it was merely present.

**Fix — policy now fails closed:**
* `forbidden_entry_points()` rejects any entry point whose **target module is a forbidden import root**
  (this includes `graphify.serve`) and any console script named in `FORBIDDEN_ENTRY_POINT_SCRIPTS`
  (`graphify-mcp`) or matching a forbidden distribution.
* `assert_no_forbidden_entry_points()` is **strict** and raises on it;
  `blocking_forbidden_entry_points()` and `verify_runtime(allow_pinned_boundary=True)` expose only the
  **recorded boundary** `DORMANT_PINNED_ENTRY_POINTS = {"graphifyy:console_scripts:graphify-mcp=graphify.serve:_main"}`
  and report it as `pinned_entry_point_boundary`. `verify_runtime()` no longer swallows the observation.
* Tests updated to expect rejection: `test_graphify_mcp_console_script_is_rejected_by_the_entry_point_policy`
  (was `test_graphify_console_scripts_are_the_only_graphify_commands`) and
  `test_entry_point_policy_fails_closed_on_the_pinned_wheel_script`. `verify_runtime` now also asserts the
  boundary is reported, so the observation is visible, not hidden.
* **Boundary recorded** in ADR 0001 §3 (no-model boundary bullet, with residual owner) and feature matrix §5
  item 5. A future wheel shipping any *other* forbidden entry point is a hard failure, not a boundary.

### 8.4 Shared source of truth for forbidden distributions

`tests/test_dependency_policy.py` no longer keeps its own `FORBIDDEN_DISTRIBUTION_PREFIXES` list. The public
`runtime_guard.is_forbidden_distribution()` (exact name or prefix variant over the extended
`FORBIDDEN_DISTRIBUTIONS`) is imported and used, and `test_forbidden_distribution_policy_has_one_shared_source_of_truth`
fails if the two views ever diverge (it also asserts prefix variants such as `torchaudio` are caught).

### 8.5 Failing-first evidence

The six new regression tests were run against the **pre-fix** guard (`git checkout HEAD -- src/soul_knowledge/runtime_guard.py`):

```
6 failed, 32 deselected
 - test_socket_guard_install_is_reference_counted_and_reentrant      (KeyError: 'connect')
 - test_verify_runtime_is_safe_inside_an_active_socket_guard
 - test_af_unix_sockets_still_work_after_install_verify_uninstall
 - test_verify_runtime_fails_closed_without_capability_evidence
 - test_verify_runtime_fails_closed_when_a_server_exposes_sampling    (TypeError: no mcp_server kwarg)
 - test_entry_point_policy_fails_closed_on_the_pinned_wheel_script    ([] != [graphify-mcp])
```

### 8.6 Gates (fresh, after the fix round)

```
$ .venv/bin/pytest tests/test_dependency_policy.py tests/test_no_ai_runtime.py -q
..........................................................               [100%]
58 passed in 6.23s                      (20 dependency-policy + 38 runtime-guard; was 47)
$ .venv/bin/pytest tests/ -q            → 58 passed
$ .venv/bin/ruff check src tests        → All checks passed!
$ .venv/bin/ruff format --check src tests → 4 files already formatted
$ .venv/bin/pyright src tests           → 0 errors, 0 warnings, 0 informations
```

### 8.7 Residual concerns from this round

1. The recorded `graphify-mcp` boundary is a genuine tolerance, not a full fix: the pinned wheel still installs
   the script. Closing it fully requires a reviewed deterministic-only distribution or a forked pin
   (ADR 0001 rollback clause). The strict guard rejects it today; only the release-gate report tolerates and
   names it.
2. `verify_runtime()` now requires MCP capability evidence. Callers (Tasks 8 and 10) must pass a live
   `mcp_server` or a snapshot; a bare `verify_runtime()` call now fails closed by design and the Task 10 gate
   must supply the product's real MCP server.
3. `observed_mcp_capabilities` maps handler *families* to capabilities. It reads `tools/resources/prompts/
   logging/completions/sampling/elicitation`; an exotic MCP method family outside that set is ignored rather
   than rejected. It cannot silently *pass* a sampling/prompts/logging surface, because those are covered and
   are also checked by `assert_no_sampling_handler` against the raw registry.
