# RESEARCH-STORAGE — Laporan Lengkap Lapisan STORAGE / GRAPH-MODEL codegraph

**Repo:** `/root/src/codegraph` @ commit `c306967` ("fix(cfnptr): a C function-pointer table links only to C and C++ functions")
**Bahasa implementasi:** TypeScript (Node.js), SQLite via `node:sqlite` (`DatabaseSync`, Node ≥ 22.5). Tidak ada native addon, tidak ada wasm fallback.

---

## 1. Schema Penyimpanan (SQLite)

### 1.1 Lokasi & file
- Satu database SQLite per proyek: `<projectRoot>/.codegraph/codegraph.db`
  (`DATABASE_FILENAME = 'codegraph.db'`, `getDatabasePath()` di `src/db/index.ts:994-1008`).
- Sidecar WAL: `codegraph.db-wal` dan `codegraph.db-shm` (`WAL_SIDECAR_SUFFIXES`, `src/db/index.ts:1001`).
- Full re-index **menghapus file DB** (`removeDatabaseFiles()`, `src/db/index.ts:1029`) daripada DELETE per baris — O(1) dan menghindari churn trigger FTS (#1067).

### 1.2 DDL nyata (kutipan dari `src/db/schema.sql`, 232 baris — satu-satunya sumber kebenaran; migrasi harus "lockstep" dengannya)

**Versi schema:**
```sql
CREATE TABLE IF NOT EXISTS schema_versions (
    version INTEGER PRIMARY KEY,
    applied_at INTEGER NOT NULL,
    description TEXT
);
```

**Nodes (simbol kode):**
```sql
CREATE TABLE IF NOT EXISTS nodes (
    id TEXT PRIMARY KEY,               -- "kind:sha256(filePath:kind:name:line)[:16][:column]"
    kind TEXT NOT NULL,                -- 23 nilai, lihat §2.1
    name TEXT NOT NULL,
    qualified_name TEXT NOT NULL,      -- "src/utils.ts::MathHelper.calculateTotal"
    file_path TEXT NOT NULL,
    language TEXT NOT NULL,            -- 41 bahasa
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    start_column INTEGER NOT NULL,
    end_column INTEGER NOT NULL,
    docstring TEXT,
    signature TEXT,
    visibility TEXT,                   -- public|private|protected|internal
    is_exported INTEGER DEFAULT 0,
    is_async INTEGER DEFAULT 0,
    is_static INTEGER DEFAULT 0,
    is_abstract INTEGER DEFAULT 0,
    decorators TEXT,                   -- JSON array
    type_parameters TEXT,              -- JSON array
    return_type TEXT,                  -- ditambah migrasi v5 (receiver-type inference C++)
    updated_at INTEGER NOT NULL
);
```

**Edges (relasi):**
```sql
CREATE TABLE IF NOT EXISTS edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    target TEXT NOT NULL,
    kind TEXT NOT NULL,                -- 13 nilai, lihat §2.2
    metadata TEXT,                     -- JSON object
    line INTEGER,
    col INTEGER,
    provenance TEXT DEFAULT NULL,      -- 'tree-sitter' | 'scip' | 'heuristic' (migrasi v2)
    FOREIGN KEY (source) REFERENCES nodes(id) ON DELETE CASCADE,
    FOREIGN KEY (target) REFERENCES nodes(id) ON DELETE CASCADE
);
```

**Files (pelacakan file sumber):**
```sql
CREATE TABLE IF NOT EXISTS files (
    path TEXT PRIMARY KEY,
    content_hash TEXT NOT NULL,        -- sha256 hex penuh dari isi file
    language TEXT NOT NULL,
    size INTEGER NOT NULL,
    modified_at INTEGER NOT NULL,
    indexed_at INTEGER NOT NULL,
    node_count INTEGER DEFAULT 0,
    errors TEXT,                       -- JSON array
    generated INTEGER NOT NULL DEFAULT 0   -- migrasi v9: deteksi file generated dari banner header
);
```

**Unresolved refs (resolusi dua-fase):**
```sql
CREATE TABLE IF NOT EXISTS unresolved_refs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    from_node_id TEXT NOT NULL,
    reference_name TEXT NOT NULL,
    reference_kind TEXT NOT NULL,      -- EdgeKind | 'function_ref'
    line INTEGER NOT NULL,
    col INTEGER NOT NULL,
    candidates TEXT,                   -- JSON array
    file_path TEXT NOT NULL DEFAULT '',      -- denormalisasi utk performa (v2)
    language TEXT NOT NULL DEFAULT 'unknown',-- denormalisasi (v2)
    status TEXT NOT NULL DEFAULT 'pending',  -- 'pending' → resolved (DELETE) | 'failed' (v8)
    name_tail TEXT NOT NULL DEFAULT '',      -- segmen terakhir nama, utk retry lookup (v8)
    FOREIGN KEY (from_node_id) REFERENCES nodes(id) ON DELETE CASCADE
);
```

**Tabel pendukung:**
```sql
-- Prose-word → symbol-name (prompt hook gate); segment = kata lowercase dari camelCase
CREATE TABLE IF NOT EXISTS name_segment_vocab (
    segment TEXT NOT NULL,
    name TEXT NOT NULL,
    PRIMARY KEY (segment, name)
) WITHOUT ROWID;                       -- v7

-- Verdict "file sumber synthesis" yang bertahan walau sumbernya dihapus sync (v10)
CREATE TABLE IF NOT EXISTS synthesis_inputs (
    file_path TEXT PRIMARY KEY REFERENCES files(path) ON DELETE CASCADE
);

-- KV metadata proyek (versi ekstraksi, flag synthesis_pending, dsb.)
CREATE TABLE IF NOT EXISTS project_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at INTEGER NOT NULL
);
```

### 1.3 Index (semua dari `schema.sql`; komentar menjelaskan *kenapa* bentuknya begitu)

```sql
-- Nodes
CREATE INDEX idx_nodes_kind           ON nodes(kind, file_path, start_line, id);  -- v10: composite utk traversal stabil
CREATE INDEX idx_nodes_name           ON nodes(name);
CREATE INDEX idx_nodes_qualified_name ON nodes(qualified_name);
CREATE INDEX idx_nodes_file_path      ON nodes(file_path);
CREATE INDEX idx_nodes_language       ON nodes(language);
CREATE INDEX idx_nodes_file_line      ON nodes(file_path, start_line);
CREATE INDEX idx_nodes_lower_name     ON nodes(lower(name));  -- v3: case-insensitive tanpa scan

-- FTS5 external-content table + 3 trigger sinkronisasi
CREATE VIRTUAL TABLE nodes_fts USING fts5(
    id, name, qualified_name, docstring, signature,
    content='nodes', content_rowid='rowid'
);
CREATE TRIGGER nodes_ai AFTER INSERT ON nodes BEGIN
    INSERT INTO nodes_fts(rowid, id, name, qualified_name, docstring, signature)
    VALUES (NEW.rowid, NEW.id, NEW.name, NEW.qualified_name, NEW.docstring, NEW.signature);
END;
CREATE TRIGGER nodes_ad AFTER DELETE ON nodes BEGIN
    INSERT INTO nodes_fts(nodes_fts, rowid, id, name, qualified_name, docstring, signature)
    VALUES ('delete', OLD.rowid, ...);
END;
CREATE TRIGGER nodes_au AFTER UPDATE ON nodes BEGIN
    INSERT INTO nodes_fts(nodes_fts, rowid, ...) VALUES ('delete', OLD.rowid, ...);
    INSERT INTO nodes_fts(rowid, ...) VALUES (NEW.rowid, ...);
END;

-- Edges: idx_edges_source / idx_edges_target SENGAJA dihilangkan (v4) —
-- left-prefix scan pada composite di bawah sudah menutupinya.
CREATE INDEX idx_edges_kind        ON edges(kind);
CREATE INDEX idx_edges_source_kind ON edges(source, kind);
CREATE INDEX idx_edges_target_kind ON edges(target, kind);
-- Identitas edge unik: INSERT OR IGNORE baru benar-benar dedup setelah ini (v6, #1034).
-- IFNULL melipat NULL line/col (SQLite menganggap tiap NULL berbeda).
CREATE UNIQUE INDEX idx_edges_identity
  ON edges(source, target, kind, IFNULL(line, -1), IFNULL(col, -1));
CREATE INDEX idx_edges_provenance ON edges(provenance);
-- Partial expression index untuk lookup synthesis site (v10/v11, guard json_valid):
CREATE INDEX idx_edges_synthesis_site
  ON edges(CASE WHEN json_valid(metadata) THEN json_extract(metadata, '$.registeredAt') END)
  WHERE CASE WHEN json_valid(metadata) THEN json_extract(metadata, '$.synthesizedBy') END IS NOT NULL;

-- Files
CREATE INDEX idx_files_language    ON files(language);
CREATE INDEX idx_files_modified_at ON files(modified_at);
CREATE INDEX idx_files_generated   ON files(path) WHERE generated = 1;  -- PARTIAL: generated itu minoritas

-- Unresolved refs — banyak partial index sempit utk retry sync (v8, v12, v15, v16)
CREATE INDEX idx_unresolved_from_node  ON unresolved_refs(from_node_id);
CREATE INDEX idx_unresolved_name       ON unresolved_refs(reference_name);
CREATE INDEX idx_unresolved_file_path  ON unresolved_refs(file_path);
CREATE INDEX idx_unresolved_from_name  ON unresolved_refs(from_node_id, reference_name);
CREATE INDEX idx_unresolved_status     ON unresolved_refs(status);
CREATE INDEX idx_unresolved_failed_tail ON unresolved_refs(name_tail) WHERE status = 'failed';
CREATE INDEX idx_unresolved_failed_import_tail ON unresolved_refs(reference_kind, name_tail)
  WHERE status = 'failed' AND reference_kind = 'imports';
CREATE INDEX idx_unresolved_failed_import_name ON unresolved_refs(reference_kind, reference_name)
  WHERE status = 'failed' AND reference_kind = 'imports';
CREATE INDEX idx_unresolved_failed_module_name ON unresolved_refs(status, reference_name)
  WHERE status = 'failed' AND name_tail GLOB 'module:*';
-- Expression index pada "member tail" (substring setelah titik terakhir); harus sama persis
-- dengan MEMBER_TAIL_SQL di src/db/reference-tail.ts atau SQLite tidak memakainya:
CREATE INDEX idx_unresolved_failed_module_member ON unresolved_refs(status,
  substr(reference_name, length(rtrim(reference_name, replace(reference_name, '.', ''))) + 1))
  WHERE status = 'failed' AND name_tail GLOB 'module:*';
```

### 1.4 Migrasi
`src/db/migrations.ts`: `CURRENT_SCHEMA_VERSION = 16`; array `migrations[]` berisi v2–v16, masing-masing dijalankan dalam `db.transaction(() => { up(db); recordMigration(...) })`. `getCurrentVersion()` = `SELECT MAX(version) FROM schema_versions`. Migrasi dominan-DDL (ALTER TABLE + CREATE INDEX IF NOT EXISTS, guard `PRAGMA table_info` untuk idempotensi); beberapa (v12–v14) menulis ulang `name_tail` baris lama agar cocok dengan konvensi parkir terbaru.

---

## 2. Model Graph

### 2.1 Node
23 `NodeKind` (`src/types.ts:22-47`, urutan array adalah kontrak wire kernel native — append-only):
`file, module, class, struct, interface, trait, protocol, function, method, property, field, variable, constant, enum, enum_member, type_alias, namespace, parameter, import, export, route, component, union`.

**ID node** = hash deterministik (`src/extraction/tree-sitter-helpers.ts:18-28`):
```ts
sha256(`${filePath}:${kind}:${name}:${line}`).hex.substring(0,32) → `${kind}:${hash}`
```
`NodeIdAllocator` (file yang sama) menambahkan suffix `:${column}` hanya bila posisi berbeda bertabrakan pada id yang sama. Konsekuensi: ID bergeser saat baris berpindah; identitas stabil per isi deklarasi.

### 2.2 Hierarki = containment tree via edge `contains`
Tidak ada kolom `parent_id` atau `depth`. Hierarki file→class→method direpresentasikan sebagai **edge biasa berkind `contains`** (komentar `src/types.ts:60`: *"Parent contains child (file→class, class→method)"*). Ada node `file` per berkas, jadi containment tree berakar di node file. Depth tidak disimpan — dihitung saat traversal (BFS/DFS `GraphTraverser`, `src/graph/traversal.ts`, opsi `maxDepth`, default `Infinity`, `direction: 'outgoing'|'incoming'|'both'`). Edge `contains` antar-file yang disintesis diberi `metadata.synthesizedBy` (mis. `go-method-contains`, v10).

### 2.3 Relasi lintas node
13 `EdgeKind` (`src/types.ts:73-86`): `contains, calls, imports, exports, extends, implements, references, type_of, returns, instantiates, overrides, decorates, navigates`.

- Edge disimpan denormal: `(source_id, target_id, kind, line, col, metadata JSON, provenance)`. Unik per `(source,target,kind,line,col)` via `idx_edges_identity`; insert selalu `INSERT OR IGNORE` (`QueryBuilder.insertEdges`, `src/db/queries.ts:748-749`).
- **Resolusi dua fase**: ekstraksi menulis node + edge intra-file + baris `unresolved_refs`; fase resolution (`src/resolution/index.ts`, 215KB; `import-resolver.ts` 202KB; `name-matcher.ts` 1.4MB) mengubah refs menjadi edges. Ref yang gagal diparkir `status='failed'` + `name_tail` supaya sync bisa retry saat file baru muncul (#1240). `rowId` pada `UnresolvedReference` memastikan cleanup per-baris (#1269).
- **Query relasi**: per-node adjacency via prepared statement
  (`src/db/queries.ts:2495-2518`):
  ```sql
  SELECT * FROM edges WHERE source = ? ORDER BY kind, target, line, col;
  SELECT * FROM edges WHERE target = ? ORDER BY kind, source, line, col;
  ```
  Filter kind memakai `edgeKindStmt()` — prepared statement per bentuk `IN (...)`, di-cache (maks 64). Traversal BFS/DFS di memori di atas adjacency ini, dengan dedup edge-identity (`source|target|kind|line|col`, #1090).
- Multi-hop khusus: `getPythonImporterClosure(filePaths, depth=6)` (`queries.ts:5195`) — BFS frontier di SQL per hop.

### 2.4 Pola query yang mengandalkan index spesifik
- Case-insensitive exact name: `WHERE lower(name) = lower(?)` — wajib bentuk itu agar seek `idx_nodes_lower_name`; `COLLATE NOCASE` tidak cocok index manapun (komentar di `searchNodes`, `queries.ts:1721`).
- `getNodesByKind` memakai `idx_nodes_kind(kind, file_path, start_line, id)` — komposit agar urutan stabil untuk pagination traversal synthesis.

---

## 3. Versioning / History

**Graph TIDAK berversi penuh** (tidak ada snapshot/diff history graph). Yang ada:

1. **Schema versioning** — tabel `schema_versions` + migrasi v1→v16 (`src/db/migrations.ts`).
2. **Extraction versioning** — `EXTRACTION_VERSION = 28` (`src/extraction/extraction-version.ts`): integer monotonik yang menandai *bentuk konten* yang ditulis ekstraktor. Disimpan ke `project_metadata` key `indexed_with_extraction_version` saat index (`src/index.ts:806`); `codegraph status` membandingkan dan merekomendasikan re-index bila lebih tua (`src/index.ts:1790-1805`). Schema migration tidak bisa backfill konten — hanya re-index.
3. **Change detection per file** — `files.content_hash = sha256(content)` (`hashContent`, `src/extraction/index.ts:174-175`). Sync incremental: `existingFile.contentHash === contentHash` ⇒ skip (line 3156); beda ⇒ re-index file itu (line 3981). Re-index file = `deleteNodesByFile` (cascade menghapus edges + unresolved refs anak) lalu insert ulang.
4. **`updated_at`** epoch-ms per node dan per metadata — hanya timestamp, bukan history.
5. **Change stamp untuk invalidasi cache** — bukan history, tapi versioning baca: `getChangeStamp()` (`queries.ts:1241-1249`):
   ```sql
   SELECT total_changes() AS changes, (SELECT data_version FROM pragma_data_version) AS version
   ```
   `data_version` bergerak saat koneksi LAIN commit — dasar memo `memoizedRead` dan `dominantFileMemo` (#1864).
6. **Deteksi DB diganti di disk** — `DatabaseConnection.openedInode` + `isReplacedOnDisk()` (`src/db/index.ts:984-988`): membandingkan `dev:ino` agar proses long-lived tidak membaca inode mati setelah `.codegraph/` dihapus-dibuat ulang (#925).

---

## 4. Indexing untuk Query Cepat

1. **FTS5** — `nodes_fts` external-content di atas `(id, name, qualified_name, docstring, signature)`, disinkronkan 3 trigger (`nodes_ai/ad/au`). Query path: `searchNodes` (`queries.ts:1666`) → `searchNodesFTS` (prefix wildcard, escaping `::`, skor BM25) → fallback `searchNodesLike` (LIKE substring, ≥2 char) → fallback `searchNodesFuzzy` (Levenshtein ≤2 atas nama distinct, ≥3 char). Deteksi FTS5 tersedia via `SELECT * FROM nodes_fts LIMIT 0` (#1532 — build Node tanpa FTS5 tetap jalan dengan LIKE).
2. **B-tree klasik** — daftar di §1.3; banyak *partial* dan *expression* index (`lower(name)`, `IFNULL(line,-1)`, json_extract guarded, member-tail substr).
3. **In-memory substring index** — `src/db/name-substring-index.ts` (#2620): menjawab `name LIKE '%word%'` (leading-% tak bisa pakai B-tree) untuk `codegraph_explore`. Struktur: satu string `hay` (nama distinct lowercase dipisah `\u0000`) + `starts: Int32Array` + grouping entries per nama + `entryRowid: Float64Array/entryKind: Uint8Array/entryLength: Int32Array`; pencarian = `hay.indexOf` berulang + binary search span; mereplikasi *persis* semantik SQLite (ASCII case-fold, `_` wildcard 1 char, `length()` dalam karakter bukan UTF-16 unit, tie-break urutan plan `idx_nodes_kind` vs rowid). Bukan trigram — full-scan string tunggal.
4. **`name_segment_vocab`** — tabel `WITHOUT ROWID` (segment, name) untuk lookup kata prosa→nama simbol (camelCase split; FTS tokenizer tidak memecah camelCase).
5. **Prepared-statement caching** — `QueryBuilder.stmts` (lazy per query), `batchStmts` untuk multi-row INSERT dengan ukuran batch tetap `[128, 32, 8, 1]` (dekomposisi greedy), `edgeKindStmts` per bentuk IN-list.
6. **Bulk-load windows** — saat index massal, index sekunder non-unik *di-DROP* lalu dibangun ulang satu scan per index: `beginBulkParseLoad/endBulkParseLoad` (15 index parse-lane), `beginBulkRefLoad/endBulkRefLoad` (5 index refs), `beginBulkEdgeLoad/endBulkEdgeLoad` (5 index edges; `idx_edges_identity` tetap ada untuk dedup + prefix source). Trigger FTS juga di-drop (`beginBulkNodeLoad`) dan `INSERT INTO nodes_fts(nodes_fts) VALUES('rebuild')` di akhir. Terukur: insert 224k edges 2.8s→1.1s. Crash di tengah window disembuhkan saat `open()` berikutnya (`healBulkNodeLoad`, `healBulkSecondaryIndexes`, atau ditunda ke worker thread via `recoverIndexesOffThread`, #1887).

## 5. Caching Layers

1. **SQLite page cache / mmap** — PRAGMA `cache_size = -64000` (64MB), `temp_store = MEMORY`, `mmap_size = 256MB` (`configureConnection`, `src/db/index.ts:33-48`).
2. **`QueryBuilder.nodeCache`** — LRU sederhana (Map insertion-ordered, maks 1000 node) untuk `getNodeById`; invalidasi eksplisit di `insertNode/updateNode/deleteNode/deleteNodesByFile` (`queries.ts:310-312, 982-988`).
3. **Memo bertanda change-stamp** — `dominantFileMemo`, `readMemos` (nama distinct untuk fuzzy, name-substring index) divalidasi oleh `total_changes():data_version`; dibuang di dalam transaksi. `rebind()` me-reset semua saat koneksi diganti.
4. **`LRUCache` generik** (`src/resolution/lru-cache.ts`) — dipakai `ReferenceResolver` untuk cache per-resolver yang dibatasi ukurannya (dulu OOM di repo 20k+ file); `resolver.clearCaches()` dipanggil setelah indexAll/sync (`src/index.ts:894, 1406-1426`).
5. **Cache write-path** — `segmentedNames: Set` (maks 65536) agar segmen nama tidak di-split+insert ulang.
6. **Compile cache Node** — `enableCompileCache()` di boot worker (parse/store).
7. **Config/ignore cache** — matcher `ignore()` memoized per identity array pola (`src/index.ts:219-230`).

## 6. Konkurensi / Locking / Transaksi

### 6.1 PRAGMA koneksi (`configureConnection`, `src/db/index.ts:33-48`)
```
busy_timeout = 5000        -- PERTAMA, sebelum pragma lain; menahan lock antar-proses (#238)
foreign_keys = ON
journal_mode = WAL         -- kecuali readOnly
synchronous = NORMAL
cache_size = -64000
temp_store = MEMORY
mmap_size = 268435456
journal_size_limit = 64MB  -- WAL_HEAL_THRESHOLD_BYTES, override CODEGRAPH_WAL_HEAL_MB (#1431)
```
Store worker pada fresh-DB init memakai `journal_mode = MEMORY; synchronous = OFF` (durability trade, `src/extraction/store-worker.ts:90-94`).

### 6.2 Model writer
- **Satu writer logis**. Fresh bulk index: worker thread khusus (`src/extraction/store-worker.ts` + `store-writer.ts` class `StoreWriter`) memegang satu-satunya koneksi tulis; main thread tidak menyentuh DB selama itu; protokol pesan `open/bundle/drain/close` dengan backpressure queue-depth; urutan bundle = urutan file ⇒ rowid deterministik (#1015).
- **Writer lock antar-proses**: pidfile `.codegraph/writer.pid` (`src/mcp/writer-lock.ts`, #1740) — maksimal satu MCP writer (daemon/direct) per proyek; liveness via `kill(pid, 0)`; ada juga `rebuild.pid` (`assertNoRebuild`). Index mutex in-process men-serialize `sync()`.
- **Reader**: MCP query pool = worker threads, masing-masing koneksi WAL **read-only** sendiri (`src/mcp/engine.ts:103-166`, `query-pool.ts`; ukuran via `CODEGRAPH_QUERY_POOL_SIZE`). WAL ⇒ reader tak pernah blok writer. Worker me-recycle koneksi read-nya saat pool idle (`QueryBuilder.rebind`) karena reader long-lived mem-pin WAL checkpoint (delete 42.6s→118.8s dengan 4 reader, §7a.6).

### 6.3 Transaksi
`NodeSqliteAdapter.transaction()` (`src/db/sqlite-adapter.ts:156-184`): `BEGIN/COMMIT/ROLLBACK` manual dengan `_txDepth` — transaksi nested di-flatten (run langsung di transaksi enclosing; tidak ada savepoint). Migrasi satu-per-transaksi. `runMigrations` memakai `db.transaction(fn)()`.

### 6.4 WAL management
- **Bulk index men-defer autocheckpoint** (`setWalAutocheckpoint(0)`, #1231: default 1000-page autocheckpoint = ~95% seluruh disk I/O; 45s vs 19+ menit di HDD).
- **`WalCheckpointValve`** (`src/db/wal-valve.ts`, 343 baris): timer 2 detik; soft threshold 256MB (skala `dbSize/4`, maks 2GB; `CODEGRAPH_WAL_VALVE_MB`) memicu `wal_checkpoint(PASSIVE)` off-thread; **growth diukur dari `sizeAtLastFullBackfill`** (ukuran file WAL tak pernah menyusut, jadi ukuran absolut tak berarti); hard cap 2× soft ⇒ `backpressure()` memarkir writer di batas antar-transaksi sampai full backfill; file cap 4× ⇒ TRUNCATE di barrier; fail-closed lempar `WalValveAbortError` bila reader mem-pin frame (#1539, pernah 64GiB).
- **Checkpoint selalu di worker thread** (`checkpointWal` di `src/db/index.ts:812-864`) agar watchdog 60s (#850) tak membunuh proses.
- **`healOversizedWal()`** di setiap `open()`: WAL > 64MB sisa proses SIGKILL di-fold+truncate, 3 percobaan, single-flight (#1431).
- **`runMaintenance()`** pasca bulk write: `analysis_limit=1000; PRAGMA optimize; wal_checkpoint(PASSIVE)` — off-thread, best-effort. `optimize()` = `VACUUM; ANALYZE`.

---

## Replika minimal storage engine setara (ringkasan arsitektur)

1. Satu SQLite file per proyek, WAL + `busy_timeout` dulu, FK ON, mmap 256MB.
2. Tabel: `nodes` (PK id = `kind:sha256(path:kind:name:line)`), `edges` (unik `(source,target,kind,line,col)` dgn IFNULL), `files` (PK path + `content_hash` sha256), `unresolved_refs` (pending/failed + name_tail), `project_metadata` KV, `schema_versions`.
3. Index: komposit `(source,kind)`/`(target,kind)` untuk adjacency, `lower(name)` expression index, FTS5 external-content + 3 trigger, partial index untuk subset kecil.
4. Resolusi dua fase: ekstraktor tulis node+edge+unresolved_refs; resolver mengubah refs→edges; gagal = parkir `failed` utk retry incremental.
5. Bulk load: drop trigger FTS + index sekunder non-unik, insert, rebuild sekali jalan; heal di open().
6. Kontrol konkurensi: satu writer (worker thread khusus saat bulk; pidfile antar-proses), reader WAL read-only di pool thread, transaksi flatten manual, WAL valve dengan growth-baseline + backpressure fail-closed.
7. Tidak ada graph versioning; staleness dideteksi via content_hash per file + EXTRACTION_VERSION global; invalidasi cache via `total_changes():pragma_data_version`.

### Path kunci
| Berkas | Peran |
|---|---|
| `src/db/schema.sql` | DDL lengkap (232 baris, sumber kebenaran) |
| `src/db/migrations.ts` | v1→v16, runner transaksional |
| `src/db/index.ts` | `DatabaseConnection`, PRAGMA, bulk-load windows, heal, WAL checkpoint off-thread |
| `src/db/sqlite-adapter.ts` | Adapter `node:sqlite`→better-sqlite3 shape, transaksi flatten |
| `src/db/queries.ts` | `QueryBuilder` (5571 baris): prepared stmts, cache, search FTS/LIKE/fuzzy, adjacency |
| `src/db/wal-valve.ts` | `WalCheckpointValve` + `WalValveAbortError` |
| `src/db/name-substring-index.ts` | Substring index in-memory (#2620) |
| `src/extraction/store-worker.ts` / `store-writer.ts` | Writer thread bulk index + protokol |
| `src/extraction/tree-sitter-helpers.ts` | `generateNodeId` (sha256) |
| `src/extraction/extraction-version.ts` | `EXTRACTION_VERSION = 28` |
| `src/graph/traversal.ts` | BFS/DFS di atas adjacency SQL |
| `src/mcp/writer-lock.ts`, `engine.ts`, `query-pool.ts` | Writer pidfile, read pool, recycling koneksi |
| `src/resolution/index.ts` + `import-resolver.ts` + `name-matcher.ts` | Fase resolusi refs→edges |
