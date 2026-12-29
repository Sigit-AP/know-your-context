# L1 FTS/Webview v8 Regression Review

**Date:** 2026-11-25
**Reviewer:** Independent subagent (Run8 P9 scope)
**Subject:** v8 schema interning broke the FTS/retrieval_v2/webview read path; §4 declaration blocked
**Evidence base:** live pytest runs on the uncommitted v8 tree (HEAD `4064f32` + working-tree changes), `src/` code inspection, `l1-run8-report.md`

---

## 1. Exact Failing Queries (evidence: live pytest + SQL reproduction)

### 1.1 `retrieval_v2/fts.py` — FTS5 external-content index

| Query | Location | Error |
|---|---|---|
| `INSERT INTO retrieval_v2_symbols_fts(retrieval_v2_symbols_fts) VALUES('rebuild')` | `fts.py:153` | `sqlite3.OperationalError: no such column: T.kind` |
| `SELECT count(*), IFNULL(sum(length(node_id) + length(name) + length(kind) + length(path) + abs(line) + abs(col)), 0) FROM symbols` | `fts.py:82-85` (`_fingerprint`) | `no such column: node_id` (would fail if reached) |
| `SELECT seq FROM symbols_watch WHERE id = 1` | `fts.py:91` (`_watch_seq`) | `no such table: symbols_watch` (on migration-path stores; see §2.3) |

**FTS5 schema:** `fts5(name, kind, path, content='symbols', content_rowid='rowid')` — the external-content contract requires `symbols` to expose `name`, `kind`, `path` as readable columns. v8 interned `kind`→`kind_id` and `path`→`path_id`, so the FTS5 rebuild command dies on `T.kind`.

### 1.2 `retrieval_v2/lookup.py` — FTS channel query

| Query | Location | Error |
|---|---|---|
| `SELECT s.node_id, s.name, s.kind, s.path, s.line, s.col, bm25(...) FROM retrieval_v2_symbols_fts CROSS JOIN symbols AS s ON s.rowid = retrieval_v2_symbols_fts.rowid WHERE ... MATCH ?` | `lookup.py:307-313` | `no such column: s.node_id` (v8 replaced `node_id` TEXT with `node_pk` INTEGER) |

### 1.3 `serve/webview.py` — HTTP 500 endpoints

| Endpoint | Query | Location | Error |
|---|---|---|---|
| `GET /api/symbols` | `SELECT COUNT(*) AS n FROM symbols WHERE kind = ?` | `webview.py:2289` | `no such column: kind` |
| `GET /api/symbols` | `SELECT node_id, name, kind, path, line, col FROM symbols ... ORDER BY node_id` | `webview.py:2291` | `no such column: node_id` |
| `GET /api/search/symbols` | `SELECT node_id, name, kind, path, line FROM symbols WHERE name LIKE ?` | `webview.py:2343` | `no such column: node_id` |
| `GET /api/refs` | `SELECT source_node_id, target_name, name_tail, kind, failure_reason, attempts FROM unresolved_refs` | `webview.py:1945` | `no such column: source_node_id` |
| `GET /api/refs/pending\|failed\|resolved` | `SELECT ref_id, source_node_id, target_name, name_tail, kind, status, attempts, failure_reason, first_seen FROM unresolved_refs` | `webview.py:2374` | `no such column: source_node_id` |
| `GET /api/search` | (via `lookup.search()` → FTS channel) | `webview.py:1135` | cascades from §1.2 |

### 1.4 `resolve/synthesis.py` — pipeline stage

| Query | Location | Error |
|---|---|---|
| `SELECT source, target, kind FROM graph_edges ORDER BY source, target, kind LIMIT ? OFFSET ?` | `synthesis.py:407` | `no such column: source` (v8 interned to `source_pk`/`target_pk`/`kind_id`) |

---

## 2. What the v8 Schema Change Broke

### 2.1 Column interning (TEXT → INTEGER FK)

| Table | v7 column | v8 replacement | Broken consumers |
|---|---|---|---|
| `symbols` | `node_id TEXT` | `node_pk INTEGER PK → nodes(node_pk)` | `fts.py`, `lookup.py`, `webview.py` |
| `symbols` | `kind TEXT` | `kind_id INTEGER → kinds(kind_id)` | `fts.py`, `lookup.py`, `webview.py` |
| `symbols` | `path TEXT` | `path_id INTEGER → paths(path_id)` | `fts.py`, `lookup.py`, `webview.py` |
| `graph_edges` | `source TEXT`, `target TEXT`, `kind TEXT` | `source_pk`, `target_pk`, `kind_id` INTEGER FKs | `synthesis.py` |
| `unresolved_refs` | `source_node_id TEXT`, `kind TEXT` | `source_node_pk`, `kind_id` INTEGER FKs | `webview.py` refs endpoints |

### 2.2 Dropped derived columns

| Table | Dropped column | Replacement |
|---|---|---|
| `symbols` | `name_tail` | compute at query time |
| `files` | `path_rev` | compute at query time |

### 2.3 Dropped / missing triggers (parity gap)

- `store.py` `_SCHEMA_V8_STATEMENTS` (lines 592-599) **does** recreate `symbols_watch_ins/upd/del` triggers on the new `symbols` table.
- `migrations/versions/0008_up.sql` **does not** include these trigger recreations.
- **Consequence:** stores migrated via the SQL file (auto-migrate-on-open in `ops/schema_migrations.py`) lose the `symbols_watch` triggers. The `symbols_watch` table survives (it's not dropped), but without triggers it never increments, so `fts.py`'s event-driven freshness fast-path silently stale-caches.

### 2.4 Dropped indexes

`idx_symbols_kind`, `idx_symbols_lower_name`, `idx_symbols_name_tail`, `idx_files_language`, `idx_files_mtime`, `idx_files_generated`, `idx_files_path_rev` — all dropped. This is intentional (artifact-size diet) but removes the query paths the webview `symbols_payload` `kind = ?` filter used.

---

## 3. Test Failure Surface (live evidence)

| Test file | Result | Notes |
|---|---|---|
| `tests/test_retrieval_v2_fts.py` | **17 failed / 2 passed** | All lifecycle + match tests fail on `no such column: T.kind` |
| `tests/test_retrieval_v2_lookup.py` | **42 failed / 18 passed** | FTS channel, LIKE fallback, fuzzy fallback, filters, freshness all fail |
| `tests/test_webview.py` | **13 failed / 155 passed** | Search (5), refs (3), token auth (2), XSS escape (1), read-only invariant (1), limit caps (1) |
| `tests/test_webview_api_v3.py` | **156 errors / 13 passed** | Nodes, edges, symbols, refs, provenance, determinism routes all error |
| `tests/test_pipeline_stages.py` | **6 failed / 31 passed** | Seal chain, resume drill, index stage — `no such column: source` in synthesis |
| `tests/test_schema_migrations.py` + `test_ops_migrate.py` | **80 passed** | P9 migration fix landed; v8 downgrade registered |
| `tests/test_store_v3.py` + `test_store_v5.py` + `test_store_v6.py` | **57 passed** | Store layer v8-aware |
| `tests/test_codeintel_sql_graph.py` + `test_query_code_index_fallback.py` | **108 passed** | Codeintel read-path fix holds |

**Subtotal of confirmed red:** 17 + 42 + 13 + 156 + 6 = **234 failed/errors** in the files I sampled. The run8 report cites **456 failed / 162 errors** in the full 17,236-test suite — the remaining ~220 failures are in other webview/retrieval/pipeline surfaces I did not individually enumerate (e.g., `test_webview_backend_parity.py`, `test_webview_async.py`, `test_webview_isolation_overload.py` pass; the red is concentrated in the v3 API and ingestion pipeline).

---

## 4. Minimal Fix Assessment

### 4.1 What must change

| Layer | File | Fix |
|---|---|---|
| **FTS schema** | `retrieval_v2/fts.py` | Rebuild the FTS5 external-content table against the v8 interned surface. Options: (a) denormalize — create a module-owned `retrieval_v2_symbols_fts` content table with `name`, `kind`, `path` TEXT columns populated by a join through `kinds`/`paths`/`nodes`; (b) switch to FTS5 contentless-delete with manual sync triggers; (c) drop external-content and maintain a standalone FTS table. **(a) is minimal** — it preserves the existing `bm25(name, kind, path)` ranking and `CROSS JOIN symbols ON rowid` shape. |
| **FTS freshness** | `retrieval_v2/fts.py` | `_watch_seq` reads `symbols_watch`; the triggers exist in `store.py` but not in `0008_up.sql`. **Add trigger recreation to `0008_up.sql`** to restore parity. |
| **FTS fingerprint** | `retrieval_v2/fts.py` | `_fingerprint` references `node_id`, `kind`, `path` — must join `nodes`/`kinds`/`paths` or use the denormalized FTS content table. |
| **Lookup query** | `retrieval_v2/lookup.py` | The FTS channel query joins `symbols AS s ON s.rowid = FTS_TABLE.rowid` and selects `s.node_id, s.kind, s.path`. With v8, `symbols.rowid` no longer exists (INTEGER PK `node_pk` makes it a WITHOUT ROWID table? No — SQLite tables with INTEGER PRIMARY KEY still have rowid alias). Actually `node_pk INTEGER PRIMARY KEY` means `rowid` aliases to `node_pk`. But `s.node_id` is gone. Fix: select `n.node_id`, `k.kind`, `p.path` via joins, or use the denormalized FTS content table directly. |
| **Webview symbols** | `serve/webview.py` | `symbols_payload` and `symbol_prefix_payload` select `node_id, kind, path` from `symbols`. Fix: join `nodes`/`kinds`/`paths`. |
| **Webview refs** | `serve/webview.py` | `refs_payload` and `refs_by_status_payload` select `source_node_id, kind` from `unresolved_refs`. Fix: join `nodes`/`kinds`. |
| **Synthesis** | `resolve/synthesis.py` | `_load_existing_edge_keys` selects `source, target, kind` from `graph_edges`. Fix: join `nodes`/`kinds`. |

### 4.2 What does NOT need to change

- `store.py` v8 schema statements — already correct (includes trigger recreation).
- `ops/schema_migrations.py` — v8 downgrade registered, 80/80 tests pass.
- `code_intel_sql.py` — read-path fix landed, 108 tests pass.
- Ingest write path — `pipeline.py` and `store.py` upserts are v8-aware.

### 4.3 Minimal fix scope estimate

- **Files:** 4 (`fts.py`, `lookup.py`, `webview.py`, `synthesis.py`) + 1 migration file (`0008_up.sql` trigger parity).
- **Lines:** ~40-60 lines of SQL rewrite (joins instead of direct column references).
- **Risk:** Low — all changes are read-path; no write-path or migration logic changes. The v8 schema itself is sound (artifact size target met, 0.781 MB < 0.852).

---

## 5. Is Fixing FTS/Webview Sufficient for §4 Declaration?

**No.** Three gates remain:

| Gate | Status | Blocker |
|---|---|---|
| **P9 repo gates** | **FAIL** | 456 failed / 162 errors in full suite. FTS/webview fix addresses the root cause, but the full suite must be re-run green. |
| **T2 stretch (artifact vs graphify)** | **NOT MET** | 0.781 MB vs 0.738 MB (+5.9%). SETARA within band, but the stretch goal is open. Requires either further artifact reduction or a signed ACCEPT decision per §4 wording rules. |
| **Full repo gates re-run** | **PENDING** | Run8 Required Action #2: full pytest (~10 min), ruff, pyright, `uv lock --check`, license_guard, bench check, bandit. Only a full-suite green proves nothing else pins the v7 surface. |

**Additional risk:** The `0008_up.sql` / `store.py` parity gap (missing `symbols_watch` triggers in the SQL file) means stores migrated via auto-migrate-on-open will have a silently stale FTS freshness token. This must be fixed before the full suite re-run, or the `test_retrieval_v2_fts.py` freshness tests will flake.

---

## 6. Evidence Index

| Claim | Evidence |
|---|---|
| `no such column: T.kind` on FTS rebuild | Live pytest: `tests/test_retrieval_v2_fts.py::TestLifecycle::test_ensure_creates_table_and_meta` |
| `no such column: node_id` on webview symbols | Live pytest: `tests/test_webview.py::TestSearchEndpoint::test_search_finds_symbol` → HTTP 500 |
| `no such column: source_node_id` on webview refs | Live pytest: `tests/test_webview.py::TestRefsEndpoint::test_shape` → HTTP 500 |
| `no such column: source` on synthesis | Live pytest: `tests/test_pipeline_stages.py::TestIngestionStagesReal::test_index_stage_reports_rebuild` |
| `symbols_watch` triggers missing from `0008_up.sql` | `grep -n symbols_watch src/know_your_context/migrations/versions/0008_up.sql` → 0 matches; `store.py:592-599` has them |
| v8 schema interning details | `src/know_your_context/migrations/versions/0008_up.sql` lines 28-34, 38-44, 50-56 |
| Run8 full-suite failure count | `docs/research/l1-run8-report.md` line 13: "456 failed / 16617 passed / 162 errors" |
| Migration tests pass | Live pytest: `tests/test_schema_migrations.py` + `test_ops_migrate.py` → 80 passed |
| Codeintel tests pass | Live pytest: `tests/test_codeintel_sql_graph.py` + `test_query_code_index_fallback.py` → 108 passed |

---

## 7. Verdict

The v8 schema interning is **architecturally correct** (artifact size target met, write path holds, codeintel read path fixed) but **incomplete**: the FTS/retrieval_v2/webview read surface was not migrated. The minimal fix is a mechanical SQL rewrite of 4 files + 1 migration parity fix. Fixing it unblocks P9, but §4 declaration additionally requires (a) full repo gates green, and (b) disposition of the open T2 stretch finding.
