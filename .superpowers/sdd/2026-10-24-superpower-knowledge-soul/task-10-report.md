# Task 10 Part 1 Report — SUB-5 (benchmark harness, frozen corpus, acceptance scaffolding, docs)

Date: 2026-10-25 UTC. Base: HEAD=5f27976. No commits, no edits to existing files
(only append-only board milestones, per delegation).

## Outcome

Delivered everything in the Task 10 brief that does not need the running
system. Runnable parts run for real; integration-dependent parts are
named, skip-gated, and self-opening at integration.

### Files created (uncommitted by rule)

- `bench/run.py` — harness: `freeze` / `verify` / `check` / `run` subcommands;
  N repeats, nearest-rank p50/p95 latency, frozen token estimator
  (`ceil(utf8_bytes/4)`), deterministic rubric quality scorer, paired
  raw-SOUL vs system comparison with the contract quality gate (quality
  regression ⇒ rejected even with token savings), machine-readable JSON
  ledger under `bench/results/`.
- `bench/cases.json` — 24 frozen questions spanning all seven primary domains
  (P1-P7), each with expected primary domain, rubric terms, and source files.
- `bench/corpus/` — frozen snapshot of `/root/.hermes/knowledge/soul/*.md`
  (28 files, read-only source) + `manifest.json` with per-file sha256.
  Totals: 52,604 bytes / 13,151 est. tokens — **matches the frozen
  token-budget contract baseline (tok-011) exactly**.
- `bench/README.md` — harness usage, paired-measurement semantics, exit codes.
- `tests/test_acceptance_e2e.py` — every Task 10 acceptance bullet as a named
  test: 18 running for real (uv lock policy, no forbidden
  distributions/imports/entry points, Python 3.14 pin, frozen-corpus
  integrity, live-corpus unmodified pin, estimator parity vs all 7 payload
  fixtures and vs `soul_knowledge.contracts`, cases schema + rubric grounding,
  bench self-check, skip-gate behavior), 30 skip-gated
  (`integration pending`).
- `README.md` — architecture, ten operations, three access paths, install/run.
- `docs/verification.md` — evidence tables (suite/type/lint/audit/bench,
  Graphify coverage ≥90% + 3 partial residuals, acceptance traceability).
- `docs/audit-release.md` — audit/findings/recovery/release-decision skeleton.

### Fresh gate evidence (exit codes)

- `.venv/bin/pytest tests/test_acceptance_e2e.py -q` → **18 passed, 30 skipped, 0 failed**, exit 0.
- `.venv/bin/ruff check bench/run.py tests/test_acceptance_e2e.py` → All checks passed, exit 0.
- `.venv/bin/pyright bench/run.py tests/test_acceptance_e2e.py` → 0 errors, 0 warnings, exit 0.
- `.venv/bin/python bench/run.py check` → OK (cases schema, frozen corpus integrity, estimator parity), exit 0.
- `.venv/bin/python bench/run.py run` → SKIPPED, exit 3, ledger written with
  `status: skipped`, 24 × `pending-integration`.

## Harness vs integration

Harness-complete now: frozen corpus + manifest, frozen questions, estimator
parity, quality rubric, ledger format, skip-gate. Awaits integration:
`soul_knowledge.cli` / `http_api` / `mcp_server` (the skip-gate opens
automatically when all three modules exist — no edit needed), then `run`
executes the paired measurement against the documented Task 2-4 interfaces
(EventStore → SourceRegistry.observe → SeedImporter.import_file per frozen
file with `FILE_DOMAIN_MAP` → GraphProjector.rebuild → KnowledgeService).

## Concerns

1. **Partial system already responds but retrieves poorly.** With the gate
   temporarily bypassed, the Task-4 WIP service answered all 24 cases in
   ~2-9 ms but rubric quality was 0.0-0.33 and every case was rejected by the
   quality gate — natural-language questions don't hit the lexical matcher.
   This is Task 4's problem (review focus: "ambiguous domain or oversized
   query"), not a harness defect; the rubric terms are verified grounded in
   the frozen corpus. Coordinator should route this observation to Agent-2.
2. **Quality gate semantics are strict**: baseline quality is 1.0 by
   construction, so any missing rubric term rejects the case. If integration
   finds this too absolute, tune `QUALITY_FLOOR`/tolerance in `bench/run.py`
   — a recorded contract decision, not a silent edit.
3. **`src/soul_knowledge/backup.py` (another agent's in-flight file) currently
   has a syntax error** (`count != expected_count_ := expected_count`). My
   forbidden-import AST scan skips unparseable files with an explicit
   `pytest.skip` listing them; at integration every module must parse, so the
   skip disappears and the scan is complete. Not my file to fix.
4. **Entry-point policy nuance**: the pinned graphifyy wheel ships the dormant
   `graphify-mcp` script; the acceptance test asserts zero *non-dormant*
   offenders via `runtime_guard.blocking_forbidden_entry_points()` (aligned
   with `tests/test_dependency_policy.py`), not absence from the wheel.
5. `tests/test_no_ai_runtime.py` (Task 10 "Modify") left untouched per the
   no-edits rule — coordinator/integrator owns that edit.

---

## Integration (SUB-10)

Date: 2026-10-25 UTC. Base: HEAD `e1835b8` (coordinator committed Agent-2
routing fix `c410fa4`, SUB-11 F2/F3 `87d6fdf`, SUB-12 F4/F5/F6 `beca29c`
mid-task). No commits by rule.

### Outcome

All integration-pending acceptance tests are now REAL and green; the no-AI
runtime guards cover the full post-integration surface; the benchmark runs
for real against the live system and honestly FAILS the quality gate; the
Graphify coverage gate passes at 97.5%; both docs carry fresh evidence.

### Files changed (uncommitted by rule)

- `tests/test_acceptance_e2e.py` — 29 skip-gated acceptance bullets made real
  (seven domains, ten audited tools, three access paths with canonical
  payload parity, exactly-one-final-audit incl. crash recovery, idempotent
  retry linkage, deterministic scoring under permutation, byte-exact
  rollback, scrubbed runtime e2e via the real MCP entry point, denied
  outbound sockets over the live lifecycle, absent sampling, MCP
  root/schema/range/capability contract, conditional access incl.
  tampered-artifact fail-closed, recommendation shape + one-observation
  promotion, operator-gated RESET/ACCUMULATE/rollback, zero evidence weight,
  no stale mixing, Graphify coverage gate, benchmark quality gate). 48
  passed, 1 skipped (the single remaining skip is the external Hermes-install
  check, recorded). Bench skip-gate test updated: `run` must now measure
  (exit 0/1), never exit 3.
- `tests/test_no_ai_runtime.py` — Task 10 "Modify": explicit
  forbidden-import scan coverage of mcp_server/cli/http_api/scoring/review/
  improvement/scheduler/relearn/security/observability/backup; one
  socket-denial smoke test running the whole runtime surface under
  `deny_outbound_sockets()`; matrix row-36/40 contract tests (kept as
  defense-in-depth duplicates of the SUB-12 versions the matrix now names).
  42 passed.
- `tests/test_scoring.py` — one-line typing fix (`Decimal("0")`) closing the
  full-tree pyright error (pre-existing at HEAD, first full-tree run).
- Repo-wide `ruff format` normalization (16 files, mechanical, suite
  re-verified green).
- `docs/verification.md`, `docs/audit-release.md` — filled with fresh
  evidence (commands + outputs + exit codes).

### Fresh gates (exit codes)

- `.venv/bin/pytest tests/ -q` → **566 passed, 1 skipped**, exit 0
- `.venv/bin/ruff check src tests bench` → exit 0 (All checks passed)
- `.venv/bin/ruff format --check src tests bench` → exit 0 (87 files)
- `.venv/bin/pyright src tests bench` → exit 0 (0 errors)
- `/root/.local/bin/uv lock --check` → exit 0 (73 packages)
- `.venv/bin/python bench/run.py run` → **exit 1** (ledger
  `bench/results/ledger-20261025T151538Z.json`, status `failed`)

### Bench headline (paired raw-SOUL vs system, repeats=5)

- Latency: p50 median 4.04 ms, p95 median 5.16 ms (max 20.86 ms)
- Token savings: mean 95.95% (min 93.16%) vs 13,151-token raw-corpus baseline
- Quality: mean 0.0778, max 0.5 → **0/24 accepted**; gate correctly rejects
  every regression despite the savings (gate semantics verified)

### Graphify coverage

40/40 named contract tests pass fresh (junit, `40 passed in 6.89s`).
Counted coverage **39/40 = 97.5%** (≥90% gate PASS). Residuals: row 22
closed at Task 3; row 38 closed at Task 10 (harness delivered); row 23 OPEN
(Task 9: whole-set durability/power-loss recovery).

### Concerns

1. **T10-1 launch-blocking (OPEN)**: benchmark quality 0/24. Diagnosis:
   routing fixed by `c410fa4` (queries now reach the correct domain + source
   nodes), but response payloads carry node summaries, not section content,
   so corpus-grounded rubric terms are absent. Owner: retrieval/service
   quality line (Agent-2). Release decision: **NO-RELEASE** until closed.
2. Row 23 residual open (T10-2, track); `importer.py` unbounded read (T10-3,
   track, SUB-12's F5 residual).
3. Mid-task hazard (resolved): SUB-11's in-flight F3 store.py edit broke
   bench system-build (IdempotencyConflict on `soul:root:KROOT`); I iterated
   against a HEAD worktree meanwhile; the committed fix tolerates the
   importer's idempotency pattern and the final gates above run on the live
   tree.
