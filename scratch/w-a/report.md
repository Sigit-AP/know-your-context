# W-A Diagnosis Report — ingest_artifact_mb byte decomposition

**Date:** 2026-11-25
**Store:** `scratch/w-a/l1.sqlite3` (fresh HEAD ingest of admitted L1 corpus, `--max-files 1024`)
**Measured size:** 2,355,200 B (575 pages × 4096 B) — matches run3 ledger exactly.
**dbstat coverage:** 2,338,816 B (99.30% of file; remainder is sqlite header + unaccounted pages).

---

## 1. Freelist / pragma control

| pragma | value |
|--------|-------|
| page_size | 4096 |
| page_count | 575 |
| freelist_count | 4 (16,384 B = 0.70%) |
| journal_mode | wal |
| auto_vacuum | 0 |

**VACUUM is not the lever:** freelist is 4 pages / 16 KB. Reclaiming it changes 2.246 MB → 2.230 MB, which does not move the verdict vs graphify (0.74 MB) or codegraph (0.85 MB). No VACUUM claim is made.

---

## 2. Per-object byte decomposition (dbstat, objects ≥ 20 KB)

| object | bytes | share |
|--------|-------|-------|
| idx_graph_edges_identity | 335,872 | 14.36% |
| graph_edges (table) | 331,776 | 14.19% |
| symbols (table) | 319,488 | 13.66% |
| idx_graph_edges_target_kind | 188,416 | 8.06% |
| idx_graph_edges_source_kind | 184,320 | 7.88% |
| unresolved_refs (table) | 151,552 | 6.48% |
| sqlite_autoindex_symbols_1 | 143,360 | 6.13% |
| idx_symbols_path | 118,784 | 5.08% |
| idx_symbols_name_tail | 69,632 | 2.98% |
| idx_unresolved_source | 65,536 | 2.80% |
| idx_symbols_name | 65,536 | 2.80% |
| idx_symbols_lower_name | 61,440 | 2.63% |
| idx_symbols_kind | 53,248 | 2.28% |
| idx_unresolved_target_name | 24,576 | 1.05% |
| idx_unresolved_failed_tail | 20,480 | 0.88% |

**Table-level rollup:**
- graph_edges (table + 3 indexes): 1,040,384 B = 44.5%
- symbols (table + 6 indexes): 831,488 B = 35.6%
- unresolved_refs (table + 4 indexes): 266,240 B = 11.4%
- everything else (45+ small objects): 200,704 B = 8.6%

---

## 3. Top-3 consumers with bytes/row × N rows arithmetic

### 3.1 graph_edges — 1,040,384 B total (378.3 B/row × 2,750 rows)

| sub-object | bytes | B/row |
|------------|-------|-------|
| idx_graph_edges_identity | 335,872 | 122.1 |
| graph_edges (table) | 331,776 | 120.6 |
| idx_graph_edges_target_kind | 188,416 | 68.5 |
| idx_graph_edges_source_kind | 184,320 | 67.0 |

**Row width evidence:** sampled 20 rows, avg payload 106.9 B (source ~40.5 B, target ~41.5 B, kind ~10 B, line/col NULL, metadata/provenance small). SQLite stores ~120 B/row after header/record overhead.

**Falsifiable hypothesis H1:** The `idx_graph_edges_identity` unique index on `(source, target, kind, IFNULL(line,-1), IFNULL(col,-1))` is pure overhead because **all 2,750 edges have `line IS NULL AND col IS NULL`** (verified). The index is therefore effectively `(source, target, kind)` — which is already unique (0 duplicates verified). Dropping this index would reclaim ~335,872 B (14.4% of store). **Lever:** index removal; **predicted reclaim:** ~336 KB.

### 3.2 symbols — 831,488 B total (318.9 B/row × 2,607 rows)

| sub-object | bytes | B/row |
|------------|-------|-------|
| symbols (table) | 319,488 | 122.6 |
| sqlite_autoindex_symbols_1 | 143,360 | 55.0 |
| idx_symbols_path | 118,784 | 45.6 |
| idx_symbols_name_tail | 69,632 | 26.7 |
| idx_symbols_name | 65,536 | 25.1 |
| idx_symbols_lower_name | 61,440 | 23.6 |
| idx_symbols_kind | 53,248 | 20.4 |

**Row width evidence:** sampled 20 rows, avg payload 132.7 B. `node_id` is a 38–42-char deterministic string (e.g. `paragraph:cc8fedf31e5e9f4862607cd33e9575be`). `path` is fully duplicated per row (avg 42 B). `name_tail` is a suffix of `name` (126/2607 rows differ; 2401 distinct tails vs 2434 distinct names).

**Falsifiable hypothesis H2a:** `idx_symbols_name_tail` is redundant — `name_tail` is derivable from `name` at query time (or is near-duplicate). Dropping it saves ~69,632 B. **Lever:** index removal; **predicted reclaim:** ~70 KB.

**Falsifiable hypothesis H2b:** `idx_symbols_name` and `idx_symbols_lower_name` are both present. If case-insensitive lookup is the only consumer, one functional index suffices. Dropping one saves ~61–66 KB. **Lever:** index consolidation; **predicted reclaim:** ~60–66 KB.

### 3.3 unresolved_refs — 266,240 B total (237.5 B/row × 1,121 rows)

| sub-object | bytes | B/row |
|------------|-------|-------|
| unresolved_refs (table) | 151,552 | 135.2 |
| idx_unresolved_source | 65,536 | 58.5 |
| idx_unresolved_target_name | 24,576 | 21.9 |
| idx_unresolved_failed_tail | 20,480 | 18.3 |
| idx_unresolved_pending | 4,096 | 3.7 |

**Row width evidence:** sampled 20 rows, avg payload 136.1 B. `source_node_id` is a 42-char hash reference. `status` distribution: 927 failed, 194 resolved, 0 pending.

**Falsifiable hypothesis H3:** `idx_unresolved_failed_tail` is a partial index on `name_tail WHERE status='failed'` (927 rows) that consumes 20,480 B to serve a query pattern that may not exist in the read path. Dropping it saves ~20 KB. **Lever:** index removal; **predicted reclaim:** ~20 KB.

---

## 4. Content split control: .py-only vs .md-only

| store | file_bytes | symbols | graph_edges | unresolved_refs | dominant consumer |
|--------|-----------|---------|-------------|-----------------|-------------------|
| **.py-only** (4 files) | 716,800 | 197 | 335 | 1,092 | unresolved_refs 143,360 B (20.3%) |
| **.md-only** (41 files) | 1,888,256 | 2,410 | 2,415 | 29 | idx_graph_edges_identity 299,008 B (15.8%) |
| **full L1** (45 files) | 2,355,200 | 2,607 | 2,750 | 1,121 | idx_graph_edges_identity 335,872 B (14.4%) |

**Split finding:** Markdown ingestion drives the graph_edges and symbols volume (2,415 edges / 2,410 symbols from 41 .md files vs 335 edges / 197 symbols from 4 .py files). Python ingestion drives unresolved_refs (1,092 refs from 4 .py files vs 29 from 41 .md files). The artifact-size problem is therefore **structural to the markdown knowledge-ingest path**, not the code-index path.

---

## 5. Build-vs-accept recommendation

**Recommendation: BUILD** (targeted index diet, not content removal).

**Rationale:**
- The top-3 hypotheses (H1, H2a, H2b, H3) are all index removals/consolidations. They do not drop indexed content, so anti-overfit rule 2 ("no content dropping") is satisfied.
- Combined predicted reclaim: ~336 + 70 + 60–66 + 20 = **486–492 KB**, bringing the store from 2,355,200 B to ~1,863,000–1,869,000 B (~1.78 MB). This is still above the 0.852 MB hard gate, so **index diet alone is insufficient**.
- Additional levers to reach the gate would require structural changes: (a) interning the 42-char `path` strings in `symbols` (45 distinct paths × 2,607 rows = ~110 KB of duplicated path bytes in the table alone, plus index amplification), (b) shortening or interning `node_id`/`source_node_id` hash strings, or (c) normalizing `graph_edges` source/target into integer foreign keys. Each of these carries schema-migration and contract-pin risk.
- Because the hard gate is < 0.852 MB and the cheapest safe levers only reach ~1.78 MB, the W-A build wave must either (i) accept that L1 artifact size will remain KALAH at run4 and document it as a scoped limitation, or (ii) authorize deeper schema refactoring with the associated regression risk. The evidence supports attempting the index diet as a first build wave while explicitly forecasting that it will not close the verdict gap alone.

**Exact evidence for ledger update:**
- Store bytes: 2,355,200 B (575 × 4096)
- dbstat decomposition: see §2 table
- Top-3 consumers: graph_edges 1,040,384 B, symbols 831,488 B, unresolved_refs 266,240 B
- Freelist: 4 pages / 16,384 B (0.70%) — VACUUM not a lever
- Split control: .py-only 716,800 B, .md-only 1,888,256 B

---

## 6. Files created

- `scratch/w-a/l1.sqlite3` — fresh L1 store
- `scratch/w-a/py.sqlite3` — .py-only control store
- `scratch/w-a/md.sqlite3` — .md-only store
- `scratch/w-a/py_only/`, `scratch/w-a/md_only/` — split corpus copies
- `scratch/w-a/report.md` — this file
