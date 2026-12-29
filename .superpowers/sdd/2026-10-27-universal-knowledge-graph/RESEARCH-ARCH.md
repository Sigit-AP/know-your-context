# Riset Arsitektur: codegraph (colbymchenry/codegraph @ c306967)

CodeGraph adalah sistem code-intelligence **lokal-first** yang membangun knowledge graph semantik dari codebase apa pun, lalu mengeksposnya ke AI coding agent (Claude Code, Cursor, Codex, dll.) lewat MCP. Versi paket: `@colbymchenry/codegraph` 1.6.2, Node `>=20 <25`.

---

## 1. Entry Points

Ada **tiga permukaan**, semuanya men-drive satu kelas fasad yang sama: `CodeGraph` di `src/index.ts` (baris 157). Tidak ada permukaan yang memanggil pipeline internal secara langsung — semua lewat `CodeGraph`.

### 1a. CLI — `src/bin/codegraph.ts`
- Bin npm: `codegraph` → `dist/bin/codegraph.js` (shebang `#!/usr/bin/env node`).
- Framework: **commander** v14. Dibangun dari `Command`.
- Langkah awal sebelum command apa pun (urutan penting, ada di header file):
  1. Import `../mcp/early-ppid` — menangkap `process.ppid` sedini mungkin (watchdog anti-orphan, issue #1185).
  2. `viewer-gate.ts` — `codegraph ui`/`web` **ditolak** kecuali `CODEGRAPH_UI=1`.
  3. `enableCompileCache()` (Node ≥22.8) — cache kompilasi V8 antar-run.
  4. `node-version-check.ts` — hard exit di Node 25+ atau <20.
  5. `installFatalHandlers()` (`fatal-handler.ts`), `installCommandSupervision()` (`command-supervision.ts`: self-terminate bila orphan / main thread macet, pakai `liveness-watchdog`).
- Daftar command (grep `.command(`): `init`, `uninit`, `index`, `sync`, `status`, `query`, `explore`, `context`, `prompt-hook` (hidden), `node`, `files`, `daemon`, `ui` (hidden, gated), `serve` (hidden — entry MCP), `unlock`, `callers`/`callees` (loop `${direction} <symbol>`), `impact`, `affected`, `install`, `uninstall`, `telemetry`, `upgrade`, `version`. Tanpa argumen → installer interaktif.
- Cara memanggil pipeline: heavy modules di-**lazy-load** (`await import(...)` / `loadCodeGraph()` helper) supaya `--help` dan command ringan tidak memuat sqlite/tree-sitter. Contoh `index` (baris ~868): acquire writer-lock (`src/mcp/writer-lock.ts`), stop daemon yang hidup (`daemon-registry.stopDaemonAt`), `CodeGraph.recreate(projectPath)` (drop + buat DB baru — full re-index, issue #874/#1067), lalu `cg.indexAll({onProgress, verbose, signal})` dengan progress UI dari `src/ui/shimmer-progress.ts`.
- `codegraph serve --mcp` (hidden) = entry point MCP server (lihat 1b). Command `daemon` = entry internal proses daemon detached.

### 1b. MCP server — `src/mcp/`
- `src/mcp/index.ts` — kelas `MCPServer`. `start()` memutuskan **tiga mode runtime** (dokumentasi header file, issue #411/#277):
  - **Direct**: 1 proses melayani 1 klien via stdio. Dipakai bila `CODEGRAPH_NO_DAEMON=1`, tidak ada `.codegraph/`, atau mesin daemon gagal.
  - **Proxy** (`src/mcp/proxy.ts`): proses tipis stdio↔socket yang dilihat host MCP; meneruskan JSON-RPC ke daemon. Membawa PPID watchdog (#277) supaya host yang di-SIGKILL mematikan proxynya. Bisa menjawab `initialize`/`tools/list` secara lokal dengan payload **identik** dengan daemon (`SERVER_INFO`, `initializeInstructions` di `session.ts`) agar handshake cepat (#172).
  - **Daemon** (`src/mcp/daemon.ts`): proses **detached** (session/process group sendiri, stdio decoupled) per project root, melayani N proxy lewat Unix-domain socket / named pipe Windows. Bukan child dari host mana pun → survive penutupan terminal. Direap lewat refcount klien + idle timeout (`CODEGRAPH_DAEMON_IDLE_TIMEOUT_MS`, default 300s). Arbitrase antar daemon lewat lockfile `.codegraph/daemon.pid` dengan `O_EXCL` atomik. Env internal: `CODEGRAPH_DAEMON_INTERNAL` (mencegah spawn rekursif), `CODEGRAPH_DAEMON_HANDOVER` (#2335).
- Lapisan dalam:
  - `src/mcp/transport.ts` — `JsonRpcTransport` interface; dua implementasi: `StdioTransport` dan `SocketTransport`. Wire format: **newline-delimited JSON-RPC 2.0**.
  - `src/mcp/session.ts` — `MCPSession`: state machine protokol per koneksi (`initialize`, `tools/list`, `tools/call`, `roots/list`). Hanya state per-klien; resource berat ada di engine. `server-instructions.ts` = instruksi di response `initialize`, **single source of truth** untuk panduan tool ke agen.
  - `src/mcp/engine.ts` — `MCPEngine`: state berat yang di-share: instance `CodeGraph`, file watcher, cache `ToolHandler` lintas proyek. Satu engine, banyak session. Inisialisasi diserialisasi lewat satu promise (tidak pernah double-open SQLite). Lazy-load `CodeGraph` via `require('../index')` agar `serve --mcp` bind + register tools dalam ~waktu startup Node, menutup race cold-start "No such tool available". Opsi: `readOnly`, `watch`, `queryPool` (offload read-tool ke worker-thread pool, `query-pool.ts`/`query-worker.ts`; default cap direct=2 via `DIRECT_QUERY_POOL_MAX`, daemon scale dengan mesin; `CODEGRAPH_QUERY_POOL_SIZE=0` mematikan).
  - `src/mcp/tools.ts` (~446 KB) — `ToolHandler` + definisi tool. Hanya **8 tool** di surface: `codegraph_search`, `codegraph_callers`, `codegraph_callees`, `codegraph_impact`, `codegraph_explore`, `codegraph_node`, `codegraph_files`, `codegraph_status` (dispatch di switch ~baris 3163: `handleSearch`, `handleCallers`, `handleCallees`, `handleImpact`, `handleExplore`, `handleNode`, `handleFiles`). `codegraph_explore` adalah tool PRIMARY. Filosofi error (AGENTS.md): `isError:true` hanya untuk penolakan keamanan (`PathRefusalError`) dan malfungsi nyata; semua kondisi recoverable (belum di-index, simbol tidak ada) mengembalikan response **success-shaped** berisi panduan. Budget explore diskalakan dengan jumlah file: `getExploreBudget(fileCount)` (1–5 call) dan `getExploreOutputBudget(fileCount)` di `tools.ts`.
  - Watchdog/keamanan proses: `ppid-watchdog.ts`, `liveness-watchdog.ts` (#850 — SIGKILL proses yang event-loopnya berhenti), `writer-lock.ts` (satu writer per proyek), `project-lifecycle.ts` (`acquireProject`/`ProjectLease`), `answer-freshness.ts`/`index-freshness.ts`.

### 1c. Library API — `src/index.ts`
- Entry npm: `main: dist/index.js`, `types: dist/index.d.ts`. Default export: kelas `CodeGraph`.
- Factory: `CodeGraph.init(projectRoot, options)` (baris 351), `CodeGraph.open(...)` (407), `CodeGraph.openSync(...)` (508), `CodeGraph.recreate(...)`.
- Komposisi internal (constructor + `wireLayers()`, baris ~198): `DatabaseConnection` + `QueryBuilder` (`src/db/`), lalu dibangun di atasnya: `ExtractionOrchestrator` (`src/extraction/index.ts`), `ReferenceResolver` via `createResolver` (`src/resolution/index.ts`), `GraphQueryManager` + `GraphTraverser` (`src/graph/`), `ContextBuilder` via `createContextBuilder` (`src/context/`). `wireLayers()` difaktorkan agar `reopenIfReplaced()` bisa membangun ulang semua layer di atas koneksi DB baru **in place** (kasus `.codegraph/` dihapus+dibuat ulang di path sama, #925) — semua pemegang instance (daemon, cache) sembuh tanpa restart.
- API publik (pilihan): `indexAll`, `indexFiles`, `sync`, `watch`/`unwatch`/`isWatching`, `resolveReferences`/`resolveReferencesBatched`, `searchNodes`, `getCallers`/`getCallees` (via traverser), `getImpactRadius`, `buildContext`, `getNode(s)…` (puluhan getter delegasi ke `QueryBuilder`), `getStats`, `getIndexState` (`'indexing'|'complete'|'partial'|'failed'`), `close`.
- Konkurensi: mutex in-proses (`Mutex`) + **file lock** lintas proses `.codegraph/codegraph.lock` (`FileLock`) — CLI, MCP, dan git hooks tidak bisa menulis bersamaan.

### 1d. Permukaan tambahan
- **Browser viewer** (belum dirilis): `src/ui-server/index.ts` — `node:http` loopback-only, tanpa framework, melayani viewer Svelte (`ui/`, npm workspace) + JSON API read-only di `src/ui-server/api/` (`node`, `flow`, `map`, `screens`, `steps`, `deadcode`, `trails`, `program`, `search`, …). Satu-satunya write: `POST/DELETE /api/trails`. Batas keamanan di `security.ts`. Digate oleh `src/bin/viewer-gate.ts` (`CODEGRAPH_UI=1`).
- **Installer multi-agen**: `src/installer/` — dipanggil dari `codegraph install` / bare `codegraph`. Plugin per target di `targets/` (lihat §5).
- **Telemetry**: `src/telemetry/index.ts` (opt-in; worker Cloudflare terpisah di `telemetry-worker/`, dashboard di `telemetry-dashboard/`).

---

## 2. Arsitektur Modul Top-Level

| Path | Tanggung jawab |
|---|---|
| `src/bin/` | CLI commander (`codegraph.ts`), supervision proses, version/fatal guards, uninstall |
| `src/index.ts` | Fasad `CodeGraph` — wiring semua layer + API publik |
| `src/types.ts` | Kontrak data: `NODE_KINDS`, `EDGE_KINDS`, `LANGUAGES` (const array — **urutan = wire contract kernel**, append-only), `Node`, `Edge`, `FileRecord`, `UnresolvedReference`, `ExtractionResult`, dll. |
| `src/directory.ts` | Manajemen `.codegraph/` (default `DEFAULT_CODEGRAPH_DIR`, varian WSL `.codegraph-wsl` #995, override `CODEGRAPH_DIR`), resolusi root, guard indexing home/root |
| `src/db/` | `DatabaseConnection` (`index.ts`), adapter `node:sqlite` (`sqlite-adapter.ts`), `QueryBuilder` (`queries.ts`, ~232 KB prepared statements), `schema.sql` + `migrations.ts`, FTS5, `wal-valve.ts` (backpressure checkpoint), `name-substring-index.ts`, `reference-tail.ts` |
| `src/extraction/` | `ExtractionOrchestrator` (`index.ts`, ~178 KB), dispatcher ekstraksi (`tree-sitter.ts` ~459 KB, `extractFromSource`), per-bahasa (`languages/*.ts`), ekstraktor custom non-tree-sitter (`svelte-`, `vue-`, `astro-`, `liquid-`, `razor-`, `dfm-`, `cfml-`, `mybatis-extractor.ts`), grammar WASM loader (`grammars.ts`, `wasm/*.wasm`), pool worker parse (`parse-pool.ts`/`parse-worker.ts`), store offload (`store-writer.ts`/`store-worker.ts`), native kernel bridge (`kernel/`), deteksi file generated (`generated-detection.ts`) |
| `src/resolution/` | `ReferenceResolver` (`index.ts` ~215 KB) mengorkestrasi: `import-resolver.ts` (~202 KB), `name-matcher.ts`, `callback-synthesizer.ts` (~262 KB, `SYNTH_PASSES`), `tier-synthesizer.ts`, framework resolvers (`frameworks/`), pool resolver (`resolver-pool.ts`), bahasa-spesifik (C/C++, Go, Dart, Pascal, dst.) |
| `src/graph/` | `GraphTraverser` (`traversal.ts`, BFS/DFS/impact/path), `GraphQueryManager` (`queries.ts`), derivasi query-time yang dipakai >1 surface: `named-symbol-flow.ts`, `type-hierarchy.ts`, `dead-code.ts`, `dynamic-boundary-report.ts`, `synthesized-hop.ts`, `branch-guards.ts`, `symbol-lookup.ts` |
| `src/context/` | `ContextBuilder` (`index.ts`) — FTS search + graph traversal → konteks markdown/JSON; `formatter.ts`, `markers.ts` |
| `src/search/` | Parser query FTS5 (`query-parser.ts`), ranking helper (`query-utils.ts`), segmentasi identifier (`identifier-segments.ts`) |
| `src/sync/` | `FileWatcher` (`watcher.ts`), `watch-policy.ts`, git hooks (`git-hooks.ts`), worktree (`worktree.ts`) |
| `src/mcp/` | Server MCP lengkap (lihat §1b) |
| `src/installer/` | Installer agent (`targets/`), template instruksi, config writer |
| `src/ui/` | UI terminal: shimmer progress (worker), glyph, warna |
| `src/ui-server/` | HTTP server viewer (lihat §1d) |
| `src/upgrade/` | Self-upgrade, update check, penghapusan binary lama |
| `src/telemetry/` | Telemetry opt-in |
| `codegraph-kernel/` | **Crate Rust (napi-rs)** — native extraction kernel (lihat §4) |
| `ui/` | Viewer Svelte (npm workspace) |
| `site/` | Situs dokumentasi |
| `scripts/` | build-bundle, build-kernel, add-lang, benchmarks, agent-eval |
| `__tests__/` | vitest; mirror struktur modul + `evaluation/` (agent A/B) |

---

## 3. Flow End-to-End

### 3.1 Write path (indexing)

```
file tree
  │  CodeGraph.indexAll()                       [src/index.ts:579]
  │   ├─ indexMutex + FileLock (.codegraph/codegraph.lock)
  │   ├─ fast-init: fresh DB → journal_mode=MEMORY, synchronous=OFF (DB disposable sampai selesai)
  │   ├─ defer WAL autocheckpoint + WalCheckpointValve (backfill PASSIVE di worker; #1231)
  │   ├─ setMetadata('index_state','indexing') — penanda index terpotong
  │   └─ db.beginBulkNodeLoad() (drop trigger FTS per-row) + beginBulkParseLoad() (drop index sekunder)
  ▼
ExtractionOrchestrator.indexAll()               [src/extraction/index.ts:2239]
  │  phase 'scanning': scanDirectoryAsync — hormat .gitignore/.git/info/exclude/core.excludesFile
  │    + codegraph.json (extension overrides, include/exclude) + batas ukuran file (file-limits.ts)
  │  ├─ detectFrameworks(files) → nama framework dipassing ke tiap parse
  │  phase 'parsing': ParseWorkerPool (N worker thread, default ≤8, cap 16; CODEGRAPH_PARSE_WORKERS)
  │    per file → ParseTask{filePath, content, language, frameworkNames}
  │    → parse-worker → extractFromSource()      [src/extraction/tree-sitter.ts:9633]
  │        ├─ bahasa custom (svelte/vue/astro/liquid/razor/xml-mybatis/cfml/dfm) → extractor khusus
  │        ├─ file-level-only language → hanya FileRecord
  │        ├─ tryKernelExtract() → Rust kernel (bila bahasa ter-route & kontrak cocok)
  │        │      fallback otomatis ke wasm bila error/parse tree mengandung ERROR
  │        └─ TreeSitterExtractor (web-tree-sitter + WASM grammar) → walk AST
  │             → ExtractionResult{nodes, edges, unresolvedReferences, errors}
  │        ├─ framework extractors jalan setelah pass tree-sitter (route nodes dll.)
  │        └─ worker di-recycle tiap 250 parse (heap WASM tidak pernah menyusut)
  │  phase 'storing': hasil disimpan begitu selesai, urutan acak
  │    ├─ fresh DB: StoreWriter → store-worker thread (bundle per file, urutan file → determinisme rowid #1015)
  │    └─ selain itu: main thread via QueryBuilder (SQLite tidak thread-safe)
  ▼
DB: nodes / edges / files / unresolved_refs (SQLite WAL)   [src/db/schema.sql]
  │  endBulkParseLoad() (rebuild index) + endBulkNodeLoad() (rebuild nodes_fts sekali)
  ▼
CodeGraph: resolver.initialize() + runPostExtract()
  │  phase 'resolving': resolveReferencesBatched()   [src/index.ts:1840]
  │   → ReferenceResolver.resolveAll / resolveBatchYielding  [src/resolution/index.ts:1122/2287]
  │      strategi: import-resolver (path aliases, workspace pkgs, Go modules, re-exports),
  │      name-matcher (per-bahasa gates), framework resolvers, ResolverPool (worker) utk batch besar
  │      ref yang cocok → edge 'calls'/'references'/…; ref gagal → tetap di unresolved_refs (status)
  │  phase 'linking': synthesis passes
  │   → synthesizeCallbackEdges (SYNTH_PASSES; callback/observer, EventEmitter, React re-render,
  │      JSX child, RN native→JS events, django ORM descriptor), tier-synthesizer (cross-tier:
  │      fetch→route, queue job→consumer, bus/socket event→handler) — semua edge hasil sintesis:
  │      provenance='heuristic' + metadata.synthesizedBy + registeredAt
  ▼
setMetadata('index_state','complete') + walValve.foldNow() + restore pragmas
```

### 3.2 Incremental path

`FileWatcher` (`src/sync/watcher.ts`) — `fs.watch` native: macOS/Windows 1 stream rekursif (O(1) descriptor), Linux 1 inotify watch per direktori (O(dirs)); scope = `git ls-files --exclude-standard`. Debounce → `CodeGraph.sync()` (`src/index.ts:926` → `ExtractionOrchestrator.sync`, `src/extraction/index.ts:3587`): reconcile added/modified/removed (cooperative yield tiap 1000 file agar watchdog & socket tetap responsif, #905) → re-parse file berubah → reopen refs lewat `module-importers` (barrels, changed defaults, declared packages) → resolve batch. Git hooks (`sync/git-hooks.ts`) memanggil `codegraph sync` pasca-checkout.

### 3.3 Read path (query)

```
MCP tools/call (atau CLI query/explore/context/callers/…)
  → MCPSession → MCPEngine (1 CodeGraph per root; QueryPool worker utk read dispatch)
  → ToolHandler.handleX                                  [src/mcp/tools.ts]
      ├─ search  → QueryBuilder.searchNodes: FTS5 (nodes_fts) + prefix + substring index
      │            + segment identifier + ranking (kindBonus, deprioritize matcher, generated files)
      ├─ callers/callees/impact → GraphTraverser (BFS/DFS, edge-kind filter)  [src/graph/traversal.ts]
      ├─ explore → named-symbol-flow (path antar simbol yang dinamai, ≤1 bridge tak-dinamai,
      │            naik synthesized edges) + budget ukuran repo
      ├─ node    → body lengkap + trail caller/callee; nama ambigu → SEMUA overload dalam 1 call
      └─ context (CLI) → ContextBuilder.buildContext   [src/context/index.ts:262]
                   FTS multi-channel + traversal → markdown/JSON siap-injek
```

Derivasi yang dirender >1 surface (explore, viewer, node) wajib tinggal di `src/graph/` (aturan AGENTS.md) — bukan di `ToolHandler`.

---

## 4. Pilihan Teknologi Kunci + Alasan

| Komponen | Teknologi | Alasan (dari komentar/docs) |
|---|---|---|
| Bahasa utama | **TypeScript → CommonJS** (tsc), Node ≥20 <25 | Ekosistem npm; CJS dipilih (ui workspace satu-satunya yang ESM). Hard exit di Node 25 (`node-version-check.ts`) |
| Parsing | **tree-sitter**, dua mesin: (a) `web-tree-sitter` + grammar **WASM** (`tree-sitter-wasms` npm + vendored `src/extraction/wasm/*.wasm`); (b) **kernel native Rust** `codegraph-kernel/` (napi-rs, `cdylib`, tree-sitter 0.25 + grammar crates) | WASM = portabel universal, tanpa build native. Kernel Rust ada karena bottleneck terukur adalah **marshaling JS↔WASM per AST node** (`docs/design/native-extraction-kernel.md`: walk Rust 1 thread 4.4× lebih cepat dari 7 worker wasm; ~14× pada parallelism setara). Kernel mengganti HANYA parse+extract walk di balik kontrak `ExtractionResult`; output = 5 flat typed buffer (`meta/nodes/edges/refs/arena`, `kernel/layout.ts` ⇄ `buffers.rs`) — **satu boundary crossing per file**. Routing per-bahasa di TS (`extraction/kernel/index.ts`, `DEFAULT_ROUTED`, kill switch `CODEGRAPH_KERNEL=0`); bahasa hanya pindah setelah "equivalence gate" lolos; kernel **opsional** — setiap kegagalan load → fallback wasm diam-diam (`kernel/loader.ts`). Grammar native & wasm harus revision-matched (parity gate, `Cargo.toml` banyak pin `=x.y.z`) |
| Storage | **SQLite via `node:sqlite` (`DatabaseSync`)** bawaan Node, adapter tipis berbentuk better-sqlite3 (`db/sqlite-adapter.ts`) | CodeGraph ship dengan **runtime Node yang di-bundle** (BUNDLING.md) → `node:sqlite` selalu ada: nol native build step, nol wasm fallback, WAL + FTS5 + mmap native. Menghilangkan "database is locked" (#238). PRAGMA: `busy_timeout=5000` PERTAMA, WAL, `synchronous=NORMAL`, cache 64MB, mmap 256MB, `journal_size_limit` + heal WAL oversized di open (#1431) |
| Skema DB | `nodes` (PK id teks, kind/name/qualified_name/file_path/line/flags), `edges` (FK cascade, `provenance`, `metadata` JSON), `files`, `unresolved_refs`, `nodes_fts` (FTS5), `name_segment_vocab`, `schema_versions` + migrasi (`db/migrations.ts`) | FTS5 untuk search; unresolved_refs sebagai tabel = pemisahan fase extract (syntactic) vs resolve (semantic) |
| Distribusi | Bundle self-contained per platform: Node resmi + `lib/dist` + `lib/node_modules` (pure JS) (`scripts/build-bundle.sh`); channel: `curl\|sh`, npm shim + optionalDependencies per-platform, `install.ps1` | Tanpa native addon (setelah better-sqlite3 dibuang) → semua target bisa dibangun di satu Linux runner; SHA-256 diverifikasi dari SHASUMS256.txt |
| MCP transport | JSON-RPC 2.0 newline-delimited; stdio (direct) atau Unix socket/named pipe (daemon) via proxy | Satu daemon per proyek = 1 koneksi SQLite (1 WAL writer), 1 watcher (1 set inotify), 1 warm-up tree-sitter untuk N agen (#411). Daemon detached supaya tidak mati bersama host; proxy menjaga PPID watchdog |
| Watcher | `fs.watch` native, tanpa dependency | Per-platform O(1)/O(dirs) descriptor — memperbaiki file-table exhaustion macOS (#644 dll.) |
| CLI | commander; prompts installer: `@clack/prompts`; ignore matching: `ignore` + `picomatch`; JSONC: `jsonc-parser` | Lazy import berat menjaga startup; jsonc-parser menjaga komentar user saat installer mengedit config |
| Viewer | Svelte (workspace `ui/`), server `node:http` tanpa framework | Tidak menambah dependency ke paket inti |

---

## 5. Pola Engineering yang Menonjol

1. **Facade + Dependency Injection manual**: `CodeGraph` (`src/index.ts`) adalah satu-satunya wiring point; layer menerima dependensi lewat constructor — `ExtractionOrchestrator(rootDir, queries)`, `createResolver(projectRoot, queries)`, `GraphTraverser(queries)`, `createContextBuilder(projectRoot, queries, traverser)`. Semua layer berbagi satu `QueryBuilder` di atas satu `DatabaseConnection`. `wireLayers()` memungkinkan rebuild in-place (`reopenIfReplaced`).
2. **Plugin system — framework resolvers**: `src/resolution/frameworks/index.ts` mempertahankan registry `FRAMEWORK_RESOLVERS: FrameworkResolver[]` (Laravel, Drupal, Express, NestJS, React/Next/Remix-style routers, Vue/Nuxt, SvelteKit, Django/Flask/FastAPI, Rails, Spring, ASP.NET, Vapor, Expo, Terraform, CICS, …). Kontrak di `src/resolution/types.ts` (`FrameworkResolver`, `ResolutionContext`); deteksi sekali per index (`detectFrameworks(files)`), resolver menghasilkan `route` nodes + `references`/`navigates` edges. Pola serupa di installer: `src/installer/targets/registry.ts` + interface `AgentTarget` (`targets/types.ts`) — menambah agen baru = 1 file + 1 entri registry.
3. **Dual-engine dengan kontrak & feature routing**: kernel Rust opsional di belakang interface `ExtractionResult` yang sama; kontrak ABI diverifikasi saat load (`contract_info()` ⇄ `NODE_KINDS`/`EDGE_KINDS` di `src/types.ts` — makanya array itu append-only); routing per-bahasa + kill switch env + fallback wasm per-file (parse tree ber-ERROR → defer ke wasm).
4. **Worker pool pattern (dipakai 3×)**: `ParseWorkerPool` (parse CPU-bound; recycle tiap 250 file karena heap WASM tak pernah menyusut; reject-bukan-retry, orchestrator yang punya retry 2 tahap), `QueryPool` (read MCP), `ResolverPool` (resolusi batch besar), plus `StoreWriter` (store thread khusus fresh DB dengan determinisme urutan file). Interface `ParsePoolWorker` memungkinkan injeksi fake worker di test.
5. **Two-phase extraction + tabel unresolved**: extract hanya syntactic; resolusi referensi adalah pass terpisah yang membaca `unresolved_refs` dan menulis edges — memungkinkan re-resolve incremental (`reopenReferencesThrough*` di `module-importers.ts`) tanpa re-parse.
6. **Edge synthesis / heuristic provenance**: dynamic dispatch yang tak tertangkap static analysis dijembatani synthesizer passes (`callback-synthesizer.ts` `SYNTH_PASSES`, `tier-synthesizer.ts`, framework synthesizers) yang menulis edge biasa dengan `provenance:'heuristic'` + `synthesizedBy` + `registeredAt`, sehingga query layer tidak perlu tahu bedanya. Prinsip terdokumentasi: coverage parsial **lebih buruk** daripada tidak ada — flow harus tertutup end-to-end.
7. **Defensive degradation & kill switches**: hampir setiap optimasi punya env kill switch (`CODEGRAPH_KERNEL=0`, `CODEGRAPH_NO_STORE_WORKER=1`, `CODEGRAPH_PARSE_WORKERS=1`, `CODEGRAPH_NO_WAL_DEFER=1`, `CODEGRAPH_NO_FAST_INIT=1`, `CODEGRAPH_QUERY_POOL_SIZE=0`, `CODEGRAPH_NO_DAEMON=1`); failure apapun pada path cepat → fallback ke path kanonik.
8. **Process supervision**: PPID watchdog (#277), liveness watchdog yang me-SIGKILL proses dengan event loop macet (#850), supervision command CLI (#999), early-ppid capture (#1185), writer lockfile + daemon lockfile O_EXCL, heal WAL oversized (#1431), `index_state` marker untuk membedakan index lengkap vs terpotong.
9. **Bulk-load DB optimizations**: drop trigger FTS + index sekunder selama mass insert lalu rebuild sekali (`beginBulkNodeLoad`/`beginBulkParseLoad`), fast-init `journal_mode=MEMORY` untuk fresh DB, WAL checkpoint deferral dengan valve backpressure — masing-masing dengan rasional terukur di komentar (19+ menit → 45 detik di HDD untuk #1231).
10. **Derivasi bersama di layer graph**: aturan arsitektur eksplisit (AGENTS.md): derivasi yang dirender ≥2 surface (explore Flow, viewer, node trail) harus tinggal di `src/graph/` (`named-symbol-flow.ts`, `type-hierarchy.ts`, `synthesized-hop.ts`, …), bukan di `ToolHandler` — "two derivations eventually disagree".
11. **Error-shape sebagai API untuk agen**: kondisi recoverable mengembalikan success-shaped response berisi panduan, bukan `isError` — karena agen yang menerima error berhenti memakai tool (diobservasi maintainer). Tool surface selalu diekspos bahkan di root yang belum di-index (#964).
