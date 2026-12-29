# L3 Plan — Finish #1 improvement loop (wave16)

Scope: PLAN ONLY. No source edits, no benchmarks, no commits. All line references verified
against the frozen working tree (HEAD 4064f32e + frozen dirty digest 4a62efb9; the wave12
store is schema v7, produced by this tree). Probes executed are saved under `probes/`.

Frozen baselines (wave12/13, scorer `bench/competitive/runners/l1_baseline.py`):
- F1 `ingest_peak_rss_mb`: KYC 80.16 MB vs graphify 69.38 MB → KALAH.
- F2 `ingest_artifact_mb`: KYC 1.633 MiB (1,712,128 B) vs graphify 0.685 MiB → SETARA (floor 1.0 MiB).

Scorer verdict rule (l1_baseline.py:613-627, METRICS floors at :68-78):
`tol = max(floor, 0.05 * max(|a|,|b|), noise)`; SETARA when `|a-b| <= tol`; lower-is-better for both.
- F1 floor = 10.0 MB → SETARA band edge: kyc ≤ 79.38 MB; MENANG requires kyc < 59.38 MB.
- F2 floor = 1.0 MiB → SETARA holds while kyc ≤ 1.685 MiB; MENANG is arithmetically
  unreachable (would need kyc < 0.685 − 1.0 < 0). F2's goal this cycle is nominal-gap
  reduction with zero regression risk, not a verdict flip.

---

## FIX-1 — F1 `ingest_peak_rss_mb` (RC-g11w12-graphify-ingest_peak_rss_mb)

- fix_id: `FIX-w16-f1-lazy-pypdf-and-dict-proposals`
- finding_id: `F-g11w12-graphify-ingest_peak_rss_mb`
- root_cause_id: `RC-g11w12-graphify-ingest_peak_rss_mb`

### SMALLEST ORIGINAL FIX

**Critical plan-level correction to the L2 sketch.** L2 sketch (a) proposed lazy-importing
`documents` out of `pipeline.py` module scope. That does NOT help the scored run: the frozen
L1 corpus contains 40 markdown files, and `pipeline.py:1049`
(`document_language = language if language in _DOCUMENT_LANGUAGES else None`) routes them into
the document lane, so `documents` is imported on every scored ingest regardless. The actual
pypdf/cryptography cost enters through `documents.py:50` (`from pypdf import PdfReader`), and
the markdown path never uses PdfReader (verified: `_extract_markdown` and `_scan_markdown`
contain no PdfReader reference — probe `probes/f1-import-ladder.txt`; PdfReader is used only in
`_extract_pdf`, documents.py:712). The minimal fix that fires on THIS corpus is therefore one
level down:

**Part A (IN SCOPE) — defer the pypdf import to the PDF branch.**

- File: `src/know_your_context/ingest/documents.py`
- Change 1: delete line 50 (`from pypdf import PdfReader`).
- Change 2: inside `_extract_pdf` (definition at line 710; current body begins
  `try:` / `reader = PdfReader(io.BytesIO(data))` at lines 711-712), add a function-local
  import as the first statement:
  ```python
  def _extract_pdf(path: str, data: bytes, config: ChunkingConfig) -> DocumentExtractionResult:
      from pypdf import PdfReader  # deferred: markdown/text corpora never pay pypdf+cryptography
      try:
          reader = PdfReader(io.BytesIO(data))
  ```
- Nature: behavior-preserving. Same call graph for PDFs (import happens once, cached in
  `sys.modules`); markdown/text paths never trigger it. No signature, return-value, or
  error-type changes (`PdfParseError`/`PdfEncryptedError` raising sites unchanged).
- Evidence this is the dominant import cost: probe `probes/f1-import-ladder.txt` —
  `import know_your_context.ingest.pipeline` lifts RSS 11.2 → 50.9 MB and loads 74
  pypdf-family modules (pypdf, cryptography, _openssl, _cffi_backend); L2 measured
  pypdf alone at +24 MB (10 → 34 MB). On the markdown-only L1 corpus, Part A keeps all
  74 modules out of the process.

**Part B (IN SCOPE) — replace whole-run pydantic proposal accumulation with plain dicts.**

- File: `src/know_your_context/ingest/pipeline.py`
- Sites (verified at frozen tree):
  - `:523-524` — `_RunState.proposals_nodes: list[GraphNode]` / `proposals_edges: list[GraphEdge]`
    → retype to `list[dict[str, Any]]`.
  - `:538-539` — initializers stay `[]` (unchanged).
  - `:1480-1513` — `_collect_proposal_nodes`: instead of constructing `GraphNode(...)`/
    `GraphEdge(...)` per symbol/edge, append the already-normalized plain dicts
    (`{"node_id": ..., "kind": ..., "name": ..., "path": ..., "line": ..., "col": ...}` /
    `{"source": ..., "target": ..., "kind": ...}`). Keep the existing skip conditions
    (the `make_node_id` identity checks at :1486-1491 and the `known`-set membership
    filters at :1508-1509) EXACTLY as they are — they define which rows reach the report.
    The validation currently performed by the pydantic constructors must be preserved as
    plain checks (non-empty node_id/name; the existing try/except mapping to `continue`).
  - `:1515-1569` — `_primary_suggestions`: construct `GraphNode`/`GraphEdge` from the dicts
    at the point of `graph.add_node`/`graph.add_edge` (lines :1539-1548), inside the existing
    try/except. The returned `primary_suggestions` mapping (:1559-1569) is byte-identical
    because `propose_primary_splits` receives the same UniversalGraph contents in the same
    insertion order.
- Nature: behavior-preserving on the scorer-visible surface. `primary_suggestions` is a
  report field (`pipeline.py:411,433`) — the plan REQUIRES a byte-equality probe of the
  report JSON before/after on the frozen corpus (see REGRESSION PROBE). RSS saving comes
  from not holding ~2069 frozen pydantic GraphNode (+4-5 MB) and ~2069 GraphEdge (+2 MB)
  instances for the whole run (L2 measurement); dicts are transiently promoted to pydantic
  only inside `_primary_suggestions`.
- Deferred from L2 sketch (b): "build UniversalGraph only when split suggestions are
  requested" is NOT in scope — `split_thresholds` defaults to None and `_primary_suggestions`
  is always called (pipeline.py:784); making it conditional would change the report shape
  (a scorer-adjacent behavior). Dict accumulation captures most of the win without that risk.

### ACCEPTANCE METRIC

- Metric: `kyc ingest_peak_rss_mb`, median of 3 clean reps, measured by
  `/root/.hermes/cache/scratch/stress3/harness_final.py` (`wait4` ru_maxrss, line 294) on the
  frozen L1 corpus (100 files / 677,295 B, tree sha256 2c6702d0), same host.
- Baseline: 80.16 MB (band 80.04-80.18).
- Target X: **≤ 62 MB**.
  Arithmetic: L2 measured the 1-file floor at 64.7 MB with pypdf loaded; pypdf+cryptography
  cost +24 MB at import (10 → 34 MB standalone; 74 modules in the warm probe). Part A removes
  ~20-24 MB from the floor on a markdown-only corpus → floor ≈ 41-45 MB; adding the
  corpus-dependent term (~15 MB, per L2) gives ≈ 56-60 MB; Part B removes a further ~6-10 MB
  of whole-run pydantic retention → ≈ 50-54 MB expected. Target is set conservatively at
  62 MB (only crediting Part A's ~18 MB against the 80.16 baseline, no credit for Part B).
- Verdict boundary: X = 62 MB ≤ 79.38 MB → flips KALAH → **SETARA** vs graphify 69.38 MB
  (tol = max(10.0, 0.05·80.16) = 10.0; |62 − 69.38| = 7.38 ≤ 10.0). MENANG (< 59.38 MB) is
  plausible if Part B lands cleanly but is NOT the acceptance bar.

### REGRESSION PROBE

- Full pytest suite green: `tests/` — specifically the document lane
  (`tests/test_ingest_documents.py`, `test_ingest_documents_pipeline.py`,
  `test_ingest_documents_properties.py`, `test_fixture_documents.py`), pipeline behavior
  (`test_ingest_pipeline.py`, `test_ingest_pipeline_properties.py`, `test_pipeline_stages.py`,
  `test_ingest_memory_bounds.py` — tracemalloc retention gates), and the lazy-import precedent
  (`test_cli_lazy_startup.py` pattern; add an analogous assertion that importing
  `know_your_context.ingest.documents` no longer loads `pypdf`).
- Report byte-equality: run `kyc --store <tmp> ingest-directory` on the frozen corpus with
  the pre-fix and post-fix code; the `primary_suggestions` array in the JSON report must be
  byte-identical, and the store's `symbols`/`graph_edges`/`unresolved_refs` row sets must be
  identical (same counts: 2069 / 2227 / 1279; same digests per row).
- PDF path still works: `tests/test_ingest_documents.py` covers PDF extraction; the
  function-local import must not change `PdfParseError`/`PdfEncryptedError` behavior.

### BUDGET

- Files touched: ≤ 3 (`ingest/documents.py`, `ingest/pipeline.py`, optionally one test file
  adding the no-pypdf-import assertion).
- LOC delta: ≤ 60 (Part A ≈ 2 lines; Part B ≈ 40 lines mechanical rewrite of two functions).
- Subagent build sessions: ≤ 2.

### ROLLBACK

- Git-level: single commit per part; `git revert <sha>` restores exact prior behavior. No
  schema or artifact-format change — old and new code read/write identical stores.
- Schema-level: none (no migration involved).

### RISKS + FALSIFIERS

- Falsifier (carried from L2, restated for the corrected fix): if deferring the pypdf import
  does NOT drop the 1-file **markdown** ingest floor by ~20 MB (measure: 1-file `.md` ingest
  before/after, `/usr/bin/time -v`), the import-cost hypothesis is wrong for this corpus —
  stop and re-diagnose before attempting Part B.
- Risk: some transitive importer re-imports pypdf anyway (e.g. an analytics module imported
  during ingest). Mitigation: the plan's acceptance probe includes
  `python -c "import sys, know_your_context.ingest.pipeline; print([m for m in sys.modules if m.startswith(('pypdf','cryptography'))])"`
  after a markdown-only ingest — must print `[]`.
- Risk (Part B): pydantic validation was silently coercing some field (e.g. `col` int
  conversion). Mitigation: the existing `int(...)` conversions at :1479-1481 stay in
  `_collect_proposal_nodes`; byte-equality probe on the report catches any drift.
- Risk: `test_ingest_memory_bounds.py` tracemalloc gates are calibrated; dict accumulation
  should only lower retention, but a gate asserting an upper bound could need re-baselining
  (allowed: it is a memory-improvement, documented in the commit).

---

## FIX-2 — F2 `ingest_artifact_mb` (RC-g11w12-graphify-ingest_artifact_mb)

- fix_id: `FIX-w16-f2-schema-v8-index-diet`
- finding_id: `F-g11w12-graphify-ingest_artifact_mb`
- root_cause_id: `RC-g11w12-graphify-ingest_artifact_mb`

### SMALLEST ORIGINAL FIX

**Falsifier executed (de-risked).** Probe `probes/f2-falsifier-dbstat.txt`: on a /tmp copy of
the wave12 store, dropping all 8 candidate secondary indexes + VACUUM yields
1,712,128 → 1,003,520 B (−0.676 MiB) with row counts unchanged (45/2069/2227/1279).
Index amplification is confirmed as the dominant recoverable term. Probe
`probes/f2-per-index-savings.txt` gives per-index attribution (post-VACUUM deltas):
idx_graph_edges_source_kind 240 KiB, idx_graph_edges_target_kind 240 KiB, idx_symbols_path
196 KiB, idx_unresolved_source 176 KiB, idx_symbols_kind 148 KiB, idx_unresolved_target_name
136 KiB, idx_symbols_lower_name 156 KiB, idx_symbols_name_tail 156 KiB.

**Index-usage evidence** (probe `probes/f2-index-usage-explain.txt`, EXPLAIN QUERY PLAN on the
wave12 store + source grep):
- `idx_symbols_kind` — used only by `resolve/synthesis.py` kind scans
  (`WHERE kind = 'import'|'class'|'interface'`, `kind IN ('function','method')`; synthesis.py
  lines 567,853,909,952-953,1061,1163). Not on the ingest hot path; 2069-row scan is trivial.
- `idx_unresolved_target_name` — NO query uses it (debt.py:71 scans; resolver uses
  source_node_id / name_tail). Dead weight.
- `idx_unresolved_source` — resolver.py:813,979-981 (`WHERE kind='imports' AND
  source_node_id = ?`). Resolve-pass only; 1279-row table.
- `idx_graph_edges_source_kind` — outgoing adjacency (store.py:2181-2187) used by
  code_intel/retrieval queries; NOT used by the ingest edge-dedup probe (the planner picks
  idx_graph_edges_target_kind for it — probe line 17).
- `idx_graph_edges_target_kind` — ingest hot path (edge dedup probe store.py:2060-2066,
  delete-missing pipeline.py:1385). **KEEP.**
- `idx_symbols_path` — ingest delete-missing per-file scan (pipeline.py:1378) and
  `symbols_for_file` (store.py:2021). Ingest-adjacent; dropping turns each deleted/unchanged
  file check into a 2069-row scan. **KEEP this cycle** (conservative; revisit with timing
  budget in a later cycle).
- `idx_symbols_lower_name`, `idx_symbols_name_tail` — resolver hot path (resolver.py:856,
  902, 939; store.py:1939,1983). **KEEP.**

**In scope for schema v8 (minimal, query-safe set of 3):**
drop `idx_symbols_kind`, `idx_unresolved_target_name`, `idx_unresolved_source`.
Measured combo saving: 1,712,128 → 1,462,272 B (−249,856 B ≈ −244 KiB) before considering
that ingest-time page layout tracks the probe closely (same corpus, same rows).

Exact change sites (mirroring the v7 precedent):
1. `src/know_your_context/store.py`:
   - `:82` — `SCHEMA_VERSION = 7` → `8`.
   - after `:442` (`_SCHEMA_V7_STATEMENTS`) — add
     `_SCHEMA_V8_DESCRIPTION`, `_SCHEMA_V8_DROPPED_INDEXES = ("idx_symbols_kind",
     "idx_unresolved_target_name", "idx_unresolved_source")`,
     `_SCHEMA_V8_STATEMENTS = tuple(f"DROP INDEX {n}" for n in ...)`.
   - extend `_check_v7_objects` pattern (:962-977) with `_check_v8_objects` (recorded ≥ 8 →
     the 3 indexes absent; 3 ≤ recorded < 8 → present), called from the consistency check.
   - add `_migrate_v8` mirroring `_migrate_v8` on the `_migrate_v7` template (:979-991):
     one transaction, DROP INDEX × 3, INSERT INTO schema_versions (8, ...).
   - fresh-store path: remove the 3 CREATE INDEX statements from the v3 constant
     (`:310` idx_symbols_kind, `:344` idx_unresolved_source, `:345` idx_unresolved_target_name)
     ONLY IF the v3 constant is what fresh stores execute — verify against the fresh-store
     creation path; the v7 precedent kept v3 intact and dropped via migration, so prefer the
     same: keep v3 constants untouched, let `_migrate_v8` drop them on both fresh and
     existing stores (fresh stores run all migrations).
2. `src/know_your_context/ops/schema_migrations.py`:
   - add `Migration(version=8, name="index_diet_v8", up_file="0008_up.sql",
     down_file="0008_down.sql", data_guard_sql=None)` after the v7 entry (:187-198);
   - extend the v7 consistency block (:300-307) with the v8 dieted set;
   - `SUPPORTED_DOWN_TARGETS` (:65) stays {2..6} → add 7 (v8→v7 rollback must be supported).
3. `src/know_your_context/migrations/versions/0008_up.sql` / `0008_down.sql`: new artifacts
   mirroring 0007 (down re-creates the 3 indexes with their original definitions from
   store.py:310,344,345).
4. `tests/test_store_v8.py`: new file mirroring test_store_v7.py (fresh store records v8,
   dieted indexes absent, survivors present — including idx_symbols_path, both edge adjacency
   indexes, idx_symbols_lower_name, idx_symbols_name_tail, idx_unresolved_pending).
5. `tests/test_schema_migrations.py`: extend the v7 rollback tests with v8→v7 round-trip.

**Deferred from L2 sketch:** (b) string interning / integer surrogate ids — wide blast radius
(touches every read path), deferred. (c) section-level markdown granularity — changes the
query-visible symbol set (removes ~1377 paragraph symbols), which alters W1/W2 query surfaces
and requires re-scored quality gates; deferred to a separate cycle. (Also deferred: dropping
idx_graph_edges_source_kind / idx_symbols_path — the two largest single-index wins — because
they touch query/delete hot paths; they are the next cycle's candidates with a timing budget.)

### ACCEPTANCE METRIC

- Metric: `kyc ingest_artifact_mb`, median of 3 clean reps, harness_final.py:188-190
  (`kyc.sqlite3` bytes) on the frozen L1 corpus, same host.
- Baseline: 1.633 MiB (1,712,128 B).
- Target Y: **≤ 1.42 MiB** (1,489,000 B).
  Arithmetic: probe-measured saving for the exact 3-index set is 249,856 B
  (1,712,128 → 1,462,272 B = 1.395 MiB) on the wave12 store copy. Target adds ~0.03 MiB
  slack for run-to-run page-layout variance; the probe result (1.395 MiB) is the expected
  value. Note the harness measures the file immediately after ingest (no explicit VACUUM) —
  the builder MUST verify whether the ingest path's final file shrinks by the probed amount
  without VACUUM; if auto_vacuum=0 leaves dropped-index pages on the freelist, the fix
  includes either a final `VACUUM` in the ingest path (check store.py:191-234 pragmas first)
  or the acceptance probe measures post-`PRAGMA wal_checkpoint` file bytes exactly as the
  harness does. This is the #1 execution risk for F2 — see RISKS.
- Verdict boundary: verdict stays **SETARA** (floor 1.0 MiB; |1.42 − 0.685| = 0.735 ≤ 1.0).
  Acceptance is the nominal-gap reduction 1.633 → ≤ 1.42 MiB with zero query-visible change;
  the finding closes when the gap narrows as predicted and no regression probe fires.
  (MENANG is arithmetically unreachable this cycle — floor 1.0 > graphify 0.685.)

### REGRESSION PROBE

- Full pytest suite green, specifically: `tests/test_store_v7.py` (must still pass — v7
  invariants preserved), new `tests/test_store_v8.py`, `tests/test_schema_migrations.py`
  (v8 up/down round-trip), `tests/test_ops_migrate.py`, `tests/test_store_v3.py`,
  `test_store_v5.py`, `test_store_v6.py`, `tests/test_query_code_index_fallback.py`,
  `tests/test_synthesis_query_batching.py` (covers the synthesis kind scans that lose
  idx_symbols_kind), `tests/test_retrieval_v2_query.py`, `tests/test_analytics_query_tools.py`.
- Query-result byte-equality on the frozen corpus: run the scorer's query manifest
  (`bench/competitive/quality/query-manifest.json`) against pre-fix and post-fix stores;
  all W1/W2 results must be byte-identical (indexes never change results, only plans).
- Resolver behavior: `tests/test_ingest_retry_sweep.py` and resolver tests cover the
  unresolved_refs paths losing idx_unresolved_source.
- Migration contract: `verify_schema` must report consistent for v8 stores; v8→v7 rollback
  restores the 3 indexes and re-opens cleanly (mirror test_schema_migrations.py:211-227).

### BUDGET

- Files touched: ≤ 7 (store.py, ops/schema_migrations.py, 2 new SQL artifacts,
  test_store_v8.py, test_schema_migrations.py, optionally test_store_v7.py comment updates).
- LOC delta: ≤ 180 (mostly boilerplate mirroring v7; SQL artifacts ≈ 30 lines).
- Subagent build sessions: ≤ 2.

### ROLLBACK

- Git-level: revert the fix commit(s); v7 code opening a v8 store raises SchemaStateError
  (fail-closed version check, store.py:766-768: "database schema is v{recorded}, newer than
  this build supports") — so a code revert REQUIRES rolling any v8 store back first.
- Schema-level: `kyc` ops rollback path — `rollback_to(path, target=7)` (schema_migrations.py:346)
  executes 0008_down.sql (re-creates the 3 indexes) in one BEGIN IMMEDIATE transaction with
  post-rollback `verify_schema`. Indexes are structural: zero data loss, no
  `allow_data_loss` needed (data_guard_sql=None). For the benchmark loop itself: the harness
  always ingests into a fresh store path, so rollback is only relevant for operator stores.

### RISKS + FALSIFIERS

- Falsifier (EXECUTED, PASSED): DROP INDEX × 8 + VACUUM on a copy yielded 0.957 MiB —
  index amplification confirmed dominant (probe f2-falsifier-dbstat.txt). The scoped 3-index
  variant is probed at 1.395 MiB (f2-per-index-savings.txt).
- Risk #1 (freelist): auto_vacuum=0 (L2 observation) — DROP INDEX pages may stay on the
  freelist and the harness measures the raw file. The v7 diet faced the same physics and
  produced a measured artifact reduction in the wave12 run (the wave12 store at v7 is the
  baseline and its freelist is only 7 pages), which is evidence that DROP INDEX during
  migration + fresh ingest layout does reclaim the bytes. The builder MUST confirm the
  post-fix fresh-ingest file size on the frozen corpus matches the probe within ±32 KiB;
  if not, add `VACUUM` at the end of `_migrate_v8` (fresh stores) — still behavior-safe.
- Risk #2 (query latency): synthesis kind scans become full 2069-row scans; resolver
  source_node_id probes scan 1279 rows. At L1 scale this is sub-millisecond; the scorer's
  query_all_p50_ms floor is 100 ms, so regression risk is negligible — but
  query_all_p50_ms must be re-measured and reported (not gated) in L5 verification.
- Risk #3: a future v9 wanting idx_symbols_kind back must re-create it (down/up artifacts
  already provide the pattern).

---

## ORDERING

**Land FIX-2 (schema v8) first, then FIX-1 (RSS).** Rationale:
- FIX-2 changes the artifact bytes → it moves the F2 baseline. FIX-1 changes no artifact
  bytes (import order and in-memory representations only). Landing FIX-2 first means the F2
  re-measurement is attributable to exactly one change.
- Both touch disjoint files (store.py + migrations vs documents.py + pipeline.py), so no
  merge conflict; the ordering is purely for measurement attribution.
- If FIX-1 lands first, the F2 measurement is unaffected anyway (RSS fix doesn't touch the
  store), so this ordering is a preference, not a requirement — but FIX-2's VACUUM/freelist
  question (Risk #1) is the loop's largest measurement uncertainty and should be resolved
  first.

## DEFERRED (explicit)

| Sketch part | Reason |
|---|---|
| F1: lazy-import `documents` from pipeline.py module scope | Does not fire on the frozen corpus (40 markdown files route into the document lane every run). Superseded by deferring pypdf inside documents.py. |
| F1: build UniversalGraph only when split suggestions requested | Changes report shape (`primary_suggestions` always present today, pipeline.py:784); scorer-adjacent behavior risk. |
| F2(b): string interning / integer surrogate ids | Touches every read/write path; wide blast radius; needs its own diagnosis-to-plan cycle. |
| F2(c): section-level markdown granularity | Removes ~1377 paragraph symbols + ~1700 contains edges from the query-visible entity set → changes W1/W2 query surfaces; requires re-scored quality gates. Largest single lever (~-1700 rows) but NOT behavior-preserving. |
| F2: drop idx_graph_edges_source_kind (240 KiB) | Query-path index (outgoing adjacency); needs a query-latency budget and re-measurement. Next cycle's candidate. |
| F2: drop idx_symbols_path (196 KiB) | Ingest delete-missing path uses it per file (pipeline.py:1378); needs timing evidence that 2069-row scans per deleted file stay within the ingest_wall_s budget. |
