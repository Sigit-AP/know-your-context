# L3 Plan Review — wave16 (INDEPENDENT, adversarial)

Reviewer: L3 plan review subagent (did not author the plan).
Scope honored: read-only on repo + wave15/16 artifacts + wave12 store copies; write-only to
`.superpowers/finish-loop/wave16/review/`. No benchmarks, no corpus ingestion, no commits.
Independent probes executed on /tmp copies only (`/tmp/l3review/`).

Plan under review: `.superpowers/finish-loop/wave16/l3-plan.md` + `l3-plan.json`
(mtime 17:15–17:16 UTC). L2 diagnosis: wave15 (CLOSED, high confidence).

---

## A. LINE-REFERENCE INTEGRITY — PASS (with noted drift)

Spot-checked 14 references against the live tree (HEAD 4064f32e + dirty):

| Plan citation | Actual | Verdict |
|---|---|---|
| documents.py:50 `from pypdf import PdfReader` | exact | OK |
| documents.py:710–712 `_extract_pdf` def + `reader = PdfReader(io.BytesIO(data))` | exact (710 def, 711 try, 712 reader) | OK |
| pipeline.py:188–194 module-scope `documents` import (try/ImportError) | exact | OK |
| pipeline.py:523–524 `_RunState.proposals_nodes/edges: list[GraphNode/GraphEdge]` | exact | OK |
| pipeline.py:1049 `document_language = language if language in _DOCUMENT_LANGUAGES else None` | exact | OK |
| pipeline.py:1126–1135 document-lane branch calling `_document_extractor.extract_document` | exact | OK |
| pipeline.py:784 `_primary_suggestions` always called | exact | OK |
| pipeline.py:411,433 `primary_suggestions` report field + `to_dict` | exact | OK |
| store.py:82 `SCHEMA_VERSION = 7` | exact | OK |
| store.py:305–349 v3 indexes (310 idx_symbols_kind, 344 idx_unresolved_source, 345 idx_unresolved_target_name) | exact | OK |
| store.py:420–421 v6 indexes; 425–442 v7 diet constants | exact | OK |
| store.py:962–977 `_check_v7_objects`; 979–991 `_migrate_v7` | exact | OK |
| schema_migrations.py:186–198 v7 Migration entry; 297–306 v7 consistency block; 359 `rollback_to` | exact | OK |

Drift found (secondary citations, does not affect change sites):
1. plan: "store.py:766-768" for the fail-closed newer-version error — actual check is
   store.py:785–787 (`raise SchemaVersionTooNew`). Plan also misnames the exception
   `SchemaStateError`; the actual type is `SchemaVersionTooNew` (store.py:786).
2. plan: "schema_migrations.py:65" for `SUPPORTED_DOWN_TARGETS` — actual line 60.
3. plan: "schema_migrations.py:346" for `rollback_to` — actual def at 359 (346 is inside
   `plan_rollback`).
4. plan: "store.py:2181-2187" outgoing adjacency — actual `WHERE {where_column} = ?`
   adjacency builder is at 2224–2229 (`outgoing_edges` at 2247). Substance correct.
5. plan: "store.py:2021 `symbols_for_file`" — the method is named `symbols_in_path`
   (def 2019); line 2021 is its `WHERE path = ?` query. Line right, name wrong.
6. plan: "_collect_proposal_nodes :1480-1513" — function body runs 1480–1529 (edge loop
   included). "_primary_suggestions :1515-1569" — actual 1531–~1585. Ranges truncated.
7. plan: "rollback_to(path, target=7) (schema_migrations.py:346)" — see (3).

Root cause of drift: the dirty tree moved after the plan was written. Plan files mtime
17:15–17:16; `store.py` mtime 17:28:19, `pipeline.py` mtime 17:25:57 (both post-plan).
All PRIMARY change sites (store.py:82/305-349/425-442/962-991, schema_migrations
60/186-198/297-306, documents.py:50/710, pipeline.py:188-194/523-524/1480+) verified
accurate against the CURRENT tree. See REQUIRED CHANGE #1 (re-pin at build time) and the
freeze-integrity note at the bottom.

## B. PLAN-LEVEL CORRECTION CHECK (F1) — PASS

The plan rejects L2 sketch (a) (lazy-import `documents` at pipeline.py module scope) and
instead defers `from pypdf import PdfReader` into `_extract_pdf`. Verified:

- The frozen L1 corpus (wave12 rep1 input) contains exactly 100 files, 40 of them `.md`
  (independently counted). `pipeline.py:1049` routes `markdown` into the document lane
  (`DOCUMENT_LANGUAGES = {"markdown","pdf","text"}`, documents.py:108), and
  `pipeline.py:1126-1135` calls `_document_extractor.extract_document` for them. So
  `documents` IS imported on every scored ingest — lazy-importing it at pipeline scope
  cannot fire. The plan's reasoning is correct.
- Whole-tree grep: `from pypdf import` / `import pypdf` / `import cryptography` /
  `from cryptography` appear ONLY at documents.py:50. All other hits are comments,
  string allowlists (runtime_guard.py:238,249), or doctor's optional-probe list
  (doctor.py:85) — none import at module scope.
- `documents` is imported only by pipeline.py:189. No other importer.
- `_extract_markdown` / `_scan_markdown` contain no `PdfReader` reference (verified via
  `inspect.getsource` — matches probe f1-import-ladder.txt).
- Conclusion: deferring the import into `_extract_pdf` (documents.py:710-712) is
  sufficient to keep all 74 pypdf-family modules out of a markdown-only ingest. The
  correction is sound and is the smallest fix that fires on this corpus.

Non-obvious hazard the plan does NOT name (builder must handle): pipeline.py uses
Python-3.14 parenthesis-less multi-except syntax (`except GraphModelError, ValueError:`,
lines 1491/1516/1528/1553 — PEP 758). Part B rewrites these functions; the rewrite must
preserve the exact exception sets and semantics, and the builder's tooling must not
"modernize"/break them. Byte-equality probe on the report mitigates.

## C. ACCEPTANCE-METRIC SOUNDNESS — PASS

Scorer (l1_baseline.py:611-628, floors :68-78) verified:
`tol = max(floor, 0.05*max(|a|,|b|), noise)`; SETARA when `|a-b| <= tol`; lower-is-better.

- F1: floor 10.0; 0.05*80.16 = 4.008 → tol = 10.0. SETARA edge kyc ≤ 79.38;
  MENANG needs kyc < 59.38. Plan's boundary claims match exactly. Target 62 MB:
  80.16 − 18 (Part A only) = 62.16 ≈ 62 — arithmetic consistent. Part A alone plausibly
  suffices (floor 64.7 − 20-24 = 41-45 + ~15 corpus = 56-60 MB < 62), and the plan says
  so honestly ("only crediting Part A's ~18 MB... no credit for Part B"). The 1-file
  markdown falsifier (~20 MB floor drop) is a real, cheap gate before Part B.
- F2: floor 1.0 MiB; |1.42 − 0.685| = 0.735 ≤ 1.0 → stays SETARA; MENANG arithmetically
  unreachable (needs < −0.315). Plan states this openly — no verdict-flip overclaim.
  Target 1.42 MiB vs probe 1.395 MiB leaves ~25 KiB slack; reasonable.
- Harness measurement points verified: argv at harness_final.py:151, artifact =
  `dir_bytes(kyc.sqlite3)` = plain `st_size` of the main DB file only (:83-88, 188-190),
  RSS = wait4 ru_maxrss (:294). wal/shm sidecars excluded (wave12 wal is 0 B — closed
  cleanly).

## D. REGRESSION-PROBE ADEQUACY — PASS

All 20 named test files exist in `tests/` (verified by listing): test_store_v3/v5/v6/v7,
test_ops_migrate, test_schema_migrations, the four document-lane files, three pipeline
files, test_ingest_memory_bounds, test_cli_lazy_startup, test_query_code_index_fallback,
test_synthesis_query_batching, test_retrieval_v2_query, test_analytics_query_tools,
test_ingest_retry_sweep.

- test_store_v7.py is a real template (10 tests: version pin, fresh-store records v7,
  dieted indexes absent, survivors present) — mirroring it for v8 is the established
  pattern.
- test_schema_migrations.py:211-227 is exactly the v7→v6 rollback round-trip the plan
  cites as the v8→v7 template (33 tests in file).
- test_ingest_documents.py covers PDF extraction (50 pdf/PdfReader hits; synthesized
  fixtures via `_doc_fixtures`) — covers the deferred-import path.
- test_ingest_memory_bounds.py gates are upper bounds (`peak < total_bytes // 2`) —
  dict accumulation can only help; plan's re-baselining note is cautious, not wrong.
- v8 migration design matches the v6/v7 contract: version constant bump, `_SCHEMA_V8_*`
  constants, `_check_v8_objects` mirroring `_check_v7_objects`, `_migrate_v8` mirroring
  `_migrate_v7` (one transaction, DROP INDEX × 3, ledger insert), Migration(version=8)
  entry with up/down SQL artifacts, SUPPORTED_DOWN_TARGETS += 7, consistency-block
  extension. One gap the plan leaves implicit: the dispatch chain
  `_apply_v5_and_v6` (store.py:835-845) must be extended to call `_check_v8_objects` and
  `if SCHEMA_VERSION >= 8 and recorded == 7: self._migrate_v8(conn)` — the plan says
  "called from the consistency check" which covers it only obliquely. See REQUIRED
  CHANGE #2 (make the dispatch edit explicit in the plan so the builder doesn't miss it).

## E. ROLLBACK HONESTY — CONCERN

- Claim "v7 code opening a v8 store raises SchemaStateError (store.py:766-768)":
  substance correct (fail-closed, refuses to open), but two factual errors: the line
  range is 785–787, and the exception type is `SchemaVersionTooNew`, not
  `SchemaStateError`. An operator following the plan literally would grep for the wrong
  type. Materially the rollback story is accurate: a code revert REQUIRES rolling v8
  stores back first — true and correctly stated as a requirement.
- Schema rollback path verified: `rollback_to` (schema_migrations.py:359) runs down
  statements in one BEGIN IMMEDIATE with post-verify; `SUPPORTED_DOWN_TARGETS` currently
  {2,3,4,5,6} at :60 — adding 7 is required and the plan says so. `data_guard_sql=None`
  matches the v7 precedent (indexes are structural). 0007_down.sql re-creates dropped
  indexes with original definitions — the plan's 0008_down.sql mirror is correct.
- The v7 down-artifact comment ("v7 write/query paths remain correct with the indexes
  present") applies equally to v8's three indexes — no hidden coupling found
  (idx_symbols_kind/idx_unresolved_* absence is not load-bearing for correctness
  anywhere; verified by grep of query shapes).

Verdict: CONCERN (not FAIL) because the rollback mechanism is real and correctly
described; only the error type/line citations are wrong.

## F. SCOPE DISCIPLINE — PASS

- Deferred items all carry sound, verified reasons:
  - idx_graph_edges_source_kind (240 KiB): serves outgoing adjacency
    (store.py:2224-2247) used by code_intel/retrieval; EXPLAIN probe confirms the ingest
    edge-dedup probe uses idx_graph_edges_target_kind instead. Deferring with a
    latency-budget requirement is correct conservatism.
  - idx_symbols_path (196 KiB): used by `symbols_in_path` (store.py:2019-2021) and the
    delete-missing per-file scan (pipeline.py:1378). Verified. Keep-this-cycle is
    conservative and stated as such.
  - string interning / integer surrogate ids: genuinely wide blast radius. Sound deferral.
  - section-level markdown granularity: removes ~1377 paragraph symbols from the
    query-visible set → changes W1/W2 surfaces → NOT behavior-preserving. Correctly
    excluded from a behavior-preservation loop.
- No hidden scope creep: F1 touches 2 source files (+1 optional test), F2 touches the
  migration contract files only. Budgets (≤3 files/≤60 LOC; ≤7 files/≤180 LOC) are
  plausible for the described edits.
- The plan's index-usage attributions all verified against source: synthesis.py
  567/853/909/952-953/1061/1163 are exactly the `WHERE kind = ...` scans;
  resolver.py:813 and 979-981 are the `source_node_id = ?` probes; ops/debt.py:71-73
  scans unresolved_refs without any index (matches EXPLAIN "SCAN unresolved_refs");
  idx_unresolved_target_name has zero query users (grep: only ORDER BY target_name,
  which uses a temp b-tree).

## G. MEASUREMENT RISK (freelist / VACUUM) — CONCERN

- Risk is real and independently reproduced: on a /tmp copy of the wave12 store,
  `DROP INDEX` × 3 WITHOUT VACUUM leaves the file at 1,712,128 B (freelist 7 → 43
  pages); only VACUUM reclaims (→ 1,462,272 B). auto_vacuum=0 confirmed on the copy.
- The plan's primary path is nonetheless sound for the SCORED measurement: the harness
  always ingests into a FRESH store, and fresh stores run v3 (create empty indexes) →
  v8 (drop them while empty, ~1 root page each) before any rows are inserted. The
  populated-store index b-trees are never allocated, so the fresh-ingest artifact should
  track the probe's 1,462,272 B closely without any VACUUM. The plan's "+0.03 MiB slack"
  and the ±32 KiB builder verification gate cover the residual page-layout uncertainty.
- The fallback ("add VACUUM at the end of `_migrate_v8`") is mechanically underspecified:
  VACUUM cannot run inside a transaction, and `_migrate_v7`'s template is
  `with self.transaction()` — a literal VACUUM inside `_migrate_v8`'s transaction would
  raise `sqlite3.OperationalError`. The established compaction pattern in this codebase
  is `VACUUM INTO` a staging file in ops/lifecycle.py:628-651, not inline VACUUM in a
  migration. If the fallback ever fires, it must run post-commit (or via VACUUM INTO +
  replace), which is a different shape than "at the end of _migrate_v8". See REQUIRED
  CHANGE #3.
- v7-precedent evidence cited ("wave12 store at v7... freelist only 7 pages") is
  verified true on the copy (freelist 7/418) and does support the fresh-layout argument.

## H. PROBE FIDELITY — PASS

Independent recomputation on my own /tmp copy of the wave12 rep1 store
(`/tmp/l3review/k.sqlite3`, source read-only):

- Row counts: files 45, symbols 2069, graph_edges 2227, unresolved_refs 1279 — match.
- schema_versions: 1..7 recorded — v7 store confirmed.
- pragmas: auto_vacuum=0, freelist 7, page_count 418 — match L2.
- 3-index combo (idx_symbols_kind, idx_unresolved_target_name, idx_unresolved_source)
  DROP + VACUUM: **1,712,128 → 1,462,272 B (−249,856 B = 1.3945 MiB)** — byte-identical
  to probe f2-per-index-savings.txt's "combo +unresolved_source" line.
- F1 import ladder re-run: bare 11.2 MB → `import know_your_context.ingest.pipeline`
  51.2 MB (probe: 50.9), 74 pypdf-family modules loaded (probe: 74, same list head).
  `_extract_markdown`/`_scan_markdown` PdfReader-free; `_extract_pdf` references
  PdfReader. All match.

Probes are faithful; no fabricated numbers found.

---

## Freeze-integrity observation (out of checklist, must surface)

The G10 freeze pins HEAD 4064f32e + dirty digest 4a62efb9 with "15 tracked files
modified (610 insertions, 165 deletions)". The current tree has **17 tracked files
modified, 711 insertions, 202 deletions** — the dirty state has grown since the freeze
(mtimes show edits at 15:25–17:28, i.e. during waves 12–16; the added content is the
W-A-fix / W-D batch-dedup work referenced in the dirty diff comments). The plan's claim
"verified against the frozen working tree (HEAD + frozen dirty digest 4a62efb9)" is
therefore not literally true of today's tree, and the tree shifted again (store.py,
pipeline.py) AFTER the plan was written at 17:15. All primary change sites still verify
accurate, but L4 must not navigate by the plan's secondary line numbers blindly. This is
a loop-hygiene issue for the coordinator (re-pin or amend the freeze), not a plan defect.

## OVERALL VERDICT: PASS-WITH-CONCERNS

Items: A PASS, B PASS, C PASS, D PASS, E CONCERN, F PASS, G CONCERN, H PASS.
(6 PASS, 2 CONCERN, 0 FAIL)

The plan is technically sound: the F1 correction is right and verified end-to-end; the
F2 arithmetic reproduces byte-exactly; scope discipline and deferral reasons all check
out; probes are faithful. The concerns are (E) wrong exception type/line in the rollback
section and (G) an underspecified VACUUM fallback — both fixable with edits to the plan
text, no re-diagnosis needed.

## REQUIRED CHANGES before L4 build may start

1. **Re-pin line references at build time.** The dirty tree moved after plan-writing
   (store.py +pipeline.py mtime 17:25–17:28 > plan mtime 17:15). Builder must re-resolve
   every cited line against the worktree it actually builds in, and the coordinator
   should re-pin or amend the G10 dirty digest (current tree: 17 files, +711/−202 vs
   frozen 15 files, +610/−165). Primary change sites verified accurate today; secondary
   citations (adjacency 2181-2187 → actual 2224-2247; symbols_for_file →
   symbols_in_path:2019-2021; _collect_proposal_nodes range 1480-1513 → 1480-1529;
   _primary_suggestions 1515-1569 → 1531-1585) must be corrected in the plan or in the
   L4 ticket.
2. **Fix the F2 rollback section's error type and lines.** "raises SchemaStateError
   (store.py:766-768)" → "raises SchemaVersionTooNew (store.py:785-787)". Also correct
   schema_migrations.py citations: SUPPORTED_DOWN_TARGETS is :60 (not :65);
   `rollback_to` def is :359 (not :346).
3. **Specify the VACUUM fallback mechanically or strike it.** If the fresh-ingest
   artifact size misses the probe by >32 KiB, the fallback cannot be "VACUUM at the end
   of _migrate_v8" (VACUUM is illegal inside the migration transaction). The plan must
   state the fallback runs post-commit outside the transaction (or uses the
   ops/lifecycle.py VACUUM INTO staging pattern), and that it applies to fresh stores
   only. Primary path (drop-while-empty on fresh stores) needs no VACUUM — keep it that
   way.
4. **Make the v8 dispatch edit explicit.** Add to the plan: extend
   `_apply_v5_and_v6` (store.py:835-845) — or its renamed successor — to call
   `_check_v8_objects(conn, recorded)` and `if SCHEMA_VERSION >= 8 and recorded == 7:
   self._migrate_v8(conn)`, mirroring the v7 pair at :843-845. Currently implied only.
5. **Preserve PEP 758 exception syntax semantics in Part B.** The rewrite of
   `_collect_proposal_nodes`/`_primary_suggestions` must keep the exact exception sets
   (`GraphModelError, ValueError[, KeyError]`) at each site; note that the file uses
   Python 3.14 parenthesis-less multi-except, and tooling must not rewrite it.

No change required to: fix scope, acceptance targets, verdict-boundary math, probe
design, test selection, ordering rationale, or deferral list.
