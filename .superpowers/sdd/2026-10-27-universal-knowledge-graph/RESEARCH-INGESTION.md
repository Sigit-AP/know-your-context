# Riset Lapisan INGESTION/PARSING — codegraph @ c306967

Repo: `/root/src/codegraph` (npm package `@colbymchenry/codegraph` v1.6.2). Stack: TypeScript (Node) + kernel Rust native (`codegraph-kernel/`, napi cdylib). Parser: **tree-sitter**, dua engine paralel — WASM via `web-tree-sitter` (fallback universal) dan kernel Rust native (default untuk bahasa yang sudah lolos gate paritas). Storage: SQLite (`better-sqlite3`), WAL.

Pipeline ujung-ke-ujung:

```
scan (git ls-files / walk) → baca file berbatas 1MB → deteksi bahasa (ekstensi)
→ preParse (blanking per bahasa, offset-preserving) → parse tree-sitter
  (kernel Rust bila dirutekan, else WASM TreeSitterExtractor di worker pool)
→ ExtractionResult {nodes, edges, unresolvedReferences}
→ finalizeStoreBundle (validasi FK) → StoreWriter worker → SQLite
→ resolution pass: unresolved_refs → edges (+ edge tersintesis)
```

Orchestrator: `src/extraction/index.ts` (`ExtractionOrchestrator`, `indexAll`, `sync`, `indexFiles`). Entry publik: `src/index.ts` (`class CodeGraph`).

---

## 1. Bahasa yang didukung dan parser-nya

### 1a. Sumber kebenaran

- `src/types.ts` — `LANGUAGES` (42 entri, urutannya bagian dari kontrak wire kernel; append-only).
- `src/extraction/grammars.ts`:
  - `WASM_GRAMMAR_FILES` — map bahasa → file `.wasm` di `src/extraction/wasm/` (asalnya paket npm `tree-sitter-wasms`, sebagian vendored/patched).
  - `EXTENSION_MAP` — ekstensi → bahasa.
  - `isSourceFile()` — satu-satunya penentu "apakah file ini di-index"; diturunkan dari `EXTENSION_MAP` + override `codegraph.json` (`loadExtensionOverrides`).
  - `isFileLevelOnlyLanguage()` = `yaml | twig | properties`.

### 1b. Bahasa dengan grammar tree-sitter WASM (29 file di `src/extraction/wasm/`)

| Language id | Grammar WASM | Ekstensi | Catatan |
|---|---|---|---|
| typescript | tree-sitter-typescript.wasm | .ts .mts .cts | |
| tsx | tree-sitter-tsx.wasm | .tsx | |
| javascript | tree-sitter-javascript.wasm | .js .mjs .cjs .xsjs .xsjslib | xsjs = SAP HANA XS Classic |
| jsx | tree-sitter-javascript.wasm | .jsx | berbagi grammar JS |
| python | tree-sitter-python.wasm | .py .pyw | |
| go | tree-sitter-go.wasm | .go | |
| rust | tree-sitter-rust.wasm | .rs | |
| java | tree-sitter-java.wasm | .java | |
| c | tree-sitter-c.wasm | .c .h | .h default C |
| cpp | tree-sitter-cpp.wasm | .cpp .cc .cxx .hpp .hxx **.metal .cu .cuh** | Metal/CUDA diparse sbg C++ setelah `blankMetalAttributes` / `blankCudaConstructs` (preParse) |
| csharp | tree-sitter-c_sharp.wasm | .cs | preParse memblank baris `#if` yang merusak grammar |
| php | tree-sitter-php.wasm | .php .module .install .theme .inc | varian full HTML-interleaving; Drupal exts |
| ruby | tree-sitter-ruby.wasm | .rb .rake | |
| swift | tree-sitter-swift.wasm | .swift | |
| kotlin | tree-sitter-kotlin.wasm | .kt .kts | |
| dart | tree-sitter-dart.wasm | .dart | |
| pascal | tree-sitter-pascal.wasm | .pas .dpr .dpk .lpr .dfm .fmx | .dfm/.fmx dialihkan ke DfmExtractor |
| scala | tree-sitter-scala.wasm | .scala .sc | |
| lua | tree-sitter-lua.wasm | .lua | grammar vendored C (tidak ada di crates.io) |
| luau | tree-sitter-luau.wasm | .luau | |
| objc | tree-sitter-objc.wasm | .m .mm | |
| r | tree-sitter-r.wasm | .r | r-lib v1.2.0, ABI 14 |
| solidity | tree-sitter-solidity.wasm | .sol | (ada di map WASM; wasm file tidak tercantum di listing — grammar dimuat lazily, fallback error ditangani) |
| cfml | tree-sitter-cfml.wasm | .cfc .cfm | tag-aware; `CfmlExtractor` dialect-switch |
| cfscript | tree-sitter-cfscript.wasm | .cfs (+ bare-script .cfc) | |
| cfquery | tree-sitter-cfquery.wasm | (internal, dialek query CFML) | |
| cobol | tree-sitter-cobol.wasm | .cbl .cob .cobol .cpy | vendored, patched (fixed-format, EXEC CICS/SQL, copybook) |
| vbnet | tree-sitter-vbnet.wasm | .vb | vendored, patched |
| erlang | tree-sitter-erlang.wasm | .erl .hrl .escript (+ .app/.app.src via `isErlangAppFile`) | WhatsApp/ELP grammar |
| terraform | tree-sitter-terraform.wasm | .tf .tfvars .tofu | dialek HCL |
| arkts | tree-sitter-arkts.wasm | .ets | fork TS-style utk HarmonyOS |
| nix | tree-sitter-nix.wasm | .nix | |

Grammar dimuat **lazily** per bahasa yang benar-benar ada di proyek (`initGrammars` → `loadGrammarsForLanguages`), bytes WASM di-pre-read sekali di main thread (`readGrammarWasmBytes`) dan dikirim ke tiap parse worker via pesan `load-grammars` (menghindari re-read disk per respawn, #1231).

### 1c. Kernel Rust native (`codegraph-kernel/`)

- `codegraph-kernel/src/`: `lib.rs`, `langs.rs`, `buffers.rs`, `ids.rs`, `stack.rs` (guard rekursi thd batas stack nyata thread), `docstring.rs`, `textutil.rs`, plus per-bahasa: `tsjs/`, `ccpp/`, `csharp.rs`, `dart.rs`, `go.rs`, `java.rs`, `kotlin.rs`, `lua.rs`, `php.rs`, `python.rs`, `rlang.rs`, `ruby.rs`, `rustlang.rs`, `scala.rs`, `swift.rs`, `cfnptr.rs` (tabel function-pointer C).
- Routing: `src/extraction/kernel/index.ts` — `DEFAULT_ROUTED` saat ini: typescript, tsx, javascript, jsx, java, python, go, c, cpp, rust, csharp (dan seterusnya per gate R7a/R7b; dikontrol env `CODEGRAPH_KERNEL`, `=0` mematikan semua). File yang parse tree-nya **mengandung ERROR** selalu defer ke jalur WASM (recovery WASM kanonik).
- Kernel mengembalikan 5 buffer (meta/nodes/edges/refs/arena) dengan layout fixed-width LE — didefinisikan di `src/extraction/kernel/layout.ts` (`KERNEL_ABI_VERSION = 2`, `NODE_ROW_SIZE = 96`, dst.; NodeKind/EdgeKind menyeberang sebagai indeks ke array di `src/types.ts` — **jangan pernah mengurutkan ulang** `NODE_KINDS`/`EDGE_KINDS`). Decode di store boundary (`materializeKernelResult`, `kernel/decode.ts`) supaya main thread tidak pernah mematerialkan objek per-node.
- Paritas grammar di-gate oleh test `kernel-grammar-parity` (node-kind table harus sama antara crate dan wasm).

### 1d. Bahasa tanpa grammar tree-sitter → custom extractor

| Language | File | Mekanisme |
|---|---|---|
| svelte | `src/extraction/svelte-extractor.ts` | potong blok `<script>` → delegasi ke extractor TS (via `sfc-script.ts`), lipat kembali offset |
| vue | `src/extraction/vue-extractor.ts` (+ `vue-options-api.ts`, `vue-template-call.ts`) | SFC script + template; template tags jadi `references` |
| astro | `src/extraction/astro-extractor.ts` | frontmatter `---` (TS) + template |
| liquid | `src/extraction/liquid-extractor.ts` | Shopify Liquid; JSON template tema via `isShopifyLiquidJson` |
| razor | `src/extraction/razor-extractor.ts` | .cshtml/.razor: tautkan `@model`/`@inject`/tag komponen ke tipe C# |
| cfml dialect | `src/extraction/cfml-extractor.ts` | pilih grammar cfml vs cfscript per isi file |
| xml | `src/extraction/mybatis-extractor.ts` | hanya MyBatis `<mapper namespace="...">` → node SQL-statement; XML lain → hanya file node |
| pascal (dfm/fmx) | `src/extraction/dfm-extractor.ts` | form file Delphi/Lazarus |
| yaml/twig/properties | — | **file-level only**: tracked di tabel `files`, tanpa simbol pada tahap ini; extractor framework (Spring, Drupal) kemudian menambah node/ref |

Dispatch-nya ada di `extractFromSource()` (`src/extraction/tree-sitter.ts:9633`): cek bahasa custom → file-level-only → kernel → fallback `TreeSitterExtractor` → (C++) `appendCppMacroMethods` → framework `fw.extract()` (routes, dll. dari `src/resolution/frameworks/*`).

### 1e. Framework extractors/resolvers (bukan bahasa, menambah node/edge)

`src/resolution/frameworks/`: react (115K), nestjs, express, nextjs, expo-router (edge `navigates`, node `route`), vue-router, sveltekit-router, tanstack-router, react-router, angular-router, drupal (routing .yml), java (Spring), play, laravel, goframe, cargo-workspace, cics, expo-modules, swift-objc, dll. Deteksi framework dari dependensi (`package-deps.ts`).

---

## 2. AST → node/edge graph

### 2a. Konfigurasi per bahasa: `LanguageExtractor`

`src/extraction/tree-sitter-types.ts` — interface deklaratif per bahasa (bukan visitor penuh):

```ts
export interface LanguageExtractor {
  preParse?: (source: string, filePath?: string) => string; // WAJIB mempertahankan byte offset (blank dgn spasi, newline utuh)
  signatureAsWritten?: boolean;
  reExportAsWritten?: (source: string) => boolean;
  // --- mapping tipe node grammar → kind ---
  functionTypes: string[];  classTypes: string[];   methodTypes: string[];
  interfaceTypes: string[]; structTypes: string[];  unionTypes?: string[];
  enumTypes: string[];      enumMemberTypes?: string[];
  typeAliasTypes: string[]; importTypes: string[];  callTypes: string[];
  variableTypes: string[];  fieldTypes?: string[];  propertyTypes?: string[];
  // field grammar
  nameField: string; bodyField: string; // + parameters, dst.
  // hooks opsional: extractImport, extractPackage, resolveBody, extractModifiers,
  // getClassScope, visitNode kustom via ExtractorContext, dll.
}
```

Implementasi per bahasa di `src/extraction/languages/*.ts` (33 file), diregistrasi di `EXTRACTORS` (`languages/index.ts`). Hook berinteraksi lewat `ExtractorContext` (`createNode`, `visitNode`, `visitFunctionBody`, `walkInitializer`, `addUnresolvedReference`, `pushScope`/`popScope`) — akses terkontrol ke inti.

### 2b. Walker inti: `TreeSitterExtractor`

`src/extraction/tree-sitter.ts` (class di baris 782; ~9.6k baris). Alur `extract()`:

1. `preParse` bila ada → `parser.parse(source)`.
2. C++ dengan tree error → `scanCppBraceScopes` (recovery berbasis kurung kurawal).
3. Buat **file node**:
   ```ts
   { id: `file:${filePath}`, kind: 'file', name: basename, qualifiedName: filePath,
     startLine: 1, endLine: source.split('\n').length, ... }
   ```
   di-push ke `nodeStack` → deklarasi top-level mendapat edge `contains` dari file.
4. `extractFilePackage()` (Java/Kotlin `package` → node `namespace` pembungkus; C++ namespace hanya prefix di qualifiedName, **tanpa node**, untuk menghindari banjir simbol bernama sama, #1093).
5. `visitNode(rootNode)` — dispatch per `LanguageExtractor` types → `createNode(...)`; rekursi ke children; body fungsi di-walk oleh `visitFunctionBody` untuk calls/refs.
6. Flush akhir file: `flushFnRefCandidates()` (function-as-value, #756), `flushValueRefs()` (baca variabel file-scope → edge `references`; default ON, `CODEGRAPH_VALUE_REFS=0` mematikan; ≤20.000 node/file), `flushPascalReads()`.
7. `commonJsRequireRefs()` — `require('./x')` diperlakukan seperti `imports`.
8. Tree ber-error tanpa satu simbol pun → error `parse_error` (severity warning).

### 2c. Struktur Node (nyata, dari `src/types.ts:140`)

```ts
interface Node {
  id: string;                 // lihat generateNodeId
  kind: NodeKind;             // 23 kind, append-only (kontrak kernel)
  name: string;               // "calculateTotal"
  qualifiedName: string;      // "MathHelper::calculateTotal" (hierarki semantik, TANPA path file)
  filePath: string;           // relatif ke root proyek
  language: Language;
  startLine: number;          // 1-indexed; endLine diperluas ke body utk function/method
  endLine: number; startColumn: number; endColumn: number;
  docstring?: string;         // komentar pendahulu + docstring body, digabung "\n\n"
  signature?: string;
  visibility?: 'public'|'private'|'protected'|'internal';
  isExported?: boolean; isAsync?: boolean; isStatic?: boolean; isAbstract?: boolean;
  decorators?: string[];      // juga dipakai utk modifier spt Kotlin expect/actual
  typeParameters?: string[];
  returnType?: string;        // nama tipe return ternormalisasi (C/C++ receiver inference)
  updatedAt: number;
}
```

`NODE_KINDS`: `file, module, class, struct, interface, trait, protocol, function, method, property, field, variable, constant, enum, enum_member, type_alias, namespace, parameter, import, export, route, component, union`.

**ID node** (`src/extraction/tree-sitter-helpers.ts:18`):

```ts
function generateNodeId(filePath, kind, name, line) {
  const hash = sha256(`${filePath}:${kind}:${name}:${line}`).hex.substring(0, 32);
  return `${kind}:${hash}`;
}
```

Contoh nyata (dihitung): `sha256("src/utils.ts:function:normalizePath:12")` → `function:c1a23b8765bedac66f0d6e29332c2041`.
`NodeIdAllocator` menambah suffix `:${column}` hanya bila dua deklarasi berbeda berbagi (file,kind,name,line). Konsekuensi (disebut di `extraction/index.ts:3184`): id menyertakan nomor baris → pergeseran baris = identitas baru (node lama terhapus oleh cascade file, yang baru dibuat).

**Qualified name** (`buildQualifiedName`, tree-sitter.ts:2186): `[...namespacePrefix(C++), ...nama scope di nodeStack (kecuali file), name].join('::')`. Object literal yang digantung di path dotted (`window.App = {...}`) dikualifikasi oleh path-nya (`objectPathOwners`).

### 2d. Struktur Edge (`src/types.ts:214`)

```ts
interface Edge {
  source: string; target: string;        // node id
  kind: EdgeKind;
  metadata?: Record<string, unknown>;    // JSON di SQLite; synthesized edges membawa synthesizedBy/registeredAt
  line?: number; column?: number;        // lokasi call site
  provenance?: 'tree-sitter'|'scip'|'heuristic';
}
```

`EDGE_KINDS` (13): `contains, calls, imports, exports, extends, implements, references, type_of, returns, instantiates, overrides, decorates, navigates`.

Di SQLite (`src/db/schema.sql`): edge unik per `(source, target, kind, IFNULL(line,-1), IFNULL(col,-1))` (`idx_edges_identity`, insert `OR IGNORE`); FK `ON DELETE CASCADE` ke nodes.

### 2e. Referensi tak-terselesaikan & fase resolution

Cross-file target tidak ditebak saat ekstraksi: extractor mengeluarkan `UnresolvedReference { fromNodeId, referenceName, referenceKind (EdgeKind | 'function_ref'), line, column, filePath, language, candidates? }`, disimpan di tabel `unresolved_refs` (status `pending` → ter-resolve = row dihapus + edge dibuat; gagal = `failed` + `name_tail` untuk retry saat file lain berubah, #1240). Resolution orchestrator: `src/resolution/index.ts` (puluhan strategi: import-resolver, name-matcher per bahasa, framework resolvers, callback-synthesizer, dsb.), berjalan sebagai fase `resolving`/`linking` setelah store, dengan `ResolverPool` worker untuk repo besar. Edge hasil resolusi menyimpan `refName` di metadata agar bisa "dibangkitkan" kembali jadi ref saat target dihapus (`resurrectRefFromDroppedEdge`).

### 2f. Contoh nyata dari kode

Node file (dibuat di tree-sitter.ts:1009):

```json
{ "id": "file:src/foo.ts", "kind": "file", "name": "foo.ts",
  "qualifiedName": "src/foo.ts", "startLine": 1, "endLine": 87, "isExported": false }
```

Edge contains yang dibuat di `createNode` (tree-sitter.ts:2090):

```ts
this.edges.push({ source: parentId, target: id, kind: 'contains' });
```

Layout wire kernel (contoh baris node, 96 byte LE): `kind:u8 @0, visibility:u8 @1, flags:u16 @2, startLine:u32 @4, ..., name:strref @20, id:strref @36, ...` — string = (offset,len) ke arena UTF-8, `0xffffffff` = absent.

---

## 3. Dukungan non-code

**Tidak ada dukungan PDF, dan Markdown TIDAK di-ingest** — `.md` tidak ada di `EXTENSION_MAP`; satu-satunya kemunculan "markdown" adalah guard agar ref tidak resolve ke target markdown (`resolution/index.ts:4429`, `name-matcher.ts:1629`). Format dokumen tidak masuk graf; hanya file dengan ekstensi di `EXTENSION_MAP` (+ override `codegraph.json`) yang di-index.

Yang didukung di luar "kode murni":

- **YAML (.yml/.yaml), Twig (.twig), .properties** — `isFileLevelOnlyLanguage()` → hanya `FileRecord` + file node tak ada simbol pada tahap ekstraksi inti. Kecuali:
  - **Spring** (`resolution/frameworks/java.ts`, `isSpringConfigFile`, pola `application(-profile)?.(yml|yaml|properties)` + `bootstrap`): parse manual (line-based, indent-aware untuk YAML) → **satu node `constant` per leaf key**; resolver menautkan `@Value("${key}")`.
  - **Drupal** (`resolution/frameworks/drupal.ts`): routing `.routing.yml` → node `route` + links.
- **XML (.xml)** — `MyBatisExtractor`: hanya file berbentuk `<mapper namespace="...">` yang menghasilkan node statement SQL; XML lain kosong (file-level).
- **Vue/Svelte/Astro/Liquid/Razor** — dokumen multi-bahasa; blok script diekstrak (offset-preserving via `sfc-script.ts`) dan didelegasikan ke extractor TS, template dianalisis khusus.
- **COBOL copybooks (.cpy), Pascal .dfm/.fmx** — ekstraktor khusus.
- **Shopify Liquid JSON templates** — butuh `rootDir` untuk memutuskan (`isShopifyLiquidJson`).

---

## 4. Granularity / "chunking"

Tidak ada text-chunking berbasis token dan **tidak ada embedding/vektor** sama sekali. Granularitas index = **satu node per simbol AST** (deklarasi function/class/method/dst.) + satu node per file. Rentang baris node (function/method diperluas hingga akhir body) adalah "chunk" alami yang kemudian dipakai lapisan context:

- `CodeBlock { content, filePath, startLine, endLine, language, node? }` (`src/types.ts:550`) — potongan source yang dibaca sesuai rentang node saat merakit `TaskContext` (`src/context/index.ts`), lalu diformat markdown/JSON (`context/formatter.ts`).
- Retrieval = FTS5 atas `name/qualified_name/docstring/signature` (`nodes_fts` di schema.sql, dijaga trigger) + traversal graf; bukan similarity vektor.
- `syntax-tokens.ts` memakai parse tree yang sama untuk pewarnaan sintaks viewer (klasifikasi language-agnostic dari tipe node), bukan untuk chunking.

Keputusan granularitas didelegasikan ke tiap `LanguageExtractor` lewat tabel `*Types` (node grammar mana yang jadi simbol) — jadi "seberapa halus" graph sepenuhnya fungsi mapping grammar→kind.

---

## 5. File besar / binary / generated

**Batas ukuran** (`src/file-limits.ts`):
- `MAX_SOURCE_FILE_SIZE_BYTES = 1 MiB`. Di atas itu file **tidak pernah dibaca/diparse**: `readBoundedSource` mengembalikan `bytes: null` (stat sebelum+sesudah open untuk menangkap file yang tumbuh saat dibaca; baca per 64KB chunk, berhenti 1 byte melewati batas).
- Hash tersimpan untuk file oversize = `oversizeStamp(size)` = `"codegraph:oversize:<size>"` — jadi change detection bekerja tanpa membaca bytes; rewrite same-size tidak dianggap berubah, melewati batas (naik/turun) dianggap berubah.

**Binary**:
- Ekstensi tak dikenal tidak di-index sama sekali (`isSourceFile`).
- Kasus khusus **`.ts` MPEG transport stream** (#1910): `isMpegTransportStream(head)` — sync byte `0x47` di tiap batas paket 188-byte pada 16 paket pertama (`MPEG_TS_SNIFF_BYTES = 3008`) DAN ≥1/64 byte kontrol (<0x20 non-whitespace). File demikian diskip sebelum parse (tree-sitter butuh ~28 s untuk clip 900KB tanpa hasil).

**Generated/minified** (`src/extraction/generated-detection.ts`) — relevansi, BUKAN filter keras (node tetap masuk graph, hanya di-rank terakhir):
- `isGeneratedFile(path)`: konvensi nama — `.pb.go`, `_grpc.pb.go`, `_mock(s).go`, `.generated/.gen/.pb.[jt]s`, `-min.js`, `_pb2.py`, `.pb.cc/.pb.h`, `.g.cs`, `Grpc.cs`, `OuterClass.java`, `.pb.swift`, `.g.dart`, `.freezed.dart`, `.generated.rs`, dll.
- `hasGeneratedHeader(content)`: scan ≤8192 char / ≤60 baris pertama; pre-filter stem `/generat/i`; banner harus berada di baris komentar (leader lintas bahasa + tracking block comment); pola: `Code generated ... DO NOT EDIT.`, `@generated`, `<auto-generated>`, "automatically generated by ...", dsb.
- `isMinifiedContent`: `.js/.mjs/.cjs` ≥4KB, runtime webpack, atau ≥50% isi di baris ≥1000 char dengan ≥3% tanda baca `;{}(),`.
- Hasil (`detectGeneratedFile` = union ketiganya) disimpan **sekali saat indexing** di kolom `files.generated` (schema v9).

**Parse pathological**:
- Pool worker (`parse-pool.ts`): timeout dasar 10 s + 10 s per 100KB, cap 20 s (`resolveParseBudgetMs`); hard-kill di 3× budget (late result tetap diterima — #1231); worker di-recycle tiap 250 parse (WASM heap tidak bisa menyusut); crash budget 100 sebelum pool menyerah.
- Retry dua tahap di orchestrator: worker segar → terakhir **strip baris yang seluruhnya komentar** (newline dipertahankan agar posisi stabil) dan parse ulang; hasilnya ditandai `salvaged_stripped`.
- Request-time parse (viewer) memakai `parseWithinBudget` (3 s, cancel via progressCallback — `parse-budget.ts`).

---

## 6. Incremental parsing / caching / invalidasi

**Yang di-cache (persisten, SQLite `files`)**: `FileRecord { path, contentHash, language, size, modifiedAt, indexedAt, nodeCount, errors?, generated? }`. `contentHash = sha256(content)` hex penuh (`hashContent`, extraction/index.ts:174); untuk oversize, stamp ukuran.

**Deteksi perubahan** (`ExtractionOrchestrator.sync`, extraction/index.ts:3587) — filesystem-based, tidak pernah git:
1. **Pre-filter murah**: `stat.size === tracked.size && floor(mtimeMs) === floor(modifiedAt)` → skip tanpa baca/hash. Blind spot yang disadari: konten berubah dengan size+mtime identik → `index --force` sebagai escape hatch. (Git selalu mengubah mtime saat checkout/merge/pull, jadi terdeteksi.)
2. Bila size/mtime beda → baca + hash untuk konfirmasi; hash sama → tidak reindex.
3. Re-index paksa walau hash sama bila: row tersimpan saat grammar gagal load (`hasGrammarLoadFailure`, #2335), atau row zero-node tanpa alasan tercatat (`healZeroNodeRows`, #1541), atau file override scope berubah.

**Scoped sync (watcher fast path)**: `sync({ paths })` merekonsiliasi hanya path yang dilaporkan OS (logika per-path identik); `scopedPaths = undefined` (directory removal, event overflow, `needsFullScan`) → full scan-diff sebagai ground truth (#1285).

**Invalidasi & efek samping removal** (#1240): sebelum `deleteFile` (cascade menghapus nodes/edges/refs file), edge cross-file masuk ke file yang dihapus **dibangkitkan kembali** menjadi unresolved refs (`resurrectRefFromDroppedEdge`) supaya bisa re-bind ke definisi alternatif; ref yang lewat file terhapus (`__init__.py`, barrel `index.ts`) dibuka ulang via `reopenReferencesThroughRemovedFiles`. Failed refs (status `failed` + `name_tail`) di-retry saat file berubah memperkenalkan simbol baru yang cocok — index khusus: `idx_unresolved_failed_import_tail`, `..._module_name`, `..._module_member`.

**Cache dalam proses**: scope matcher (`buildScopeIgnore`) di-memoize pada mtime `codegraph.json`/`.gitignore` dan dibuang saat full sync (#1728); grammar WASM di-cache per proses/worker; `resolver`/name-matcher memakai `LRUCache` + memo per-pass; tabel `name_segment_vocab` (segmen nama untuk gate prompt) terisi saat write; `synthesis_inputs` menyimpan verdict gate edge tersintesis agar bertahan saat source dihapus.

**Versi & staleness**: `schema_versions` (migrasi layout DB, `src/db/migrations.ts`) vs `EXTRACTION_VERSION = 28` (`src/extraction/extraction-version.ts`) — versi *konten hasil ekstraksi*; index yang dibangun engine lama direkomendasikan re-index via `codegraph status`/`upgrade` (migrasi skema tidak bisa backfill simbol).

**Watcher** (`src/sync/watcher.ts`, `FileWatcher`): `fs.watch` rekursif (macOS/Windows) atau per-directory (Linux, dengan penanganan ENOSPC inotify + symlink-cycle guard), debounce, `pendingFiles` (firstSeen/lastSeen) yang diekspos ke MCP tools sebagai sinyal stale per-file (#403), degrade graceful pada lock contention / kegagalan sinkron berulang dengan retry budget; catch-up full reconcile saat lock hilang. `CodeGraph.watch()` di `src/index.ts:1626` menghubungkan watcher → `sync({paths})`.

**Throughput indexing**: baca file I/O batch 10 paralel (`FILE_IO_BATCH_SIZE`); parse pool default `clamp(cores-1, 1, 8)` worker (`CODEGRAPH_PARSE_WORKERS`), prewarm untuk bulk; store di `StoreWriter` worker thread (fresh-DB bulk path) dengan backpressure `waitBelow(limit)` + `drain()`, dan `finalizeStoreBundle` (drop node tanpa identitas, edge harus menghubungkan node yang ter-insert, ref didenormalisasi filePath/language) — kill switch `CODEGRAPH_NO_STORE_WORKER=1`. Reconcile sync yields tiap 1000 file (`SYNC_RECONCILE_YIELD_INTERVAL`) agar event loop/watchdog tidak macet (#905). WAL checkpoint valve dipanggil antar file (`wal-valve.ts`, #1539).

---

## 7. Blueprint ringkas untuk layanan setara

1. Registry bahasa: EXTENSION_MAP + map grammar WASM + set custom-extractor + set file-level-only + override config proyek.
2. Scanner: `git ls-files` bila bisa (plus aturan embedded repo), else walk dengan .gitignore bertingkat; filter `isSourceFile`.
3. Reader berbatas 1MB + stamp oversize + sniffer MPEG-TS untuk `.ts`.
4. Dispatcher ekstraksi: custom extractors → kernel native (per bahasa, defer bila tree error) → walker WASM generik yang dikonfigurasi tabel tipe-node per bahasa (`LanguageExtractor`).
5. Node id = `kind:sha256(path:kind:name:line)[:col]`; scope stack untuk `contains` + qualifiedName `::`; file node `file:<path>` sebagai akar.
6. Jangan resolve cross-file saat ekstraksi — keluarkan `unresolved_refs`, resolve dalam pass terpisah dengan status pending/failed + name_tail untuk retry inkremental.
7. Store: SQLite (nodes, edges unik (source,target,kind,line,col), files, unresolved_refs) + FTS5 trigger; validasi bundle sebelum insert.
8. Incremental: (size,mtime) pre-filter → sha256 confirm → delete-cascade + resurrect refs → re-extract; watcher fs.watch dengan scoped sync + full-scan fallback; versi konten ekstraksi terpisah dari versi skema.
9. Robustness: worker pool dgn recycle berkala (heap WASM), timeout berlapis (soft/hard), retry strip-komentar, batasi generated/minified sebagai hint ranking bukan filter.
