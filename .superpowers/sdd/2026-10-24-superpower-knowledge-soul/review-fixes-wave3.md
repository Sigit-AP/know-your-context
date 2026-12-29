# SUB-35 — Adversarial re-review of wave-3 fixes + wave-track fixes

- **Date**: 2026-10-26 ~00:55–01:20 UTC — **Reviewer**: SUB-35 (read-only adversarial)
- **Target**: `feature/superpower-knowledge-soul` @ `5112339`; fresh worktree `/tmp/sub35-head`, fresh `uv sync --frozen` venv. Pre-fix worktrees: `/tmp/sub35-pre-w31` @ `ff06e3d`, `/tmp/sub35-pre-w32` @ `b8e8357`, `/tmp/sub35-pre-ops` @ `c1165b5`, `/tmp/sub35-pre-f789` @ `560705c`, `/tmp/sub35-pre-row23` @ `eebe06e`, `/tmp/sub35-pre-task1` @ `71f7547` (uv.lock byte-identical across all commits — verified by sha256 — so pre-fix worktrees ran against the same dependency set).
- **Method**: every fix claim re-proven by (1) running the fix's own regression tests / behavioral probes against the pre-fix commit (RED) and (2) against HEAD (GREEN); then attacking the fix itself for new breakage. Probes: `/root/.hermes/cache/scratch/sub35/probe_*.py`, logs `…/sub35/*.log`. Main tree untouched.

## Base gates (fresh, `/tmp/sub35-head` @ `5112339`)

| Gate | Result |
|------|--------|
| `pytest tests/ -q` | **708 passed, 0 skipped** in 111.98s, exit 0 |
| `ruff check .` | exit 0 |
| `ruff format --check .` | exit 1 — **sole offender `docs/mathematics/scoring.md`, pre-existing drift since `724843c`** (verified present at release commit `560705c`; untouched by the fix wave; matches SUB-26/SUB-33's documented residual) |
| `pyright` | 0 errors / 0 warnings, exit 0 |
| `python bench/run.py check` | exit 0 (corpus integrity + estimator parity) |
| `python bench/run.py run` | exit 0, ledger `ledger-20261026T004352Z.json`, **24/24 accepted**, q03/q07 notes printed |

Wave-fix test files explicitly at HEAD: `test_audit_wave3_residual.py` + `test_wave3_ids_sanitization.py` + `test_audit_wave3_ops_boundary.py` + `test_wave2_track_security.py` + `test_power_loss_recovery.py` + `test_no_ai_runtime.py` + `test_dependency_policy.py` = **137 passed, exit 0**.

## Verdict: **ALL ADDRESSED** — with 2 new Minor findings (SUB-35-F1, SUB-35-F2) filed below

Every original finding is closed with RED-on-pre-fix + GREEN-on-HEAD evidence. No new breakage crosses a trust boundary; the two new findings are Minor (fail-closed content-quality / overstated-claim class), same trust prerequisite as the findings they extend.

---

## Per-finding verification

### W3-1 (Important) — relearn rollback wedge — **VERIFIED FIXED**
- RED @ `ff06e3d`: fix's regression tests fail with the exact original defect — `sqlite3.ProgrammingError: Cannot operate on a closed database` at `store.py` (2 failed, exit 1; log `red-w31.log`).
- GREEN @ HEAD: both tests pass; independent probe `probe_reopen.py` (exit 0): typed `status=restored`, `verify_chain().ok=True` immediately after rollback **and** after a subsequent new write; `knowledge_seq` monotonic across the reopen (11 → 12, no PK collision); concurrent-reader stress (6 threads × query/get_node during rollback) → **zero** `ProgrammingError`; fd count before/after 3 rollback cycles: 13 → 13 (no connection leak; `EventStore` has no `__del__`, so the transplanted connection survives the temporary `fresh` object's GC).
- Residual (accepted, typed): an invocation in flight *during* the rollback window fails with typed `UnknownInvocation` (`StoreError`) because the byte-restore removes its journal row. Inherent to state-restore semantics, fail-loud, strictly better than the pre-fix total wedge.

### W3-2 (Important) — file-scoped id collisions — **VERIFIED FIXED**
- RED @ `b8e8357`: behavioral probe (`sub33/probe_prefix.py` re-run, exit 0): 4 colliding pairs (`COLLIDE=True` ×4), e2e merge of `alpha-one.md`+`alpha_one.md` into one file node titled by the second file.
- GREEN @ HEAD: same probe publishes `alpha-2d-one` and `alpha_one` as separate file nodes with correct per-file sections.
- **Injectivity counterexample hunt (my own, not their property test)**: 20 000 adversarial-alphabet samples (`-`, `2d`, `n1`, `.`, `:`, `/`, `..`, space): 4 388 collisions, **0 outside the declared normalization equivalence** (verified programmatically: every colliding pair shares the legacy normalized stem). Crafted escape-mimicry pairs (`a-2d-b.md` vs `a_b.md`, `x.md` vs `x-n1.md`, `-2d-.md` vs `-.md`, `a:b.md` vs `a/b.md`, NFC vs NFD `café`) all distinct. The `-n<digits>` occurrence suffix is unreachable from E-images (`n` not hex) — confirmed by construction and fuzz.
- **No stale old-scheme paths**: `file_scoped_id` survives only inside the frozen generator plus the importer's legacy→injective wikilink scope index (deliberate back-compat); bench cases reference no node ids; the fresh ledger's `ceiling_node_ids` use the new scheme (`07-2d-calibration-2d-bayes`); only two historical recovery docs quote old ids (prose, frozen). Importer↔projection-replica parity: 300-doc fuzz — 44 docs show the file node missing from the replica key set (no-H1 documents); the replica branch structure is **byte-identical to pre-fix** (verified via `git show b8e8357`), so this is a pre-existing enrichment gap, not a wave-3 regression; no replica-only phantom ids (wrong-target enrichment) in 300 docs.
- Wikilink back-compat: unique legacy target resolves to the injective id (edge present in graph); legacy id shared by two live scopes → `unresolved`, never guessed; ghost → `unresolved`. Import-order dependence (linker before target → unresolved) is **pre-existing** — identical unresolved sets at `b8e8357` (verified).
- Residual (declared, inherited): `a.2..md` ≡ `a.md` — the `..`-anywhere collapse is the legacy equivalence class, kept deliberately; both are legal coexisting filenames, so a silent merge remains possible inside the declared equivalence. Documented in `importer.py:108-113`; flagged for the record, not a new defect.

### W3-3 — redact-then-strip in `_clean_sentence` — **VERIFIED FIXED**
RED pre-fix: post-clean text matched `aws access key`. GREEN: no match; strip→emphasis→whitespace→path-mask→redact-last order confirmed by reading `projection.py:298-308` + probe.

### W3-4 — redact bypass via ZWSP/fullwidth/homoglyph — **VERIFIED FIXED for Cf/Cc; see SUB-35-F2 for Zs**
GREEN: `AKIA\u200b…` (ZWSP), `AKIA\u200c…`, `AKIA\ufeff…`, `AKIA\t…`, fullwidth-colon `password：…`, Cyrillic-а `pаssword: …` all redacted / quarantined (probe E1: `view-joins=True, redacted=True, quarantine-cat='aws access key'` for every Cf/Cc separator). Quarantine now matches raw + match view (`projection.py:560-577`). Frozen bench corpus: 29/29 files byte-identical through `redact_text` (token-budget contract intact; `bench check` estimator parity exit 0).

### W3-5 — >256-char store summaries — **VERIFIED FIXED**
GREEN: 575-char summary → 251-char label, whole-word boundary, `identical_to_raw=False`, tail intact within the cap.

### W3-6 — raw newlines/tabs in labels — **VERIFIED FIXED**
GREEN: `has_lf=False has_tab=False` in the published label; whitespace collapsed to single spaces.

### W3-7 — ops-path hardlink/TOCTOU — **VERIFIED FIXED**
RED @ `c1165b5`: 10 failed exit 1 (`red-ops.log`, matches SUB-34's record). GREEN: 14/14 pass. My independent probe `probe_hardlink.py` (exit 0): legit backup+restore works on **tmpfs (/dev/shm) and ext4 (/tmp)**; hardlinked dest refused with typed `PATH_ESCAPE` (`nlink=2` in message) on both; missing dest passes; directory exempt; overwrite-restore onto existing nlink==1 file works. (overlayfs untested — host has none; `st_nlink` semantics for regular files are POSIX-standard.)

### W3-8(a) — provenance-free rubric — **VERIFIED FIXED, both sides consistent**
RED @ `c1165b5`: `test_provenance_only_term_scores_zero` + `test_q16_steel_man_hit_is_content_delivered` fail. GREEN: `rubric_scoring_text` applied to the system response (`run.py:713`) and the ceiling (`run.py:417`) — symmetric; provenance still counted in token estimation on both sides; probe: provenance-only `steelman` → 0.0, content-carried `steelman` → 1.0; ledger gate record carries the `rubric_scope` note. Fresh bench 24/24.

### W3-9 — `body_timeout_seconds <= 0` — **VERIFIED FIXED**
RED/GREEN in the ops boundary file (incl. refusal before socket bind). The TE-on-GET pin observation from the audit is unchanged — it was reported as bounded behavior with the deadline firing, not a defect; no fix was claimed.

### W3-10 — FragmentCache.prune dead in production — **VERIFIED (guard approach)**
`grep -rn "FragmentCache(" src/` → 0 instantiations; `grep -rn "\.prune(" src/` → 0. Guard test passes at HEAD and pins exactly the forbidden middle state. Decision documented (Chesterton's fence) — acceptable.

### W3-11 — vacuous external test — **VERIFIED FIXED**
RED: `git show c1165b5:tests/test_acceptance_e2e.py:1089` → body is literally `...`. GREEN: HEAD runs the real check (HEAD==`v0.22.5^{commit}`, clean porcelain, empty stash) — **1 passed, 0 skipped** on this host (not skipped).

### F7/F8/F9 (wave-2 track) — **VERIFIED FIXED**
RED @ `560705c`: 6 failed / 3 passed exit 1 (`red-f789.log`, matches SUB-28's record). GREEN: 9/9. My independent quarantine probe `probe_quarantine.py` (exit 0): plaintext-secret node absent from `graph.json`, no edge references it, `get_node` → typed `NodeNotFound`, `get_subtree` from the linked parent excludes it, `query` excludes it, one `security.projection_quarantine` audit event with category+node id only (no secret material), `verify_chain().ok`. Quarantine happens at the projection and reads go through the published snapshot (`service.py:686-688`), so no other read path can surface a quarantined node.

### Row 23 — whole-set durability / power loss — **VERIFIED FIXED**
RED @ `eebe06e` (behavioral probe `probe_row23_red.py`, exit 0): staged generation files + CURRENT pointer **never fsynced** (fsync spy: only stage dir + soul.db); crash at the activation rename → old backup **destroyed** (`exists=False`). GREEN @ HEAD: every staged file fsynced (incl. `-shm`/`-wal`) before activation; crash at the same point → old backup rolled back into place whole (12 entries). 12 crash-injection tests (`_crash_child.py`, real `os._exit(137)`) pass at HEAD within the 708.

### Task-1 deferred minors (×9) — **VERIFIED FIXED**
RED @ `71f7547`: **11 failed / 70 passed, exit 1** (`red-task1.log`) — the failing 11 are the behavioral item tests (static-scan family, dirty/unparseable entry points, import-block evidence, exotic MCP family, boundary-aware matching, matrix rows). GREEN @ HEAD: all in the 708. One honest discrepancy: SUB-30's record says "12 failed"; my RED shows 11 — the delta is `test_reachability_walk_follows_only_approved_extras`, which carries its own fixpoint-walk replica in the test file and therefore passes on pre-fix code by construction (the live lock content didn't change). Item 7's real behavioral RED is the synthetic-lock tripwire test, which is self-contained; the fix is test-infrastructure-side by design. Not a false claim, but the "12 RED" count is environment-dependent.

---

## New findings (this review)

### SUB-35-F1 (Minor) — entropy-run redaction false-positives on kebab-case paths (the project's own naming convention)
- **Where**: `src/soul_knowledge/security.py:237-254` (`_ENTROPY_RUN_RE` = `[A-Za-z0-9+/=_-]{40,}`, `-` counted as a symbol class).
- **What**: any ≥40-char lower+digit+hyphen run is redacted as `[REDACTED:high-entropy token]`. The repo's own dated-kebab paths trip it: `redact_text("see docs/superpowers/specs/2026-10-24-superpower-knowledge-soul-design for details")` → `see [REDACTED:high-entropy token] for details` (probe, exit 0). 35/55 repo docs contain at least one such run (verified programmatically: all attributable to the new entropy rule, not pre-existing patterns).
- **Impact**: a node summary or error envelope mentioning a long kebab path/slug is content-corrupted on read surfaces. Fail-closed (no leak), frozen bench corpus verified clean (29/29 byte-identical), token contract intact — but the fix doc's "clean input stays byte-identical" holds only for the pinned corpus, not for this project's natural vocabulary. Suggested direction: exclude runs whose only symbol class is `-` (kebab), or require a base64-specific symbol (`+/=_`) for the symbol class.
- **Severity rationale**: same trust prerequisite as W3-4 (corpus/field write), integrity-not-confidentiality, fail-closed. Minor.

### SUB-35-F2 (Minor) — split-secret bypass closed only for Cf/Cc separators; Zs-class (hair/thin/NNBSP/ideographic/NBSP) still evades match view, redaction, and quarantine
- **Where**: `security.py:214-226` (`_redaction_match_view` strips only `Cf`/`Cc`), `projection.py:560-577` (quarantine scan inherits this).
- **What** (probe `probe_zs.py`, exit 0): `AKIA<sep>IOSFODNN7EXAMPLE` with `sep ∈ {U+200A, U+2009, U+202F, U+3000, U+00A0}` (all category `Zs`) → `view-joins=False, redacted=False, quarantine-cat=None`. E2E: a node summary carrying `AKIA\u200a…` publishes; W3-6's whitespace collapse turns the Zs into a plain space, so `graph.json` carries the full key material split by one visible space — recoverable by whitespace-stripping, invisible to the pinned pattern.
- **Assessment**: pre-fix the artifact carried the raw Zs char (equally recoverable), so this is **not a regression** — but the recovery doc's claim that the "split-secret hole" is closed is true only for invisible (Cf/Cc) separators. A space inside a key is also weaker exfil (visually obvious). Fix direction if desired: treat `Zs` inside otherwise-secret-shaped runs as joinable in the *match view only* (keep raw output when no match).
- **Severity rationale**: same trust prerequisite and blast radius as the original W3-4 (Minor); partial-claim falsification. Minor.

## Areas attacked that HELD
- In-place reopen: lock discipline (all store access under `store._lock`; rollback holds the RLock across close→replace→reopen), no `__del__` GC hazard, no fd leak (13→13 over 3 cycles), chain continuity + seq monotonicity verified.
- Injective ids: 20k adversarial fuzz found zero collisions outside the declared normalization; escape-mimicry counterexamples all fail; importer↔replica parity equal-or-pre-existing; wikilink ambiguity fails safe.
- Hardlink refusal: legit tmpfs/ext4 backup/restore unaffected; refusal typed and message-safe (names only the caller's candidate).
- Provenance rubric: symmetric both sides; tokens still counted; ledger note present; 24/24 with identical quality/ceiling means.
- Task-1 guard hardening: all 9 items verified via RED tests + GREEN at HEAD.
