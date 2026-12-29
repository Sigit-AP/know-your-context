# RESEARCH-COVERAGE-AUDIT — Audit Cakupan Riset codegraph @ c306967

**Pertanyaan:** Apakah klaim "riset codegraph 100% tercakup" oleh 5 laporan
(RESEARCH-ARCH / -INGESTION / -STORAGE / -QUERY / -OPS) benar?

**Verdict ringkas: DIBANTAH untuk bentuk aslinya.** Kelima laporan mencakup
semua *poros arsitektur* dengan kualitas tinggi, tetapi cakupan per-modul
sebelum audit ini adalah:

| Metrik (src/, 298 file non-test, 183.900 LOC) | File | LOC |
|---|---:|---:|
| ✅ COVERED (dijelaskan path + fungsi kunci) | 132 (44,3%) | 86.306 (46,9%) |
| 🟡 PARTIAL (disebut, inti tidak dijelaskan) | 99 (33,2%) | 78.751 (42,8%) |
| ❌ MISSED (tidak disebut sama sekali) | 67 (22,5%) | 18.843 (10,2%) |

**Setelah gap-fill di dokumen ini (§4): 298/298 file (100%) dan 183.900/183.900
LOC (100%) tercakup** — dengan catatan bahwa ~43% LOC "tercakup" oleh gap-fill
di sini, bukan oleh 5 laporan asli. Distribusi LOC sangat timpang: dua file
PARTIAL terbesar (`name-matcher.ts` 28.056 LOC, `callback-synthesizer.ts`
5.504 LOC) sendirian menahan 18% seluruh LOC src/.

Catatan scope: LOC grammar vendored (`codegraph-kernel/grammars/**/parser.c`,
2,36 juta LOC generated tree-sitter) dan `.wasm` (29 file, 65 MB) dihitung
sebagai *asset*, bukan modul — keduanya tercakup konseptual di INGESTION §1b/§1c.
`src/viewer/` **tidak ada** — viewer browser = `ui/` (Svelte) yang di-serve dari
`dist/viewer/` oleh `src/ui-server/`; keduanya diaudit di sini.

---

## 1. Inventaris top-level repo

| Path | Isi | LOC/ukuran | Status riset |
|---|---|---|---|
| `src/` | Engine TypeScript (22 subdir) | 298 file, 183.900 LOC | detail di §3 |
| `codegraph-kernel/` | Crate Rust napi-rs: `src/` 22 file .rs (29.332 LOC), `grammars/` 5 grammar C vendored (2,36 jt LOC generated), `build.rs`, `Cargo.toml` | 29.332 LOC Rust | ✅ per-file .rs terdaftar di INGESTION §1c; ❌ `build.rs` (gap-fill §4.12) |
| `src/extraction/wasm/` | 29 grammar `.wasm` (65 MB) | binary | ✅ INGESTION §1b (tabel lengkap per bahasa) |
| `ui/` | Viewer Svelte 5 (npm workspace) — `src/` 91 file, 25.321 LOC | 25.321 LOC | 🟡 view terdaftar di QUERY §6; lib/adapter/model tidak (gap-fill §4.6) |
| `ui-server` | (ada di `src/ui-server/`) | — | 🟡 (gap-fill §4.5) |
| `scripts/` | 75 file, 9.472 LOC: build/release, `add-lang/`, `agent-eval/`, `benchmarks/` | 9.472 LOC | 🟡 4 tercakup (build-bundle, pack-npm, npm-shim, benchmarks); sisanya tidak (gap-fill §4.13) |
| `telemetry-worker/` | Cloudflare Worker ingest: `src/index.ts`, `src/rollup.ts`, 4 migrasi D1 | 1.350 LOC | ✅ OPS §5 (rollup.ts 🟡 → §4.14) |
| `telemetry-dashboard/` | Worker pembaca D1 (stats.getcodegraph.com): `src/` 4 file + `public/` 3 file JS | 4.466 LOC | ❌ hanya disebut sebaris (gap-fill §4.14) |
| `site/` | Situs docs Astro Starlight → GitHub Pages | 2.045 LOC | 🟡 sebaris di ARCH §2 (gap-fill §4.15) |
| `__tests__/` | 770 file `.test.ts`, ~9.368 kasus, 11 fixture dirs, `integration/`, `evaluation/` | — | ✅ OPS §3 |
| `docs/` | 75 file: `design/` (25 md + kernel-port checklists), `benchmarks/` (19), `grammars/` (patch grammar vendored), `plans/`, SEARCH_QUALITY_LOOP.md | — | 🟡 4 dokumen dikutip (SEARCH_QUALITY_LOOP, native-extraction-kernel, regression-audit, viewer-launch-changelog); sisanya peta di §4.16 |
| `assets/languages/` | 34 SVG ikon bahasa | — | ❌ trivial (gap-fill §4.16) |
| Root: `BUNDLING.md`, `install.sh`, `install.ps1`, `package.json`, `tsconfig.json`, `vitest.*.mts`, `AGENTS.md`, `README.md`, `CHANGELOG.md`, `TELEMETRY.md`, `CLAUDE.md` | Distribusi, build, kontrak kontributor | — | ✅ OPS §4/§8 + ARCH §4; detail ekstra BUNDLING.md (code-signing TODO, gap `npm uninstall`) di §4.17 |
| `.github/workflows/` | `release.yml`, `deploy-site.yml` | — | ✅ OPS §4 |

## 2. Subdirektori `src/` (22) — status agregat

| Subdir | File | LOC | Status dominan |
|---|---:|---:|---|
| `src/bin/` | 6 | 3.322 | ✅ semua (ARCH §1a) |
| `src/context/` | 3 | 1.927 | ✅ (QUERY §2.2/§5) |
| `src/db/` | 11 | 8.260 | ✅ 8; 🟡 node-sqlite, wsl-shared-index; ❌ open-error, synthesis-stage |
| `src/extraction/` | 27 | 22.519 | ✅ mayoritas; ❌ wasm-runtime-flags; 🟡 function-ref, vue-options-api, vue-template-calls |
| `src/extraction/kernel/` | 4 | 826 | ✅ (INGESTION §1c) |
| `src/extraction/languages/` | 33 | 11.834 | ✅ sebagai pola `LanguageExtractor` (INGESTION §2a) — per-bahasa tidak didetailkan, tapi itu memang sifat tabel deklaratifnya |
| `src/graph/` | 12 | 6.891 | ✅ 7; 🟡 branch-guards, dead-code, dynamic-boundary-report, symbol-lookup; ❌ go-package |
| `src/installer/` + `targets/` | 18 | 3.804 | 🟡/❌ hampir semua (gap-fill §4.4) — hanya pola registry yang tercakup |
| `src/mcp/` | 28 | 18.302 | ✅ inti (daemon/proxy/engine/tools/session/transport/watchdog); ❌ 7 modul kecil (§4.7) |
| `src/resolution/` | 47 | 66.058 | ✅ orchestrator/import-resolver/pool; 🟡 name-matcher, synthesizers; ❌ 36 helper per-bahasa (§4.3) |
| `src/resolution/frameworks/` | 33 | 15.069 | ✅ pola registry; 🟡 tiap resolver individual (§4.3b) |
| `src/search/` | 4 | 1.391 | ✅ semua (QUERY §1–2) |
| `src/sync/` | 5 | 1.924 | ✅ 4; ❌ worktree.ts |
| `src/telemetry/` | 1 | 628 | ✅ (OPS §5) |
| `src/ui/` (terminal) | 5 | 527 | ✅ (ARCH §2) |
| `src/ui-server/` + `api/` + `highlight/` | 34 | 10.965 | 🟡 endpoint terdaftar di QUERY §6; implementasi tidak (§4.5) |
| `src/upgrade/` | 3 | 1.515 | 🟡/❌ (§4.11) |
| root `src/*.ts` | 9 | 6.642 | ✅ 6; 🟡 utils; ❌ web-tree-sitter.d.ts, worker-teardown |

## 3. Tabel lengkap per modul (298 file `src/`, non-test)

### `src/` — 9 file, 6,642 LOC

| File | LOC | Status |
|---|---:|---|
| `directory.ts` | 1,165 | ✅ COVERED |
| `errors.ts` | 254 | ✅ COVERED |
| `file-limits.ts` | 110 | ✅ COVERED |
| `index.ts` | 2,870 | ✅ COVERED |
| `project-config.ts` | 449 | ✅ COVERED |
| `types.ts` | 726 | ✅ COVERED |
| `utils.ts` | 786 | 🟡 PARTIAL |
| `web-tree-sitter.d.ts` | 182 | ❌ MISSED |
| `worker-teardown.ts` | 100 | ❌ MISSED |

### `src/bin/` — 6 file, 3,322 LOC

| File | LOC | Status |
|---|---:|---|
| `codegraph.ts` | 2,982 | ✅ COVERED |
| `command-supervision.ts` | 108 | ✅ COVERED |
| `fatal-handler.ts` | 93 | ✅ COVERED |
| `node-version-check.ts` | 76 | ✅ COVERED |
| `uninstall.ts` | 34 | ✅ COVERED |
| `viewer-gate.ts` | 29 | ✅ COVERED |

### `src/context/` — 3 file, 1,927 LOC

| File | LOC | Status |
|---|---:|---|
| `formatter.ts` | 298 | ✅ COVERED |
| `index.ts` | 1,610 | ✅ COVERED |
| `markers.ts` | 19 | ✅ COVERED |

### `src/db/` — 11 file, 8,260 LOC

| File | LOC | Status |
|---|---:|---|
| `index.ts` | 1,040 | ✅ COVERED |
| `migrations.ts` | 398 | ✅ COVERED |
| `name-substring-index.ts` | 222 | ✅ COVERED |
| `node-sqlite.ts` | 36 | 🟡 PARTIAL |
| `open-error.ts` | 93 | ❌ MISSED |
| `queries.ts` | 5,571 | ✅ COVERED |
| `reference-tail.ts` | 159 | ✅ COVERED |
| `sqlite-adapter.ts` | 208 | ✅ COVERED |
| `synthesis-stage.ts` | 92 | ❌ MISSED |
| `wal-valve.ts` | 343 | ✅ COVERED |
| `wsl-shared-index.ts` | 98 | 🟡 PARTIAL |

### `src/extraction/` — 27 file, 22,519 LOC

| File | LOC | Status |
|---|---:|---|
| `astro-extractor.ts` | 336 | ✅ COVERED |
| `cfml-extractor.ts` | 838 | ✅ COVERED |
| `commonjs-requires.ts` | 68 | ✅ COVERED |
| `dfm-extractor.ts` | 164 | ✅ COVERED |
| `extraction-version.ts` | 24 | ✅ COVERED |
| `function-ref.ts` | 1,035 | 🟡 PARTIAL |
| `generated-detection.ts` | 290 | ✅ COVERED |
| `grammars.ts` | 950 | ✅ COVERED |
| `index.ts` | 4,040 | ✅ COVERED |
| `liquid-extractor.ts` | 531 | ✅ COVERED |
| `mybatis-extractor.ts` | 313 | ✅ COVERED |
| `parse-budget.ts` | 23 | ✅ COVERED |
| `parse-pool.ts` | 524 | ✅ COVERED |
| `parse-worker.ts` | 155 | ✅ COVERED |
| `razor-extractor.ts` | 280 | ✅ COVERED |
| `sfc-script.ts` | 141 | ✅ COVERED |
| `store-worker.ts` | 153 | ✅ COVERED |
| `store-writer.ts` | 200 | ✅ COVERED |
| `svelte-extractor.ts` | 295 | ✅ COVERED |
| `syntax-tokens.ts` | 468 | ✅ COVERED |
| `tree-sitter-helpers.ts` | 261 | ✅ COVERED |
| `tree-sitter-types.ts` | 402 | ✅ COVERED |
| `tree-sitter.ts` | 9,745 | ✅ COVERED |
| `vue-extractor.ts` | 381 | ✅ COVERED |
| `vue-options-api.ts` | 204 | 🟡 PARTIAL |
| `vue-template-calls.ts` | 561 | 🟡 PARTIAL |
| `wasm-runtime-flags.ts` | 137 | ❌ MISSED |

### `src/extraction/kernel/` — 4 file, 826 LOC

| File | LOC | Status |
|---|---:|---|
| `decode.ts` | 183 | ✅ COVERED |
| `index.ts` | 352 | ✅ COVERED |
| `layout.ts` | 112 | ✅ COVERED |
| `loader.ts` | 179 | ✅ COVERED |

### `src/extraction/languages/` — 33 file, 11,986 LOC

| File | LOC | Status |
|---|---:|---|
| `arkts.ts` | 128 | ✅ COVERED |
| `c-cpp.ts` | 2,710 | ✅ COVERED |
| `cfquery.ts` | 26 | ✅ COVERED |
| `cfscript.ts` | 166 | ✅ COVERED |
| `cobol.ts` | 527 | ✅ COVERED |
| `cpp-brace-scopes.ts` | 375 | ✅ COVERED |
| `cpp-macro-methods.ts` | 571 | ✅ COVERED |
| `csharp.ts` | 171 | ✅ COVERED |
| `dart.ts` | 837 | ✅ COVERED |
| `erlang.ts` | 388 | ✅ COVERED |
| `go.ts` | 269 | ✅ COVERED |
| `index.ts` | 72 | ✅ COVERED |
| `java.ts` | 399 | ✅ COVERED |
| `javascript.ts` | 103 | ✅ COVERED |
| `kotlin.ts` | 554 | ✅ COVERED |
| `lua.ts` | 155 | ✅ COVERED |
| `luau.ts` | 36 | ✅ COVERED |
| `nix.ts` | 324 | ✅ COVERED |
| `objc.ts` | 204 | ✅ COVERED |
| `pascal-preparse.ts` | 1,083 | ✅ COVERED |
| `pascal-system.ts` | 31 | ✅ COVERED |
| `pascal.ts` | 78 | ✅ COVERED |
| `php.ts` | 189 | ✅ COVERED |
| `python.ts` | 115 | ✅ COVERED |
| `r.ts` | 310 | ✅ COVERED |
| `ruby.ts` | 162 | ✅ COVERED |
| `rust.ts` | 192 | ✅ COVERED |
| `scala.ts` | 226 | ✅ COVERED |
| `solidity.ts` | 282 | ✅ COVERED |
| `swift.ts` | 184 | ✅ COVERED |
| `terraform.ts` | 667 | ✅ COVERED |
| `typescript.ts` | 307 | ✅ COVERED |
| `vbnet.ts` | 145 | ✅ COVERED |

### `src/graph/` — 12 file, 6,763 LOC

| File | LOC | Status |
|---|---:|---|
| `branch-guards.ts` | 2,398 | 🟡 PARTIAL |
| `cobol-copybooks.ts` | 122 | ✅ COVERED |
| `dead-code.ts` | 1,116 | 🟡 PARTIAL |
| `dynamic-boundary-report.ts` | 359 | 🟡 PARTIAL |
| `go-package.ts` | 67 | ❌ MISSED |
| `index.ts` | 37 | ✅ COVERED |
| `named-symbol-flow.ts` | 677 | ✅ COVERED |
| `queries.ts` | 396 | ✅ COVERED |
| `symbol-lookup.ts` | 263 | 🟡 PARTIAL |
| `synthesized-hop.ts` | 86 | ✅ COVERED |
| `traversal.ts` | 760 | ✅ COVERED |
| `type-hierarchy.ts` | 482 | ✅ COVERED |

### `src/installer/` — 5 file, 1,083 LOC

| File | LOC | Status |
|---|---:|---|
| `beta-signup.ts` | 169 | ❌ MISSED |
| `clack.d.ts` | 58 | ❌ MISSED |
| `config-writer.ts` | 60 | 🟡 PARTIAL |
| `index.ts` | 745 | 🟡 PARTIAL |
| `instructions-template.ts` | 51 | ❌ MISSED |

### `src/installer/targets/` — 15 file, 4,256 LOC

| File | LOC | Status |
|---|---:|---|
| `antigravity.ts` | 301 | 🟡 PARTIAL |
| `claude.ts` | 516 | 🟡 PARTIAL |
| `codex.ts` | 232 | 🟡 PARTIAL |
| `copilot-cli.ts` | 201 | 🟡 PARTIAL |
| `copilot-jetbrains.ts` | 230 | 🟡 PARTIAL |
| `copilot-vscode.ts` | 212 | 🟡 PARTIAL |
| `cursor.ts` | 247 | 🟡 PARTIAL |
| `gemini.ts` | 162 | 🟡 PARTIAL |
| `hermes.ts` | 444 | 🟡 PARTIAL |
| `kiro.ts` | 165 | 🟡 PARTIAL |
| `opencode.ts` | 347 | 🟡 PARTIAL |
| `registry.ts` | 97 | ✅ COVERED |
| `shared.ts` | 460 | ❌ MISSED |
| `toml.ts` | 522 | ❌ MISSED |
| `types.ts` | 120 | 🟡 PARTIAL |

### `src/mcp/` — 29 file, 17,579 LOC

| File | LOC | Status |
|---|---:|---|
| `answer-freshness.ts` | 66 | 🟡 PARTIAL |
| `daemon-manager.ts` | 135 | ❌ MISSED |
| `daemon-paths.ts` | 206 | 🟡 PARTIAL |
| `daemon-registry.ts` | 548 | 🟡 PARTIAL |
| `daemon.ts` | 1,052 | ✅ COVERED |
| `dynamic-boundaries.ts` | 401 | ❌ MISSED |
| `early-ppid.ts` | 25 | ✅ COVERED |
| `engine.ts` | 494 | ✅ COVERED |
| `explore-dedup.ts` | 252 | ✅ COVERED |
| `explore-diagnostics.ts` | 812 | ✅ COVERED |
| `explore-session-state.ts` | 368 | ✅ COVERED |
| `index-freshness-worker.ts` | 29 | ❌ MISSED |
| `index-freshness.ts` | 88 | 🟡 PARTIAL |
| `index.ts` | 815 | ✅ COVERED |
| `liveness-watchdog.ts` | 372 | ✅ COVERED |
| `ppid-watchdog.ts` | 95 | ✅ COVERED |
| `process-identity.ts` | 146 | ❌ MISSED |
| `project-lifecycle.ts` | 209 | ✅ COVERED |
| `proxy.ts` | 771 | ✅ COVERED |
| `query-pool.ts` | 383 | ✅ COVERED |
| `query-worker.ts` | 103 | ✅ COVERED |
| `server-instructions.ts` | 111 | ✅ COVERED |
| `session.ts` | 374 | ✅ COVERED |
| `startup-handshake.ts` | 80 | ❌ MISSED |
| `stdin-teardown.ts` | 46 | ❌ MISSED |
| `tools.ts` | 8,833 | ✅ COVERED |
| `transport.ts` | 436 | ✅ COVERED |
| `version.ts` | 61 | ❌ MISSED |
| `writer-lock.ts` | 268 | ✅ COVERED |

### `src/resolution/` — 54 file, 63,536 LOC

| File | LOC | Status |
|---|---:|---|
| `alias-binding.ts` | 162 | ❌ MISSED |
| `ambient-modules.ts` | 875 | ❌ MISSED |
| `angular-template-synthesizer.ts` | 832 | ✅ COVERED |
| `c-feature-variants.ts` | 310 | ❌ MISSED |
| `c-fnptr-synthesizer.ts` | 1,452 | 🟡 PARTIAL |
| `callback-synthesizer.ts` | 5,504 | 🟡 PARTIAL |
| `cooperative-yield.ts` | 53 | ❌ MISSED |
| `cpp-constructor.ts` | 141 | ❌ MISSED |
| `cpp-includers.ts` | 164 | ❌ MISSED |
| `cpp-macro-visibility.ts` | 379 | ❌ MISSED |
| `cpp-namespaces.ts` | 127 | ❌ MISSED |
| `cpp-raw-strings.ts` | 139 | ❌ MISSED |
| `cpp-supertypes.ts` | 386 | ❌ MISSED |
| `cpp-type-aliases.ts` | 819 | ❌ MISSED |
| `dart-libraries.ts` | 811 | ❌ MISSED |
| `dart-local-scope.ts` | 676 | ❌ MISSED |
| `expo-router-synthesizer.ts` | 201 | ❌ MISSED |
| `go-func-field-synthesizer.ts` | 821 | ❌ MISSED |
| `go-module.ts` | 81 | ❌ MISSED |
| `go-stdlib-methods.ts` | 254 | ❌ MISSED |
| `goframe-synthesizer.ts` | 148 | ❌ MISSED |
| `import-resolver.ts` | 4,577 | ✅ COVERED |
| `index.ts` | 4,471 | ✅ COVERED |
| `js-builtins.ts` | 61 | ❌ MISSED |
| `js-class-expressions.ts` | 66 | ❌ MISSED |
| `js-super-calls.ts` | 139 | ❌ MISSED |
| `jsx-code.ts` | 519 | ❌ MISSED |
| `lru-cache.ts` | 62 | ✅ COVERED |
| `memory-budget.ts` | 123 | ❌ MISSED |
| `module-importers.ts` | 789 | ✅ COVERED |
| `name-matcher.ts` | 28,056 | 🟡 PARTIAL |
| `next-router-synthesizer.ts` | 104 | ❌ MISSED |
| `override-parameters.ts` | 410 | ❌ MISSED |
| `pascal-scope.ts` | 1,108 | ❌ MISSED |
| `path-aliases.ts` | 397 | ❌ MISSED |
| `react-router-synthesizer.ts` | 196 | ❌ MISSED |
| `resolver-pool.ts` | 374 | ✅ COVERED |
| `resolver-worker.ts` | 143 | ✅ COVERED |
| `resurrect-ref.ts` | 38 | ✅ COVERED |
| `ruby-constant-paths.ts` | 120 | ❌ MISSED |
| `rust-scopes.ts` | 795 | ❌ MISSED |
| `shopify-themes.ts` | 41 | ❌ MISSED |
| `strip-comments.ts` | 587 | ❌ MISSED |
| `sveltekit-synthesizer.ts` | 163 | ❌ MISSED |
| `swift-objc-bridge.ts` | 276 | ❌ MISSED |
| `swift-type-visibility.ts` | 461 | ❌ MISSED |
| `synth-utils.ts` | 67 | ❌ MISSED |
| `tanstack-router-synthesizer.ts` | 108 | ❌ MISSED |
| `tier-synthesizer.ts` | 1,288 | 🟡 PARTIAL |
| `type-parameters.ts` | 346 | ❌ MISSED |
| `types.ts` | 565 | 🟡 PARTIAL |
| `vbnet-receivers.ts` | 1,906 | ❌ MISSED |
| `vue-router-synthesizer.ts` | 109 | ❌ MISSED |
| `workspace-packages.ts` | 736 | 🟡 PARTIAL |

### `src/resolution/frameworks/` — 36 file, 16,367 LOC

| File | LOC | Status |
|---|---:|---|
| `angular-router.ts` | 1,117 | 🟡 PARTIAL |
| `astro.ts` | 220 | 🟡 PARTIAL |
| `cargo-workspace.ts` | 244 | 🟡 PARTIAL |
| `cics.ts` | 91 | 🟡 PARTIAL |
| `csharp.ts` | 425 | 🟡 PARTIAL |
| `drupal.ts` | 414 | 🟡 PARTIAL |
| `expo-modules.ts` | 304 | 🟡 PARTIAL |
| `expo-router.ts` | 885 | 🟡 PARTIAL |
| `express.ts` | 751 | 🟡 PARTIAL |
| `fabric.ts` | 413 | 🟡 PARTIAL |
| `go.ts` | 201 | 🟡 PARTIAL |
| `goframe.ts` | 118 | 🟡 PARTIAL |
| `index.ts` | 205 | ✅ COVERED |
| `java.ts` | 566 | 🟡 PARTIAL |
| `laravel.ts` | 626 | 🟡 PARTIAL |
| `name-heuristic.ts` | 73 | 🟡 PARTIAL |
| `nestjs.ts` | 993 | 🟡 PARTIAL |
| `nextjs.ts` | 363 | 🟡 PARTIAL |
| `object-literal.ts` | 123 | 🟡 PARTIAL |
| `package-deps.ts` | 115 | 🟡 PARTIAL |
| `page-component.ts` | 44 | 🟡 PARTIAL |
| `play.ts` | 145 | 🟡 PARTIAL |
| `python.ts` | 652 | 🟡 PARTIAL |
| `react-native.ts` | 640 | 🟡 PARTIAL |
| `react-router.ts` | 235 | 🟡 PARTIAL |
| `react.ts` | 2,512 | 🟡 PARTIAL |
| `ruby.ts` | 500 | 🟡 PARTIAL |
| `rust.ts` | 364 | 🟡 PARTIAL |
| `svelte.ts` | 296 | 🟡 PARTIAL |
| `sveltekit-router.ts` | 181 | 🟡 PARTIAL |
| `swift-objc.ts` | 299 | 🟡 PARTIAL |
| `swift.ts` | 565 | 🟡 PARTIAL |
| `tanstack-router.ts` | 476 | 🟡 PARTIAL |
| `terraform.ts` | 259 | 🟡 PARTIAL |
| `vue-router.ts` | 556 | 🟡 PARTIAL |
| `vue.ts` | 396 | 🟡 PARTIAL |

### `src/search/` — 4 file, 1,448 LOC

| File | LOC | Status |
|---|---:|---|
| `identifier-segments.ts` | 187 | ✅ COVERED |
| `query-parser.ts` | 184 | ✅ COVERED |
| `query-paths.ts` | 540 | ✅ COVERED |
| `query-utils.ts` | 537 | ✅ COVERED |

### `src/sync/` — 5 file, 1,864 LOC

| File | LOC | Status |
|---|---:|---|
| `git-hooks.ts` | 333 | ✅ COVERED |
| `index.ts` | 33 | ✅ COVERED |
| `watch-policy.ts` | 122 | ✅ COVERED |
| `watcher.ts` | 1,158 | ✅ COVERED |
| `worktree.ts` | 218 | ❌ MISSED |

### `src/telemetry/` — 1 file, 628 LOC

| File | LOC | Status |
|---|---:|---|
| `index.ts` | 628 | ✅ COVERED |

### `src/ui/` — 5 file, 469 LOC

| File | LOC | Status |
|---|---:|---|
| `color.ts` | 38 | ✅ COVERED |
| `glyphs.ts` | 138 | ✅ COVERED |
| `shimmer-progress.ts` | 151 | ✅ COVERED |
| `shimmer-worker.ts` | 134 | ✅ COVERED |
| `types.ts` | 8 | ✅ COVERED |

### `src/ui-server/` — 6 file, 1,184 LOC

| File | LOC | Status |
|---|---:|---|
| `assets.ts` | 76 | ❌ MISSED |
| `constants.ts` | 36 | ✅ COVERED |
| `index.ts` | 535 | 🟡 PARTIAL |
| `open-browser.ts` | 82 | ❌ MISSED |
| `security.ts` | 317 | 🟡 PARTIAL |
| `static.ts` | 138 | ❌ MISSED |

### `src/ui-server/api/` — 26 file, 11,180 LOC

| File | LOC | Status |
|---|---:|---|
| `deadcode.ts` | 222 | 🟡 PARTIAL |
| `effects.ts` | 562 | 🟡 PARTIAL |
| `entrypoints.ts` | 424 | 🟡 PARTIAL |
| `events.ts` | 480 | 🟡 PARTIAL |
| `file.ts` | 302 | 🟡 PARTIAL |
| `filecode.ts` | 297 | 🟡 PARTIAL |
| `flow.ts` | 899 | 🟡 PARTIAL |
| `hierarchy.ts` | 145 | 🟡 PARTIAL |
| `index.ts` | 421 | 🟡 PARTIAL |
| `map.ts` | 930 | 🟡 PARTIAL |
| `node.ts` | 508 | 🟡 PARTIAL |
| `nodes.ts` | 54 | 🟡 PARTIAL |
| `program.ts` | 430 | 🟡 PARTIAL |
| `respond.ts` | 207 | 🟡 PARTIAL |
| `route-roots.ts` | 117 | 🟡 PARTIAL |
| `routes.ts` | 211 | 🟡 PARTIAL |
| `screens.ts` | 673 | 🟡 PARTIAL |
| `search.ts` | 237 | 🟡 PARTIAL |
| `session.ts` | 190 | 🟡 PARTIAL |
| `source.ts` | 474 | 🟡 PARTIAL |
| `stats.ts` | 149 | 🟡 PARTIAL |
| `steps.ts` | 1,754 | 🟡 PARTIAL |
| `trail-store.ts` | 362 | 🟡 PARTIAL |
| `trails.ts` | 491 | 🟡 PARTIAL |
| `when.ts` | 290 | 🟡 PARTIAL |
| `wire.ts` | 351 | 🟡 PARTIAL |

### `src/ui-server/highlight/` — 4 file, 546 LOC

| File | LOC | Status |
|---|---:|---|
| `bounded-tokenize.ts` | 112 | ❌ MISSED |
| `index.ts` | 362 | ❌ MISSED |
| `languages.ts` | 47 | ❌ MISSED |
| `tokenize-worker.ts` | 25 | ❌ MISSED |

### `src/upgrade/` — 3 file, 1,515 LOC

| File | LOC | Status |
|---|---:|---|
| `index.ts` | 960 | 🟡 PARTIAL |
| `remove-binary.ts` | 305 | ❌ MISSED |
| `update-check.ts` | 250 | 🟡 PARTIAL |

---

## 4. Gap-fill — inti setiap modul PARTIAL/MISSED

Semua ringkasan di bawah dibaca langsung dari kode @ c306967. Setelah bagian ini,
setiap modul punya: tanggung jawab, pola, dan hal penting untuk replikasi.

### 4.1 Synthesis passes (`src/resolution/callback-synthesizer.ts`, 5.504 LOC) — sebelumnya PARTIAL

Menutup lubang **dynamic dispatch** yang tak terlihat static analysis. Dua bentuk kanal
didasarkan di header file: (1) *field-backed observer* (registrar `onUpdate(cb)` menampung
callback, dispatcher `for (cb of callbacks) cb()`), (2) *string-keyed EventEmitter*
(`.on('mount', fn)` ↔ `.emit('mount')`). Prinsip: **high-precision/low-recall** — hanya
callback bernama; kanal field dipasangkan per file+field; event dengan fan-out >
`EVENT_FANOUT_CAP = 6` diskip (terlalu generik tanpa info tipe); kanal callback dibatasi
`MAX_CALLBACKS_PER_CHANNEL = 40`. Semua edge `provenance:'heuristic'`.

`SYNTH_PASSES` (45 pass, **urutan = merge order** — dedup first-seen mengikuti array):
`fieldEdges`, `closureCollEdges`, `tierEdges` (cross-tier, lihat 4.2), `testRequestEdges`
(test Spring/Laravel → route yang dijangkaunya), `emitterEdges`, `renderEdges` (React
re-render), `jsxEdges` (JSX child), `vueEdges`, `svelteKitEdges` (load), `pascalEdges`
(form), `flutterEdges` (build), `arkuiStateEdges`/`arkuiEmitter`/`arkuiRoutes`,
`cppEdges` (override), `ifaceEdges` (interface→implementasi di 9+ bahasa),
`kotlinExpectActual`, `goGrpcEdges`, `rnEventEdgesList` (RN native→JS), `fabricNativeEdges`,
`expoXPlatEdges` (butuh swift DAN kotlin), `rnXPlatEdges`, `mybatisEdges` (java/kotlin+xml),
`ginEdges` (middleware chain), `thunkEdges` (Redux), `registryEdges` (object registry),
`rtkEdges` (RTK Query), `piniaEdges`, `vuexEdges`, `celeryEdges`, `springEdges`,
`mediatrEdges`, `sidekiqEdges`, `erlangBehaviourEdges`, `laravelEdges`, `cFnPtrEdges`
(tabel function-pointer C/C++), `goframeEdges`, `goFuncFieldEdges`, `expoRouterReturnEdges`,
`nextLinkEdges`, `reactRouterLinkEdges`, `tanstackLinkEdges`, `vueRouterLinkEdges`,
`angularTemplateEdges`, `svelteKitPageEdges`, `svelteKitLinkEdges`, `nixOptionEdges`.

Mekanik penting untuk replikasi:
- **Gate per pass**: `gate(has)` memeriksa bahasa yang ada di proyek; pass yang provably-empty
  diskip (mis. `expoXPlatEdges` tanpa swift+kotlin). `hasSynthesisPattern(filePath, content)`
  = gate konservatif level file (regex cepat per pola dispatch) — menentukan file mana yang
  verdict-nya disimpan ke tabel `synthesis_inputs`.
- **Fixed steps** di luar registry: `goMethodContains`, `goImplements`, dedupe-merge,
  `insertMergedEdges` (`FIXED_SYNTH_STEPS = 4`; dua pre-pass Go menulis edge `contains`/
  `implements` implisit ke DB *sebelum* pass lain karena `ifaceEdges` membacanya).
- **Cost hints**: `SYNTH_PASS_COST_HINT` (cFnPtr=100, registry=60, tier=55, …) hanya untuk
  mengurutkan dispatch ke pool (terberat dulu) — salah hint hanya rugi waktu, tidak rugi edge.
- Pass individual besar hidup di file sendiri (semua sebelumnya MISSED):
  `c-fnptr-synthesizer.ts` (dispatch via tabel fnptr C/C++, #932), `goframe-synthesizer.ts`
  (route→controller GoFrame, #747), `go-func-field-synthesizer.ts` (`d.refreshf(ctx)` →
  fungsi yang di-assign ke field), `expo-router-synthesizer.ts` (`router.push(await helper())`
  — return literal helper = layar tujuan), `next-/react-/tanstack-/vue-router-synthesizer.ts`
  (navigasi yang ditulis sebagai markup `<Link href>`/`<a href>` — bukan call, jadi extractor
  tidak melihatnya), `sveltekit-synthesizer.ts` (`goto()` + page component), `angular-
  template-synthesizer.ts` (komponen yang dirender template + `routerLink`).
- Helper bersama: `synth-utils.ts` (`enclosingFn`, `makeLineAt` — "fungsi yang memuat baris
  ini"), `strip-comments.ts` (strip komentar/string **dengan spasi, offset-preserving** agar
  `match.index` regex tetap akurat), `cooperative-yield.ts` (yield berkala agar event loop/
  watchdog tidak macet di span sinkron panjang).

### 4.2 `tier-synthesizer.ts` (1.288 LOC) — cross-tier channels — sebelumnya PARTIAL

Tiga kanal dalam satu scan, semuanya dipasangkan via **string di kedua sisi wire**:
1. `http-client`: literal path di `fetch`/`axios`/`ky`/`got`/`$fetch`/`useFetch`/`useSWR`
   (atau instance `axios.create()`) → satu node route `METHOD path`. Template hole cocok
   dengan `:param`; hole di depan (`${API_URL}/users`) dicocokkan dari ekor path. Edge:
   enclosing fn → route, `tier: 'client→server'`.
2. `queue-job`: `queue.add('job')` dengan queue bernama (`new Queue('email')`,
   `@InjectQueue('email')`) → `@Process('job')` pada `@Processor('email')`, WorkerHost,
   `new Worker('email', h)`, Bull `queue.process`.
3. `event-bus` + socket dua arah: `eventEmitter.emit('x')` → `@OnEvent('x')` (glob
   dihormati); client `socket.emit` → server `@SubscribeMessage`/`socket.on`
   (client→server), server `server.emit` → client `socket.on` (server→client).

Semua edge `kind:'calls'`, `provenance:'heuristic'`, metadata `synthesizedBy`, `channel`
(`http|queue|event|socket`), `tier`, `event/queue/method/href`, `registeredAt` (situs
wiring untuk audit). Test suite & file generated tidak pernah jadi *source* pass
(kecuali `testRequestEdges`, yang edge-nya dikecualikan dari fan-in).

### 4.3 Helper resolusi per-bahasa (`src/resolution/`, 36 file) — sebelumnya MISSED

Pola umum: **name-matcher.ts (28.056 LOC) adalah mesin pencocokan nama** — strategi
per ref: matchByFilePath, matchFunctionRef, matchMethodCall (3 strategi: class-name /
receiver-type / fuzzy), matchDottedCallChain, matchScopedCallChain, dsb. Gate lintas
bahasa: `LANGUAGE_FAMILY`/`sameLanguageFamily`, `crossesCodeBoundary` (JS↔native),
`gateLanguageMatch`. **AMBIGUOUS_NAME_CEILING = 500** (env `CODEGRAPH_AMBIGUOUS_NAME_CEILING`):
nama yang didefinisikan >500× ("ubiquitous", mis. widget SDK vendored) ditolak oleh
strategi fuzzy — mencegah O(K²) yang pernah mem-pin 1 core 15–28 mnt (#999). Memo per-pass
via `WeakMap<ResolutionContext, …>`.

| File | Inti |
|---|---|
| `alias-binding.ts` | Nama yang terikat hanya ke simbol lain (`export const alias = realImpl`) — pola p1/p5/p6 |
| `ambient-modules.ts` | `declare module 'x' {…}` di .d.ts script = deklarasi module; scan global scope |
| `c-feature-variants.ts` | Fungsi C yang hanya ada di build-flag tertentu (off-by-default) |
| `cpp-constructor.ts` | `T obj(args);` tak punya call node → ref `ns::T::T/<arity>` (#1839) |
| `cpp-includers.ts` | Siapa meng-`#include` file ini, transitif sampai translation unit |
| `cpp-macro-visibility.ts` | Apakah nama call = function-like macro yang visible di situs call |
| `cpp-namespaces.ts` | Alias namespace (`namespace py = pybind11;`) & macro pembuka namespace (`FMT_BEGIN_NAMESPACE`) |
| `cpp-raw-strings.ts` | Blank raw string `R"cc(…)cc"` (protobuf) sebelum scan deklarasi |
| `cpp-supertypes.ts` | Base class C++ `class X final : public Y` |
| `cpp-type-aliases.ts` | `typedef`/`using` dalam tipe tertulis |
| `dart-libraries.ts` | Visibilitas `library`/`part of` Dart; privat `_name` per library |
| `dart-local-scope.ts` | Nama yang di-bind fungsi/closure/blok Dart di sekitar call |
| `go-module.ts` | Baca directive `module` di go.mod — tanpa itu setiap import in-module tampak eksternal |
| `go-stdlib-methods.ts` | Tabel method tipe stdlib yang di-embed (digenerate `scripts/gen-go-stdlib-methods.mjs` dari GOROOT) |
| `js-builtins.ts` | Tabel built-in JS/TS (`JS_ARRAY_METHODS`, `TS_PRIMITIVE_TYPES`, …) |
| `js-class-expressions.ts` | `register(class Gadget {…})` — nama class expression hanya terikat di dalamnya (#2499) |
| `js-super-calls.ts` | `super.run(…)` → method parent (atau ancestor terdekat yang punya; static→static) (#2497) |
| `jsx-code.ts` | Membaca JSX sebagai kode (untuk menemukan `<Link href>` dsb.) |
| `lru-cache.ts` | LRU Map insertion-ordered; batasi cache per-resolver (dulu OOM di repo 20k+ file) |
| `memory-budget.ts` | Sizing pool sadar cgroup (Linux) & reclaimable (macOS) — `os.freemem()` buta container |
| `module-importers.ts` | Ref lewat barrel/`__init__.py` yang muncul/hilang → reopen refs |
| `override-parameters.ts` | Overload mana yang di-override: Java/Kotlin/C#/Scala mengulang parameter list (#2663) |
| `pascal-scope.ts` | Call Pascal tanpa kurung (`Before;`, `Result := F.Value + 1`) (#2514) |
| `path-aliases.ts` | `compilerOptions.paths` tsconfig/jsconfig → bentuk yang dipakai import-resolver (`@/components/Foo`) |
| `resurrect-ref.ts` | Edge yang targetnya dihapus → dibangkitkan kembali jadi unresolved ref |
| `ruby-constant-paths.ts` | `Billing::ChargeCard` / `::Foo` — lookup konstanta Ruby dari scope penulisan (#2503) |
| `rust-scopes.ts` | Binding lokal Rust dari teks (param, `let`, `if let`, match arm) untuk mengetik receiver method call |
| `shopify-themes.ts` | `{% render 'price' %}` → `snippets/price.liquid` milik tema yang sama |
| `swift-objc-bridge.ts` | Bridging Swift↔ObjC (`@objc`, generated header) |
| `swift-type-visibility.ts` | Di mana referensi tipe Swift boleh mendarat (visibility, extension conformance) |
| `type-parameters.ts` | Type parameter enclosing (`def zipWith[A,B,C]`) menang atas simbol proyek bernama sama |
| `vbnet-receivers.ts` | Receiver VB.NET, proyek, call tanpa receiver |
| `workspace-packages.ts` | Resolusi paket workspace JS/TS monorepo (fingerprint + dir) |
| `types.ts` | Kontrak `FrameworkResolver`, `ResolutionContext`, `UnresolvedRef/ResolvedRef` |

### 4.3b Framework resolvers (`src/resolution/frameworks/`, 33 file) — registry lengkap

Pola plugin tercakup di ARCH §5.2; yang hilang adalah **isi registry**. `FRAMEWORK_RESOLVERS`
berisi 31 resolver (urutan stabil): **PHP**: laravel, drupal (routing .yml). **JS/TS**:
express, nestjs, react (+ reactRouter: `<Route>` milik react; `history.push`/`navigate` →
`navigates`), tanstackRouter (`createFileRoute`/`createRoute` → route nodes), nextjs
(`app/**/page.tsx`, `pages/**`, `route.ts` → endpoints), svelte, svelteKitRouter
(`goto`/`redirect` → navigates), vue, nuxt (`pages/**`, `server/api/**`, `middleware/`),
vueRouter (`createRouter({routes})`), angularRouter, astro. **Python**: django, flask,
fastapi. **Ruby**: rails. **Java**: spring, play. **Go**: go, goframe. **Rust**: rust.
**C#**: aspnet. **Swift**: swiftUI, uikit, vapor. **Bridging**: swiftObjcBridge (iOS
campuran), reactNativeBridge (legacy + TurboModules), expoModules (Swift/Kotlin DSL),
expoModulesJs (`requireNativeModule('N').fn()`), expoRouter (`app/` → route nodes),
fabric (RN Fabric/Codegen: TS spec → component nodes), cics (TRANSID hop COBOL
pseudo-conversational), terraform (disambiguasi var/local/module/resource ke modul
satu direktori). Helper bersama: `package-deps.ts` (deteksi dari dependensi),
`name-heuristic.ts`, `object-literal.ts`, `page-component.ts`, `cargo-workspace.ts`.

### 4.4 Installer multi-agen (`src/installer/`) — sebelumnya PARTIAL/MISSED

- `index.ts` (745 LOC): orkestrator `@clack/prompts`. Entry: interaktif (`codegraph install`
  tanpa arg) dan `runInstallerWithOptions` (non-interaktif `--target/--location/--yes`;
  `--yes` = location=global, autoAllow=true, target=auto — untuk CI). Import submodule
  ringan langsung (bukan barrel `../sync`) supaya installer tetap bisa di-import walau
  modul native gagal load. ESM-only `@clack/prompts` dimuat via `new Function('return
  import(...)')` karena tsc CJS mengubah `import()` jadi `require()`.
- `targets/types.ts`: interface `AgentTarget` (`detect(loc)`, write config MCP +
  instructions + permissions). Menambah agen = 1 file + 1 entri registry.
- `targets/registry.ts`: `ALL_TARGETS` (11, frozen, urutan = urutan prompt):
  claude, cursor, codex, opencode, hermes, gemini, antigravity, kiro, copilot-vscode,
  copilot-cli, copilot-jetbrains. `resolveTargetFlag`: `auto` (semua yang terdeteksi,
  fallback claude), `all`, `none`, atau CSV (id tak dikenal = throw).
- `targets/shared.ts` (460 LOC): helper komposisi untuk target (bukan base class —
  target terlalu berbeda: JSON vs TOML vs Markdown, marker idempotensi beda).
- `targets/toml.ts` (522 LOC): mini-TOML — hanya inject/replace/remove satu blok
  `[mcp_servers.codegraph]` di `~/.codex/config.toml`; sengaja BUKAN parser umum
  (hemat dependensi ~50KB untuk ~6 baris output).
- `config-writer.ts`: **shim backwards-compat** — fungsi writer Claude-only lama,
  didelegasikan ke target claude; test & downstream lama tetap jalan.
- `instructions-template.ts`: blok instruksi marker-fenced yang ditulis ke
  CLAUDE.md/AGENTS.md/GEMINI.md. Sejak #529 BUKAN playbook penuh — itu duplikat
  instruksi `initialize` MCP; sekarang pointer ke `mcp/server-instructions.ts`.
- `beta-signup.ts`: opt-in waitlist CodeGraph Pro — harus jawab ya DAN ketik email;
  tidak pernah muncul di `--yes`/non-interaktif; tidak ada yang dikirim tanpa email.
- `clack.d.ts`: deklarasi tipe minimal untuk `@clack/prompts`.

### 4.5 UI server (`src/ui-server/`, 34 file) — sebelumnya PARTIAL/MISSED

- `index.ts` (535 LOC): `startUiServer()` — `node:http` murni, loopback. Routing:
  `/api*` → `createGraphApi`, sisanya static + SPA fallback `index.html`.
  `listenWithFallback` untuk port. Ekspor barrel semua sub-modul.
- `security.ts` (317 LOC): **threat model eksplisit = DNS rebinding**. Aturan:
  (1) `Host` wajib loopback (`localhost|127.0.0.1|[::1]`) + port milik sendiri, else 403;
  (2) `Origin` bila ada wajib loopback; (3) **tidak pernah ada header CORS**;
  (4) GET/HEAD di mana saja; POST/DELETE hanya di `/api/` + wajib header khusus
  (`WRITE_HEADER`, tak bisa dipalsukan form); (5) semua path lewat
  `validatePathWithinRoot` (chokepoint yang sama dengan read sink MCP; menangkap `../`
  dan symlink in-tree keluar root, #527).
- `assets.ts`: menemukan viewer build di `dist/viewer/` relatif `__dirname` (bukan cwd)
  — dikirim di dalam paket seperti `schema.sql`. `dist/viewer` BUKAN `dist/ui`
  (`src/ui/` = UI terminal, dikompilasi tsc ke `dist/ui/`).
- `static.ts`: MIME table + stream + SPA fallback; ekstensi tak dikenal →
  `application/octet-stream` + `nosniff` (browser mengunduh, bukan mengeksekusi).
- `open-browser.ts`: `open`/`xdg-open`/`start` tanpa dependensi; hormat `BROWSER_ENV`.
- `highlight/` (CG-57): pewarnaan sintaks **dari parse tree-sitter engine sendiri** —
  Shiki + 56 grammar TextMate dibuang. Tiga properti: (1) tidak pernah menggagalkan
  request (grammar gagal → `engine:'plain'`, source tetap keluar); (2) token kode dipecah
  ke identifier runs agar viewer bisa "mengklaim token" untuk link call-site;
  (3) output = nama kelas, bukan warna (CSS custom properties; satu stream untuk light/dark).
  Terukur 3.000 baris cold: TS 700ms (Shiki) → 24–41ms. `bounded-tokenize.ts` (budget),
  `languages.ts` (map bahasa→grammar), `tokenize-worker.ts` (offload thread).
- `api/index.ts`: 13 endpoint + SSE. Prinsip: **satu round-trip per layar** (seperti
  `codegraph_explore`). Satu-satunya write: `/api/trails` → `.codegraph/ui/trails/`,
  ditolak di `--read-only`. Hanya `source.ts` dan `trail-store.ts` yang menyentuh filesystem.
- Per endpoint: `stats.ts` (kepercayaan index: state indexing/partial, drift), `search.ts`
  (3 lookup: substring, exact, FTS), `node.ts` (Symbol view 3 pane: callers|body+call-site
  ports|callees + blast radius), `nodes.ts` (nama untuk id yang sudah dimiliki — trail
  di URL), `source.ts` (source verbatim + verdict drift, atau penolakan jujur), `file.ts`
  (outline + import rails, 4 query batched), `filecode.ts` (whole-file: ports, arcs, callee
  rail), `routes.ts` (URL→handler; manifest sengaja flat tanpa node id), `entrypoints.ts`
  (routes, roots, tests, hubs), `map.ts` (modul, link, cycles), `deadcode.ts` (derivasi
  `graph/dead-code.ts` — dibagi agar 2 surface tak pernah beda jawaban), `flow.ts` (call
  path antar dua simbol sebagai kartu), `screens.ts` (layar + transisi berlabel kondisi),
  `steps.ts` (1.754 LOC — jalan maju dari anchor: step = screen/trigger/bridge/native
  event/store/effect; sisanya `via` di label link; `when` = kondisi branch digabung; finite
  karena ANCHORED+CAPPED; setiap cap yang menembak dilaporkan), `program.ts` (membaca body
  anchor dalam urutan kode — untuk handler, bukan screen), `effects.ts` (tabel kurasi call
  yang meninggalkan proses: network/storage/device/telemetry — dicocokkan pada call
  *sebagaimana tertulis*), `when.ts` (anotasi kondisi branch per edge dalam 1 pass per file),
  `route-roots.ts` (simbol yang berjalan saat request tiba di route — tiap framework mengikat
  route→handler dengan edge berbeda), `hierarchy.ts` (ancestors/descendants + fan dispatch
  interface), `trails.ts` + `trail-store.ts` (satu-satunya write: simpan/hapus trail JSON),
  `events.ts` (SSE `EventHub` — drift & refresh), `session.ts` (`GraphSession` — satu handle
  terbuka ke index), `respond.ts` (`ok/fail/badRequest/notFound` — plain data, header di satu
  tempat), `wire.ts` (tipe wire + aturan: satu round-trip per layar).

### 4.6 Viewer frontend (`ui/`, Svelte 5, 25.321 LOC) — sebelumnya PARTIAL

- `main.ts`: mount `App.svelte`; **font di-vendor** (`@fontsource*`) — viewer loopback
  harus jalan offline dan tak boleh "membocorkan" proyek ke CDN.
- `lib/adapter.ts` + `lib/api.ts`: **GraphAdapter interface** — viewer standalone memakai
  `createHttpAdapter`; host yang sudah memegang index (aplikasi Pro) memasang adapter
  sendiri. Fungsi api = 1 call per endpoint; tipe wire dari `./wire`.
- `lib/*-model.ts`: satu model per layar (`flow-model`, `map-model`, `screens-model`,
  `steps-model`, `symbol-model`, `file-model`, `filecode-model`, `program-model`,
  `deadcode-model`, `entry-model`, `hierarchy-model`, `search-model`, `trails-model`).
- `lib/router.svelte.ts`, `project.svelte.ts`, `live.svelte.ts` (SSE), `palette.svelte.ts`,
  `toast.svelte.ts`, `focus.svelte.ts`, `trail.svelte.ts` + `trail-codec.ts` (trail ↔ URL),
  `walk.ts`, `navigation.ts`, `conditions.ts` (label `when`), `highlight.ts`,
  `export-image.ts`/`export-svg.ts`, `kinds.ts` (glyph per NodeKind), `theme.css`.
- Views: Home, Entry, File, FileCode (22K), Flow, Map, Screens (28K), Steps (48K — terbesar),
  Symbol (24K), DeadCode, NotFound. Komponen: SearchPalette, SavedTrails, TrailBar,
  DriftBanner, ExportButtons, KindGlyph, TopBar, Toast. `CodegraphUi.svelte` = komponen
  embeddable (paket `@colbymchenry/codegraph-ui`, versi disinkronkan engine oleh
  `scripts/sync-ui-version.mjs`).

### 4.7 MCP — modul kecil yang terlewat (`src/mcp/`) 

- `daemon-paths.ts` (206 LOC): dua path IPC per proyek — `daemon.sock` (UDS/named pipe) dan
  `daemon.pid` (lockfile `O_EXCL`); kandidat socket + decode lock info + probe identitas.
- `daemon-registry.ts` (548 LOC): registry **discovery** global di `~/.codegraph/daemons/`
  (untuk `codegraph list`/`stop --all`). Bukan source of truth — pid hidup adalah kebenaran;
  record yatim (SIGKILL) dipruning via `isProcessAlive`. Cross-platform: hanya file +
  `process.kill`.
- `daemon-manager.ts` (135 LOC): logika interaktif `codegraph daemon` — dipisah dari CLI
  agar bisa di-test dengan `select` palsu (tanpa TTY/clack).
- `process-identity.ts` (146 LOC): menilai lockfile dari command line proses (#2770) —
  pid bisa didaur ulang OS; daemon yang tak menjawab hello tak bisa membuktikan dirinya (#1553).
- `startup-handshake.ts` (80 LOC): backstop "never-initialized" (#1185) — server yang tak
  menerima byte sama sekali selama ber menit = sisa launch yang ditinggalkan → mati sendiri.
- `stdin-teardown.ts` (46 LOC): stdin `'error'` juga shutdown signal (#799) — VS Code memakai
  socket-backed stdin yang error tanpa `end`/`close`.
- `version.ts` (61 LOC): versi paket = datum rendezvous daemon↔proxy; proxy menolak IPC
  lintas versi (fallback direct) atau mengganti daemon versi lebih tua (`isOlderRelease`).
- `dynamic-boundaries.ts` (401 LOC): deteksi situs dynamic-dispatch untuk explore (#687) —
  bila flow tak terhubung statis, explore **mengumumkan batasnya dengan jujur** (situs, bentuk
  dispatch, key bila literal) daripada menebak edge ("silent beats wrong"). Regex deterministik
  di atas body; lapisan graph-aware-nya di `graph/dynamic-boundary-report.ts`.
- `answer-freshness.ts` (66 LOC): stempel versi index yang dipakai membangun jawaban —
  konsisten walau query lompat ke query-worker.
- `index-freshness.ts` (88) + `index-freshness-worker.ts` (29): hitung perubahan CLI-parity
  di worker terpisah agar event loop transport MCP tak tersumbat scan filesystem besar (#1959).
- `explore-session-state.ts` (368): state sesi untuk dedup explore lintas call (CG-17).

### 4.8 DB — modul kecil yang terlewat (`src/db/`)

- `node-sqlite.ts` (36): satu-satunya tempat `node:sqlite` dimuat — runtime tanpa itu gagal
  dengan satu pesan yang tepat (perlu Node 22.5+ / bundled runtime).
- `open-error.ts` (93): membedakan kegagalan open SQLite (file locked/unreadable/jaringan)
  dari "node:sqlite tidak ada" — sebelumnya semua kegagalan menyesatkan user ke versi Node.
- `synthesis-stage.ts` (92): `SynthesisStage` — **overlay edge privat** untuk pass synthesis:
  pass melihat base edges + edge prasyarat Go yang baru, tanpa menulis ke DB lebih dulu.
- `wsl-shared-index.ts` (98): Windows + WSL berbagi satu index di drive Windows (#995) —
  locking SQLite & `-shm` tak bertahan di jembatan 9p/DrvFs, jadi WSL memakai `.codegraph-wsl`.

### 4.9 Graph — derivasi yang terlewat (`src/graph/`)

- `branch-guards.ts` (2.398 LOC): **kondisi branch di mana call site berjalan** — label
  `when` ("when dirty flag set"). Dari AST saat query: jalan dari node terdalam di posisi
  call ke enclosing function, mencatat `if/else/ternary/switch/&&/||/catch` + early-exit
  (`if (x) return`, Swift `guard`). **Tidak ada yang disimpan di index** — viewer & explore
  sudah membaca ulang source per request; file terparse ~1ms; LRU kecil untuk parse tree.
  Loop bukan kondisi dan tidak dilaporkan; kondisi yang tak terbaca → tidak ada label,
  bukan label salah.
- `dead-code.ts` (1.116 LOC): `unreferenced` = fakta (tak ada edge masuk selain `contains`);
  `dead` = inferensi subtraktif di atasnya — kandidat gugur bila: exported (termasuk isi
  `declare module`/`declare global` TS!), di file test/generated, abstract/interface member,
  decorated (`@app.route` = registrasi yang framework-nya di luar graph), override member
  ancestor. Output = daftar + "apa yang tak bisa dilihat daftar ini".
- `symbol-lookup.ts` (263): satu jalur "apa maksud user dengan nama ini" — menyatukan
  disambiguasi yang sebelumnya ad-hoc per verb CLI.
- `go-package.ts` (67): package Go sebuah file (biasanya nama direktori, tapi root package
  modul tidak) — untuk query `pkg.Type.method`.
- `dynamic-boundary-report.ts` (359): lapisan graph-aware di atas `mcp/dynamic-boundaries.ts`.

### 4.10 Extraction & root — sisa yang terlewat

- `extraction/wasm-runtime-flags.ts` (137): workaround **V8 turboshaft WASM Zone OOM**
  (#293/#298) — grammar tree-sitter besar meledakkan arena Zone V8 di Node ≥22 (fatal OOM
  walau RAM puluhan GB). Solusi: `--liftoff-only` (baseline compiler saja; parsing tetap
  benar). Flag harus di command line saat V8 init — runtime `setFlagsFromString`,
  `execArgv` worker, dan `NODE_OPTIONS` semuanya terbukti tidak bekerja. Delivery: launcher
  bundle menyertakan flag; path lain → CLI **re-exec dirinya sekali** dengan flag.
  `--disable-warning=ExperimentalWarning` ikut untuk membungkam warning `node:sqlite`
  per-thread — sengaja di luar gate re-exec.
- `extraction/function-ref.ts` (1.035): function-as-value capture (#756) — kandidat
  `fnRef` untuk registration-linking callback; flush di akhir file.
- `extraction/vue-options-api.ts` (204) / `vue-template-calls.ts` (561): Options API
  (`data/methods/computed`) → node; panggilan dari template Vue → `references`.
- `utils.ts` (786): `Mutex`, `FileLock`, `processInBatches`, `MemoryMonitor`,
  `validatePathWithinRoot`/`validateProjectPath` (chokepoint keamanan path),
  `escapeRegExp`, `lexicalPathWithinRoot`.
- `worker-teardown.ts` (100): mengakhiri worker thread tanpa meruntuhkan proses — di
  Windows, worker yang berakhir saat concurrent marker V8 aktif bisa crash access
  violation (0xC0000005); `--no-concurrent-marking` menambal tapi indexing 33% lebih
  lambat, jadi CodeGraph menghindari momen berbahayanya (`WORKER_START_SETTLE_MS`,
  `collectBeforeExit`).
- `web-tree-sitter.d.ts` (182): deklarasi tipe untuk `web-tree-sitter` (paket tak
  membawa tipe yang cukup).
- `sync/worktree.ts` (218): git worktree di dalam checkout utama (mis.
  `.claude/worktrees/<name>/`) — walk-up `findNearestCodeGraphRoot` akan keliru memakai
  index checkout UTAMA; modul ini membuat resolusi root sadar worktree.
- `upgrade/remove-binary.ts` (305): `codegraph uninstall` yang lengkap (#1071) —
  sebelumnya 3 path masing-masing menghapus SEBAGIAN (config agen / bundle / npm
  preuninstall); modul ini merencanakan penghapusan semua binary install di mesin.
- `upgrade/update-check.ts` (250): cek versi GitHub non-blocking untuk server long-lived
  (#1243); notice satu baris (stderr, instruksi initialize MCP, `codegraph_status`);
  never-stdout; mati via `CODEGRAPH_NO_UPDATE_CHECK=1`/`DO_NOT_TRACK=1`.
- `upgrade/index.ts` (960): deteksi metode install (bundle/npm/homebrew…), semver
  compare, `resolveLatestVersion`, `runUpgrade`, advisory re-index.

### 4.11 Kernel Rust — `build.rs` + `Cargo.toml` (sisanya ✅ di INGESTION §1c)

- `build.rs` (115): `napi_build::setup()` + kompilasi grammar C vendored (dart/kotlin/lua/
  scala/swift). Contoh kontrak: tree-sitter-kotlin crates.io 0.3.8 mem-pin tree-sitter
  `<0.23` sedangkan kernel link 0.25, dan `-ng` adalah grammar BERBEDA — jadi sources
  checked-in (sha-matched vs tarball crates.io) dikompilasi di sini. Patch scanner
  terdokumentasi di `docs/grammars/*.patch`.
- `Cargo.toml` (77): cdylib napi-rs, tree-sitter 0.25, grammar crates di-pin `=x.y.z`
  (revision-match dengan WASM — parity gate).

### 4.12 `scripts/` (75 file) — inventaris fungsional

- **Build/release** (✅ sebagian): `build-bundle.sh` (Node resmi + dist + deps → arsip
  per platform; SHA-256 diverifikasi dari SHASUMS256.txt), `pack-npm.sh`, `npm-shim.js`
  (thin-installer ala esbuild: paket per-platform di optionalDependencies; shim jalan di
  Node user, exec bundle Node 24), `npm-sdk.js` (entry embedded SDK #354: `require(...)`
  mengembalikan class CodeGraph dari `lib/dist/` dalam bundle per-platform),
  `build-kernel.sh` (build + stage `.node` ke `codegraph-kernel/prebuilds/<platform>/`;
  kernel opsional — tanpa itu fallback wasm), `prepare-release.mjs` (promote `[Unreleased]`
  → `[<version>]` di CHANGELOG), `extract-release-notes.mjs` (join paragraf hard-wrapped
  ~75 kolom agar GFM merender bersih), `local-install.sh` (link global untuk testing,
  `--undo`), `sync-ui-version.mjs` (paket UI ikut nomor versi engine — sync, bukan assert),
  `check-ui-build.mjs` / `check-ui-package.mjs` (assert `dist/viewer/` benar-benar terbuild),
  `try-repo.sh` (clone preset → index → buka viewer; demo Steps/Screens).
- **`add-lang/`** (❌): `dump-ast.mjs` (dump AST tree-sitter untuk menulis mapping
  LanguageExtractor), `check-grammar.mjs` (verifikasi kesehatan grammar wasm SEBELUM
  menulis extractor — grammar Lua ABI 13 mengorupsi heap WASM bersama di web-tree-sitter
  0.25), `verify-extraction.mjs` (assert simbol nyata ter-extract via `codegraph status
  --json`; exit non-zero untuk loop write-extractor→build→re-check), `bench.sh` (clone →
  index → verify → A/B retrieval).
- **`agent-eval/`** (🟡, ~25 file): harness A/B Claude Code nyata — `ab-sufficiency.sh`
  (apakah agent masih Read setelah explore/node), `ab-adoption.sh` (tool CHOICE: Read vs
  codegraph_node), `ab-hook.sh` (PreToolUse redirect hook), `ab-impl.sh` (tugas
  implementasi, repo fresh per run), `ab-new-vs-baseline.sh` (isolasi perubahan vs git ref),
  `arms-matrix.sh`/`arms-F.sh` (ablasi tool-surface A–F), `block-read-hook.sh` (deny Read
  untuk file ter-index), `itrun.sh` (sesi interaktif via tmux — headless `-p` memilih
  subagent berbeda), `no-cli-shim.sh` (MCP sebagai satu-satunya jalan), `offload-eval-*`
  (matrix offload), `compare-arms.mjs`, `offload-eval-judge.mjs`, ground-truth JSON.
- **`benchmarks/`** (✅ OPS §2): `measure-index.cjs`, `observe-index.py`; `kernel-parity.mjs`
  di root scripts; `dump-graph.mjs` (dump graph by natural keys — **gate byte-identik**
  untuk setiap PR perf/kernel: dua dump diff bersih iff graf identik secara semantik;
  field volatil dikecualikan), `gen-go-stdlib-methods.mjs` (regenerate tabel dari GOROOT).

### 4.13 Telemetry dashboard & worker — bagian yang terlewat

- `telemetry-worker/src/rollup.ts` (🟡): cron malam — menggulung events mentah hari itu ke
  agregat harian anonim lalu **menghapus rows mentah**; retensi dikonfigurasi; ada handler
  admin rollup manual.
- `telemetry-dashboard/` (❌ → kini tercakup): Worker privat pembaca D1
  (stats.getcodegraph.com). `src/index.ts`: **deny-by-default** — `assets.run_worker_first`
  memastikan static-asset server tak pernah melihat request yang belum diotorisasi;
  satu-satunya surface publik = halaman login inline + robots.txt. CSP ketat
  (`default-src 'none'`, nonce untuk style login), `x-frame-options: DENY`. D1 read-only
  di sini; tulis hanya milik cron ingest. `src/auth.ts`: password check, session cookie,
  guard same-origin POST. `src/api.ts`: satu JSON endpoint per bentuk chart, semua dari
  tabel rollup (`daily_*`, `machine_days`, `machine_first_seen`) — **tidak ada panel yang
  membaca `events` mentah** (D1 = 1 query per database; scan lambat menggagalkan semua
  panel di belakangnya). Hari ini dalam range tapi hari yang belum dihitung = null (gap
  jujur, bukan cliff). Semua query parameterized; nama dimensi/metrik adalah closed set.
  Response berbentuk chart (`labels[]+datasets[]`) + `rows`. `public/app.js|panels.js|
  theme.js`: frontend vanilla; `scripts/fixture.sql`: fixture lokal.

### 4.14 `site/` (Astro Starlight) — sebelumnya sebaris

Situs docs di GitHub Pages (`colbymchenry.github.io/codegraph`, `base=/codegraph`).
Astro + `@astrojs/starlight`; tema default light "paper" (script head set localStorage);
font Archivo + IBM Plex Mono vendored; Expressive Code dua tema; komponen kustom
`SiteTitle.astro`, `SocialIcons.astro` (pill star-count live via `lib/github.ts`),
`GraphDiagram.astro`; konten `src/content/docs/` via docsLoader Starlight. Sidebar:
Getting Started (6), Core Concepts (3 — how-it-works, knowledge-graph, resolution),
Guides (4 — indexing, viewer, framework-routes, affected-tests CI), Reference (5 — MCP
server, integrations, CLI, API, languages), Troubleshooting. Deploy: workflow
`deploy-site.yml` saat push `site/**` (OPS §4).

### 4.15 Sisa kecil: `assets/`, `docs/`, `BUNDLING.md`

- `assets/languages/`: 34 SVG ikon bahasa untuk viewer/site. Trivial; tidak ada logika.
- `docs/` (75 file): selain 4 yang dikutip laporan — `design/` memuat dokumen desain
  yang dirujuk kode (callback-edge-synthesis, dynamic-dispatch-coverage-playbook,
  dispatch-synthesizer-backlog, value-reference-edges(+playbook), framework-coverage,
  generated-file-detection, function-ref-capture, template-markup-parser, telemetry,
  codegraph-ui-design-spec, adaptive-explore-sizing, explore-budget-allocation,
  explore-session-dedup, mixed-ios-and-react-native-bridging, chained-call-resolution,
  main-thread-stall-followup, 9 × *-kernel-port-checklist, rust-lang-kernel-migration-plan,
  cg57-highlighting-parity); `benchmarks/` (19 A/B notes); `grammars/` (patch + md untuk
  grammar vendored cobol/kotlin/swift/vbnet); `plans/` (3 plan ber-tanggal).
- `BUNDLING.md` (✅ OPS §4; detail ekstra): isi bundle `node|node.exe + lib/dist +
  lib/node_modules + bin/codegraph[.cmd]`; 6 target; **semua target bisa dibangun di satu
  Linux runner** (nol native addon); TODO yang tercatat: code signing (Gatekeeper/
  Authenticode), retire version gate di CLI (bundle selalu Node 24), rewire cleanup
  `npm uninstall` lewat shim.

---

## 5. Perhitungan cakupan akhir

| Tahap | File COVERED | LOC COVERED |
|---|---:|---:|
| 5 laporan asli (penuh) | 132/298 (44,3%) | 86.306/183.900 (46,9%) |
| + PARTIAL dihitung "disebut" | 231/298 (77,5%) | 165.057/183.900 (89,8%) |
| **Setelah gap-fill §4 (dokumen ini)** | **298/298 (100%)** | **183.900/183.900 (100%)** |

Di luar `src/`: kernel Rust ✅ (dengan §4.11), wasm grammars ✅ (INGESTION §1b),
`scripts/` ✅ (dengan §4.12), `ui/` ✅ (dengan §4.6), `ui-server` ✅ (§4.5),
`telemetry-worker` ✅, `telemetry-dashboard` ✅ (§4.13), `site/` ✅ (§4.14),
`__tests__/` ✅ (OPS §3), docs/bundling ✅ (§4.15).

## 6. Verdict

**Klaim "riset codegraph 100% tercakup": DIBANTAH untuk 5 laporan asli; TERBUKTI hanya
setelah dokumen ini dihitung sebagai bagian dari korpus riset.**

- Yang benar dari klaim: semua **poros arsitektur** (pipeline indexing, schema storage,
  retrieval/ranking, MCP daemon model, dual-engine kernel/WASM, watcher, telemetry,
  distribusi) memang tercakup dalam dengan kualitas tinggi dan akurat (diperiksa silang
  terhadap kode saat gap-fill — tidak ditemukan klaim keliru yang material).
- Yang salah: **44% file / 47% LOC** baru pada level "dijelaskan", dan seluruh area
  berikut pada dasarnya absen: detail 45 synthesis passes + tier-synthesizer, 36 helper
  resolusi per-bahasa, isi registry framework, internals installer multi-target, seluruh
  implementasi ui-server + viewer frontend, telemetry-dashboard, site/, 60+ file scripts,
  dan ~15 modul kecil tapi tajam (wasm-runtime-flags, worker-teardown, startup-handshake,
  stdin-teardown, worktree, open-error, synthesis-stage, …).
- Risiko replikasi sebelum gap-fill: seseorang mereplikasi dari 5 laporan akan mendapat
  arsitektur yang benar tetapi harus menebak ±43% LOC — terkonsentrasi justru di bagian
  paling sulit (resolusi nama, synthesis dinamis, installer, viewer).
- Rekomendasi: jadikan §4 dokumen ini sebagai lampiran wajib korpus riset, atau port
  4.1–4.3 ke RESEARCH-INGESTION/resolution, 4.4 ke RESEARCH-OPS, 4.5–4.6 ke RESEARCH-QUERY.
