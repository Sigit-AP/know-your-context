# Finish coordinator state

## Corrections (2026-11-28, UTC)

The wave-22 section below inverted the two corpus labels and published a verdict the
current tolerance does not support. Corrected here; each correction names its evidence.

- **Corpus labels corrected.** `225a9f7a…19dc0` (1,307,413 B / 100 files / 16,860 LOC) is the
  **admitted canonical** L1 corpus: it passes materialisation verification
  (`.cache/competitive-acquisition/admitted/verification-pass1.json` and `-pass2.json`,
  `status PASS`) and it is the corpus of every `docs/research/l1-run*` run. `8a31fb71…` is a
  **harness-method digest of the 677,295 B / 100-file staging fan-out tree**
  (`wave8/fanout`; canonical `git-blob-path-sha256-v1` digest `24ee7fa9…`), which
  `verify_materialized` **rejects** (`plan_missing` `codegraph/CHANGELOG.md`, `plan_extra`
  `codegraph/__tests__/absent-member-calls.test.ts`). The earlier line calling
  `8a31fb71` "canonical" and attributing the M3 defect to `225a9f7a` is withdrawn as
  inverted.
- **M3 is not a label for 225a9f7a.** M3 found that one release-notes file supplied 49.11 %
  of L1's bytes. That 642,093 B `codegraph/CHANGELOG.md` **exists in** the admitted tree and
  is **absent from** the staging tree – a fact about corpus contents, not a verdict that the
  admitted corpus is defective.
- **Wave-22 artifact verdict is KALAH, not SETARA.** 757,760 B vs graphify 718,185 B =
  +39,575 B (+5.5 %) against the tolerance now in force (`bench/competitive/verifier.py`:
  `rel` 2 %, `abs_cap` 2 % → 1.45 % for this pair). `1,488,978 B` is the **F2 budget gate**,
  not a pairwise verdict boundary. `docs/frameworks/records/decision-next-step.json` already
  records this cell as KALAH.
- **One number stays unverified.** Wave 20's F1 acceptance median (64.81 MB) has no retained
  three-rep rows under `wave20/` (only a before/after report pair), so it is recorded as
  *reported, not verified*. The wave-22 RSS figure (64.957 MB) is the verified one.
- **Authority.** `docs/research/l1-run11-report.md` — run11 on the **admitted** corpus
  (`225a9f7a…`), with a `window_id` and declared 45 / 82 / 26 coverage — is the current L1
  position. The wave-22 numbers below remain the record of the **staging** tree (677,295 B;
  canonical digest `24ee7fa9`, harness digest `8a31fb71`) and are labelled as such.

## Wave 22 (this tick) — FULL L1 RE-RUN + G12 RE-SCORE + G14 RE-REVIEW: ALL PASS. L1 verdict path re-closed post-F1+v8.

*("ALL PASS" is the wave-22 staging-window result. It is **not** the current L1 position: run11 on the admitted corpus is `WINDOW_NOT_CERTIFIABLE` and withholds P5/P6/P7. See Corrections above.)*
- Kill switches absent; 0 live coordinator children at intake; HEAD 4064f32e unchanged.
- **Idle gate MET at dispatch:** last parallel-program write 19:39:21 (16.5 min), zero project processes → satisfied wave21's criterion (zero processes + no .py writes 15+ min).
- **Freeze re-pinned (wave22/freeze.json):** HEAD 4064f32e, harness sha c890c361…9371 MATCH, 20 dirty tracked files, dirty-content digest c5be35c2…d5. (Reviewer INFO: freeze_utc field is a placeholder string; integrity carried by verified head_sha + digest.)
- **L1 re-run (deleg_63b00b4b, synchronous):** 6 cells strictly serial kyc1→graphify1→kyc2→graphify2→kyc3→graphify3, window 20:00:09–20:02:34 UTC, all exit 0, stderr empty, no sigkill/timeout, idle preflight before each cell. codegraph cell explicitly host-blocked (Node 26 vs 20-24).
- **Results (medians, independently recomputed by coordinator AND by G14 reviewer — all match):**
  - kyc: ingest_wall 2.819785s (band 2.7959–2.8218; wave12 baseline 3.098721 → −0.279s), peak RSS 64.957 MB (64.41–65.45; baseline 80.16 → −15.20 MB, F1 fix holds in full run), artifact 757,760 B (0.723 MiB; wave19 probe 880,640 B → −122,880 B).
  - graphify: wall 7.142645s (6.3323–8.2804; baseline 7.113120 → +0.030s), RSS 69.809 MB (baseline 69.38 → +0.43), artifact 718,185 B.
  - Verdicts (wave-22 staging tree, 677,295 B, harness digest `8a31fb71`; medians of 3 reps): wall MENANG, RSS SETARA (64.957 vs graphify 69.809 MB in the same window, gap 4.85 MB inside the 10 MB floor), **artifact KALAH** (757,760 vs 718,185 B = +39,575 B / +5.5 % against the current `rel` 2 % / `abs_cap` 2 % tolerance → 1.45 %; the earlier "SETARA (757,760 ≤ 1,488,978 gate)" compared against the F2 **budget**, not a verdict boundary, and is withdrawn), w1_hit_rate MENANG (5/6 vs 4/6), query p50 BELUM TERUKUR both (kyc 1 err/10, graphify 2/10 — unchanged rule).
  - **F1 holds CLOSED** (RSS in band, same-window comparison). **F2 is closed on the budget** (757,760 B vs 1,488,978 B = 608,338 B / 41 % headroom) **but the pairwise artifact cell is a recorded KALAH, not a tie.** On the admitted corpus at run11 the same cell is MENANG (729,088 vs 773,363 B, −44,275 B) — the sign of the gap differs by corpus and the two must never be quoted as one result.
- **G14 re-review (deleg_3985fa45, independent, adversarial):** verdict **PASS** — 0 BLOCKER/MAJOR/MINOR, 2 INFO (freeze_utc placeholder; drift-time disclosure 20:06:37 vs actual mtime 20:08:07 — both after window, conclusion unaffected). Reviewer recomputed harness sha, HEAD, all 6 medians, verdict tolerances (RSS in-window floor: graphify 69.809 + 10.0 MB), artifact bytes on disk, and ledger rows after canonical-JSON normalisation — zero divergence. (The earlier wording "ledger **byte-identity**" is withdrawn: nothing compared ledger bytes, and artifact byte-identity is impossible under LEDGER L-012.)
- **Contamination:** NONE for the measurement. Parallel program resumed writing tests/test_schema_migrations.py at 20:06–20:08 UTC — AFTER last cell end 20:02:34. Current tree digest differs from freeze exactly as predicted by that post-window drift (same 20 paths). Parallel program ACTIVE again at tick end.
- **Coordinator verification:** recomputed all medians from raw ledger (match), all exits/stderr/sigkill (clean), artifact bytes (match), w1 hits (match), contamination window (match). The harness `EXPECTED_CORPUS_SHA256` mismatch (`2c6702d0` pin vs computed `8a31fb71`) is a **method mismatch over one 677,295 B tree**, not two corpora: `2c6702d0` is sha256 over the concatenated per-file sha256 hex values, `8a31fb71` is the harness's own method, and the repo's canonical `git-blob-path-sha256-v1` digest of that tree is `24ee7fa9`. The harness itself is `c890c361…`.
- **Next eligible:** nothing unblocked right now. Remaining program items all gated: (1) codegraph L1 — user decision (install Node 20-24 vs accept unsupported); (2) L2+ — host-inadmissible (needs 4 cores/8 GB); (3) two corpora in use (staging fan-out 677,295 B, harness digest 8a31fb71 / harness c890c361 vs admitted 225a9f7a / harness e9ae50b9) — one of them must be chosen for any published L1 claim; (4) README EN/ID currency + final audit — README.md/README.id.md are in the parallel program's active write set (both M), so coordinator stands down on those until their session is durably done. If all four stay gated next tick and the parallel program is durably done, evaluate terminal BLOCKED/COMPLETE report path per procedure Completion section.

## Wave 21 (prior tick) — STAND DOWN: parallel program resumed and live-writing
- Kill switches absent; 0 live coordinator children at intake; HEAD 4064f32e unchanged.
- **Parallel program ACTIVE again:** store.py/service.py/resolver.py/test_query_code_index_fallback.py all written 19:39:03 (~14s before check); pytest burst ran 19:38 (codeintel/store tests, 70% CPU, exit before 19:39:17). Tree drift now 20 files +1492/−355 (wave20: 17 files). Same-second mtime cluster + .git/index touch = git operation + write burst in progress.
- **F1 changes VERIFIED INTACT amid their writes:** documents.py:709 deferred pypdf import present (module-scope line 50 removal confirmed in diff); pipeline.py:588 `proposals_nodes: list[dict[str, Any]]` present.
- **Decision: STAND DOWN** (procedure: no overlap writers, no benchmarks during concurrent heavy work). Wave20's "durably done" assessment superseded — the parallel program resumed within ~50 min.
- **Next eligible (unchanged, gated on their idle):** re-pin freeze (HEAD + dirty digest post-F1+v8+their-new-work) → full L1 re-run (3 reps serial, kyc+graphify) → G12 re-score → G14 re-review. Idle criterion: zero project pytest/python + no .py writes for 15+ min.
- **Standing blockers unchanged:** codegraph L1 host-blocked (Node 26 vs 20-24); L2+ host-inadmissible; corpus/harness divergence (ours 8a31fb71/c890c361 vs theirs 225a9f7a/e9ae50b9) needs user reconciliation.

## Wave 20 — F1 BUILD + ACCEPTANCE: KALAH→SETARA flip VERIFIED. Both Finish #1 findings now CLOSED.
- Kill switches absent; 0 live children at intake; HEAD 4064f32e unchanged.
- **Parallel program DURABLY DONE:** their `test_store_v8.py` now 13/13 PASSED (was 12/1 at wave19 — the self-incomplete budget failure is fixed). Last write 18:46:36 (24 min before dispatch). Zero live processes. Tree drift settled on ingest path (pipeline.py/store.py unchanged since 18:46:36).
- **F1 BUILD dispatched (deleg_8448d906, scope: documents.py + pipeline.py only):**
  - Part A: `documents.py:709` — `from pypdf import PdfReader` moved from module-scope (line 50) into `_extract_pdf` function body. GREEN probe: `import know_your_context.ingest.pipeline` → zero pypdf/cryptography modules loaded (was 74).
  - Part B: `pipeline.py` — `_RunState.proposals_nodes/edges` retyped to `list[dict]`; `_collect_proposal_nodes` appends plain dicts; `_primary_suggestions` constructs GraphNode/GraphEdge at the add_node/add_edge call sites. Byte-equality probe: `primary_suggestions` array identical before/after (5 suggestions, same root_id/metrics/reasons).
  - Tests: 277 passed, 0 new failures (1 pre-existing failure in test_ingest_documents_pipeline.py unrelated).
  - LOC delta: +156/−63 (net +93).
- **F1 ACCEPTANCE (3 clean serial reps, harness c890c361, staging fan-out tree 677,295 B = canonical digest 24ee7fa9 / harness digest 8a31fb71, wave8/fanout/kyc):**
  - Rep 1: peak_rss 64.80 MB | Rep 2: 64.81 MB | Rep 3: 64.84 MB → **median 64.81 MB**
  - Baseline (wave13): 80.16 MB → **−15.35 MB (−19.2%)**
  - Conservative target ≤62 MB missed by 2.81 MB, BUT verdict boundary ≤79.38 MB (SETARA vs graphify 69.38) **SATISFIED** → **F1 KALAH→SETARA CLOSED**
  - Artifact size also improved: **757,760 B (0.7227 MiB; 0.7578 MB)** — was 1.633 MB at wave13 (v8 interning from parallel program + F1 changes). The earlier "0.727 MB" matched no byte count under either MB or MiB convention and is withdrawn.
  - run_ids: f1-w20-r{1,2,3}; all exit 0, stderr empty, no sigkill
- **Finish #1 findings status: BOTH CLOSED**
  - F1 (ingest_peak_rss_mb): KALAH→SETARA ✓ (this wave)
  - F2 (ingest_artifact_mb): VERIFIED CLOSED wave19 (0.840 MiB vs gate 1.42 MiB, 41% headroom) ✓
- **Next eligible:** re-pin freeze (HEAD + dirty digest post-F1+v8) → full L1 re-run (3 reps serial, kyc+graphify) to refresh ALL metrics post-changes → G12 re-score → G14 re-review. Then evaluate Finish #2 L2+ eligibility (host-blocked: L2 needs >4GB, L3/L4 need 4 cores/8GB — standing blocker).
- **Standing blockers (unchanged):** codegraph L1 host-blocked (Node 26 vs 20-24); L2+ host-inadmissible; two corpora in use (staging 677,295 B with harness digest 8a31fb71 / harness c890c361; admitted 225a9f7a at 1,307,413 B with harness e9ae50b9) — a published L1 claim must name which.

## Wave 19 — PARALLEL PROGRAM IDLE → F2 VERIFIED CLOSED on staging fan-out corpus; F1 build prepared but STAND-DOWN (collision risk)
- Kill switches absent; 0 live coordinator children at intake; HEAD 4064f32e unchanged.
- **Parallel program confirmed IDLE:** last tree write 18:16:30 (pipeline.py), store.py 18:12:39; zero project python/pytest processes; zero .py modified in 10+ min; zero fresh .pyc in 15+ min. Tree drift stable 17 files +1219/−307 (wave18 +1216/−307 → only +3 lines, settling).
- **Their v8 landed but SELF-INCOMPLETE:** `tests/test_store_v8.py` = 12 passed / 1 FAILED (`test_l1_artifact_under_budget`: 0.930 MB > their budget 0.852 MB) on THEIR corpus (`.cache/competitive-acquisition/admitted/L1`, tree_digest `225a9f7a` — the admitted corpus, and the tree that **contains** the 642,093 B `codegraph/CHANGELOG.md` M3 identified). v8 wired in store.py `_migrate_v8` (:1170) + `_check_v8_objects` fail-closed; but `ops/schema_migrations.py` MIGRATIONS tuple stops at v7 (declarative ops registry not yet updated — runtime path is complete). Failing own-budget test = strong signal they intend to resume.
- **F2 VERIFIED CLOSED on the staging fan-out corpus (subagent deleg_4e3371be, synchronous, read-only repo, scratch-only store):** ingested the 677,295 B wave8/fanout/kyc tree (canonical digest `24ee7fa9`, harness digest `8a31fb71`, 100 files — **not** the admitted L1 corpus `225a9f7a`) under current v8 code → artifact = **880,640 B (0.840 MiB)** vs F2 gate 1,488,978 B → **PASS, 608,338 B (41%) headroom**. vs wave12 baseline 1,712,128 B → **−831,488 B = −48.6%**. schema MAX(version)=8, interning tables [kinds,nodes,paths] present (v8 genuinely active). exit 0. Report: wave19/f2-verify.md. **Coordinator independently reverified: stat=880,640 B exact match; sqlite max_version=8 + interning tables [kinds,nodes,paths] confirmed.** Labeled engineering measurement probe, not a competitive result.
- **F1 (RSS 80.16 vs 69.38 MB KALAH) now the ONLY open Finish #1 finding.** Build scope confirmed: documents.py:50 `from pypdf import PdfReader` still module-scope (mtime 2026-11-01, untouched); pipeline.py:189 already lazy-imports documents inside function (wave16 module-scope correction already satisfied by existing pattern). FIX-w16-f1 spec ready (defer pypdf import into _extract_pdf + plain-dict proposals).
- **Decision: F1 build STAND-DOWN despite idle tree.** pipeline.py is the parallel program's most-recent active write target (18:16) and their v8 work is self-incomplete (failing own-budget test → likely to resume). Editing pipeline.py now risks mid-build collision the procedure forbids ("do not overlap writers"). F1's acceptance probe is also an ingest benchmark. F1 build is PREPARED and eligible the moment the parallel program is confirmed durably done (their test suite green / session closed), not merely idle.
- **Next eligible (priority):** (1) confirm parallel program durably finished (their v8 test green or session closed) → dispatch F1 build (documents.py + pipeline.py, RED/GREEN per FIX-w16-f1); (2) re-pin freeze (HEAD + dirty digest) once tree stable; (3) full L1 re-run (3 reps serial) under re-pinned freeze to refresh all metrics incl. F1 RSS + F2 artifact post-v8.
- **Corpus identity (corrected 2026-11-28):** the 677,295 B tree (`24ee7fa9` canonical digest, `8a31fb71` harness digest) is the **staging fan-out tree** and fails materialisation verification; `225a9f7a` (1,307,413 B) is the **admitted canonical** L1 corpus. Two harnesses (c890c361 / e9ae50b9) and two artifact gates (1.42 MiB / 0.852 MB) remain as before. Any published claim must name its corpus.

## Wave 18 (prior tick) — stand-down; parallel program live; F2 open under v8
Status: G6 fan-out CLOSED / G7 query manifest CLOSED / G9 graphify pin CLOSED / G8 harness CLOSED (Option B) / G13 quality CLOSED / G10 freeze CLOSED (wave12) — **STALE, SEE BELOW** / G11 three-clean-reps CLOSED (wave12, partial: kyc+graphify; codegraph host-blocked) / G12 scoring CLOSED (wave13) / G14 independent review CLOSED (wave14, verdict PASS) / L2 diagnosis CLOSED (wave15) / L3 plan CLOSED + independent review CLOSED (wave16, PASS-WITH-CONCERNS, 5 required changes) / **L4 BUILD STAND-DOWN — parallel program's schema-v8 SUBSUMES F2 and is LIVE-WRITING the tree this tick** / L2+ host-inadmissible / L4+ capacity-blocked — Finish #1/#2 OPEN.

## Wave 17 (this tick) — verification-only + stand-down; F2 fix SUBSUMED by parallel program's live schema-v8
- Kill switches absent; zero live coordinator children at intake; HEAD unchanged. No subagent dispatched (no eligible non-colliding work).
- **Parallel program CONFIRMED LIVE this tick:** store.py mtime 17:55:25 (14s before check), new tests/test_store_v8.py + fresh pytest .pyc. Tree drifted to 17 files +898/−202 (was +711/−202 at wave16). store.py +422 lines.
- **F2 (artifact) SUBSUMED:** their landed schema v8 (SCHEMA_VERSION=8, store.py:82) is a strictly deeper refactor than wave16 FIX-w16-f2: full path/node/kind interning (paths/nodes/kinds tables) + derived-column diet (name_tail, path_rev) + index diet (drops idx_symbols_kind + 6 more) + unresolved_refs.source_node_id→INTEGER FK. Predicted ~925 KB reclaim → ~1,016,504 B vs my plan's ~250 KB → 1,462,272 B. Drops idx_symbols_kind (one of my 3) and reworks the other 2 on interned FKs. **My FIX-w16-f2 is OBSOLETE — building it would be duplicate execution + schema conflict.**
- **F1 (RSS) UNTOUCHED by parallel program:** `from pypdf import PdfReader` still module-scope at documents.py:50. Nobody owns F1. But building it edits documents.py/pipeline.py while they actively write pipeline.py (mtime 17:25) — collision risk real.
- **Decision (procedure: no overlap writers / no benchmarks during concurrent heavy work / avoid duplicate execution):** STAND DOWN. Wait for parallel program's session to go idle, then: (a) re-pin freeze, (b) re-measure artifact under their v8 (F2 may already be closed by them — verify against ≤1.42 MiB gate), (c) build F1 (pypdf lazy import + dict proposals) in isolation if still open.
- **Next eligible ownership scopes (disjoint, post-idle):** F1 build = ingest/documents.py + ingest/pipeline.py ONLY (parallel program owns store.py/schema_migrations.py). Re-measure = bench/competitive/ + wave18/ only.

## Wave 16 (this tick) — L3 plan CLOSED, independent review DONE, L4 BLOCKED on tree-sharing collision
- Kill switches absent; zero live coordinator children at intake; HEAD unchanged.
- **L3 planner subagent (synchronous, read-only repo, write-only wave16/):** wrote l3-plan.md + l3-plan.json + 4 probe outputs. Scope decisions:
  - FIX-w16-f1 (RSS, target ≤62 MB from 80.16): IN = defer `from pypdf import PdfReader` from documents.py:50 into `_extract_pdf` (:710-712) + replace pydantic GraphNode/GraphEdge proposal accumulation with plain dicts. OUT = module-scope lazy-import of `documents` (plan-level correction: cannot fire — 40/100 frozen-corpus files are markdown routing into the document lane every run; verified pipeline.py:1049/1126). Part A alone credited with the target; Part B is upside.
  - FIX-w16-f2 (artifact, target ≤1.42 MiB from 1.633): IN = schema-v8 diet of exactly 3 indexes (idx_symbols_kind, idx_unresolved_target_name, idx_unresolved_source) following v7 precedent. OUT = the 2 big hot-path indexes (idx_graph_edges_source_kind 240 KiB, idx_symbols_path 196 KiB), string interning, section-level markdown granularity (changes query-visible entities → separate cycle).
  - F2 falsifier EXECUTED by planner on /tmp copy: 8-index drop+VACUUM 1,712,128 → 1,003,520 B; index amplification confirmed dominant. Ordering: FIX-2 first (changes artifact bytes; FIX-1 changes none).
- **Coordinator independent verification:** recomputed the plan's 3-index combo on own /tmp copy of wave12 rep1 store: 1,712,128 → 1,462,272 B EXACT MATCH with plan probe; row counts unchanged (2069/2227/1279). JSON plan valid; no writes outside wave16/.
- **Independent plan reviewer subagent (synchronous, read-only, write-only wave16/review/):** verdict **PASS-WITH-CONCERNS** (6 PASS / 2 CONCERN / 0 FAIL). Reviewer independently recomputed 3-index combo byte-identical (1,462,272 B) and F1 import ladder (11.2→51.2 MB, 74 pypdf-family modules). 5 REQUIRED CHANGES before L4: (1) re-pin line refs at build time + amend G10 dirty digest (tree drifted); (2) fix F2 rollback error type/lines (SchemaVersionTooNew, store.py:785-787, not SchemaStateError); (3) specify VACUUM fallback mechanically (post-commit outside migration txn, or VACUUM INTO per ops/lifecycle.py) or strike it; (4) make v8 dispatch edit explicit (extend _apply_v5_and_v6 store.py:835-845); (5) preserve PEP 758 parenthesis-less multi-except semantics in Part B rewrite.
- **BLOCKER DISCOVERED — parallel work program on the shared tree:** delegation sessions NOT spawned by this coordinator (deleg_3527c2f6 16:35, deleg_0f41b2d7 17:19, deleg_4b773e53 17:30 RUNNING at report time) are executing a separate Finish-adjacent program: "W-A+W-C+W-D fixes", "L1 run5", temp-table batch dedup in store.py add_graph_edges, ingest_wall ≤3.29s / artifact ≤1.852MB gates. Evidence: store.py mtime 17:28, pipeline.py 17:25 (during wave16); git diff shows their edits (schema v7 description "index diet... (W-A)", CREATE TEMP TABLE incoming_edges). Their run5 uses corpus digest 225a9f7a (the PRE-wave7 corpus with the M3 codegraph/CHANGELOG.md defect — 49.1% of bytes) and harness digest e9ae50b9 (NOT the wave11-pinned c890c361). Only one Finish cron job exists (8c7dc9d59e8c = this job) → parallel program is interactive user sessions.
- **Freeze staleness:** G10 freeze (wave12) pinned 15 modified files +610/−165, digest 4a62efb9. Current tree: 17 files +711/−202. The wave15 diagnosis and wave16 plan analyzed the EVOLVING tree, not the wave12-frozen tree. All wave12 L1 numbers remain valid for their freeze, but the working tree no longer matches it.
- **Decision (procedure: "do not overlap writers", "no benchmarks during concurrent heavy work", "avoid duplicate execution"):** L4 build NOT dispatched. Two programs building different fixes for the same two findings on one shared dirty tree would collide (their W-A index diet drops DIFFERENT indexes than FIX-w16-f2; their temp-table dedup touches add_graph_edges which FIX-w16-f2 migration tests exercise). Requires user reconciliation: which program owns Finish #1 improvement, and on which corpus/harness freeze.

## Wave 15 (this tick) — Finish #1 improvement loop L2 diagnosis CLOSED
- Kill switches absent; zero live children at intake; HEAD unchanged.
- **L2 dispatched as ONE synchronous read-only subagent** (scope: wave15/ only; read-only on repo + wave12 store copy).
- **RC-1 ingest_peak_rss_mb (confidence high):** fixed ~65 MB process floor dominates. pypdf+cryptography +24 MB imported unconditionally at module scope (pipeline.py:188-194 via documents.py:50); pydantic +8 MB (domain.py:30); CLI baseline 18.6 MB. 1-file ingest peaks 64.7 MB → corpus term only ~15 MB (whole-run pydantic GraphNode/GraphEdge proposal accumulation, pipeline.py:523-524,1480-1529, re-inserted into UniversalGraph at :1531-1574).
- **RC-2 ingest_artifact_mb (confidence high):** indexes 49.6% of file (835,584 B idx vs 847,872 B tables; 8 v3 indexes on symbols/edges/refs = 0.625 MiB) + entity proliferation (40 md → 1377 paragraph + 418 section symbols of 2069; 2227 contains edges re-storing 41-char node_ids; 1279 unresolved_refs, 1059 failed).
- **Coordinator independently verified all strongest claims from raw artifacts:** dbstat index ratio 49.6% MATCH; symbol counts 1377/418 MATCH; edges 2227 MATCH; unresolved 1059 failed MATCH; freelist 7/418 MATCH; import ladder (bare 10.86 MB / pypdf-only 35.0 MB / full pipeline 52.2 MB) MATCH. Zero divergence.
- Fix sketches (recorded, not built): RC-1 lazy-import document lane (~-20 MB floor) + plain-dict proposals (~-8-10 MB); RC-2 schema-v8 index diet + path/string interning + section-level markdown granularity.

## Wave 14 — G14 independent review, verdict PASS
- Kill switches absent; zero live children at intake; HEAD unchanged.
- **G14 dispatched as ONE synchronous subagent** (read-only audit scope; wrote only wave14/g14-review.md).
- Subagent verdict: **PASS** — 0 BLOCKER / 0 MAJOR / 0 MINOR / 2 INFO (both already-disclosed: repetition-field defect, codegraph host-blocked).
- Audit coverage A–G all clean: freeze integrity (6/6 digest recomputations match), harness integrity (4/4 SHA-256 match), query manifest (ec5c7b00 match), G11→G12 ledger consistency (0/6 row mismatches), scorer arithmetic (0/20 median mismatches, 0/20 verdict mismatches), improvement ledger (exactly 2 findings, numbers match), p50 inadmissibility rule correctly applied.
- **Coordinator independently reverified the strongest claim:** recomputed all 6 corpus digests (2 methods × 3 staging trees) from raw bytes — all MATCH (pin `2c6702d0…`, harness-method corpus digest `8a31fb71…`; the harness itself is `c890c361…`). HEAD re-parsed: 4064f32e ✓.

## Wave 13 (this tick) — G12 scoring, independently verified
- Kill switches absent; zero live children at intake; HEAD unchanged.
- **G12 dispatched as ONE synchronous subagent** (scope: wave13/ only; read-only on wave12/g11/).
- Assembled run_dir `wave13/g12-run/`: ledger-kyc.jsonl (3 rows), ledger-graphify.jsonl (3 rows), ledger-codegraph.jsonl (empty — host-blocked), run-manifest.json (run_id g11w12, corpus_sha256 `8a31fb71…` = harness-method digest of the 677,295 B staging tree, harness_sha256 `c890c361…`).
- Scorer `l1_baseline.py report` exit 0, stderr empty. Outputs: parsial-verdict-L1.json, PARSIAL-verdict-L1.md, improvement-ledger-graphify.jsonl (2 findings).
- **Coordinator independently recomputed all 12 medians (6 metrics × 2 products) from raw wave12 rows: 0 mismatches vs scorer output.**

## G12 verdicts (L1, PARSIAL — kyc vs graphify / vs codegraph)
- ingest_wall_s: kyc 3.099s vs graphify 7.113s → **MENANG** / BELUM TERUKUR
- ingest_peak_rss_mb: kyc 80.16 vs graphify 69.38 MB → **KALAH** / BELUM TERUKUR
- ingest_artifact_mb: kyc 1.633 vs graphify 0.685 MB → SETARA (kyc nominally behind) / BELUM TERUKUR
- query_error_rate: kyc 0.1 vs graphify 0.2 → **MENANG** / BELUM TERUKUR
- w1_hit_rate: kyc 0.833 vs graphify 0.667 → **MENANG** / BELUM TERUKUR
- w2_hit_rate: 0 vs 0 → SETARA / BELUM TERUKUR
- query_peak_agg_rss_mb: 38.88 vs 45.92 → SETARA / BELUM TERUKUR
- query_sigkill: 0 vs 0 → SETARA / BELUM TERUKUR
- query_all_p50_ms: **BELUM TERUKUR both** — scorer rule: p50 inadmissible when error_count>0 (kyc 1/10, graphify 2/10 deterministic failures). The wave12-reported p50 numbers (kyc ~651-694ms, graphify ~865-929ms) are NOT scorer-admissible; recorded as raw observation only.
- solo_w1_p50_ms: BELUM TERUKUR both (same rule).

## Improvement findings emitted (2 vs graphify, 0 vs codegraph)
- F-g11w12-graphify-ingest_peak_rss_mb (KALAH): kyc peak RSS 80.16 MB vs graphify 69.38 MB — kyc uses ~15.5% more peak memory at ingest.
- F-g11w12-graphify-ingest_artifact_mb (SETARA, kyc nominally behind): kyc artifact 1.633 MB vs graphify 0.685 MB — kyc artifact ~2.4x larger.

## Data defects recorded (not fixed)
- All 6 G11 rows carry `repetition: 1` (should be 1/2/3). run_id suffix (-r1/-r2/-r3) disambiguates; ledger keys unique; scoring unaffected (median over rows per product). Harness defect for future runs.
- codegraph ledger empty → all codegraph cells BELUM TERUKUR (host Node 26 vs required 20-24). Honest explicit gap, not fabricated.

## Gate scoreboard (L1 verdict path, current)
- [S] G1 host admission (L1 only), G2 pool, G3 admitted, G4 materialized, G5 independent rehash.
- [S] G6 fan-out — CLOSED wave8.
- [S] G7 query manifest — CLOSED.
- [S] G8 harness — CLOSED wave11 (Option B rebuild; user override Option A remains open).
- [S] G9 product identity pinned — CLOSED wave9.
- [S] G10 freeze — CLOSED wave12.
- [S] G11 three clean reps — CLOSED wave12 (partial 2/3 products; codegraph host-blocked, explicit).
- [S] **G12 scorer — CLOSED wave13.**
- [S] G13 quality labelled-answers — CLOSED.
- [S] **G14 independent review — CLOSED wave14 (verdict PASS, 0 blocker/major/minor, 2 INFO both pre-disclosed).**
- [N] G15 L2/L3/L4 (host/corpus-inadmissible), G16 five-reference (3 of 5 blocked).

## Next action (smallest eligible, in order)
1. **L2 diagnosis CLOSED for both findings (wave15).** Next gate: **L3 Plan** — define smallest original fix per finding with acceptance metric, regression probe, budget, rollback, owner; independent plan review. Then L4 build (isolated worktree, RED/GREEN), L5 audit/retest (same frozen manifest), L6 closure. RC-1 fix sketch: lazy-import document lane + plain-dict proposals. RC-2 fix sketch: schema-v8 index diet + string interning + section-level markdown granularity.
2. codegraph L1 (BLOCKED on Node 20-24 runtime — user decision: install system Node, or accept codegraph L1 as unsupported-on-host).
3. L3 re-plan; L4 staged acquisition review — capacity/host-blocked, not urgent.

## Standing blockers (unchanged, measured)
- Host gate: only L1 admissible (2 cores / 3.82 GiB). L2 impossible-by-construction on 4 GB; L3/L4 need 4 cores/8 GB.
- L4 capacity: short 329,309 loc + 1,972,103 B; staged external acquisition STAGED_NOT_ADMITTED.
- codegraph L1: host Node incompatible (26.x present; needs 20-24). Explicit blocked cell.
- G8 residual: rebuild is Option B. If user supplies the original approved artifact (Option A), the rebuild is discarded and the original's SHA-256 recorded instead. All L1 numbers carry the rebuild provenance flag.

## Budget / risks
No commits, resets, stashes, cleans, or provider changes this tick. One synchronous subagent ran G12 scoring (light, deterministic — no benchmark, no ingestion). Residual: bench/competitive/ tree untracked; L1 numbers carry "rebuild": true provenance until/unless Option A overrides; codegraph L1 absent from matrix (host block); p50 latency metrics scorer-inadmissible due to deterministic query failures.

## Wave 24 (this tick) — stand-down #3; parallel program running own bench suite
- Kill switches absent; 0 coordinator children; HEAD 4064f32e unchanged.
- **Parallel program LIVE:** pytest PID 1603548 running 4m50s at 52% CPU (started 20:43); bench/results/ ledger JSONs written 20:42:14/20:43:19/20:44:07 — they are mid-benchmark on their own harness.
- Tree unchanged since wave 23 (20 files +1708/−412). F1 lazy-pypdf + v8 interning both still in tree, still UNVERIFIED under the admitted corpus by us (all recorded measurements were taken on the staging tree) (our wave-22 full re-run already verified F1+F2 CLOSED at that freeze; their continued writes since 20:14 may require one more confirmation re-run once durably idle).
- **Decision: STAND DOWN** (no-overlap-writers; no-benchmark-during-heavy-work). No subagent dispatched.
- **Post-idle plan (unchanged):** (a) re-pin freeze; (b) confirmatory L1 re-run 3 reps serial on the admitted corpus 225a9f7a / harness c890c361 (the staging tree's `8a31fb71` is not the corpus any published L1 claim should use) if tree changed since wave-22 freeze c5be35c2; (c) remaining hard gates: codegraph L1 (Node 20-24, user call), L2+ (hardware), corpus/harness divergence reconciliation (user call), README EN/ID + final audit.

## Wave 25 (this tick) — stand-down #4; parallel program still writing tests + running pytest
- Kill switches absent; 0 coordinator children (delegate_task list = 0); HEAD 4064f32e unchanged; tree still 20 files +1708/−412.
- **Parallel program LIVE at tick 21:04:** pytest PID 1609759 since 21:02 (20.6% CPU); NEW writes since 20:50: tests/test_store_v7.py (+ pyc) — they are now exercising the v7 W-A index-diet migration path. No new bench ledger since 20:44:07.
- F1 lazy-pypdf fix + v8 interning remain in tree. Wave-22 full L1 re-run (20:00–20:02, staging tree 677,295 B / harness digest `8a31fb71` / harness c890c361, 6 cells serial, all exit 0, G14 re-review PASS) verified F1+F2 CLOSED at freeze c5be35c2; their writes since then (incl. now v7-test activity) mean one confirmatory re-run once durably idle.
- **Decision: STAND DOWN** (no-overlap-writers; no-benchmark-during-heavy-work — active pytest run would contaminate any probe). No commits, no subagents dispatched.
- **Pre-decided this tick (read-only, light):** recomputed dirty-content digest = `18ee067c…` ≠ wave-22 freeze `c5be35c2…` (same method, wave22/freeze.json). Tracked content changed since the verified freeze → confirmatory 6-cell L1 re-run is REQUIRED, not optional, on first durably-idle tick.
- **Post-idle plan (unchanged):** (a) re-pin freeze; (b) confirmatory L1 re-run 3 reps serial; (c) hard gates: codegraph L1 (Node 20-24, user call), L2+ (hardware), corpus/harness divergence reconciliation (user call), README EN/ID + final audit.

## Wave 26 (this tick) — stand-down #5; parallel program running own router-quality bench
- Kill switches absent; 0 coordinator children; HEAD 4064f32e unchanged.
- **Parallel program LIVE at 21:22:** pytest PID 1609759 since 21:02 (~42% CPU); NEW bench ledgers ledger-20261125T210841Z/210930Z.json — their internal soul-router quality bench (raw-corpus baseline, per-case token saving, p50/p95) mid-run.
- **README gate progress (read-only):** README.md + README.id.md both rewritten at 20:14:59 (+208/−60 lines combined) — candidate content now exists; quality verification (real numbers, EN/ID parity, no slop) owed post-idle.
- **Decision: STAND DOWN** (no-overlap-writers; no-benchmark-during-heavy-work). No commits, no subagents.
- **Post-idle plan (unchanged):** (a) re-pin freeze; (b) confirmatory 6-cell L1 re-run serial on the admitted corpus `225a9f7a` / harness c890c361 (REQUIRED — wave25 digest 18ee067c ≠ wave22 freeze c5be35c2, and new writes since); (c) README EN/ID quality verification; (d) hard gates: codegraph L1 (Node 20–24, user call), L2+ (hardware), corpus/harness divergence reconciliation (user call), final audit.

## Wave 28 (this tick) — stand-down #6; parallel program restarted pytest + new allocate_admitted worker
- Kill switches absent; 0 coordinator children; HEAD `4064f32e` unchanged; tree still 20 files +1708/−412.
- **Parallel program LIVE at 21:55:** NEW pytest PID 1678126 since 21:52 (18% CPU, `.venv/bin/python -m pytest tests/ -q -p no:cacheprovider`); allocate_admitted PID 1702914 in D state at 21:55 (bench.competitive.corpus.allocate_admitted --validate on a pytest tmp inventory). No new bench ledger since 21:09:30.
- **Decision:** STAND DOWN (no-overlap-writers; no-benchmark-during-heavy-work). No commits, no subagents.
- **Post-idle plan (unchanged):** (a) re-pin freeze; (b) confirmatory 6-cell L1 re-run serial on the admitted corpus `225a9f7a` / harness `c890c361` (REQUIRED — wave25 digest `18ee067c` ≠ wave22 freeze `c5be35c2`, and writes continued since); (c) README EN/ID quality verification (candidate content exists since 20:14); (d) hard gates: codegraph L1 (Node 20–24, user call), L2+ (hardware), corpus/harness divergence reconciliation (user call), final audit.

## History (prior waves, condensed)
## Wave 30 (this tick) — stand-down #8; parallel program debugging v8 FTS/webview regression
- Kill switches absent; 0 coordinator children; HEAD `4064f32e` unchanged; tree still 20 files +1708/−412.
- **Parallel program LIVE at 22:29:** pytest PID 1831180 since 22:26 (17.3% CPU, full suite `--tb=short -q`); allocate_admitted PID 1856007 in S state at 22:29 (bench.competitive.corpus.allocate_admitted --validate on pytest tmp inventory). `tests/test_retrieval_v2_fts.py` modified 22:20:22 — actively iterating on FTS fix.
- **Digest drift:** dirty-content digest `b741043a` ≠ wave29 `68652fa5` ≠ wave25 `18ee067c` ≠ wave22 freeze `c5be35c2` — confirmatory 6-cell L1 re-run remains REQUIRED on first durably-idle tick.
- **Decision:** STAND DOWN (no-overlap-writers; no-benchmark-during-heavy-work). No commits, no subagents.
- **Post-idle plan (unchanged):** (a) re-pin freeze; (b) confirmatory 6-cell L1 re-run serial on the admitted corpus `225a9f7a` / harness `c890c361`; (c) README EN/ID quality verification (candidate content exists since 20:14); (d) hard gates: codegraph L1 (Node 20–24, user call), L2+ (hardware), corpus/harness divergence reconciliation (user call), final audit.

## Wave 29 (prior tick) — stand-down #7; parallel program debugging v8 FTS/webview regression
- Kill switches absent; 0 coordinator children; HEAD `4064f32e` unchanged; tree still 20 files +1708/−412.
- **Parallel program LIVE at 22:13:** `docs/research/l1-run8-report.md` written 22:09:58 (3 min ago) — run8 measured VALID but §4 declaration blocked by P9 (v8 FTS/webview read-path regression: 456 failed / 162 errors in full suite; `retrieval_v2/fts.py` builds FTS5 over `symbols(name,kind,path)` but v8 interned `kind`→`kind_id` and `path`→`path_id`). `.pytest_cache/v/cache/lastfailed`+`nodeids` written 22:12:46 (18s ago) — actively debugging.
- **Digest drift:** dirty-content digest `68652fa5` ≠ wave25 `18ee067c` ≠ wave22 freeze `c5be35c2` — confirmatory 6-cell L1 re-run remains REQUIRED on first durably-idle tick.
- **Decision:** STAND DOWN (no-overlap-writers; no-benchmark-during-heavy-work). No commits, no subagents.
- **Post-idle plan (unchanged):** (a) re-pin freeze; (b) confirmatory 6-cell L1 re-run serial on the admitted corpus `225a9f7a` / harness `c890c361`; (c) README EN/ID quality verification (candidate content exists since 20:14); (d) hard gates: codegraph L1 (Node 20–24, user call), L2+ (hardware), corpus/harness divergence reconciliation (user call), final audit.

---

## Corrections applied (2026-11-28)

| # | original text | corrected to | evidence |
|---|---|---|---|
| 1 | L54 "two corpora (ours 8a31fb71 canonical / theirs 225a9f7a M3-defective)" | staging tree `24ee7fa9`/`8a31fb71` (677,295 B, fails `verify_materialized`) vs admitted corpus `225a9f7a` (1,307,413 B, PASS) | `admitted/verification-pass1.json`, `-pass2.json`; run11 L16-24 |
| 2 | L49 "tree_digest 225a9f7a = pre-wave7 M3-defective" | admitted corpus, and the tree that contains the 642,093 B `codegraph/CHANGELOG.md` M3 identified | `stat` 642,093 B; `diff -rq` |
| 3 | L11 "artifact SETARA (757,760 ≤ 1,488,978 gate)" | **KALAH** — 757,760 vs 718,185 B = +39,575 B / +5.5 % vs 1.45 % tolerance; 1,488,978 is the F2 budget | `verifier.py` `ingest_artifact_mb` rel 2 % / abs_cap 2 %; `decision-next-step.json` |
| 4 | L13 "ledger byte-identity" | "ledger rows equal after canonical-JSON normalisation" | L-012; g14-rereview L64 |
| 5 | L15 "EXPECTED_CORPUS_SHA256 mismatch (2c6702d0 vs computed 8a31fb71)" | method mismatch over one tree; canonical digest `24ee7fa9`; harness `c890c361` | digest recomputation, audit-numeric §0.2 |
| 6 | L50 "OUR canonical corpus … ingested canonical corpus 8a31fb71" | staging fan-out corpus, explicitly not the admitted L1 corpus | run11 L7-10 |
| 7 | L92 "harness 8a31fb71" | `8a31fb71` is a corpus digest; harness is `c890c361` | `wave22/freeze.json` |
| 8 | L38 "0.727 MB" | 757,760 B (0.7227 MiB) | wave22 ledger |
| 9 | L153/158/168/174/182/189 "canonical corpus 8a31fb71" | "admitted corpus 225a9f7a" for future re-runs; past measurements labelled staging | run11 |
