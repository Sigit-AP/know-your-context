# RESEARCH-OPS — Operasi & Kualitas CodeGraph

Repo: `/root/src/codegraph` @ commit `c306967` — paket npm `@colbymchenry/codegraph` **v1.6.2** (`package.json`).
Stack: TypeScript (Node), kernel ekstraksi Rust (napi-rs), SQLite via `node:sqlite` bawaan Node 22.5+, tree-sitter (WASM + native). Bukan proyek Python — tidak ada pip/PyPI.

---

## 1. File watching / incremental reindex

**File kunci:** `src/sync/watcher.ts` (1.158 baris), `src/sync/watch-policy.ts`, `src/sync/git-hooks.ts`, `src/index.ts` (`sync()` di baris 926).

- **Library: TIDAK ada pihak ketiga** (no chokidar). Pakai `fs.watch` bawaan Node langsung, dengan strategi per-platform:
  - macOS/Windows: satu `fs.watch(root, {recursive:true})` → O(1) descriptor (FSEvents / ReadDirectoryChangesW). Ini perbaikan untuk file-table exhaustion macOS (#644/#496/#555/#628).
  - Linux: recursive tidak didukung → satu inotify watch per direktori non-ignored → O(direktori), bukan O(file); dibatasi cap watch (`CODEGRAPH_MAX_DIR_WATCHES`).
- **Debounce (adaptif):**
  - Default penuh `debounceMs = 2000` ms (override env `CODEGRAPH_WATCH_DEBOUNCE_MS`).
  - Quick path: `QUICK_SYNC_MAX_PENDING = 2` file → `QUICK_SYNC_QUIET_MS = 300` ms (save tunggal tersinkron nyaris instan; burst tetap terkoalesensi).
  - Scoped-sync ceiling: `SCOPED_SYNC_MAX_PENDING = 500` — di atas itu watcher beralih ke full scan-diff (mis. checkout branch), yang juga self-heal event yang terlewat.
- **Invalidasi:** hash konten **SHA-256** per file — `hashContent()` di `src/extraction/index.ts:175`; perbandingan `contentHash` di baris 3156/3817/3981 menentukan file berubah vs tidak. Node id = `sha256(filePath:kind:name:line)`. Scope ignore via `buildScopeIgnore` (default bawaan + `.gitignore` + `.git/info/exclude` + `core.excludesFile`) — scope watcher dicocokkan dengan `git ls-files --exclude-standard` (#276/#407/#1728). Edit `codegraph.json` memicu full reconcile (matcher dibangun ulang, #1590).
- **Degradasi & retry:** `MAX_LOCK_RETRIES = 5`, `LOCK_REARM_COOLDOWN_MS = 30_000`, `MAX_SYNC_FAILURE_RETRIES = 5`, `MAX_RETRY_BACKOFF_MS = 30_000`. EMFILE/ENFILE → auto-sync dimatikan dengan pesan actionable; ENOSPC (inotify `max_user_watches`) → warning non-fatal saja.
- **Watch policy** (`src/sync/watch-policy.ts`): prioritas `CODEGRAPH_NO_WATCH=1` → off; `CODEGRAPH_FORCE_WATCH=1` → on; WSL2 + mount `/mnt/<huruf>` → off otomatis (fs.watch rekursif terlalu lambat, #199). Alternatif: git hooks (`src/sync/git-hooks.ts`).
- Angka klaim (CHANGELOG 1.5.0): save→graph ~0,3 dtk pada repo 4.400 file, ~0,4 dtk pada repo 27.000 file (Swift compiler), byte-identik dengan full reconcile.

## 2. Performa: benchmark & optimasi

**Benchmark yang dimiliki:**
- `scripts/benchmarks/measure-index.cjs` — harness standalone: argumen `<built-engine> <fixture> <out> native|wasm`; mengukur wall/cpu/RSS per stage (indexing, resolution-and-synthesis, database-maintenance), event-loop delay via `perf_hooks.monitorEventLoopDelay`, trace NDJSON; menolak fixture yang sudah punya index.
- `scripts/benchmarks/observe-index.py` — observer Linux: sampling `/proc/<pid>/task/*`, `/proc/stat|meminfo|pressure/*`, cgroup v1/v2, tanpa timeout wall-clock.
- `scripts/kernel-parity.mjs` — verifikasi paritas native-vs-WASM.
- Dokumen audit: `docs/benchmarks/regression-audit-2026-09.md` (perbandingan release 1.6.0 vs main, native vs forced-WASM, korpus Express/Gin/Django/Excalidraw, 44 index korpus, cek integrity/FK/orphan) + belasan dokumen A/B (`explore-allocation-ab-1500.md`, dst).

**Optimasi (dengan env knob):**
- **Parse worker pool** — `src/extraction/parse-pool.ts`: `worker_threads`, tiap worker punya heap WASM sendiri; ukuran pool = `resolveParsePoolSize(CODEGRAPH_PARSE_WORKERS, max(3, os.availableParallelism()))` (`src/extraction/index.ts:2371`) — sadar cpuset/cgroup (bukan `os.cpus()` host). Worker di-recycle setelah N parse (heap WASM tidak pernah menyusut); parse yang crash **reject, bukan retry** di worker yang sama, lalu fallback worker bersih. `CODEGRAPH_PARSE_TIMEOUT_MS` untuk budget per file.
- **Resolusi paralel adaptif**: menyala saat ≥ ~150k pending refs; hasil diterapkan dalam urutan identik dengan path single-thread → graph byte-identik. Knob: `CODEGRAPH_NO_PARALLEL_RESOLVE`, `CODEGRAPH_PARALLEL_RESOLVE_MIN`, `CODEGRAPH_RESOLVE_WORKERS`, `CODEGRAPH_RESOLVER_CACHE_SIZE`.
- **Kernel Rust native** — `codegraph-kernel/` (napi-rs cdylib, tree-sitter 0.25): **20 bahasa** native (java, python, go, c/cpp, rust, csharp, ruby, php, swift, kotlin, r, lua/luau, scala, dart + keluarga ts/js sebagai default arm di `src/lib.rs:238`). Stack-guard (`stack.rs`) mengubah stack overflow jadi error `defer:` → fallback WASM per file, bukan SIGSEGV. `CODEGRAPH_KERNEL=0` mematikan. Prebuild wajib per release (matrix gagal = release batal).
- **DB/batching**: writer thread khusus (`src/extraction/store-worker.ts`, `CODEGRAPH_NO_STORE_WORKER`); deferred durability untuk fresh index (`CODEGRAPH_NO_FAST_INIT`); WAL valve (`src/db/wal-valve.ts`, `CODEGRAPH_WAL_VALVE_MB`, `CODEGRAPH_NO_WAL_DEFER`, `CODEGRAPH_WAL_HEAL_MB`) — indexing di HDD lambat 25 mnt → <1 mnt (1.4.0); secondary index disisihkan lalu dibangun ulang sekali di akhir; pekerja berikutnya sudah resolve saat batch sebelumnya ditulis.
- Angka klaim: Linux kernel (70k file, 2M simbol, 6,4M relasi) selesai di mesin 2-core/6GB <12 mnt (dari 26); Swift compiler 27k file 185 dtk → <100 dtk; Kong (Lua) +16–23%; tokio +23%.

## 3. Testing strategy

- Runner: **Vitest 2.1.9** (`npm test` = `vitest run`). Workspace dua project (`vitest.workspace.mts`): `engine` (env node) dan `ui` (jsdom + plugin Svelte, dipisah karena `resolve.conditions:['browser']`).
- Base config `vitest.config.mts`: `globals:true`, include `__tests__/**/*.test.ts`; **globalSetup**: build `dist/` + sandbox home; **setupFiles**: home-dir sekali-pakai per file test (#2275); env test: `CODEGRAPH_ALLOW_UNSAFE_NODE=1`, `CODEGRAPH_TELEMETRY=0`; V8 flag WASM (Liftoff baseline) via `poolOptions.forks.execArgv` (#1779); coverage provider **v8**.
- **Skala nyata:** **770 file `.test.ts`** di `__tests__/` dengan **≈9.368 test case** (hitungan `it(`/`test(`). Mayoritas test regresi per-bug/per-bahasa (contoh: `c-fnptr-kernel-sweep.test.ts`, `cfml-*.test.ts`, 7 file `cfml-*`, dll).
- **Fixtures:** `__tests__/fixtures/` — 11 direktori fixture bernama (ambient-decls-ts, dense-header-ts, displacement-ts, explore-path-pinning, factory-closure-ts, kernel-parity, oversize-member-ts, payroll-go, php-import-alias-static, starved-cluster-ts, tail-render-ts).
- **Integration:** `__tests__/integration/` (full-pipeline, lru-cache, mcp-input-limits). Banyak test menspawn CLI/MCP server sungguhan (`dist/bin/codegraph.js serve --mcp`).
- **Evaluasi kualitas jawaban:** `__tests__/evaluation/` (runner.ts, scoring.ts, test-cases.ts) — `npm run test:eval` / `npm run eval`; metodologi di `docs/SEARCH_QUALITY_LOOP.md`.
- Angka audit (Sept 2026): full suite ~4.636 pass/3 fail (review independen); 655 test ekstraksi (dijalankan 7 batch fresh-process karena SIGKILL di RSS ~1,6–1,7 GB); installer suite 245 kasus.

## 4. CI/CD, packaging, distribusi

- **CI/CD:** `.github/workflows/release.yml` (manual `workflow_dispatch`): (1) matrix kernel prebuild — macos-14 (aarch64+x86_64), ubuntu-22.04 (x64), ubuntu-22.04-arm, windows-latest (x64+arm64); (2) promote `## [Unreleased]` → `## [<version>]` di CHANGELOG + commit balik; (3) build bundle self-contained (satu runner, tanpa kompilasi native selain kernel); (4) GitHub Release `v<version>` dengan semua arsip + notes dari CHANGELOG; (5) **npm publish OIDC trusted publishing** (tanpa NPM_TOKEN), `npm publish --access public --provenance`, + **Sigstore attestations** (`gh attestation verify`). Workflow kedua: `deploy-site.yml` (Astro → GitHub Pages saat push `site/**`). Tidak ada workflow test-on-PR di repo ini.
- **Packaging npm:** pola *thin-installer* ala esbuild — paket utama shim (`scripts/npm-shim.js`) + paket per-platform di `optionalDependencies`; dirakit `scripts/pack-npm.sh`. Engines: Node `>=20 <25`.
- **Bundle standalone:** `scripts/build-bundle.sh` — Node runtime divendor per target (`darwin-arm64/x64`, `linux-x64/arm64`, `win32-x64/arm64`); zero native addon selain kernel `.node`; `.tar.gz` (Unix) / `.zip` (Windows); SHA-256 Node diverifikasi dari `SHASUMS256.txt`. Lihat `BUNDLING.md`.
- **Kanal instal:** `install.sh` / `install.ps1` (curl|sh), npm/npx, bundle GitHub Releases. **Tidak ada** distribusi pip/PyPI.
- Build dev: `tsc` + copy `schema.sql` & `*.wasm` + build UI Svelte (`ui/` adalah npm workspace satu-satunya).

## 5. Telemetry (`TELEMETRY.md`, klien `src/telemetry/index.ts` 628 baris)

- **Endpoint:** `https://telemetry.getcodegraph.com/v1/events` — first-party Cloudflare Worker, source publik di `telemetry-worker/` (allowlist field ditegakkan di server, IP tidak pernah dibaca/disimpan, rate-limit per machine ID), storage **Cloudflare D1** (skema di `telemetry-worker/migrations/`), tanpa vendor pihak ketiga. Dashboard: `telemetry-dashboard/`.
- **Envelope:** `machine_id` (UUID acak, disimpan di `~/.codegraph/telemetry.json`), `codegraph_version`, `os`/`arch`, `node_major`, `ci`, `schema_version=2`.
- **4 event:** `install` (agents, global/lokal, fresh/upgrade/rerun); `index` (nama bahasa, bucket jumlah file `<100/100-1k/1k-10k/10k+`, bucket durasi `<10s/10-60s/1-5m/5m+`); `usage_rollup` (agregat harian per tool: nama, jumlah run, jumlah error, nama+versi agent dari handshake MCP, counter keputusan prompt-hook gate); `uninstall` (agents yang dihapus).
- **Tidak pernah dikumpulkan:** source code, path/nama file, nama simbol, query, IP, hostname, username, env vars.
- **Transport:** fire-and-forget, timeout pendek, buffer lokal dibatasi **256 KB** (`MAX_BUFFER_BYTES`), fail-silent, flush periodik untuk daemon MCP; event individu **dihapus setelah 90 hari** (yang tersisa: total harian anonim).
- **Off-switch:** `codegraph telemetry off` (menghapus identitas + antrian), `CODEGRAPH_TELEMETRY=0`, `DO_NOT_TRACK=1` (precedence tertinggi); `CODEGRAPH_TELEMETRY=1` memaksa on. Terpisah: update-check harian ke GitHub — dimatikan `CODEGRAPH_NO_UPDATE_CHECK=1` atau `DO_NOT_TRACK=1`.

## 6. Error handling & logging

- `src/errors.ts`: hierarki `CodeGraphError` (field `code` + `context`) dengan subclass `FileError`, `ParseError`, `SearchError`, `VectorError`, `ConfigError`. **`PathRefusalError`** sengaja plain `Error` (bukan CodeGraphError) — marker keamanan yang dicek `instanceof` di semua read sink dan MCP; penolakan path sensitif (`~/.ssh`, `/etc`, junction/symlink, `\\?\` spelling) tidak bisa di-bypass.
- Logger: interface `Logger` (debug/warn/error); `defaultLogger` ke console (debug digate `CODEGRAPH_DEBUG`); `silentLogger` untuk test; `setLogger/getLogger`; helper `logDebug/logWarn/logError`. Debug tambahan: `CODEGRAPH_MCP_DEBUG`, `CODEGRAPH_EXPLORE_DEBUG`, `CODEGRAPH_KERNEL_DEBUG`, `CODEGRAPH_WAL_VALVE_DEBUG`, `CODEGRAPH_TELEMETRY_DEBUG`.
- Pola ketahanan: budget retry watcher (lihat §1); parse worker reject-don't-retry + recycle; kernel stack-guard → fallback WASM; telemetry fail-silent; **watchdog main-thread** untuk index hang (kooperatif yield; `CODEGRAPH_NO_WATCHDOG`, `CODEGRAPH_WATCHDOG_TIMEOUT_MS`); index terpotong/parsial dilaporkan di `codegraph status` (1.3.0).

## 7. Konfigurasi

- **File config proyek:** `codegraph.json` di root proyek (`PROJECT_CONFIG_FILENAME`, `src/project-config.ts`), di-cache per mtime. Field: `extensions` (map ekstensi kustom → bahasa), `exclude` (pola gitignore, recall), `includeIgnored` (whitelist), `deprioritize` (ranking-only, 1.6.0). Parse toleran komentar (jsonc-parser).
- **Env vars:** **80 variabel `CODEGRAPH_*` berbeda** dipakai di `src/`. Yang utama: `CODEGRAPH_DIR` (nama dir index, default `.codegraph`), `CODEGRAPH_NO_WATCH` / `CODEGRAPH_FORCE_WATCH` / `CODEGRAPH_WATCH_DEBOUNCE_MS` / `CODEGRAPH_MAX_DIR_WATCHES`, `CODEGRAPH_PARSE_WORKERS` / `CODEGRAPH_PARSE_TIMEOUT_MS`, `CODEGRAPH_NO_PARALLEL_RESOLVE` / `CODEGRAPH_PARALLEL_RESOLVE_MIN` / `CODEGRAPH_RESOLVE_WORKERS`, `CODEGRAPH_KERNEL` / `CODEGRAPH_KERNEL_LANGS` / `CODEGRAPH_KERNEL_PATH`, `CODEGRAPH_NO_FAST_INIT` / `CODEGRAPH_NO_STORE_WORKER` / `CODEGRAPH_NO_WAL_DEFER` / `CODEGRAPH_WAL_VALVE_MB`, `CODEGRAPH_MCP_TOOLS`, `CODEGRAPH_NO_PROMPT_HOOK`, `CODEGRAPH_TELEMETRY` / `DO_NOT_TRACK`, `CODEGRAPH_NO_UPDATE_CHECK`, `CODEGRAPH_DEBUG`, `CODEGRAPH_NO_WATCHDOG`, `CODEGRAPH_ALLOW_UNSAFE_NODE`, `CODEGRAPH_QUERY_POOL_SIZE`, `CODEGRAPH_AMBIGUOUS_NAME_CEILING`, `CODEGRAPH_EXPLORE_DEDUP`.
- **State global:** `~/.codegraph/` (telemetry.json, consent); data proyek `.codegraph/` (SQLite WAL).
- **Default penting:** debounce 2000 ms / quick 300 ms untuk ≤2 file; scoped ceiling 500 file; pool parse `max(3, availableParallelism())`; buffer telemetry 256 KB; retry watcher 5×/backoff ≤30 dtk.

## 8. CHANGELOG — fitur mayor per versi

`CHANGELOG.md` (627 KB, Keep a Changelog + SemVer); rilis 0.9.x→1.6.2 antara 2026-05 s/d 2026-10. Versi terkini **1.6.2** (2026-10-03).

| Versi | Fitur mayor |
|---|---|
| **1.0.0** (2026-06-12) | Security: symlink path-traversal fix; rahasia di Spring `application.*` hanya diindex per-key. Bahasa **R**; workspace multi-git-repo; explore menjelaskan ujung dispatch runtime; **telemetry diperkenalkan**; CLI `explore`/`node` untuk subagent; daftar tool MCP difokuskan ke 4; dukungan **Astro**; edge callback-registration lintas bahasa; `codegraph upgrade`; klaim cakupan 22 bahasa / 14 framework |
| **1.1.0** (2026-06-23) | Claude Code prompt hook; bridging framework: Pinia/Vuex, RTK Query, Celery, Spring events, MediatR, Sidekiq, Laravel events, GoFrame; dispatch function-pointer C/C++; dukungan **Lombok**; MCP multi-proyek monorepo |
| **1.2.0** (2026-07-02) | Resolusi method-call via variabel lokal di 12+ bahasa (lalu Lua/Luau/R/Pascal); fix watchdog false-positive (#1091); fix kedip console Windows; perbaikan C++ (fwd-decl, `FORCEINLINE`, operator konversi) |
| **1.3.0** (2026-07-07) | Bahasa baru: **Nix, ArkTS, Terraform/OpenTofu, CUDA, Solidity**; bridging modul NixOS & ArkUI; behaviour dispatch Erlang; status index terpotong/parsial terlihat |
| **1.4.0** (2026-07-10) | WAL deferral — indexing di storage lambat 25 mnt → <1 mnt (#1231); `CODEGRAPH_PARSE_TIMEOUT_MS`; grammar dikirim ke worker dari memori |
| **1.5.0** (2026-07-21) | **"Rust engine release"**: kernel native Rust untuk 20 bahasa (graph diverifikasi byte-identik vs engine WASM); sizing adaptif sadar cgroup; resolusi paralel adaptif; **sync nyaris instan** (quick window 300 ms + scoped sync); npm provenance + Sigstore attestation; validasi skala Linux-kernel (70k file) |
| **1.6.0** (2026-08-26) | Dukungan **GitHub Copilot** (VS Code/CLI/JetBrains); `install --yes --init`; dedup sesi `codegraph_explore` + banyak perbaikan ranking; setting `deprioritize`; perintah `codegraph context`; fix kebocoran WAL puluhan GB; penemuan proyek dari root monorepo |
| **1.6.1 / 1.6.2** | Rilis perbaikan (akurasi graf TS/JS/Python/Delphi/VB.NET/CFML, dsb) |

**Jumlah bahasa (angka nyata dari kode):** konstanta `LANGUAGES` di `src/types.ts` = **43 entri** (termasuk `unknown` dan bahasa SFC/markup seperti svelte/vue/astro/liquid/razor/yaml/twig/xml/properties); `WASM_GRAMMAR_FILES` di `src/extraction/grammars.ts` = **32 grammar tree-sitter** (29 file `.wasm` di `src/extraction/wasm/`); kernel Rust native = **20 bahasa** (`codegraph-kernel/src/lib.rs:238`). Materi pemasaran menyebut "30+ languages".

---

### File kunci (ringkas)
- Watcher: `src/sync/watcher.ts`, `src/sync/watch-policy.ts`, `src/sync/git-hooks.ts`
- Index/sync: `src/index.ts` (123,7 KB), `src/extraction/index.ts` (178 KB), `src/extraction/tree-sitter.ts` (459,5 KB)
- Paralelisme: `src/extraction/parse-pool.ts`, `src/extraction/store-worker.ts`, `src/resolution/`
- DB: `src/db/` (schema.sql, wal-valve.ts, queries.ts 232 KB)
- Kernel: `codegraph-kernel/` (Rust/napi), `src/extraction/kernel/loader.ts`
- Error/log: `src/errors.ts`; Config: `src/project-config.ts`; Telemetri: `src/telemetry/index.ts`, `telemetry-worker/`
- Test: `vitest.config.mts`, `vitest.workspace.mts`, `__tests__/` (770 file, ~9.368 kasus), `scripts/benchmarks/`
- Release: `.github/workflows/release.yml`, `scripts/build-bundle.sh`, `scripts/pack-npm.sh`, `BUNDLING.md`
