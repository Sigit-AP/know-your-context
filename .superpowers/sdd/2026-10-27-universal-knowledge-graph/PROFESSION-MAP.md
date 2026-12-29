# PROFESSION-MAP — Peta Global Profesi × Bagian Produk

**Penyusun:** SUB-154 (MAPPING ARCHITECT) · **Tanggal:** 2026-11-08 · **HEAD:** `5952097` (tree bersih)
**Metode:** inventarisasi programatik dari kode nyata (perintah tercantum per angka), skill
`codebase-architecture-mapping` dipakai sebagai metodologi; skill `reverse-engineer-anything`
dimuat lalu **diskip sesuai aturannya sendiri** ("Skip REA for ordinary source-repository
architecture analysis"). Tidak ada kode yang diubah; dokumen saja.

---

## 0. Pola Pikir Pakar (EXPERT-THINKING, 7 pertanyaan — wajib tertulis)

1. **Masalah**: operator butuh satu peta global yang menjawab "bagian produk apa ada, siapa
   (profesi apa) yang memilikinya, dan bagaimana kematangan tiap bagian dinilai secara terukur" —
   tanpa peta ini, verdict para researcher adalah opini yang tidak bisa dibandingkan.
2. **Kendala**: tidak boleh mengubah kode; kontrak beku v1–v5 tidak disentuh; angka harus dari
   perintah nyata yang bisa diulang siapa pun; coverage dan depth tidak boleh dicampur.
3. **Tujuan terukur**: 100% file sumber non-fixture terpetakan ke ≥1 bagian (denominator dari
   `find`, bukan klaim); setiap bagian punya profesi pemilik + LOC + test count + modul; kerangka
   verdict mendefinisikan % dengan metrik scriptable per sumbu (algoritma/performa/profesional).
4. **Manfaat**: researcher wave berikutnya menulis verdict dengan definisi % yang sama; auditor
   bisa membantah verdict secara numerik; operator melihat celah kepemilikan (bagian tanpa profesi).
5. **Pelajaran**: peta sebelumnya (RESEARCH-*.md) per-subjek, bukan per-profesi, dan tidak punya
   standar % — verdict "72.7%" style baru muncul ad-hoc di recovery docs. Standar harus ada SEBELUM
   researcher mengukur, bukan sesudah.
6. **Prinsip**: (a) setiap angka membawa perintah reproduksinya; (b) missing ≠ dikecualikan dari
   denominator; (c) satu profesi utama per bagian, kontributor eksplisit; (d) instrumen repo yang
   sudah ada (`bench/verdict`, `bench/scorecard`, `test_serve_gates`) adalah sumber kebenaran,
   bukan opini mapper.
7. **Kill criteria**: berhenti menambah granularity bila bagian <100 LOC dan sudah tercakup profesi
   induknya; berhenti mengukur bila metrik butuh LLM (N/A per no-AI boundary).

**Coverage claim (falsifiable):** seluruh `src/know_your_context/**` (69.964 LOC Python,
`find src/know_your_context -name '*.py' ! -path '*__pycache__*' -exec cat {} + | wc -l`),
`kernel-rust/src` (1.793 LOC Rust), `bench/**` (9.130 LOC), `tests/` (99.666 LOC, 245 file),
`webview_assets` (4.866 LOC) — 28 bagian, 0 tidak terpetakan. **Depth:** L2–L3 (struktur + peran +
instrumen verdict per bagian); bukan L4 (tidak setiap fungsi dibaca).

---

## 1. Angka Headline (semua dari instrumen repo sendiri)

| Metrik | Nilai | Perintah reproduksi |
|---|---|---|
| Source LOC (non-blank) | **61.540** | `.venv/bin/python bench/verdict/run.py metric l1.source_loc --repo ours` |
| Test cases | **6.993** (245 file) | `bench/verdict/run.py metric l1.test_cases --repo ours` |
| Test LOC | 99.666 | `cat tests/*.py \| wc -l` |
| CLI commands | 58 | `... metric l3.cli_commands --repo ours` |
| HTTP routes | 142 | `... metric l3.http_routes --repo ours` |
| MCP tools | 18 | `... metric l3.mcp_tools --repo ours` |
| DB tables | 26 (schema **v5**) | `... metric l3.db_tables --repo ours`; `grep SCHEMA_VERSION src/know_your_context/store.py` |
| Property-based tests | 405 | `... metric l5.property_tests --repo ours` |
| Bench suites | 9 (`bench/run.py` + memory + institutional + codebase + tokens + competitive + scorecard + verdict + serve) | `ls bench/*/run.py bench/run.py` |
| Kontrak beku | 7 dokumen, 726 baris | `wc -l docs/contracts/*.md` |

---

## 2. Inventarisasi Bagian (28 bagian)

LOC = `wc -l` pada file `.py` non-`__pycache__` (kecuali dinyatakan lain). Test count = pemetaan
nama file `tests/test_*.py` → bagian via keyword (metode: `grep -c 'def test_'` per file, bucket
keyword; 6.293 terpetak + 699 cross-cutting/integration/wave yang sengaja tidak dipaksakan masuk
satu bagian). Test count adalah **aproksimasi kepemilikan**, bukan klaim coverage.

| # | Bagian | Path utama | LOC | Modul kunci | ±Test | Profesi pemilik |
|---|---|---|---|---|---|---|
| 1 | **Storage / Store** | `store.py`, `migrations/`, `backup.py` | 1.917 + 769 + 2 SQL | schema v5, WAL, group commit, hash-chained journal, tombstone | 183 | Storage Engineer (SQLite/durability) |
| 2 | **Service core** | `service.py` | 2.209 | fasad aplikasi, write path disk-mode | 30 (+cross-cutting) | Backend/Service Engineer |
| 3 | **Superpower server** | `serve/superpower.py`, `pipeline_stages.py`, `watchdog.py`, `simulation.py`, `daemon_config.py`, `flow_retry.py`, `rpc.py`, `proxy.py`, `middleware.py`, `budgets.py` | 10.296 | admission control, WFQ lanes, group commit, watermark, session leases, drain, kill-9 safety | 510 | Distributed Systems Engineer |
| 4 | **Webview UI** | `serve/webview.py` + `webview_assets/` | 3.702 + 4.866 (JS/CSS/HTML) | 14 tab visual-first, DOM graph, short-poll, token gate, DNS-rebinding guard | 436 (+109 asersi DOM harness) | UI/Frontend Engineer |
| 5 | **HTTP API** | `http_api.py` | 1.884 | 142 route /v1 + /api | 20 (+cross) | API/Protocol Engineer |
| 6 | **MCP server** | `mcp_server.py` | 1.281 | 18 tool, stdio proxy surface | 5 (+cross) | Protocol Engineer (MCP) |
| 7 | **CLI** | `cli.py` + `ops/*_cli.py` | 1.613 + 1.108 | 58 command | 59 | CLI/DevEx Engineer |
| 8 | **Ingest** | `ingest/` | 6.133 | extractor (33 bahasa tree-sitter), pipeline, watcher, documents (pypdf), languages, kernel_bridge, fuzzgen/difuzz | 632 | Language/Parser Engineer + Pipeline Engineer |
| 9 | **Kernel Rust** | `kernel-rust/` | 1.793 (.rs) + 125 (benchmark.py) | walker, canon, registry, lib (PyO3), main (CLI), parity tests | 36 | Systems/Rust Engineer (hot path) |
| 10 | **Resolve** | `resolve/` | 2.627 | two-phase resolver, 12 synthesis passes, name_matcher, 21 lang_helpers | 336 | Compiler/Static-Analysis Engineer |
| 11 | **Retrieval** | `retrieval.py` + `retrieval_v2/` | 1.012 + 2.135 | FTS5 symbol lookup, call hierarchy, token budgeting, experience | 431 | Information Retrieval Engineer |
| 12 | **Analytics** | `analytics/` | 6.788 | algorithms, centrality, communities, code_intel, timeline, debt, health, bridges, cycles, paths, query_tools | 880 | Graph Algorithms Engineer |
| 13 | **Extraction intake** | `extraction/` | 1.948 | engine, schema, queue (sidecar), corroboration, tier, errors | 158 | Protocol/Data Engineer |
| 14 | **Security & guardrails** | `security/`, `runtime_guard.py`, `autoreview.py` | 1.611 + 1.327 + 363 | capabilities, provenance, dependency policy, prompt-injection/secret scan | 303 + 87 | Security Engineer |
| 15 | **Scoring & memory** | `scoring.py`, `relearn.py`, `improvement.py`, `review.py` | 848 + 885 + 787 + 409 | scored learning, rollback, operator-gated relearn, auto-review hooks | 51+63+45 | Memory Systems Engineer (deterministic) |
| 16 | **Projection / read model** | `projection.py`, `read_model_validator.py` | 1.339 + 508 | CQRS read model + validator | 118 | CQRS/Read-Model Engineer |
| 17 | **Hardware** | `hardware/` | 1.121 | probe, tuning, autoscaler (scale-UP), gpu_gate, profile (satu HardwarePlan global) | 199 | Performance/Hardware Engineer |
| 18 | **Ops** | `ops/` | 7.497 | switches (1.370), lifecycle, doctor, migrate, config, diagnose, metrics, retention, watchtower, debt | 641 | SRE/DevOps Engineer |
| 19 | **Exporters** | `exporters/` | 5.086 | 13+ format: graphml, gexf, mermaid, cytoscape, d3force, dot, tgf, adjacency, tabular, book, html_view | 382 | Data-Format/Integration Engineer |
| 20 | **Viz layout** | `viz/` | 448 | layout engine | 22 | Visualization Engineer |
| 21 | **Report** | `report/` | 1.274 | graph_report (god nodes, surprising connections), report_v2 | 124 | Reporting Engineer |
| 22 | **Contracts** | `contracts.py` + `docs/contracts/` | 864 + 726 doc | v1/v2 byte-frozen, v3 ingestion, v4 extraction, v5 write (disk-mode), access-policy, relearn | 102 + 29 | Protocol Engineer (contract pinning) |
| 23 | **Observability & audit** | `observability.py`, `audit.py`, `leases.py`, `events.py` | 357 + 247 + 386 + 157 | metrics, audit chain, node leases (NODE_IN_USE), event types | 43+30 | Observability Engineer |
| 24 | **Graph model / domain** | `graph_model.py`, `domain.py`, `enums.py`, `interfaces.py` | 949 + 375 + 68 + 89 | universal node kinds, `kind:sha256` ids, containment enforcement | 160+63 | Domain Modeling Engineer |
| 25 | **Importer / sources** | `importer.py`, `source_registry.py`, `source_watcher.py`, `fragment_generator.py`, `graphify_adapter.py`, `update_pipeline.py`, `scheduler.py` | 649+530+133+213+345+331+132 | source ingestion lama, adapter, scheduler | 44 | Integration Engineer |
| 26 | **Bench harness** | `bench/` (9 suite) | 9.130 | verdict 7-level (~70 metrik), scorecard (124 kapabilitas berbobot), competitive, institutional, codebase, tokens, memory, serve | 71 | Performance/Benchmark Engineer |
| 27 | **QA tooling & tests** | `tests/`, `tools/power_of_ten.py`, `scripts/license_guard.py` | 99.666 + 768 + 209 | PoT gate, license guard, 6.993 test | — | QA Engineer |
| 28 | **Deploy** | `deploy/Dockerfile` | 32 | container image | — | DevOps Engineer |

---

## 3. Matriks Profesi × Bagian

● = pemilik utama (accountable) · ○ = kontributor nyata di kode

| Profesi | Bagian yang dimiliki (●) | Kontributor (○) |
|---|---|---|
| **Storage Engineer** | 1 Store/Backup | 3 (group commit), 23 (journal chain) |
| **Backend/Service Engineer** | 2 Service core | 5, 6, 22 |
| **Distributed Systems Engineer** | 3 Superpower server | 17 (autoscaler), 23 (leases) |
| **UI/Frontend Engineer** | 4 Webview | 20 (viz layout), 19 (html_view) |
| **API/Protocol Engineer** | 5 HTTP, 6 MCP, 22 Contracts | 13 (extraction intake), 2 |
| **CLI/DevEx Engineer** | 7 CLI | 18 (ops CLI) |
| **Language/Parser Engineer** | 8 Ingest | 9 (grammar bridge), 10 (lang_helpers) |
| **Systems/Rust Engineer** | 9 Kernel Rust | 8 (kernel_bridge), 26 (benchmark.py) |
| **Compiler/Static-Analysis Engineer** | 10 Resolve | 8 (extractor semantics), 27 (PoT) |
| **Information Retrieval Engineer** | 11 Retrieval | 12 (query_tools), 26 (tokens bench) |
| **Graph Algorithms Engineer** | 12 Analytics | 21 (report), 26 (institutional bench) |
| **Protocol/Data Engineer** | 13 Extraction | 22 (v4/v5), 14 (autoreview) |
| **Security Engineer** | 14 Security/guardrails | 4 (token gate, CSP), 5 (header auth), 28 |
| **Memory Systems Engineer** | 15 Scoring/memory | 22 (relearn-contract), 14 (auto-review) |
| **CQRS/Read-Model Engineer** | 16 Projection | 1 (store read), 21 |
| **Performance/Hardware Engineer** | 17 Hardware | 3 (stress matrix), 26, 9 |
| **SRE/DevOps Engineer** | 18 Ops, 28 Deploy | 3 (daemon lifecycle), 23 |
| **Data-Format/Integration Engineer** | 19 Exporters, 25 Importer | 20, 4 |
| **Visualization Engineer** | 20 Viz | 19, 4 |
| **Reporting Engineer** | 21 Report | 12 |
| **Domain Modeling Engineer** | 24 Graph model/domain | semua penulis node/edge |
| **Benchmark Engineer** | 26 Bench | semua (setiap bagian punya gate) |
| **QA Engineer** | 27 Tests/tooling | semua (TDD wajib) |

**Celah kepemilikan (jujur):** tidak ada bagian yatim — setiap bagian punya ≥1 profesi pemilik.
Celah terlemah adalah *dedicated ownership* (bagian 5/6/22 berbagi satu profesi Protocol Engineer;
bagian 25 Importer adalah jalur lama yang sebagian tumpang-tindih dengan 8 Ingest).

---

## 4. Verdict per Bagian

Standar pengukurannya ada di **`VERDICT-FRAMEWORK.md`** (direktori ini) — tiga sumbu
(Algoritma / Performa / Profesional), semua scriptable, mengikat untuk semua researcher.
Dokumen ini sengaja TIDAK mengisi angka verdict: mengisi angka tanpa menjalankan instrumen
akan melanggar prinsip 6a; verdict diisi researcher per bagian dengan kerangka itu.
