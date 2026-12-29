# RESEARCH-QUERY — Lapisan QUERY / RETRIEVAL / SEARCH CodeGraph

Repo: `/root/src/codegraph` @ `c306967`. Bahasa: TypeScript. Inti query/retrieval ada di
`src/search/` (parsing query & scoring), `src/db/queries.ts` (SQL/FTS, 5.571 baris),
`src/context/index.ts` (context builder / hybrid search), `src/graph/` (traversal),
dan `src/mcp/tools.ts` (handler MCP + rendering output, 8.833 baris).

**Temuan kunci yang harus digarisbawahi:** tidak ada *vector/embedding search*.
"Semantic search" di komentar kode (`src/context/index.ts:209`) adalah murni **lexical
hybrid**: SQLite FTS5 (BM25) + exact-name lookup + LIKE substring + fuzzy Levenshtein +
segment-vocabulary, lalu dirakit lewat graph traversal. Pencarian makna dicapai lewat
stemming, pemecahan camelCase, dan kosakata segmen identifier — bukan embedding.

---

## 1. Jenis query yang didukung

### A. Natural-language / bag-of-symbols exploration — `codegraph_explore`
Handler: `ToolHandler.handleExplore` (`src/mcp/tools.ts:4208`) →
`ContextBuilder.findRelevantContext` (`src/context/index.ts:477`).
Menerima pertanyaan NL ("How does the caching system work?") atau campuran nama
simbol/file ("AuthService loginUser session-manager", `runs/[runId]/+page.svelte`,
anchor `file.ts:123`). Contoh query dari `docs/SEARCH_QUALITY_LOOP.md` (Test 7):
`'What classes implement the Cache interface?'`, `'Cache entries are not being evicted
when they should be — where should I look?'`.

### B. Symbol lookup — `codegraph_search`
Handler: `handleSearch` (`src/mcp/tools.ts:3177`) → `QueryBuilder.searchNodes`
(`src/db/queries.ts` ~1660). Mendukung **field-qualified syntax** via
`parseQuery` (`src/search/query-parser.ts:66`):
```
kind:function name:auth path:src/api authenticate
kind:class CacheBuilder        lang:python path:"src/some path" get
```
Field: `kind:` (dari `NODE_KINDS`), `lang:`/`language:`, `path:` (substring file_path),
`name:` (substring nama). Prefix tak dikenal (`TODO:`) lolos ke FTS sebagai teks biasa.
Alias MCP: `kind: "type"` dipetakan ke `type_alias` (`tools.ts:3186`).

### C. Call hierarchy — `codegraph_callers` / `codegraph_callees`
Handler: `handleCallers` (`tools.ts:3237`), `handleCallees` (`tools.ts:3320`) →
`cg.getCallers/getCallees(nodeId)`. Overload ditangani dengan `groupDefinitions`
(satu grup per `(filePath, qualifiedName)`, #764), bisa dipersempit dengan arg `file`.
Edge non-`calls` diberi label, mis. `— via callback registration` (`edgeLabel`,
`tools.ts` ~8730, `edge.metadata.fnRef === true`).

### D. Impact analysis — `codegraph_impact`
Handler: `handleImpact` (`tools.ts:3400`) → `cg.getImpactRadius(nodeId, depth)`
(default depth 2). Menjawab "kalau simbol ini diubah, apa yang terdampak".

### E. Node/file read — `codegraph_node` (dual mode)
Handler: `handleNode` (`tools.ts:7858`) + `handleFileView` (`tools.ts:7987`).
- *Symbol mode*: `symbol` + opsional `file`/`line` untuk disambiguasi overload,
  `includeCode` (default false). Ada jalur stale-index: `renderStaleNodeSection`
  (`tools.ts:8202`) menandai `⚠ as of the last index sync` dan bisa menyematkan
  source file penuh yang *current* (Read-parity, dibatasi
  `STALE_WHOLE_FILE_MAX_CHARS/LINES`).
- *File mode*: pengganti `Read` — `file` + `offset`/`limit` (cap 2000 baris),
  atau `symbolsOnly: true` untuk peta simbol + dependents.

### F. Status & file tree — `codegraph_status`, `codegraph_files`
`handleStatus` (`tools.ts:8286`): jumlah file/node/edge, backend
(`node:sqlite … full WAL + FTS5`), journal mode. `handleFiles` (`tools.ts:8426`):
pohon file terindeks, format `tree|flat|grouped`, filter `path` + glob `pattern`.

### G. Grep / text search
Tidak ada tool grep mentah; perannya digantikan FTS BM25 + LIKE + fuzzy di dalam
`searchNodes` (lihat §2). Library API yang setara: `cg.searchNodes(query, {limit,
kinds})`, `cg.findRelevantContext(query, opts)`.

### H. Query ber-path (pinning) & copybook COBOL
`extractQueryPaths` (`src/search/query-paths.ts`) mengekstrak path file dari query
mentah → **pinned files** (jaminan masuk output explore). Copybook COBOL
(`COPY CVACT01Y`) di-pin seperti file (`tools.ts:4267-4282`, #2342;
`findNamedCopybooks` di `src/graph/cobol-copybooks`).

---

## 2. Algoritma retrieval & ranking

### 2.1 Kanal pencarian di `QueryBuilder.searchNodes` (`src/db/queries.ts` ~1660–1809)
Bertingkat, fallback berurutan:
1. **FTS5 + BM25** — `searchNodesFTS` (`queries.ts:1992`). Query dibangun:
   ```ts
   query.replace(/::/g,' ').replace(/['"*():^]/g,'').split(/\s+/)
        .filter(!/^(AND|OR|NOT|NEAR)$/i).map(t => `"${t}"*`).join(' OR ')
   ```
   SQL nyata:
   ```sql
   SELECT nodes.*, bm25(nodes_fts, 0, 20, 5, 1, 2) as score
   FROM nodes_fts CROSS JOIN nodes ON nodes.rowid = nodes_fts.rowid
   WHERE nodes_fts MATCH ? ... ORDER BY score LIMIT ? OFFSET ?
   ```
   Bobot kolom BM25: `id=0, name=20, qualified_name=5, docstring=1, signature=2`;
   fetch 5× limit (`max(limit*5, 100)`) untuk ruang rescoring.
2. **LIKE substring** — `searchNodesLike` (`queries.ts:2069`), skor CASE:
   exact=1.0, prefix=0.9, contains=0.8, qualified_name=0.7, else 0.5. Ada pre-filter
   murah via `qualifiedNameRuns` + `fuzzyNames().lowered` agar scan penuh 120ms di
   indeks 560k node dihindari (#2620).
3. **Fuzzy fallback** — `searchNodesFuzzy` memakai `boundedEditDistance`
   (`src/search/query-parser.ts:157`, Damerau-Levenshtein berbatas, early-exit),
   hanya jika FTS & LIKE kosong dan teks ≥3 char.
4. **Suplemen exact-name** — `WHERE lower(name) = lower(?)` (wajib bentuk ini agar
   kena `idx_nodes_lower_name`; diukur 0.002ms vs 2.4ms full-scan di Django,
   `queries.ts:1721-1732`), disuntik dengan skor = max skor FTS.
5. **Rescoring multi-sinyal** (`queries.ts:1759-1787`):
   `score += kindBonus(kind) + scorePathRelevance(filePath, query, projectNameTokens,
   deprioritized) + nameMatchBonus(name, query)` (dengan
   `DEPRIORITIZED_NAME_BONUS_SCALE` untuk path yang di-`deprioritize` di
   `codegraph.json`, #982). Filter `path:`/`name:` diterapkan TERAKHIR sebagai gate keras.

Konstanta scoring (`src/search/query-utils.ts`):
- `nameMatchBonus` (baris 438): exact=80, exact-token=60, prefix=`10+30*ratio`,
  semua term cocok=15, substring=10.
- `kindBonus` (baris 483): function/method=10, interface/trait/protocol/route=9,
  class/component=8, enum=5, import/export=1, dst.
- `scorePathRelevance` (baris 298): +10/ kata yang cocok nama file, +5 dir, +3 path;
  **−15** untuk file test/non-produksi (kecuali query memang tentang test) atau path
  `deprioritize`. Kata yang hanya menamai *proyek* (go.mod/package.json/root dir,
  `deriveProjectNameTokens`, baris 29) dibuang agar tidak mengangkat satu pohon
  direktori (#720).

### 2.2 Pipeline hybrid `ContextBuilder.findRelevantContext` (`src/context/index.ts:477-1340`)
Tidak ada semantic vector; yang ada adalah orkestrasi kanal lexical + graph:

1. **Ekstraksi simbol dari query** — `extractSymbolsFromQuery` (baris 68): pola
   camelCase, snake_case, SCREAMING_SNAKE, akronim, dot.notation, lowercase identifier;
   disaring `commonWords` (~100 kata). Cap: `MAX_QUERY_SYMBOLS=64`,
   `MAX_QUERY_TERMS=128` (baris 52-53) — mencegah paste log panjang memakan menit
   pencarian (#2620).
2. **Exact-match** — `findNodesByExactName` + **segment-vocab seeds** (`seedNames`,
   diskor ×0.6) lalu **co-location boost**: +20 per simbol tambahan yang cocok di
   file yang sama (baris 545-551).
3. **Prefix definisi** — "REST"→`Rest*` class/interface, +15 + brevity bonus
   `max(0, 10-(len-titleLen)/3)`; stem variants (`getStemVariants`,
   query-utils.ts:85: caching→cach/cache, eviction→evict, handler→handl/handle…).
4. **FTS per-term** — setiap term dicari terpisah, node yang kena ≥2 term dapat
   `+(termHits-1)*5`.
5. **Merge** max-score per node; file test ×0.3 (kecuali test query); **core-directory
   boost** +25 jika ada file dominan (≥3× edge berikutnya, mis. `lib/sinatra/base.rb`).
6. **Re-ranking ko-okurensi multi-term** (baris 777-861): kelompokkan stem-variant
   (agar "indexed/indexe/index" = 1 konsep); ≥2 kelompok cocok → skor ×(1+0.5·match);
   exact-match pada **identifier khas** (`isDistinctiveIdentifier`, query-utils.ts:529
   — snake_case/digit/camel boundary) dipertahankan; exact-match kata umum
   ("flat"→konstanta `FLAT`) ×0.3; single-term generik ×0.6.
7. **CamelCase-boundary LIKE** (Step 5b, baris 863+): `findNodesByNameSubstring` 200
   baris per batch (definisi & callable terpisah, #1196), wajib match di batas hump
   kapital; skor `8 + brevity + pathScore`; multi-term diagresifkan
   `score*(1+termCount)+(termCount-1)*30`.
8. **Compound-term** (Step 5c): kelas yang memuat ≥2 term di posisi mana pun,
   `10 + (terms-1)*20 + pathScore + brevity`.
9. Truncate `searchLimit*3`, saring `minScore` (default 0.3), **resolve import/export
   → definisi aslinya** (`resolveImportsToDefinitions`, baris 1547).
10. **Ekspansi graph**: type-hierarchy 2-pass (`getTypeHierarchy`, budget
    maxNodes/4 — agar subclass/superclass selalu muncul) + BFS per entry point
    (`GraphTraverser.traverseBFS`, `direction:'both'`, limit
    `maxNodes/entryPoints`), lalu **edge recovery** (`findEdgesBetweenNodes`,
    kinds calls/extends/implements/references/overrides/navigates).
11. **Budget caps**: maxNodes (default 20), per-file cap ~20% (entry point & class
    diutamakan), non-produksi ≤15%, sambil jaga `roots`.
12. **Confidence signal** (baris 1105): query multi-term tanpa kooroborasi ≥2 term /
    identifier khas → `confidence:'low'` → footer jujur `buildLowConfidenceNote`
    (baris 338) yang mengarahkan agent ke explore dengan nama simbol eksak.

### 2.3 Perakitan konteks untuk agent (explore)
`handleExplore` merakit respons per file:
- **Pinned files** (path/copybook yang disebut query) selalu masuk & diurut pertama.
- **Flow spine**: `resolveNamedSymbolFlow` (`src/graph/named-symbol-flow`) via
  `buildFlowFromNamedSymbols` (`tools.ts:8672` doc) — jalur panggilan antar simbol
  yang disebut query, termasuk hop *dynamic dispatch* yang disintesis
  (`describeSynthesizedHop`, label `[...]` + situs wiring `@file:line`), dirender:
  ```
  **Flow (call path among the symbols you queried)**
  1. mutateElement (src/…:123)
     ↓ calls (when dirty flag set)
  2. renderScene (src/…:456)
  ```
  (diverifikasi test: `__tests__/adaptive-explore-sizing.test.ts:288`).
- **Blast radius** (always-on): dependents + test yang meng-cover entry symbol;
  test `__tests__/explore-exact-target.test.ts:266` memotong seksi
  `**Blast radius`…`**Relationships**`.
- **Relationships** (tier ≥500 file): edge non-`contains` dikelompokkan per kind,
  cap `maxEdgesPerRelationshipKind`.
- **Alokasi byte proporsional skor** — `allocateExploreBudget` (`tools.ts:795`):
  setiap file dapat reservasi byte ∝ skor sebelum render; file "cliffed" dikirim
  sebagai pointer (path+simbol+baris). File di spine/exact-target/anchor dapat
  source penuh; **polymorphic siblings** (≥3 implementer supertype yang sama,
  `MIN_SIBLINGS=3`) di-skeletonize → marker `· skeleton (signatures only`
  (test: `adaptive-explore-sizing.test.ts:36`). File "family" raksasa yang
  mendefinisikan supertype polimorfik (Django `compiler.py`) tetap
  di-skeleton meski dinamai (baris 5416-5429).
- Window body untuk simbol besar difokuskan ke baris anchor/hop berikutnya/call ke
  simbol pertanyaan (`bodyFocusLines`, baris 5311).
- **Cross-call dedup** (CG-17/18, `src/mcp/explore-dedup.ts`,
  `explore-session-state.ts`): source yang sudah pernah disajikan di sesi ini
  dikirim sebagai back-reference; kalau seluruh respons jadi back-reference,
  file teratas dipulihkan (`suppressedFallback`). Nonaktif via
  `CODEGRAPH_EXPLORE_DEDUP=0`.
- Diagnostik opt-in `CODEGRAPH_EXPLORE_DEBUG` (`ExploreDiagnostics`,
  `src/mcp/explore-diagnostics.ts`) — observasi saja, tak pernah memengaruhi render.

---

## 3. docs/SEARCH_QUALITY_LOOP.md — loop kualitas pencarian

Isinya adalah **Language Verification Guide**: loop QA untuk membuktikan suatu bahasa
"covered" sebelum dinyatakan verified. Siklusnya:

1. **Build & index** — `npm run build && rm -rf <repo>/.codegraph && node
   dist/bin/codegraph.js init -iv <repo>`.
2. **Sanity check SQL langsung** — cek `qualified_name` method memuat owner type
   (`file.go::StructName::method` BAIK vs `file.go::file.go::method` BURUK),
   distribusi `edges`/`nodes` per kind via sqlite3.
3. **Baterai 7 test** (dengan template script Node siap adaptasi):
   - T1 `codegraph_explore` deep exploration — 5 tipe query (subsystem, deep-dive
     kelas, cross-cutting, data flow, detail implementasi) via
     `findRelevantContext(q, {searchLimit:8, traversalDepth:3, maxNodes:80,
     minScore:0.2})`; cek entry points masuk akal, file yang benar muncul, edge
     bercampur (bukan cuma `contains`).
   - T2 `searchNodes` symbol lookup — target harus top-3; nama umum (`get`) tetap
     dapat qualified name; zero-result = bug.
   - T3 callers/callees — method inti harus punya keduanya; 0+0 = ekstraksi edge
     rusak.
   - T4 `getImpactRadius(nodeId, 2)` — interface inti harus punya radius lebar.
   - T5 distribusi edge — `contains` terbanyak, `calls` melimpah, `imports`/
     `extends`/`implements` ada.
   - T6 kelengkapan node kind per bahasa (tabel ekspektasi).
   - T7 ≥5 prompt gaya LLM nyata (8 pola: "How does X work", "Where is X", "What
     calls X", impact, interaksi X–Y, flow A→B, implementasi X, bug investigation)
     dengan VERDICT PASS/FAIL terprogram (`hasEntryPoints && hasEdges &&
     hasMultipleFiles`).
4. **Tabel diagnosis** (baris 438-466): gejala → penyebab → lokasi fix. Ini peta
   akurat lapisan query: mis. "explore returns irrelevant files → common names
   flooding FTS → `src/db/queries.ts: findNodesByExactName`, `src/context/index.ts`";
   "search term dropped → `src/search/query-utils.ts: STOP_WORDS`".
5. **Fix → rebuild → re-index → re-run** + `npm test` penuh sebelum bahasa ditandai
   verified. Ada panduan menambah `getReceiverType` (referensi Go, baris 505).
6. **Status bahasa**: 16 bahasa Verified (Go, Swift, Java, Python, Rust, C, C++, C#,
   Ruby, TS, Dart, Kotlin, Svelte, PHP…), masing-masing dengan catatan fix historis.

Loop ini juga berfungsi ganda sebagai dokumentasi akurat "file kunci" lapisan
retrieval (tabel baris 527-535).

---

## 4. MCP tools yang diekspos

Definisi: `src/mcp/tools.ts` baris 1685-1880. **PENTING**: default surface hanya
**`codegraph_explore`** — `DEFAULT_MCP_TOOLS = new Set(['explore'])` (`tools.ts:1953`);
tool lain tetap berfungsi penuh tapi tidak di-*list* ke agent, bisa diaktifkan via env
`CODEGRAPH_MCP_TOOLS=explore,node,search,...` (`tools.ts:2236`). Instruksi server
(`src/mcp/server-instructions.ts`) sengaja hanya menyebut explore. `codegraph_explore`
membawa `_meta: {'anthropic/alwaysLoad': true}` agar tak tersembunyi di balik
ToolSearch Claude Code (#1696).

| Tool | Input utama | Output |
|---|---|---|
| `codegraph_explore` | `query` (wajib; NL atau bag-of-names), `maxFiles` 1–20 (default adaptif), `projectPath` | Source verbatim bernomor baris per file (Read-equivalent), Flow call-path, Blast radius, Relationships (tier besar), daftar "not shown", completeness signal. Cap total ~13K–24K char |
| `codegraph_search` | `query` (wajib, mendukung `kind:`/`lang:`/`path:`/`name:`), `kind`, `limit` (default 10, max 100) | `**Search Results (N found)**` lalu per hasil: `**name** (kind)`, `path:line`, signature. Tanpa kode |
| `codegraph_callers` | `symbol` (wajib), `file`, `limit` (default 20, max 100) | Daftar `Callers of X`; multi-definisi → satu seksi per definisi (`**Callers of X — N distinct definitions (narrow with `file`)**`); marker truncasi `> Showing N of M callers…`; label edge non-call (`— via callback registration`) |
| `codegraph_callees` | sama dengan callers | `Callees of X`, format sama |
| `codegraph_impact` | `symbol` (wajib), `file`, `depth` (default 2) | Simbol terdampak per file dari `getImpactRadius` |
| `codegraph_node` | `symbol?`, `file?`, `includeCode?` (default false), `line?`, `offset?`, `limit?` (cap 2000), `symbolsOnly?`, `projectPath` | Symbol mode: lokasi+signature(+body); file mode: source bernomor baris seperti Read, atau peta simbol+dependents; ada jalur stale-index ⚠ |
| `codegraph_status` | `projectPath` | Statistik indeks: file/node/edge, backend `node:sqlite … WAL + FTS5`, journal mode, update notice |
| `codegraph_files` | `path?`, `pattern?` (glob), `format` = tree\|flat\|grouped (default tree), `projectPath` | Pohon file terindeks + jumlah simbol/bahasa |

Semua read-only (`READ_ONLY_ANNOTATIONS`). Dispatch: `tools.ts:3163-3169`.

---

## 5. Format hasil untuk agent & token budgeting

- **Budget adaptif per ukuran proyek** — `getExploreOutputBudget(fileCount)`
  (`tools.ts:308`): tier `<150` file → `maxOutputChars 13.000, maxFiles 4,
  maxCharsPerFile 3.800, gap 7, tanpa Relationships/AdditionalFiles/Completeness/
  BudgetNote`; `<500` → 18K/5/3.8K; `<5000` → 24K/8/6.5K + semua meta; `<15000` dan
  ≥15000 → 24K/8/7.0K. Alasan cap 24K: tool-result inline cap host ~25K char — di
  atas itu host mengeksternalisasi ke file dan agent harus Read balik (A/B README
  n=4, komentar baris 309-319). Invarian: tier lebih besar tak boleh punya
  `maxCharsPerFile` lebih kecil.
- **Saran jumlah call** — `getExploreBudget` (`tools.ts:255`): <500→1, <5000→2,
  <15000→3, <25000→4, else 5 call explore. Murni advisori, tidak pernah menolak call.
- **Alokasi byte ∝ skor** (`allocateExploreBudget`, `tools.ts:795`): bukan
  first-come-first-served; file di-reserve dulu, ada `MIN_CHARS`, `FILE_OVERHEAD`,
  `MAX_SHARE`; cliffed file → pointer.
- **Skeletonization & focusing**: polymorphic siblings → `· skeleton (signatures
  only)`; body besar di-window ke baris fokus (anchor, next-hop call, call ke simbol
  pertanyaan; `MAX_BODY_FOCUS_LINES`).
- **Line-numbered, Read-parity**: source dikemas `<n>\t<line>` sehingga aman untuk
  `Edit`; footer `> **Complete source for N files is included above — do NOT
  re-read them.**` (`tools.ts:1391`) mencegah double-read.
- **Generated files diturunkan**: predicate DB-backed (`generatedPredicateFor`),
  `.pb.go`/mocks diurut terakhir / dibuang dari Related Symbols
  (`src/context/formatter.ts:36-61`, #1500).
- **Kejujuran**: low-confidence footer (`LOW_CONFIDENCE_MARKER`,
  `src/context/markers.ts`); "Not pinned: …" untuk file bernama sama yang tak
  di-pin (`tools.ts:4285`); marker truncasi callers; stale-index ⚠ di node.
- **Library formatter** (`src/context/formatter.ts`): `formatContextAsMarkdown`
  (Entry Points → Related Symbols ≤10 → Code blocks), `formatContextAsJson`
  (serialisasi penuh node/edge/codeBlocks/stats), `formatSubgraphTree` (ASCII tree
  dengan ringkasan `calls: a, b and N more`). Default build options ketat:
  maxNodes 20, maxCodeBlocks 5, maxCodeBlockSize 1500, searchLimit 3,
  traversalDepth 1, minScore 0.3 (`src/context/index.ts:167-176`).
- Config-leaf nodes (`.env` dsb.) tidak pernah dibaca nilainya dari disk — hanya key
  (`extractNodeCode`, `src/context/index.ts:1402`, #383).

Contoh bentuk nyata dari test:
```ts
// __tests__/adaptive-explore-sizing.test.ts:288
expect(text).toContain('**Flow (call path among the symbols you queried)');
// :36
const SKELETON_MARK = '· skeleton (signatures only';
// __tests__/explore-exact-target.test.ts:266 — seksi Blast radius mendahului Relationships
const blast = text.slice(text.indexOf('**Blast radius'), text.indexOf('**Relationships**'));
expect(first).toContain(`\`as_sql\` (${COMPILER}:${lineOf.asSqlDef})`);
```

---

## 6. Viewer / UI

Ada, tapi **belum dirilis**: perintah `codegraph ui [path]` (alias `web`) digate
`CODEGRAPH_UI=1` (`src/bin/codegraph.ts:23-39`, `viewer-gate.ts`); tanpa flag →
`error: 'codegraph ui' is not in this release yet.`
- **Server**: `src/ui-server/` — loopback-only 127.0.0.1 (`bin/codegraph.ts:2119`),
  port default `DEFAULT_UI_PORT` (`ui-server/constants.ts`), security di
  `ui-server/security.ts`. Viewer **hanya membaca indeks yang sudah ada**, tak pernah
  mengindeks (`bin/codegraph.ts:2044-2059`); mode `--read-only` menonaktifkan
  penyimpanan trails.
- **JSON API** (`src/ui-server/api/`): `/api/search`, `/api/node`, `/api/nodes`,
  `/api/file`, `/api/filecode`, `/api/source`, `/api/flow`, `/api/map`,
  `/api/screens`, `/api/steps` (89K — trail/step replay), `/api/entrypoints`,
  `/api/deadcode`, `/api/routes`, `/api/stats`, `/api/trails`, `/api/events` (SSE),
  `/api/users`.
- **Frontend**: Svelte di `ui/src/` — `App.svelte`, `SearchPalette.svelte`,
  views: `HomeView`, `FileView`/`FileCodeView`, `FlowView`, `MapView`,
  `SymbolView`, `StepsView` (47K), `ScreensView`, `DeadCodeView`, `EntryView`,
  plus `SavedTrails`/`TrailBar` (konsep "trails" = jalur eksplorasi tersimpan).
- Dokumen desain/riwayat: `docs/viewer-launch-changelog.md` (70K).

---

## 7. Peta file kunci (ringkas)

| Path | Peran |
|---|---|
| `src/mcp/tools.ts` (8.833 baris) | Definisi + handler 8 tool MCP, budget adaptif, rendering explore, Flow, blast radius, dedup |
| `src/mcp/server-instructions.ts` | Playbook agent di `initialize` MCP (hanya explore) |
| `src/context/index.ts` (1.610 baris) | `ContextBuilder.findRelevantContext` — orkestrasi hybrid search + graph expansion + confidence |
| `src/context/formatter.ts` | Markdown/JSON/tree formatter library |
| `src/db/queries.ts` (5.571 baris) | `searchNodes`/`searchNodesFTS` (BM25)/`searchNodesLike`/`searchNodesFuzzy`/`findNodesByExactName`/`findNodesByNameSubstring`/`findEdgesBetweenNodes`/`getDominantFile` |
| `src/db/name-substring-index.ts` | Indeks substring nama untuk LIKE cepat |
| `src/search/query-parser.ts` | Parser `kind:/lang:/path:/name:` + `boundedEditDistance` |
| `src/search/query-utils.ts` | `STOP_WORDS`, `extractSearchTerms`, `getStemVariants`, `scorePathRelevance`, `nameMatchBonus`, `kindBonus`, `isDistinctiveIdentifier`, `isTestFile` |
| `src/search/query-paths.ts` | `extractQueryPaths` — pinning path/anchor `file:line` dari query |
| `src/search/identifier-segments.ts` | Segment vocab (`name_segment_vocab` di schema.sql) — jangkauan lintas-bahasa prose→identifier |
| `src/graph/` | `GraphTraverser` (BFS, type hierarchy, impact), `named-symbol-flow`, `synthesized-hop`, `cobol-copybooks` |
| `src/ui-server/` + `ui/src/` | Viewer Svelte gated `CODEGRAPH_UI=1` |
| `docs/SEARCH_QUALITY_LOOP.md` | Loop verifikasi kualitas pencarian per bahasa (7-test battery) |
| `__tests__/explore-*.test.ts`, `adaptive-explore-sizing.test.ts`, `flow-named-implementation.test.ts` | Test perilaku retrieval/formatting nyata |

## Catatan/celah
- Tidak ada embedding/vector search; "semantic" = lexical hybrid + graph. Klaim
  "semantic search" di beberapa komentar lama menyesatkan.
- `docs/SEARCH_QUALITY_LOOP.md` namanya generik tapi isinya spesifik verifikasi
  bahasa (bukan loop metrik retrieval seperti MRR/recall); tidak ada harness
  evaluasi kualitas pencarian kuantitatif di doc itu — evaluasi agent ada terpisah
  di `scripts/agent-eval/` dan `__tests__/evaluation/`.
- tools.ts sangat besar (456KB) — risiko maintainability, tapi bukan scope riset ini.
