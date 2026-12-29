# SUB-23 — Scoped adversarial re-review: wave-2 fix commits 5e8990c..2cd51ea

Date: 2026-10-25 — Reviewer: SUB-23 (read-only; probes in /tmp only, no repo edits, no commits)
Range: `5e8990c` (F1–F6) → `4b4286c` (R1 redaction, R2 importer) → `c5792f9` (L1–L3, T8-1, relearn backup) → `2cd51ea` (T10-1 Opsi A, R2 publish cap).

## Verification gates (fresh worktree `/tmp/sub23-review` @ `2cd51ea`, `uv sync --frozen`)

| Gate | Result | Exit |
|---|---|---|
| `pytest tests/ -q` | **620 passed, 1 skipped** (design skip-gate, external Hermes tree) | 0 |
| `ruff check src tests bench` | All checks passed | 0 |
| `ruff format --check src tests bench` | 90 files already formatted | 0 |
| `pyright` | 0 errors, 0 warnings | 0 |

Frozen-contract surfaces: `git diff 5e8990c~1..2cd51ea --name-only` over `bench/`, `tests/fixtures/`, `src/soul_knowledge/{scoring,retrieval}.py`, `docs/contracts`, `docs/mathematics` → **0 files**. Kontrak beku Task 3A (fixtures/formula/threshold) untouched; suite green covers its tests.

## Probe methodology

Non-vacuity was proven two ways: (1) my own wire-level probes executed against **pre-fix worktrees** (`/tmp/sub23-pre-f`=94a3321, `-r`=5e8990c, `-l`=4b4286c, `-t`=c5792f9) via `PYTHONPATH` isolation (import path verified per run), and (2) the commits' own new regression tests run against the pre-fix code with pytest config neutralized (`-c /dev/null`, after catching that the repo's `pythonpath=["src"]` ini option silently re-bound the first run to the fixed tree — all RED results below are from the corrected setup).

---

## Findings-by-finding verdict

### F1 (loopback CSRF + arbitrary-path ops) — CLOSED, root cause fixed
- **RED (94a3321, live wire)**: `POST /v1/ops/backup` `text/plain` → **200, file written**; absolute path outside any root → 200 written; `..`-traversal → 200 written; loopback request without key while a key is configured → **200**.
- **GREEN (2cd51ea, live wire)**: `text/plain` → **415**, no file, handler never reached; absolute-outside → **400 PATH_ESCAPE**; `../../../../tmp/...` → **400 PATH_ESCAPE, no file written** (the one `file_written: True` reading in my first post-fix run was a stale artifact from the pre-fix run — re-probed clean: 400, no file); loopback without configured key → **401**, with key → 200; in-root backup `"backups/ok.db"` → **200** (non-vacuous positive control).
- Their `test_wave2_security.py` vs 94a3321: **12 failed / 2 passed**; the 2 passes are the positive controls (charset variant, keyless loopback) — correct non-vacuous structure.
- **(c) ops_root soundness**: default = the store's directory (exists by construction); `resolve_within_root` resolves the root `strict=True`, follows symlinks in every existing component, and fails closed on `..`/absolute escapes; `ops_root=None` refuses backup/restore outright; CLI `--ops-root` wired. Assessment: **safe, not escapable** from the API surface. TOCTOU window after resolve requires write access inside ops_root itself (same privilege domain as the DB).
- Fix is at the right layer (boundary middleware + dispatch path confinement); fail-closed trade-off (key gates loopback/unix too) is deliberate, documented, and safe because the CLI dispatches in-process.

### F2 (unix socket 0666) — CLOSED
- RED: umask 0 → socket **0o666**, anonymous local connect reaches the app. GREEN: umask 0 → **0o600**. Pre-binding + `os.chmod` before `listen()` + fd handoff to uvicorn (`uvicorn.Config(app, fd=...)`) leaves no world-writable *listening* window (between `bind()` and `chmod` the socket is not yet listening → `ECONNREFUSED`; not exploitable).

### F3 (MCP `--transport http` dead `--api-key`) — CLOSED
- RED (94a3321 subprocess, real uvicorn): POST without key → **406** (MCP app reached, no auth). GREEN (2cd51ea): without key → **401**; with key → 406 (reaches the app — non-vacuous). The http branch now wraps `streamable_http_app()` in the same `BoundaryMiddleware` (shared, no duplicated auth logic — renamed and exported from `http_api`).

### F4 (body cap after buffering; chunked bypass; no read timeout) — CLOSED with one Minor residual
- RED: chunked over-cap body → **no response before body end** (server consumed everything); silent dribble held **≥8 s**. GREEN: chunked over-cap → **413 before the final chunk** (cut at cap+1); silent dribble → **408 after exactly the configured timeout**.
- **Residual (Minor)**: the timeout is **per-read**, not total. Probed: dribbling 1 byte every 0.5 s against a 1.0 s timeout held the connection for the full 5 s probe window and only died 1.0 s after the last byte. Memory is now hard-bounded (cut at cap+1), so this is fd/task occupancy only, not the original memory finding — a slow-drip attacker can still pin connections indefinitely. A total-body deadline would close it. File: `src/soul_knowledge/http_api.py` (`BoundaryMiddleware.__call__`, `asyncio.wait_for(receive(), timeout=self._body_timeout_seconds)`).

### F5 (INTERNAL envelope leaks raw exception text) — CLOSED
- RED: forced untyped error → 500 `"Cannot operate on a closed database."` on the wire. GREEN: same fault → 500 `"internal error"` (fixed string), detail goes to server log via `logger.exception`. Typed errors keep redacted messages; CLI (local operator surface) intentionally unchanged. Root cause (catch-all reflection), not the symptom.

### F6 (API key in argv) — CLOSED
- `--api-key-env NAME` on both CLIs, mutually exclusive with `--api-key`; unset/empty variable fails closed (exit 2, `CLI_USAGE` envelope — probed); env value reaches `serve()` as `api_key` (probed via mocked `serve`: `rc 0, api_key='hunter2'`); option absent pre-fix (grep of 94a3321 — RED by construction). `--api-key` help now documents the argv exposure.

### R1 (read surfaces unredacted) — CLOSED
- RED (5e8990c): node summary `Rollback drill; contact admin@example.com for access` → `get_node` returned it **verbatim**. GREEN: `contact [REDACTED:email address] for access`. Same wrapper applied to `_result_node`, `_node_view` (summary/provenance/context_tags), `_result_node_from_node`, `_query` provenance — single helper `_redacted_content`, single pattern source (`security.redact_text`), byte-identical on clean input (frozen token-budget contract safe).
- Their `test_audit_wave1_residual_probes.py` vs 5e8990c: **8 failed / 2 passed**, passes = positive controls (clean-text parity, normal imports). Non-vacuous.

### R2 (importer uncontained/unbounded reads) — CLOSED
- RED (5e8990c): symlink `linked.md → /tmp/...-outside.md` **IMPORTED (escape followed)**; 1 MiB+1 file **IMPORTED (unbounded)**. GREEN: symlink → `PathEscapeError` before any byte is read; oversize → typed `OversizedPayloadError` naming the cap; stat-then-read re-check closes the grow-mid-read race; normal + in-root-symlink imports still work (positive control, both trees). Right layer; mirrors `SourceRegistry._scan`'s single-file rule.

### L1 (mutation audits: null correlation/projection_outcome, duration_ms=0) — CLOSED
- Their `test_audit_wave2_chain.py` vs 4b4286c: **8 failed / 2 passed** (passes = pre-existing approval-gate test + a mechanism-presence test). Non-vacuous.
- **Live verification (2cd51ea)**: walked log_event → propose → apply → rollback; every final audit carries `correlation_id` (= invocation id), `projection_outcome="appended"`, measured `duration_ms` (3–4 ms, no longer hardcoded 0), and `result_references`. Failure path uses the same helpers (`failure_outcome`). Shared helpers in `audit.py` — deduplicated, right layer.

### L2 (apply_improvement audit not linked to its domain event) — CLOSED
- Live: apply's final audit `linked_domain_event_id` resolves to a real domain event (verified against `event_log`), as do all sibling mutations. `merge_nodes` links its `NODE_RETIRE` too.

### L3 (spec 7.9 response fields) — **NOT CLOSED at the wire (Important)**
- `contracts.py` gained the fields; `ProposalRecord`/`ImprovementReceipt`/`MergeReceipt` carry real values at the module boundary (tested). **But** `KnowledgeService.propose_improvement` (`service.py:1191`), `apply_improvement` (`service.py:1236`) and `rollback` (`service.py:1285/1311`) never pass them — probed live: all three responses return `domain_event_id=None, audit_event_seq=None, node_version=None, knowledge_seq=None`. `_meta_after` supplies no `audit_event_seq` either.
- The regression test `test_response_models_expose_spec_7_9_fields` is **schema-level only** (hand-constructs models with values) — it cannot catch the missing service wiring. The recovery doc discloses this ("None until the service layer wires them — service.py is outside this repair's scope"), but spec §7.9 binds the **response**, and every adapter serializes these models verbatim, so the finding effectively remains open on the wire. Fix is small: pass `receipt.domain_event_id/node_version/knowledge_seq` and the final audit `event_seq` through at the three call sites.

### T8-1 (sampling/elicitation lines in hermes.md) — CLOSED
- Both config lines and their justification paragraph removed from `docs/integration/hermes.md`; replacement prose states the entry must not configure them. Literal brief satisfied.

### Relearn backup (wave-1 residual) — CLOSED with one Minor regression
- `_verified_backup` now delegates to `backup_protected_artifacts` (online SQLite backup API with `quick_check` + event-count + chain-head verification, `CURRENT` pointer staged and hash-checked, generation artifacts verified against **manifest-declared** hashes, single atomic rename). New `test_relearn.py` vs 4b4286c: `test_apply_takes_verified_atomic_backup` **fails** (RED); the full file passes on 2cd51ea.
- **(b) byte-exactness question**: the rollback tests still prove byte-exact restore — now bound to the **verified backup's recorded hashes** (plus graph bytes and the `CURRENT` pointer, both asserted post-rollback), not to the pre-relearn live file bytes. That is inherent to the online backup API (not byte-identical to a live WAL-mode DB) and matches the contract as written ("restored sha256 == backup manifest sha256"); content equivalence to the live DB is covered inside `backup_store` (quick_check/event-count/chain-head). **Not a weakening of the contract** — but note `test_rollback_restores_exact_pre_relearn_state` passes on both pre- and post-fix trees, i.e. it guards the invariant rather than the new mechanism (the new mechanism is pinned by the RED tests above).
- **Minor regression**: the relearn `manifest.json` is now written **after** `backup_protected_artifacts` has already atomically activated the backup directory (`relearn.py`, `(final / "manifest.json").write_text(...)` after the call). Pre-fix it was staged *inside* the temp dir before the rename. A crash in that window leaves an activated backup with no manifest → rollback fails closed (availability, not corruption). Stage the manifest via the helper or accept-and-document.

### T10-1 (Opsi A summary enrichment) — CLOSED; two observations
- **RED (c5792f9)**: labels are heading-only (`first_sentence_published: false`, `term_digest_published: false`). **GREEN (2cd51ea, own probe)**: `Alpha Section — TermAlpha; TermBeta FirstSentenceMarker ends here.` — digest terms + exactly the first sentence published; **second/third sentences absent**; **gloss text absent** (only the bold-lead term, never its body); email → `[REDACTED:email address]`; two rebuilds byte-identical (`same_hash: true`); source drift → degrade to heading-only (`after_drift_first_sentence_present: false`); cap enforced against whole fragments only (no mid-word cuts; `max_label_len` bounded by 256).
- **(d) leak ceiling**: no raw body text beyond "heading + digest-of-term-leads + first sentence" is published — probed with marker sentences, gloss markers and PII. **Observation 1**: the defined-term digest collects bold leads from the *entire* section, which exceeds the ruling's literal "heading + kalimat pertama". The leads are mini-headings (label-like), sanitized and 256-capped, and the recovery doc discloses the shape openly — but strictly it is content beyond sentence one; operator confirmation of the digest is recommended (quality data in the doc shows the digest carries most of the routing gain).
- **Observation 2**: 2-segment absolute paths survive unmasked (`/etc/passwd` appeared verbatim in a published label; `/var/log/app/secret.log` was masked). The masking regex intentionally mirrors the read-model validator's rule (`(?:[\w@.+-]+/){2,}` = ≥3 segments), so this is **consistent with the pre-existing portability policy**, not a regression — but the docstring "absolute POSIX / drive paths may never appear in a published artifact" overstates the invariant.
- **(a) test_service.py fixture change**: the marker moved to the *second* sentence and a first sentence was added; assertions unchanged. The test still pins the real contract (raw body beyond the published first sentence never leaks) and now implicitly exercises the boundary — the first sentence *is* published while the marker must not appear. It no longer guards the first sentence itself, which is exactly what Opsi A sanctions; first-sentence-only behavior is pinned by the new projection tests. **Acceptable, disclosed; not a stealth weakening.**
- **Measured claims reproduced independently** (fresh bench run, repeats=1, `/tmp/sub23-review`): mean quality **0.4139**, accepted **4/24**, max system payload **993/1024 tokens** (budget holds), q06 **0.5 @ 412 tokens**, bench exit **1** — all exactly as documented, including the honest residual that the parity-vs-raw-corpus gate is structurally unreachable (Opsi C, out of ruling). Live routing probe: q03→P1 ✓, q06→P2 ✓, **q07→P7 (expected P2)** — matches the disclosed residual (P7 corpus file is in the case's own `source_files`; fix would require forbidden per-question hardcoding or breaking the frozen 256 cap).

### R2 (write-side publish cap) — CLOSED; honest scope
- RED (c5792f9): 70 000-char node summary accepted by `log_event`, then `rebuild()` → **bare `OversizedPayloadError`** from `security.sanitize_text`. GREEN: typed `OversizedArtifactError` naming node+field (`node 'n-huge' field summary holds 70000 chars…`), raised eagerly before assembly; artifact-level caps at build and at the write point; `CURRENT` untouched in both trees (pre-fix was already fail-closed, only untyped — the recovery doc states this accurately, no inflated claims).

---

## Architecture & craft assessment
- Fixes land at the right layers: boundary middleware (shared between the JSON API and the MCP http transport — no auth-logic duplication), dispatch-path confinement (single `_resolve_ops_path`), shared audit-outcome helpers (`audit.py`) instead of three hand-rolled outcomes, reuse of the Task 9 `backup_protected_artifacts` instead of the inline relearn reimplementation (removes a real duplication).
- All solutions deterministic: no models, no wall-clock content (measured `duration_ms` is metadata, not identity), enrichment is a pure function of store + hash-verified source bytes.
- Error sanitization is consistent (typed errors redacted; INTERNAL fixed-string, parity with MCP).
- Minor: `BoundaryMiddleware._authorize_local` re-implements the digest-compare from `security.authorize_request` (justified by the loopback early-return semantics; a `gate_loopback=` flag on the shared function would deduplicate).

## Breakage check (frozen contracts)
- Frozen corpus, token-budget fixtures, access-policy fixtures, scoring/retrieval source: **0 changes** in range.
- Full suite 620 passed incl. Task 3A contract tests, matrix contract tests, token-estimator parity, and the MCP parity tests.
- `test_response_never_contains_raw_corpus_text` and `test_reads_never_touch_the_raw_corpus` both green; enrichment does not move raw corpus text into read paths beyond the sanctioned summary channel (read paths still only touch the projection — verified by the untouched second test).

## Verdict: **NEEDS FIX** (1 Important, 2 Minor, 3 observations)

1. **Important — L3 not closed on the wire** (`src/soul_knowledge/service.py:1191, 1236, 1285, 1311`): spec 7.9 mutation responses still return `domain_event_id/audit_event_seq/node_version/knowledge_seq = None` (probed live on propose/apply/rollback). Module receipts carry the values; the service never forwards them, and the regression test is schema-level only. Wire the four fields (and `audit_event_seq` from the final audit) into the three response constructors; extend the test to assert values end-to-end via the service.
2. **Minor — F4 residual** (`src/soul_knowledge/http_api.py`, `BoundaryMiddleware`): body timeout is per-read; sub-timeout dribble holds a connection indefinitely (probed: 5 s window against a 1 s per-read timeout). Memory is bounded, so impact is fd/task occupancy. Consider a total-body deadline.
3. **Minor — relearn manifest write no longer atomic** (`src/soul_knowledge/relearn.py`, `_verified_backup`): `manifest.json` is written after the backup dir is activated; a crash leaves an activated-but-unusable backup (fails closed). Pre-fix it was staged pre-rename.
4. Observation — T10-1 digest exceeds the ruling's literal "heading + kalimat pertama" (term leads from the whole section); disclosed, sanitized, capped, and carrying most of the routing gain; recommend explicit operator confirmation.
5. Observation — 2-segment absolute paths (`/etc/passwd`) pass unmasked into enriched labels; consistent with the validator's pre-existing rule but the docstring overstates the invariant.
6. Observation — `PATH_ESCAPE` error messages disclose the ops_root absolute path to callers; acceptable for a local authenticated surface, noted for completeness.

Everything else (F1–F3, F5, F6, R1, R2-importer, L1, L2, T8-1, T10-1 containment, R2 publish cap) is **ADDRESSED** — root causes, not symptoms, with non-vacuous probes proven RED against pre-fix code and GREEN on 2cd51ea.

## Evidence index
- Gates: fresh worktree `/tmp/sub23-review` @ 2cd51ea (pytest 620 passed/1 skipped; ruff check/format clean; pyright 0/0).
- Probes: `/tmp/sub23_probe_http.py` (F1/F4/F5, both trees), `/tmp/sub23_probe_misc.py` (F2/F3/F4-residual), `/tmp/sub23_probe_t10.py` (T10-1 containment), `/tmp/sub23_probe_r2cap.py` (R2 cap), `/tmp/sub23_probe_r1r2.py` + `/tmp/sub23_probe_r1b.py` (R1/R2), L1–L3 live walk in `/tmp/sub23-l12`.
- RED runs (corrected PYTHONPATH isolation): `test_wave2_security.py` vs 94a3321 → 12 failed/2 passed; `test_audit_wave1_residual_probes.py` vs 5e8990c → 8/2; `test_audit_wave2_chain.py` vs 4b4286c → 8/2; `test_relearn.py` vs 4b4286c → 1 failed/19 passed. All pre-fix passes are the documented positive controls.
- Bench reproduction: `/tmp/sub23-review/bench/results/ledger-20261025T192948Z.json` (mean 0.4139, 4/24, max 993 tokens, exit "failed" as documented).
