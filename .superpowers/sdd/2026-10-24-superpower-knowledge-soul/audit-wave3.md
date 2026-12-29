# SUB-31 — Adversarial audit wave 3 (post-RELEASE-GO)

- **Date**: 2026-10-25 ~23:59 UTC — **Auditor**: SUB-31 (read-only adversarial)
- **Target**: `feature/superpower-knowledge-soul` @ `560705c` (release evidence commit), fresh worktree `/tmp/audit3-worktree`, fresh `uv sync --frozen` venv. Main tree untouched.
- **Method**: re-read all 9 prior reports to avoid re-finding; attacked only new/changed surfaces; every finding has a live probe with command + observed output. Probes: `/root/.hermes/cache/scratch/sub31/probe_*.py`.

## Base gates (fresh, worktree, HEAD `560705c`)

| Gate | Result |
|------|--------|
| `pytest tests/ -q` | **632 passed, 1 skipped** in 94.7s, exit 0 |
| `ruff check .` | exit 0, all checks passed |
| `pyright` | 0 errors / 0 warnings, exit 0 |
| `uv lock --check` | exit 0 (73 packages) |
| `python bench/run.py check` | exit 0 |
| `python bench/run.py run` | exit 0, ledger `ledger-20261025T231941Z.json`, 24/24, gate 2.1.0, q03/q07 notes printed |

## Verdict: **RELEASE-GO stands for security posture, but two new Important defects need a patch release**

No launch-claim is falsified and no exploit crosses a trust boundary the operator doesn't already hold. But W3-1 makes one of the ten audited operations fail *noisily wrong* on its only real path, and W3-2 silently corrupts the knowledge graph for a realistic corpus shape. Both were invisible to waves 1-2 and all three prior reviews.

---

## Findings

### W3-1 (Important) — `service.rollback(relearn_id=...)` durably succeeds but raises an untyped `ProgrammingError`, then permanently wedges the whole service

- **Where**: `src/soul_knowledge/service.py:1300-1314` (relearn branch of `rollback`) + `src/soul_knowledge/relearn.py:729` (`self._store.close()`) and `relearn.py:771` (engine rebinds *its own* `self._store = EventStore(db_path)`; `KnowledgeService._store` still references the closed instance).
- **What**: `RelearnEngine.rollback` closes the *shared* `EventStore`, replaces the DB file, and reopens a new handle **only on itself**. Control returns to `service.rollback`, which calls `_meta_after(...)` (`service.py:1302`) on the now-closed store → `sqlite3.ProgrammingError: Cannot operate on a closed database` escapes untyped (HTTP 500 "internal error"). The rollback itself **did** commit: `ROLLED_BACK` marker written, second rollback refused as "already rolled back".
- **Evidence** (probe `sub31-l3e`, exit 0):
  ```
  rollback raised: ProgrammingError Cannot operate on a closed database.
  ROLLED_BACK marker: True
  second rollback attempt refused: RelearnError ... was already rolled back
  service query after rollback: ProgrammingError Cannot operate on a closed database.
  get_node after rollback: ProgrammingError Cannot operate on a closed database.
  ```
  After one relearn rollback, **every** service operation (query, get_node, …) fails with the same untyped error until process restart. The caller is told the rollback failed when it succeeded — the worst possible signal for a recovery operation.
- **Why prior waves missed it**: every relearn-rollback test drives `fx.engine.rollback(...)` directly and then *manually reopens* the store (`test_acceptance_e2e.py:656-665`), sidestepping the shared-handle wedge. No test exercises `service.rollback(RollbackRequest(relearn_id=<real id>))` to completion — `test_service_lifecycle.py:244-254` covers only invalid/missing ids. The happy path of a shipped, adapter-exposed operation is dead-on-arrival.
- **Fix direction**: after `RelearnEngine.rollback` rebinds, the service must rebind too (e.g. engine exposes the new store / service constructs the engine with a store factory), or `_meta_after` must run against the engine's fresh store. Add a happy-path `rollback(relearn_id)` test that then queries the same service instance.

### W3-2 (Important) — File-scoped node-id collisions silently merge distinct corpus files

- **Where**: `src/soul_knowledge/fragment_generator.py:84-96` (`file_scoped_id` via graphify `make_id`, which maps both `-` and `_` to `_`); no collision detection in `importer.py` or `projection.py` (`_extraction`: `nodes[event.node_id] = event.node`, last write wins).
- **What**: `file_scoped_id("a-b.md") == file_scoped_id("a_b.md") == "a_b"`; also `"a/b_c.md"` vs `"a_b/c.md"`, `"x y.md"` vs `"x-y.md"`, `"10-Q Report.md"` vs `"10_q_report.md"`. Two files in one corpus produce identical file/section node ids; the projection merges them silently — the second file's title wins the shared file node while sections from both interleave.
- **Evidence** (probe, exit 0):
  ```
  'a-b.md' -> 'a_b'   'a_b.md' -> 'a_b'   COLLIDE=True
  ```
  End-to-end (`alpha-one.md` + `alpha_one.md` in one corpus, rebuild exit 0):
  ```
  alpha_one | Alpha Two | alpha_one.md                      <- file node: SECOND file's title
  alpha_one_section_a | Section A — Content of file ONE.    <- FIRST file's section survives under it
  alpha_one_section_b | Section B — Content of the SECOND file only.
  ```
  No error, no warning, no validator rule can see it (the collision has already collapsed to one node).
- **Impact**: silent knowledge-graph corruption for a realistic naming drift (someone renames `foo-bar.md` to `foo_bar.md` or adds a sibling). The frozen 28-file bench corpus has no colliding pair (verified implicitly: bench green), so this is latent, not active. Fail-loud (importer rejecting the second colliding id) is the honest behavior.
- **Severity rationale**: integrity-affecting, silent, and reachable through the normal import path — but requires a corpus shape that doesn't exist in the pinned corpus. Important, not Critical.

### W3-3 (Minor, extends W2-F7) — Redact-then-strip order in projection enrichment reconstitutes split secrets into validator-matching shapes → whole-read outage

- **Where**: `src/soul_knowledge/projection.py:287-295` (`_clean_sentence` runs `redact_text` **before** stripping Cf/Cc chars). The service read path uses the safe order (`service.py:130-141`: `sanitize_text` strips, *then* `redact_text`).
- **What**: a source line `AKIA\u200bIOSF\u200cODNN7EXAMPLE` (zero-width chars inside the key) is invisible to `redact_text`; the strip step then reconstitutes the exact `AKIA[0-9A-Z]{16}` shape into the artifact → the read-model validator fails the **entire generation** (`ProjectionValidationError`) → all reads down (the W2-F7 blast radius, triggered by content that is *not* secret-shaped at rest and passes every write-side check).
- **Evidence**: unit probe (`probe_enriched.py` P3): post-`_clean_sentence` string matches `aws access key`; e2e probe (case A): `rebuild BLOCKED: ProjectionValidationError: artifact graph.json contains a secret-shaped string …; analysis.json …; graph.html …`.
- **Assessment**: fail-closed (no leak), but a single crafted corpus line wedges all reads with an error that names a secret prefix. Fix = swap the order (strip → redact), matching the service path. Same trust prerequisite as W2-F7 (corpus write), hence Minor; fix is one line.

### W3-4 (Minor) — `redact_text` silently bypassed by unicode homoglyphs, fullwidth separators and split secrets; base64/hex shapes uncovered

- **Where**: `src/soul_knowledge/security.py:117-137`.
- **Evidence** (probe, exit 0; PASSTHROUGH = unredacted):
  - `AKIA\u200bIOSFODNN7EXAMPLE`, `AKIA\tIOSFODNN7EXAMPLE`, `sk-abc\u200b…`, `bearer abcdef\u200b…` → PASSTHROUGH on surfaces that call `redact_text` *without* a prior sanitize (HTTP error envelopes `http_api.py:516`, `_journal_validation_failure:381`, MCP `_error_text`). The secret reaches the wire recoverable (a reader strips zero-widths).
  - `pаssword: hunter2secret` (Cyrillic а), `password：hunter2secret` (fullwidth colon), `pass\u200bword: …` → PASSTHROUGH **everywhere**, publish gate included — confirmed end-to-end: the string lands verbatim in `graph.json` and in the `get_node` read surface (probe B2: `"summary": "Section Two — The раssword: hunter2secretvalue stays."`).
  - JWT with a <8-char segment → PASSTHROUGH; `user@localhost` → PASSTHROUGH; base64/hex blobs → PASSTHROUGH (design boundary: "known secret shapes" only).
- **Assessment**: regex redaction is best-effort by design, but the homoglyph/fullwidth holes defeat the *credential-assignment* pattern with a one-character change, and the split-secret hole hits exactly the error surfaces meant to be safe. Worth documenting as a known limitation or normalizing (NFKC + strip) before matching.

### W3-5 (Minor) — Store-written summaries >256 chars publish verbatim, then truncate mid-word at read; the bench ceiling counts the untruncated label

- **Where**: `projection.py:116-119` claims the enrichment cap "matches the read-side `ResultNode.summary` limit so no downstream truncation can cut a term mid-word"; `enriched_summary` (`projection.py:298-334`) never caps the *heading* itself; `service.py:125` (`_MAX_SUMMARY_LENGTH = 256`).
- **Evidence** (probe, exit 0): `log_event` node with a 645-char summary → graph.json label is 645 chars, byte-identical (`identical to raw: True`); `get_node` returns 256 chars ending `'tok033 tok034 tok035 tok0'` — `ZEBRATAILMARKER` lost, cut mid-token.
- **Impact**: (a) falsified invariant comment; (b) `bench/run.py:_ceiling_payload` uses the full label while the wire can only deliver 256 chars, so for such nodes the "compliant ceiling" exceeds what any compliant response can deliver (fail-strict direction — bench rejection, not gaming). Import-derived headings can't exceed 256 (the adapter rejects 310-char ids), so this only bites `log_event`-written nodes.

### W3-6 (Minor) — Raw newlines/tabs survive into published `graph.json` labels; read-side stripping concatenates words

- **Where**: publish path uses `security.sanitize_text` (keeps `\t\n\r`, `security.py:100-110`) — the comment at `projection.py:546-551` ("stripped of control/bidi/zero-width characters") is inaccurate for the three kept controls; the read path uses `retrieval.sanitize_text` which strips *all* Cc **without** substituting a space.
- **Evidence** (probe, exit 0): summary `"Line one\n# Injected Heading\nLine three\twith tab"` → published label contains the raw `\n`/`\t`; read surface returns `'Line one# Injected HeadingLine threewith tab'` — words fused. A label-embedded `# ` heading also pollutes any markdown rendering of GRAPH_REPORT consumers.

### W3-7 (Minor) — `ops_root` containment is path-only: hardlinks pass, resolve-then-use TOCTOU exists (impact bounded)

- **Where**: `security.py:196-219` (`resolve_within_root`), used by `http_api.py:323-336` for backup/restore and `source_registry.py:194,213` / `importer.py:98` for reads.
- **Evidence** (probe `probe_opsroot.py`, exit 0):
  - symlink chain `a→b→/etc/passwd` → **blocked** ✓.
  - hardlink inside the root to an outside inode → **containment PASSES**, content readable through it (`same inode: True`). Path-based resolution is structurally blind to hardlinks.
  - TOCTOU: path resolves clean, then a parent dir swapped for a symlink → the pre-resolved path reads outside content; re-resolution after the swap is blocked (window is resolve-then-use only).
  - Impact check: backup **onto** a hardlink dest is safe (atomic rename breaks the link — outside inode untouched, verified); restore from a hardlink is double-gated by backup verification (`BackupError: refusing to restore an unverified backup`).
- **Assessment**: the security.py docstring's "fails closed on … cross-tree reads" is falsified for hardlinks. Exploitation needs write access inside the ops root plus ownership/read of the target (`fs.protected_hardlinks`), i.e. operator-level. Document the boundary; consider `O_NOFOLLOW`/`st_nlink==1` checks if the root is ever shared.

### W3-8 (Minor, measurement) — bench ceiling/rubric notes

- (a) q16's rubric term `steelman` is satisfied by the **provenance URI filename alone** (`soul://corpus/09-premortem-steelman.md`), no content needed — the rubric measures payload text, not delivered knowledge. Verified: `q16-premortem-steelman: rubric hits from provenance URIs alone: ['steelman']`. One case; symmetric across baseline/ceiling/system, so no verdict distortion today.
- (b) `_ceiling_payload` (`bench/run.py:341`) always includes **all** case `source_files` in provenance, regardless of subset — a small head start baked into the ceiling; direction is fail-strict.
- (c) Doc vs code: `bench/run.py:489-496` and the gate text say the ceiling uses roots "the deterministic router actually selected"; the code derives them from the **response's own result domains** (`run.py:693`). Direction is fail-safe (the response can only raise its own bar — monotonicity probe: superset ceiling ≥ subset ceiling ✓), but the doc overstates the mechanism.
- (d) Greedy fallback (`>12` candidate nodes): deterministic, matched the brute-force true max on the synthetic 15-node probe; the exact/greedy boundary at `CEILING_EXACT_MAX_NODES` is clean. No counterexample found; remains a documented approximation.

### W3-9 (Minor) — BoundaryMiddleware edge behavior

- Cap boundary is **exact**: bodies of 1023/1024 bytes → 200, 1025 → 413, for declared Content-Length, single-chunk, split-chunk, and cap-straddling chunk deliveries (live uvicorn probe `probe_http3.py`). CL:0 + chunked smuggling → 400 at h11 (fail closed). Dribble → 408 at the total deadline (3.6s observed for 1.0s budget + dribble).
- `body_timeout_seconds=0.0` wedges *every* request with a body (408 even for instantly-delivered bodies; `wait_for(receive(), timeout=0.0)` loses the race). No constructor validation (`http_api.py:545-558`). Not CLI-exposed — API misconfiguration only.
- GET/HEAD with `Transfer-Encoding: chunked` and no body pins the connection for the full body deadline before a 408 (`HEAD /v1/health` + TE → 408 after exactly 1.00s with a 1.0s deadline). Bounded slow-loris surface, per-connection; the deadline does its job, but requests that can never carry a body pay it.
- F1 closure verified end-to-end: unix socket mode `0o600`; with a key configured, UDS peers without/with-wrong key → 401, correct key → 200; CLI in-process `dispatch_text` unaffected by any key material (by design).

### W3-10 (Minor) — `FragmentCache.prune` is never called from production code

- `grep -rn ".prune(" src/` → no hits (only `tests/test_projection.py`). The docstring (`projection.py:343-344`) advertises "prune bounds the entry count by the live document set" but no rebuild ever prunes — the fragment cache grows unboundedly across corpus edits. Dead-in-production maintenance hook.

### W3-11 (Minor, evidence integrity) — the skipped external test is a vacuous stub; the release-time verification claim is unevidenced

- `tests/test_acceptance_e2e.py:1088-1089`: the entire body of `test_hermes_source_tree_is_unmodified` is `...`. Forced execution passes **asserting nothing** (`forced-run result: None`). The skip reason says "verified at release time against the installed Hermes source tree", but `docs/audit-release.md` §5 records the install-tree check as "**pending at release**" — no evidence artifact (hash listing, git status capture) exists in the repo.
- **Ran the real check myself**: `/root/.hermes/hermes-agent` is a git checkout at `v0.22.5` (detached), `git status --porcelain` → **0 modified/untracked entries**, exit 0; `git stash list` empty. The property the test names **holds today** on this host — but the release record's "verified at release time" phrasing is unsupported, and the stub can never regress. Recommend either implementing the check (git-status/hash pin of the install tree) or downgrading the docstring to name the corpus-side pin as the only real control.

---

## Areas attacked that HELD (no finding)

- **Bench ceiling gaming**: `routed_domains` is response-derived but the ceiling is monotone in the allowed set (superset ⇒ ceiling can only rise), so a response cannot lower its own bar; verdict math is exact at the ledger's 6dp rounding; 23/23 byte-identity re-verified by SUB-27 still stands (my fresh ledger `231941Z` reproduces the same annotations and 24/24).
- **q05/q16 fix regressions**: 400 seeded random-vocabulary queries against the frozen-corpus service → **0 errors, 0 nondeterministic routings** (routing mix: 179 ranked / 47 ambiguous / 174 no_match); all 24 bench questions route to their expected domain except the disclosed q07 (P2→P7, annotated). Edge queries (empty, punctuation-only, stopwords-only, `café Übermensch`, `0123456789`) all fail typed, no crash.
- **Reciprocal-rank aggregation**: Decimal prec-34 division, deterministic; ties → typed `ambiguous` (47 fuzz hits), never a guessed root.
- **L3 §7.9 on error paths**: failure audits carry `status=failure`, `projection_outcome="skipped"`, `correlation_id`, measured `duration_ms` — verified for `apply_improvement` (unknown proposal), `query` (bad domain), `get_node` (missing). The earlier L3 gap stays closed.
- **Fragment id replica**: `_source_section_fragments` replicates the pinned generator's id walk exactly (heading-level stack, occurrence suffixes, `slugify`/`make_id` recipe, NFC on both sides).
- **Token-estimator parity / frozen corpus / host allowlist / unix-socket perms**: re-verified green via base gates and prior probes.
- **F-1/F-2/F-3 closure** from the release commit: `docs/verification.md:27` now says 139 files; Dockerfile header now discloses the `pip install .` vs `uv.lock` caveat; W2-F7/F8/F9 are tracked in `audit-release.md:42-44`.

## Prioritized follow-ups

1. **W3-1**: fix the store-rebind after relearn rollback + add a happy-path `service.rollback(relearn_id)` regression test. (Blocks trust in the rollback tool; user-facing 500 on success.)
2. **W3-2**: fail loud on file-scoped id collision at import time (detect duplicate `file_scoped_id` across the corpus set and raise).
3. **W3-3**: swap redact/strip order in `_clean_sentence` (one line) to match the service path.
4. W3-4/W3-5/W3-6/W3-7/W3-10/W3-11: document or harden at the next convenience; none blocks operation.
