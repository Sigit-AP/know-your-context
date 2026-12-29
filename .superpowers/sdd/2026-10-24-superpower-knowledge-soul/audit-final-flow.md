# SUB-37a — Audit FINAL: flow & korektur end-to-end (adversarial, read-only)

- **Date**: 2026-10-26 ~02:00–04:00 UTC — **Auditor**: SUB-37a (final, read-only, adversarial)
- **Target**: `feature/superpower-knowledge-soul` @ `51565d3`, fresh worktree `/tmp/sub37a-wt`, fresh `uv sync --frozen` venv. Repo tree untouched; probes in `/root/.hermes/cache/scratch/sub37a/` (p1_lifecycle.py, p2_concurrency.py, p3_error_paths.py, p4_determinism.py, p5_state_machine.py, p6_watcher_seam.py + logs).
- **Method**: fresh-worktree gates; full lifecycle driven across **real** surfaces (CLI subprocesses, real uvicorn HTTP servers, real MCP stdio sessions via the official client); two-process concurrency on one store; thread storms; SIGKILL mid-flood; relearn offer→approve→rollback; systematic fuzz of all 14 operations × 10 broken inputs × 3 surfaces; 3× from-zero determinism with PYTHONHASHSEED variation; 22 illegal-transition probes. All prior wave 1–3 reports + 4 reviews read first; only seams not previously crossed were attacked.

## Base gates (fresh, worktree @ `51565d3`)

| Gate | Result |
|------|--------|
| `pytest tests/ -q` | **732 passed, 0 skipped**, exit 0 (194s) |
| `ruff check .` | exit 0 |
| `pyright` | 0 errors / 0 warnings, exit 0 |
| `bench/run.py check` | exit 0 |
| `bench/run.py run` | exit 0, ledger `ledger-20261026T020755Z.json`, 24/24, both case-debt notes printed |

## Verdict: **NEEDS PATCH** — 4 Important + 5 Minor findings

The ten-operation lifecycle itself is sound: the full chain import→query→log_event→record_outcome→evaluate→review→propose→apply→rollback→backup→restore→rebuild→SIGKILL-recovery→relearn offer→approve(RESET)→rollback ran green across all three surfaces with a verifying hash chain (P1, 0 findings). Two-process concurrent writers + readers: 80/80 writes durable, exactly-once, chain intact (P2-C1). Idempotency is exact across surfaces (replay + typed `IdempotencyConflict` on key reuse with a different payload). Determinism holds: three from-zero pipeline runs (one under `PYTHONHASHSEED=1`) produced **byte-identical** projection artifacts (12/12 files); event payloads differ only in random `event_id` + timestamps (by design). Every fuzzed error on every surface was typed — with two structural exceptions below.

The failures concentrate exactly where the operator asked to look: the *jahitan* (seams) — ops/restore vs the live store, the ops/rebuild watermark parameter, the publish cap vs unbounded writes, the watcher path vs the relearn gate, and the relearn lifecycle vs the shipped surfaces.

---

## Findings

### F-1 (Important) — `ops/restore overwrite=true` onto the LIVE store path succeeds and produces a chimera: the restore silently does not restore, and the live handle half-breaks

- **Where**: `src/soul_knowledge/http_api.py:401-407` (`_call_restore` — no guard against `dest == stack.store.db_path`); `src/soul_knowledge/backup.py:153-165` (`_copy_into` os.replaces the main file but leaves the live `-wal`/`-shm` untouched).
- **Probe** (exit 0): backup at n1 → write n2 → `restore_store(b, live_path, overwrite=True)` → inode replaced, **WAL left live** → fresh connections replay the old WAL over the restored file (on disk: `domain nodes= ['n1','n2','n3']` — the "restore" regressed nothing); the stack's own handle then raises **untyped** `sqlite3.OperationalError: no such table: event_log` on read while a write through it returns success.
- **Via surface** (P3-A3, live HTTP): `POST /v1/ops/restore {"backup_path":"b1.sqlite3","dest_path":"soul.sqlite3","overwrite":true}` → **HTTP 200** with a `BackupReceipt` whose `event_count`/`sha256` describe the pre-rename temp copy, not the final visible state. Health afterwards reads `ok:true` (fresh connection) while the service handle is incoherent.
- **Why it matters**: the operator believes a recovery happened; it didn't; subsequent handle behavior is split (writes "succeed", reads crash untyped). Worst possible signal for a recovery operation — same failure class as wave-3 W3-1, one layer down.
- **Fix direction**: refuse restore when `os.path.samefile(dest, store.db_path)` (fail-closed typed `BackupError`); or require a stopped service + checkpoint-and-remove of `-wal`/`-shm` before replace.

### F-2 (Important) — `ops/rebuild upto_knowledge_seq` in the future writes a manifest that lies about coverage → the read model freezes silently and permanently (survives clean restarts)

- **Where**: `src/soul_knowledge/projection.py:1009` (`watermark = ... if upto_knowledge_seq is None else upto_knowledge_seq` — no clamp/validation against the store's real watermark); `src/soul_knowledge/service.py:307-311` (`_try_snapshot` accepts the snapshot when `manifest.watermark >= required`); `src/soul_knowledge/audit.py:195-197` (startup repair only runs when stale journals exist).
- **Probe** (exit 0): `dispatch(stack, "rebuild", {"upto_knowledge_seq": 10**9})` → receipt + manifest claim `source_knowledge_high_watermark: 1000000000` (store: 21 events). Then `log_event` a new node → `get_node` for it → `NodeNotFound: node 'post-lie' is absent from the active projection` — the read path never triggers repair because the manifest's lie satisfies every staleness check. A clean process restart does **not** heal it (no stale journals → no repair).
- **Impact**: any operator (or script) passing a future/typo'd `upto_knowledge_seq` freezes the served knowledge indefinitely with every response looking current. Reachable via CLI + HTTP.
- **Fix direction**: reject `upto_knowledge_seq > store.knowledge_high_watermark()` (typed 400), or clamp to the real watermark.

### F-3 (Important) — Unbounded write growth meets a hard 64 KiB artifact publish cap → permanent total read outage with no shipped recovery

- **Where**: `src/soul_knowledge/projection.py:122` (`ARTIFACT_MAX_BYTES = 64 * 1024`, every published artifact incl. `graph.json`); no override is wired into `build_stack` (`http_api.py:197-218`), the CLI, or the MCP server; `log_event` has no corresponding growth bound.
- **Probe** (P2-C3, exit 0): after ~230 accumulated `log_event` nodes, every repair/rebuild fails with typed `OversizedArtifactError: artifact graph.json is 77117 bytes, over the 65536-byte publish cap`; from then on **all** reads fail (`_snapshot` → repair → OversizedArtifactError → 503/typed error, forever). `get_node` post-relearn-rollback wedged the same way.
- **Calibration**: the *frozen production corpus alone* already publishes `graph.json` = **33,186 bytes — 51% of the cap**. Roughly a doubling of the corpus, or a few hundred operator `log_event` nodes, crosses it irreversibly.
- **Fix direction**: raise/partition the cap (per-artifact budget that scales with node count), surface `max_artifact_bytes` as a configured value, and/or bound write-side growth; at minimum document the hard ceiling and add a health check that warns at e.g. 80%.

### F-4 (Important) — The documented corpus-change path (watcher → update pipeline) bypasses the relearn gate entirely; and the relearn lifecycle is not operable from any shipped surface

Two halves of one broken seam (spec 13.3 + 13.5):

- (a) `update_from_changes` (`src/soul_knowledge/update_pipeline.py:67`) re-imports via `registry.observe` (`source_registry.py:313-324`), which inserts the changed corpus as a new `CURRENT` version **without emitting a RelearnOffer and without setting RELEARN_PENDING** — that is `detect_change`'s job (`source_registry.py:412+`) and the pipeline never calls it. Probe P6 (exit 0): watcher-driven change → `relearn_state=None`, `active()` baseline **silently flipped** to the new unapproved version; old-version evidence silently falls out of `compatible_source_version_ids` (scores quietly zero). Spec 13.3: *"the system emits a deterministic RelearnOffer and sets RELEARN_PENDING … No operator decision means no change"* — violated on exactly the path spec 13.5 names for doc changes.
- (b) The relearn happy path (offer → preview → approve → apply) is **unreachable from all three shipped surfaces**: CLI/HTTP expose only the 10+4 operations (rollback accepts `relearn_id`), MCP exposes the 10 tools; `RelearnApproval` cannot be presented anywhere, and the `offer_id` an approval must name is not retrievable via any surface. `relearn_pending` is visible only on `knowledge.review` responses (`contracts.py:604`) — query/evaluate/health/MCP-resources never flag it. P1 drove approve via raw Python; an operator with only the shipped CLI/HTTP/MCP cannot perform the spec's "explicit operator decision".
- (c) Compounding: `SourceWatcher`/`update_from_changes` have **zero production wiring** (no serve loop, CLI command, or cron references them — grep-confirmed; same dead-in-production class as wave-3 W3-10).
- **Fix direction**: pick one — wire the watcher through `detect_change` (offer-gated), or delete the watcher path and document import as operator-explicit; add a relearn status/approve surface or document the Python runbook.

### F-5 (Minor) — `BackupError`/ProjectionError family surface as envelope code `INTERNAL`; HTTP then replaces the message with "internal error"

- **Where**: `backup.py:58` (`BackupError(RuntimeError)` — not a `StoreError`), `projection.py:144-164` (`ProjectionError` family incl. `ProjectorBusy`, `ShrinkGuardError`, `OversizedArtifactError`), `http_api.py:584-609` (`error_envelope` fallback → `INTERNAL`), `http_api.py:891-896` (code==INTERNAL → wire message replaced by fixed "internal error").
- **Probes** (live HTTP, exit 0): restore-onto-existing-without-overwrite → **HTTP 400 `{"code":"INTERNAL","message":"internal error"}`** (the useful "pass overwrite=True" guidance is sanitized away; note status/body incoherence: `_STATUS_BY_TYPE["BackupError"]=400` fires while the envelope claims INTERNAL). Concurrent `ops/rebuild` loser → **HTTP 500 `INTERNAL`** for what is a typed `ProjectorBusy` busy signal (should be 409/503 retryable).
- **Note**: the *fuzz* sweep itself was clean — all 14 ops × 10 broken inputs × CLI/HTTP + 10 tools × 5 bad args × MCP produced typed non-INTERNAL envelopes (0 findings). The INTERNAL leaks are confined to this class-hierarchy gap.

### F-6 (Minor) — Rollback to the *current* version succeeds as a no-op revision that flips lifecycle status to `rollback`

- **Where**: `improvement.py:725-732` — no `to_version == current` guard. Probe P5-T11: `rollback {"node_id": X, "to_version": <current>}` → `status=rolled_back`, version bumps, content unchanged, `lifecycle_status` flips to `rollback` with zero content change. Also repeatable: a second target-less rollback appends another identical-content revision (P1 step 10b). Typed and audited, but a status mutation with no content change pollutes the review state machine's inputs.

### F-7 (Minor) — Reader starvation + rebuild amplification under sustained writes

- P2-C2 (exit 0): 4 writer + 6 reader threads on one service → **112 read errors, all typed `StaleProjectionUnavailable` (503)**. Each stale read triggers a full synchronous `repair_if_stale` rebuild (`service.py:336-343`, exactly one retry per spec 7.6); under a continuous write stream the watermark moves during the rebuild, so every read pays a rebuild and still 503s. Fail-closed and typed, but availability under sustained writes is effectively zero and the projector rebuilds continuously. No cooldown/backoff between reader-triggered repairs.

### F-8 (Minor) — POST `/v1/ops/health` always returns HTTP 200, GET `/v1/health` maps ok→200/503

- `http_api.py:850+` (`_handle` returns 200 unconditionally) vs `:818-820`. Probe P1 (post-crash): `ops/health` → `200 {"ok": false}` while GET on the same stack → 503. Monitoring wired to the wrong verb sees green during degraded states.

### F-9 (Minor, informational) — After SIGKILL mid-write-flood, restart leaves health red until the first read

- Startup recovery (`recover_incomplete`) skips projection repair when no journal is older than 300s (by design — fresh journals may belong to live invocations), so a freshly restarted server reports `ok:false` (`projection_watermark:false`, watermark 25 vs 120) until the first read lazily repairs (verified: first query post-restart → 200 → health green). Behavior is correct and self-healing, but the gap is invisible in `docs/operations.md` ("Run readiness before accepting traffic" doesn't mention the lazy-repair window).

---

## Verified-clean areas (negative results, probed)

- Full lifecycle cross-surface (P1): 20-step chain, exit 0, final `verify_chain ok=True checked=178`.
- Cross-surface idempotency: same key replayed CLI→HTTP returns `idempotent_replay=true`; key reuse with a different payload → typed `IdempotencyConflict` (fail-loud).
- Two service processes on one store: 80 concurrent writes, 0 lost, 0 duplicate domain events, chain intact (P2-C1; an earlier "duplicate" signal was probe artifact — recount by `kind='domain'` shows exactly-once).
- Relearn under live query load (P2-C3/C3b): apply + rollback with 4 concurrent readers — 0 untyped errors; rollback receipt `verified=True`; service handle stays coherent (in-place reopen from W3-1 fix holds under thread concurrency).
- Backup during write flood (P2-C4): 3 backups, all `quick_check ok`, 0 writer errors.
- State machine (P5): 22 illegal transitions — all typed fail-closed (`VALIDATION_ERROR`, `NODE_NOT_FOUND`, `UNKNOWN_RELEARN`, `IMPROVEMENT_NOT_FOUND`, `PROPOSAL_INVALID`, `LIFECYCLE_ERROR/VersionConflict`, `OperatorDecisionRequired`, `NoPendingRelearn`, "already rolled back"); apply-twice, stale-base apply, wrong-offer approve, apply-after-clear, rollback-twice all refuse correctly. `preview` is read-only. T12–T15 (query/evaluate/review/log_event during RELEARN_PENDING) verified as **correct** behavior — the operator-approved old baseline keeps serving; review flags `relearn_pending=true`.
- Determinism (P4): 3 from-zero runs byte-identical across all 12 artifacts incl. a `PYTHONHASHSEED=1` run; 71/71 events chain-verified per run.
- Error fuzz (P3-B): 14 ops × 10 broken payloads × {CLI, HTTP} + 10 tools × 5 bad-arg sets × MCP-stdio → every failure typed, no non-JSON CLI envelope, no MCP `isError:false` on broken input, no stack trace on any wire.
- Crash recovery (P1 step 14): SIGKILL during a 65-write flood → restart → journals reconciled, lazy repair on first read, final chain verifies.

## Suggested patch order

1. F-1 (restore-over-live samefile guard) + F-2 (clamp/reject future `upto_knowledge_seq`) — both are silent-integrity-loss on operator-reachable ops routes.
2. F-3 (publish cap vs growth) — needs a design decision (raise cap / partition / bound writes); at minimum a health warning threshold.
3. F-4 (relearn gate: wire watcher through `detect_change` or remove the watcher; decide the operator approve surface).
4. F-5 (make `BackupError`/`ProjectionError` subclasses of the typed hierarchy or extend `error_envelope`; map `ProjectorBusy` → 409/503 retryable).
5. F-6/F-7/F-8/F-9 minors.
