# Audit wave 1 — security + correctness (SUB-8)

Scope: committed code at HEAD `3e60a2b` (`src/soul_knowledge/{service,retrieval,contracts,scoring,review,improvement,scheduler,relearn,security,observability,backup,update_pipeline,projection,read_model_validator}.py` + tests). Audited in a `git worktree` at `/tmp/audit-w1` pinned to `3e60a2b`; tests run with the main `.venv` via `PYTHONPATH=/tmp/audit-w1/src`. All probes in `/tmp/audit-w1-probes.py` (re-runnable).

Baseline: `pytest tests/ -q` at `3e60a2b` → **442 passed, 30 skipped, exit 0** (26.7s).

## Findings

### F1 — launch-blocking — quarantined evidence still scores after RESET (frozen relearn contract breach)
`src/soul_knowledge/scoring.py:824` (`ScoreEngine._snapshot` replays *all* domain evidence; no consultation of `relearn_quarantine` / `compatible_source_version_ids`). Contract `docs/contracts/relearn-contract.md` ("Modes"): "RESET … P=M=E=0, U=1" and "unmapped evidence is quarantined from scoring"; relearn receipt *claims* the zero vector (`relearn.py:75-81`) while the engine still returns the old scores.
Probe P1 evidence (`/tmp/audit-w1-probes.py`, exit 0):
```
before RESET: P=0.777499…  E=0.298507…
quarantined after RESET: ['e1','e2','e3']
after RESET:  P=0.777499…  E=0.298507…   (contract: P=M=E=0, U=1) -> VIOLATED
```
Note: `review.py:325-337` has an `evidence_scope` hook that *would* filter quarantine, but nothing wires it into `ScoreEngine`. (SUB-9 flagged the same gap from spec reading; this is the live-proof.)

### F2 — fast-follow — idempotent retry of relearn `apply` after success raises `NoPendingRelearn`
`src/soul_knowledge/relearn.py:445` — `apply()` calls `_pending_offer()` (raises `NoPendingRelearn` once `relearn_state=CLEAR`) *before* the idempotent-replay lookup at `relearn.py:462-473`; `_apply_mutation` sets `relearn_state=CLEAR` (`relearn.py:562`). A retried apply with the same idempotency key therefore errors instead of returning the original receipt (spec 7.9 idempotent-retry guarantee).
Probe P2: `retry raised NoPendingRelearn: no RELEARN_PENDING offer … -> BROKEN-RETRY`.

### F3 — launch-blocking — idempotency-key collision across operations silently drops writes
`src/soul_knowledge/store.py:413-426` — `append_domain` deduplicates on `idempotency_key` + `kind='domain'` only; no operation or request-hash comparison. A second, *different* event under a reused key returns the first event's receipt (`idempotent_replay=True`) and is never persisted — silent write loss reported as success.
Probe P3: node upsert under key `shared-key` (replay=False), then evidence append under the same key → `replay=True`, same `domain_event_id`, `get_evidence("ev-1") is None` -> COLLISION-SILENT.

### F4 — fast-follow — secret shapes outside the validator's regex set reach `graph.json` and read responses unredacted
`src/soul_knowledge/read_model_validator.py:65-72` (`_SECRET_RES`) is narrower than `security.py:118-134` (`_SECRET_PATTERNS`): no JWT (`eyJ…`), no `bearer …`, no `github_pat_`, no slack `xoxr/xoxs`, no generic `token=` forms. Redaction is wired *only* into `observability.py:160`; service read surfaces sanitize control chars but never redact (`service.py:256,274`); projection copies `node.summary` verbatim into labels (`projection.py:283`).
Probe P4: node summaries containing a JWT and a bearer token → both present verbatim in the published, validator-passing `graph.json`, and the JWT is returned verbatim by `KnowledgeService.get_node` -> LEAK.

### F5 — fast-follow — symlinked file inside a corpus root reads outside content (resolve_within_root never wired)
`src/soul_knowledge/source_registry.py:176-197` (`_scan`: `rglob("*")` + `is_file()` follows file symlinks, `read_bytes()` reads the target) and `importer.py:156` — `security.resolve_within_root` (`security.py:197`) has **zero callers** in committed code (grep-verified). This is the explicitly deferred Task 3 symlink finding, still open at `3e60a2b`.
Probe P5: corpus containing only `linked.md -> /tmp/…/outside-secret.txt` → registry manifest records `linked.md` with the *outside file's* SHA-256 -> ESCAPE (outside content enters the store/projection as corpus).

### F6 — track — bidi/zero-width characters persist raw in published artifacts
Node summaries with U+202E/U+202C/U+200B are stored and projected unmodified (`projection.py:283`); the read-model validator has no control-character check. Service responses strip them on read (`retrieval.sanitize_text`, probe-verified), but `graph.json`/`graph.html`/`GRAPH_REPORT.md` carry them raw — trojan-source display risk in any artifact viewer.
Probe: `bidi raw in graph.json: True; zero-width raw in graph.json: True; service stripped controls: True`.

### F7 — track — size guards and bind/request policy defined but unwired
`security.ensure_payload_size` / `ensure_text_size` / `assert_bind_allowed` / `authorize_request` have no callers at `3e60a2b` (grep-verified; HTTP wiring is Task 7, landed only in `3a90f51`). `importer.py:156` (`path.read_bytes()`) and `source_registry._scan` read unbounded file bytes into memory — fine for operator-sized corpora, unbounded for adversarial ones.

## Clean areas (verified, one line each)

- Scoring engine: **all 37/37 frozen fixtures** in `tests/fixtures/scoring_cases.json` match `score_items` output programmatically (incl. hand-calculated M-bin, tie-break, E-saturation, G-gate cases); `scoring_config.toml` matches the frozen contract values (P weights 0.30/0.25/0.20/0.15/0.10 sum 1; M gate 0.70 / ≥3 groups; E weights 0.4/0.4/0.2, baselines 1000ms/4000ch/1000ms, cap 2; half-lives 90/30/7; level thresholds/caps; promotion 0.70/≥10 groups/U≤0.50; G exponents 0.5/0.3/0.2). P-gate: `G=0` below P=0.70 confirmed (fixture `score-033` + code `scoring.py:653-665`).
- `resolve_within_root`: fails closed on `..`, absolute-outside, symlink-escape; `%2e%2e` is not decoded (stays in-root, safe); in-root normal path accepted (probe P6).
- Backup/restore (`backup.py`): online backup → restore roundtrip restores all 3 events, `verify_chain` ok on the restored DB, backup sha == restored sha (probe P7). Note: restored file is content-equal but not byte-identical to the live source (WAL/online-backup semantics); the *relearn* rollback path uses byte-exact file copies and hash-verifies each (probe P9: verified=True, chain ok post-apply and post-rollback; empty-quarantine RESET also ok).
- Review state machine: hysteresis bands (0.30/0.35, 0.70/0.75) show zero transitions under alternating in-band p (probe P8); cooldown, one-event-cannot-promote (min 2 evidence + min 2 qualifying reviews), and the RELEARN_PENDING promotion gate all present (`review.py:159-172`).
- No-AI boundary: `tests/test_no_ai_runtime.py:444-465` statically scans *every* `src/**/*.py` (rglob — covers all committed modules incl. scoring/relearn/review/improvement/backup) against `FORBIDDEN_IMPORT_ROOTS`; runtime socket guard + MCP capability asserts exist; suite green.
- Event-chain integrity: SHA-256 chain + system-state anchors verified on every store built in probes; `verify_chain` cross-checks journal audit linkage.
- Relearn: empty-quarantine RESET produces zero-vector receipt with intact chain; rollback restores byte-exact pre-relearn DB (hash-verified) + one linked audit event.
- Review non-transitions are zero-weight admin records (knowledge watermark unmoved) — verified by reading `review.py:381-392` and the green suite.

## Overall assessment

**NOT release-ready at `3e60a2b`.** Two launch-blocking correctness findings: the frozen relearn contract's core guarantee (quarantine exclusion from scoring) is unenforced (F1), and idempotency keys silently cross-collapse distinct operations into a false-success receipt (F3). Fast-follows: relearn-apply retry semantics (F2), read-surface redaction coverage (F4), corpus symlink escape (F5). The scoring core itself is exact against its frozen fixtures, and path/backup/review/boundary defenses verify clean.

## Audit wave-1 fixes (SUB-11)

Fixed at uncommitted worktree state on top of `ed53aba` (coordinator commits). TDD: probes in `tests/test_audit_wave1_fixes.py` (6 probes) verified RED against pre-fix HEAD sources (F3: silent-drop replayed, 2 fail; F2: `NoPendingRelearn` on retry, 2 fail), GREEN after the fix.

### F3 — CLOSED — `store.py` `append_domain` fails loud on idempotency-key collision
New typed `IdempotencyConflict(StoreError)` (exported). On an idempotency-key hit, the stored event's payload is compared with the incoming one via a retry-stable request fingerprint (`_event_request_fingerprint`): SHA-256 over the canonical event minus per-attempt identity (`event_id`, `occurred_at`) and environmental context (`source_version_id`; node-level `created_at`/`updated_at`/`version`/`provenance` — the `SeedImporter.ensure_roots` and mirror-import re-assertions deliberately replay fixed keys across advancing source versions/URIs, and existing tests pin that). Fingerprint match ⇒ genuine replay (receipt preserved). Mismatch ⇒ replay only if ≥2 audited invocations under the key (stored write's + current) carry one identical journal `request_hash` (covers the improvement re-apply, whose content legitimately drifts); otherwise `IdempotencyConflict` — the write is never silently dropped. Deviation from the audit's suggested mechanism: the journal `request_hash` alone is not usable as the comparator because `service.py` hashes include fresh `event_id`/`occurred_at` (not retry-stable); the fingerprint + journal-agreement hybrid preserves every existing replay contract (full suite: 521 passed / 30 skipped / 0 failed at HEAD+fix in isolation).

### F2 — CLOSED — `relearn.py` apply retry after success returns the original receipt
`apply()` now resolves the idempotent-replay lookup (`_replay_receipt`) *before* `_pending_offer()`, so a retry after success (state `CLEAR`) rebuilds the original `RelearnReceipt` from the stored relearn record (`idempotent_replay=True`, same `relearn_id`/`offer_id`/carry sets) and audits the retry as its own invocation (exactly one final audit event each). Key reuse with a different mode, or a key bound to a non-relearn write, raises `IdempotencyConflict`. The old code's replay branch also never began a journal before `audit.complete` (would have raised `UnknownInvocation`); the restructure removes that latent bug.

### F1 — VERIFIED, NO PATCH NEEDED — RESET quarantine is excluded from scoring
End-to-end probe at HEAD (wiring landed in `3a90f51` via `service._relearn_scope` → `ScoreEngine(evidence_scope=...)`): real corpus RESET quarantines old evidence; `service.evaluate` then returns the frozen zero vector (`P=M=E=0.000000000000`, `U=1.000000000000`, level 1, `promotable=False`) and the review recommendation block never promotes the node (`best_actions == ()`, no `promoted=True` items). Note (not blocking): `service._evidence_ids_by_node` still *lists* quarantined evidence ids inside recommendation items (they classify as `anti_pattern`/`UNSCORED`-adjacent buckets, never promoted); if wave 2 wants the ids filtered from those lists, that edit belongs to service.py's owner.

### Gates
- `.venv/bin/pytest tests/test_event_store.py tests/test_relearn.py tests/test_audit_wave1_fixes.py -q` → **62 passed** (exit 0).
- Isolated full suite (git worktree at HEAD + only this fix): **521 passed, 30 skipped, 0 failed** — no regressions. The live tree's suite currently shows unrelated collection/test errors from other agents' in-flight edits (`test_security.py`, `test_operations.py`, `test_acceptance_e2e.py`, `test_audit_wave1_probes.py`, `service.py`/`retrieval.py` WIP) — not touched by SUB-11.
- `ruff check` on the three touched files → clean; `pyright` → 0 errors.

## Audit wave-1 fixes (SUB-12)

Fix round at working tree over HEAD `c410fa4`; gates run in a baseline-pinned shadow tree (SUB-11's in-flight `store.py`/`relearn.py` held at HEAD) because the live tree is mid-F3-RED. TDD: 6 behavioral failures + 1 collection error observed before implementation.

### F4 — CLOSED. Validator secret shapes unified with `security.SECRET_PATTERNS`
`read_model_validator.py` no longer carries a private `_SECRET_RES` list; the artifact scan iterates `soul_knowledge.security.SECRET_PATTERNS` (exported publicly — one shared list, no duplication), adding JWT (`eyJ…`), `bearer …`, `github_pat_`, Slack `xoxr/xoxs` and generic `token=` credential-assignment coverage. The validator — and therefore the publish gate — fails closed on all of them. Probes (`tests/test_audit_wave1_probes.py`): tampered `graph.json` with each shape fails validation; a node summary carrying each shape makes `rebuild()` raise `ProjectionValidationError` with nothing activated. Residual (not in lane): `service.py` read surfaces (`get_node`) still return pre-existing raw store content unredacted — `service.py` is Agent-2's file; redaction-on-read for legacy rows is a coordinator decision.

### F5 — CLOSED. `SourceRegistry._scan` wires `security.resolve_within_root`
Every scan candidate (corpus `rglob` and single-file observes) is resolved against the scanned root; an escaping symlink is skipped, recorded, and fails the scan closed with a typed `PathEscapeError` naming every escaped path — outside bytes are never read and nothing is persisted (`registry.active()` stays `None` in the probe). In-root symlinks still scan normally (probe-verified). Residual (not in lane): `importer.py:156` reads file bytes directly with no containment or size bound — same class as F5/F7, flagged for the coordinator (file owned by Task 3 lineage).

### F6 — CLOSED. Publish-time sanitization in `projection.py`
`_extraction` now passes free text (label/summary, `source_file`, provenance, context tags) through `security.sanitize_text`, so `graph.json`, `graph.html` and `GRAPH_REPORT.md` can no longer carry raw control/bidi/zero-width characters (probe: U+202E + U+200B + C0 in a node summary → published label is `payload text`, raw bytes absent from all three artifacts, validator still green). Identifiers are untouched; the validator's `_ID_RE` junk-node gate already fails closed on control-character ids. Behavior note: `sanitize_text`'s 64 KiB fail-closed cap now also applies at publish (an overlong summary fails the rebuild with a typed `OversizedPayloadError`).

### SUB-9 Task 9 gaps — CLOSED
- (a) The three matrix-named contract tests exist and pass: `tests/test_operations.py::test_pre_apply_backup_is_verified` (row 25), `tests/test_security.py::test_no_db_sink_and_no_credentials_on_argv` (row 36), `tests/test_security.py::test_containment_caps_and_generation_secret_scan` (row 40). Matrix `docs/research/graphify-feature-matrix.md` annotated: rows 25/36/40 `Covered?` → yes + a dated Task 9 verification note. Row-36 test pins `--api-key` (cli.py/mcp_server.py, docs/operations.md) as the single sanctioned auth-bearing argv option — any new credential-on-argv surface fails the test; no DB-sink driver import exists in `src/`.
- (b) Query-audit export implemented: `observability.export_query_audit(store, *, operations=QUERY_AUDIT_OPERATIONS)` — canonical JSON-lines of completed `knowledge.query`/`get_node`/`get_subtree` journals ordered by `audit_event_seq`, redacted through `redact_value`, deterministic; test `tests/test_operations.py::test_query_audit_export`. Residual: `docs/operations.md` (SUB-10's lane) should document the export.
- (c) `backup.backup_protected_artifacts(store, projection_root=…, dest_dir=…)` backs up the full protected set — SQLite (online-backup API + anchor verification), the `CURRENT` pointer, and the active generation — staged and hash-verified (generation artifacts against *manifest-declared* hashes) before one atomic `os.replace` activation; exercised by the row-25 named test incl. pointer rotation. Residual: `relearn.py:_verified_backup` (SUB-11's file) still omits the `CURRENT` copy — adopting `backup_protected_artifacts` (or copying `CURRENT`) there is a one-line closure for the coordinator.

### F7 — VERIFIED WIRED at `c410fa4` (no action)
`http_api.py` imports from `security.py` and enforces: `assert_bind_allowed` before uvicorn starts (`serve`), `authorize_request` + Host allowlist on every request (`_BoundaryMiddleware`), request-body cap driven by `DEFAULT_MAX_PAYLOAD_BYTES` (`_handle`), `redact_text` on error surfaces. No unwired spot found in `http_api.py`. Track-note residual: `importer.py`'s unbounded `read_bytes()` (see F5 residual).

### Gates (fresh)
Touched modules `tests/test_audit_wave1_probes.py` (6 probes) + `test_operations.py` + `test_security.py` + `test_read_model_validator.py`: **72 passed** (shadow tree, exit 0). Full suite in shadow minus other agents' in-flight test files: **508 passed** (exit 0). `ruff check` on all touched files: clean (the three `ruff format` complaints in `security.py`/`observability.py`/`test_security.py` are pre-existing at HEAD, verified via `git show`). `pyright` on all touched files: 0 errors. Live tree is currently RED independent of these changes: SUB-11's in-flight F3 `IdempotencyConflict` in `store.py:441` fires on `importer.ensure_roots`' fixed `soul:root:*` idempotency keys (fresh `occurred_at` per call) — coordinator integration point between SUB-11's store fix and the importer call pattern.
