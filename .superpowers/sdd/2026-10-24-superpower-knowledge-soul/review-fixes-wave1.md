# Review — audit wave-1 fix commits 87d6fdf + beca29c (SUB-14)

Scope: `git diff c410fa4..e1835b8` (commits `87d6fdf` F1/F2/F3, `beca29c` F4/F5/F6 + Task 9, `e1835b8` .gitignore chore). Read-only re-review; evidence line numbers are at `e1835b8`. Probes: `/tmp/sub14_f3_probes.py` (re-runnable, runs against committed code). Baseline gates run in a pristine `git worktree` at `e1835b8` (live tree carries other agents' WIP test files; src/ is untouched).

## Verdicts

| Finding | Verdict | Evidence |
|---|---|---|
| F1 — RESET quarantine excluded from scoring | **ADDRESSED** (verified, no patch needed — wiring pre-landed in `3a90f51`; `87d6fdf` adds the regression probe) | `service.py:187-198` (`_evidence_scope = _relearn_scope` → `ScoreEngine(evidence_scope=…)`); `scoring.py:753-765` (`_in_scope` fail-closed). Probe: post-RESET wired service returns P=M=E=`0.000000000000`, U=`1.000000000000`; the same store scored with `ScoreEngine(store, evidence_scope=None)` returns P=`0.7775…` — the probe is **non-vacuous** (fails if wiring is removed). `test_f1_reset_quarantined_evidence_is_excluded_from_scoring_and_recommendations` passes. |
| F2 — relearn apply retry after success | **ADDRESSED** | `relearn.py:454` replay lookup runs *before* `_pending_offer()`; `_replay_receipt` (`relearn.py:523-583`) rebuilds the original receipt (`idempotent_replay=True`, same `relearn_id`/`offer_id`/carry sets) and audits the retry as its own invocation. Key bound to a non-relearn write → `IdempotencyConflict` (`relearn.py:547`); mode mismatch → conflict (`relearn.py:551`). `test_f2_*` both pass. |
| F3 — idempotency-key collision silently drops writes | **ADDRESSED** | `store.py:85` `IdempotencyConflict`; `store.py:159-168` retry-stable fingerprint (strips `event_id`/`occurred_at`/`source_version_id` + node `created_at`/`updated_at`/`version`/`source_version_id`/`provenance`); `store.py:450` fail-loud raise; `store.py:502-530` journal-agreement fallback (≥2 journaled invocations under the key carrying one identical `request_hash`). FP/FN probes below. |
| F4 — validator secret shapes narrower than security.py | **ADDRESSED** | `read_model_validator.py:66-69` deletes the private `_SECRET_RES`; the scan iterates `security.SECRET_PATTERNS` (`read_model_validator.py:263`), now exported as the single source of truth (`security.py:121-137`) — covers JWT `eyJ…`, `bearer …`, `github_pat_`, Slack `xox[baprs]`, private-key blocks, credential assignments. Probes: tampered artifacts fail validation; secret-shaped summaries make `rebuild()` raise `ProjectionValidationError` with nothing activated. Residual (documented, Agent-2's lane): `service.get_node` still returns legacy raw content unredacted. |
| F5 — corpus symlink escape | **ADDRESSED** | `source_registry.py:194-210` — every `rglob` candidate resolved via `security.resolve_within_root`; escapes are skipped, named, and fail the whole scan closed with `PathEscapeError` (`registry.active()` stays `None` in probe). In-root symlinks still scan (`test_f5_in_root_symlink_still_scans`). Single-file observes contained too (`source_registry.py:186-188`). Residual (documented): `importer.py:156` unbounded direct `read_bytes()` — flagged for coordinator. |
| F6 — bidi/zero-width raw in published artifacts | **ADDRESSED** | `projection.py:285-301` — label/summary, `source_file`, provenance and context tags pass through `security.sanitize_text` at publish; probe confirms U+202E/U+200B/C0 absent from `graph.json`/`graph.html`/`GRAPH_REPORT.md`, label becomes `payload text`, validator green. Documented behavior change: the 64 KiB fail-closed cap now applies at publish (see residual R2 below). |
| Task 9 (a) matrix rows 25/36/40 | **ADDRESSED** | Named tests exist and pass: `test_operations.py::test_pre_apply_backup_is_verified`, `test_security.py::test_no_db_sink_and_no_credentials_on_argv`, `test_security.py::test_containment_caps_and_generation_secret_scan`; matrix `docs/research/graphify-feature-matrix.md` rows annotated `yes` + dated Task-9 verification note (line 116). |
| Task 9 (b) query-audit export | **ADDRESSED** | `observability.py:133-186` `export_query_audit` — completed query-op journals only, ordered by `audit_event_seq`, `redact_value` on every field, deterministic (live probe: two runs byte-identical, no request payloads). `test_query_audit_export` passes. Residual (documented): `docs/operations.md` documentation is SUB-10's lane. |
| Task 9 (c) `backup_protected_artifacts` | **ADDRESSED** | `backup.py:244-…` — live probe: sqlite (online backup) + `CURRENT` pointer + 7 manifest-hash-verified generation files, staged and activated in one shot; `verified=True`, pointer rotation across two backups works. Residual (documented): `relearn.py:_verified_backup` still omits the `CURRENT` copy — one-line closure for the coordinator. |
| F7 — size/bind policy unwired | **ADDRESSED at `c410fa4`** (verified by SUB-12, re-confirmed) | `http_api.py` wires `assert_bind_allowed`, `authorize_request`, payload cap, `redact_text`. No action claimed in the fix commits; no regression found. |

## F3 hybrid — false-positive / false-negative probes (`/tmp/sub14_f3_probes.py`)

**Can a legitimate retry be rejected (false positive)? — No case found.**

- **FP-A** `SeedImporter.ensure_roots` + `import_file` across two *advancing* source versions plus one identical re-import (the exact live-tree RED scenario SUB-12 hit mid-flight): no `IdempotencyConflict`; fixed `soul:root:*` keys replay cleanly — node drift fields are stripped. **PASS**
- **FP-B** `apply_improvement` retried after success under one key: node content legitimately drifts (`from_version` advances), fingerprint differs, and the journal-agreement fallback carries it — `apply_improvement`'s request hash is `sha256({"apply": proposal_id})`, stable across retries, both invocations journaled before the write (`improvement.py:_Audited.__init__` begins the journal before `append_domain`). Retry replays the original domain event. **PASS**
- **FP-C** service-level genuine retry (`log_event`, fresh `event_id`/`occurred_at`, same content): fingerprint match → replay. **PASS**

**Can a true collision slip through (false negative)? — Only via a fabricated caller identity (residual R1).**

- **FN-A** audit's original P3 (raw `append_domain`, node upsert then evidence append under one key): `IdempotencyConflict`, write refused, `get_evidence` returns `None`. **PASS**
- **FN-B** journaled collision via the service path (two different nodes, one key): journal `request_hash`es disagree → `IdempotencyConflict`. **PASS**
- **FN-D** raw first write + journaled colliding second write: only 1 journal row → `< 2` → `IdempotencyConflict`. **PASS**
- **FN-C / residual R1**: two `apply_improvement` calls under one key with the *same `proposal_id` but different diffs* replay silently (request hash covers only `proposal_id`). **However**, through the sanctioned `propose()` flow this cannot occur: `_proposal_id` (`improvement.py:296-304`) is content-derived (hash of node_id/base_version/diff/rationale) — probed: two different diffs yield different proposal ids, and the second apply then fails loud with `IdempotencyConflict`. The slip requires fabricating an `ImprovementProposal` with a colliding caller-chosen id (bypassing `propose()`), i.e. two layers of API misuse, and the outcome is a visible `idempotent_replay=True` no-op, not data corruption. Documented limitation of the journal-agreement trust model, not a launch blocker.

## New breakage in `c410fa4..e1835b8`

- **NB-1 (real, low severity): `e1835b8` corrupts `.gitignore`** — the edit produced the line `*.sqlite3-shmbench/results/` (missing newline). Effect: `bench/results/` is **not** ignored (dozens of ledger files currently pollute `git status`) **and** `*.sqlite3-shm` lost its ignore rule (SHM sidecar files can now be committed accidentally). The chore commit fails at its own purpose. One-line fix (split into two lines). No runtime impact.

No other new breakage found in the range.

## Residuals carried (documented by the fixers, confirmed, none blocking)

- **R1** (above): journal-agreement fallback trusts caller-supplied `request_hash`; safe through all committed flows because `propose()` derives ids from content.
- **R2**: F6's publish-time 64 KiB cap can wedge the projection: the store accepts a 70 KB node summary (probed: write succeeds), then **every** subsequent `rebuild()` fails with `OversizedPayloadError` until the node is superseded — there is no write-side size guard (F7 territory: `ensure_text_size` has no write-path caller). Fail-closed and documented, but availability-impacting; coordinator should note a write-side cap as a follow-up.
- **R3**: `importer.py:156` unbounded `read_bytes()` (F5/F7 residual, documented).
- **R4**: `service.get_node` read surface unredacted for legacy rows (F4 residual, Agent-2's file).
- **R5**: `relearn.py:_verified_backup` omits the `CURRENT` copy (documented; `backup_protected_artifacts` exists as the adoptable closure).

## Gates (fresh, pristine worktree at `e1835b8`)

- Full suite: `pytest tests/ -q` → **532 passed, 30 skipped, 0 failed** (45.5 s, exit 0).
- Scoped set (`test_event_store`, `test_relearn`, `test_audit_wave1_fixes`, `test_audit_wave1_probes`, `test_operations`, `test_security`, `test_read_model_validator`) → **134 passed** (7.5 s, exit 0). Note: 134 is the actual committed collection count for those seven files; the brief's "~172" does not match committed reality.
- `ruff check` on all 12 touched files → **clean**. `ruff format --check`: 3 files would be reformatted (`relearn.py`, `observability.py`, `security.py`) — all three were already format-dirty at parent `c410fa4` (verified via `git show`), i.e. pre-existing drift, not introduced by these commits (though `relearn.py`'s new `_replay_receipt` adds one more format-dirty hunk).
- `pyright` on all 12 touched files → **0 errors, 0 warnings**.

## Overall verdict

**ALL ADDRESSED.** Every wave-1 finding (F1–F6) and all three Task-9 gaps are verifiably closed at `e1835b8` with fresh green gates. The F3 fingerprint + journal-agreement hybrid shows no reachable false positive across every committed retry/re-assertion flow and no false negative through any sanctioned caller path. Recommend the coordinator land the one-line `.gitignore` repair (NB-1) with the next commit; R1–R5 stay on the residual list.
