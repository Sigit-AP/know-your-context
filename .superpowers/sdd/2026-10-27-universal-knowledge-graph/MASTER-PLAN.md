# Master Plan — Know Your Soul v0.2.0 "Universal Knowledge Graph"

Sumber: 5 laporan riset codegraph (`research-codegraph/RESEARCH-*.md`, commit
c306967) + konsep operator (node primary berketurunan dalam + bridge antar-primary).

## Tujuan

Memperluas Know Your Soul dari korpus SOUL.md menjadi graph pengetahuan
universal: kode multi-bahasa (tree-sitter), PDF, markdown, teks apa pun —
dengan model node ibu→anak→keturunan sedalam yang dibutuhkan, bridge antar
node primary, dan siklus improve/upgrade yang sudah ada (P/M/E + proposal).

90% pola dari codegraph (terverifikasi dari kode mereka), 10% ATM disesuaikan
dengan kontrak beku kita. Tanpa AI, deterministik penuh, TDD.

## Pilar arsitektur yang diadopsi dari codegraph (90%)

1. **Node id**: `kind:sha256(path:kind:name:line)[:col]` — identitas stabil,
   rename-safe per lokasi.
2. **Hierarki = edge, bukan kolom**: `contains` berakar di node `file`;
   depth arbitrer muncul dari rantai edge, bukan field depth.
3. **Resolusi dua fase**: cross-file reference masuk `unresolved_refs`
   (pending→resolved/failed), di-resolve pass terpisah. Tidak menebak.
4. **Storage**: SQLite WAL + FTS5 external-content + trigger; migrasi
   transaksional berversi; satu writer, banyak reader.
5. **Incremental**: pre-filter (size, mtime) → konfirmasi sha256; watcher
   dengan debounce + full-scan fallback; extraction version terpisah dari
   schema version.
6. **Query**: FTS5 BM25 berbobot kolom → LIKE → fuzzy; graph expansion BFS;
   token budgeting bertingkat; hasil selalu membawa provenance.
7. **Kill-switch env** untuk setiap optimasi; error-shape sebagai API.

## Yang di-ATM / ditambah (10% + konsep operator)

1. **Node primary ("ibu")**: entitas first-class — banyak primary, masing-masing
   single-responsibility, saling terhubung via edge `bridges` (relasi baru,
   bukan `contains`). Primary dibuat saat konteks besar di-dekomposisi.
2. **Siklus hidup terukur**: setiap primary "tahu kapan" anak/keturunannya
   harus di-improve/upgrade — via sinyal review (stale, skor rendah,
   drift) yang sudah ada + diperluas ke node kode/dokumen.
3. **Kontrak beku tetap 14 ops**; kapabilitas baru lewat addendum kontrak v3
   (ingest, symbol, call_hierarchy) — v1/v2 tidak disentuh.
## Keputusan arsitektur multi-bahasa (ditambahkan 2026-10-28, perintah operator)

Produk dipakai di dua jalur, keduanya harus optimal:

- **Jalan 1 — VPS/server**: standalone HTTP server, ingestion volume besar,
  throughput adalah raja.
- **Jalan 2 — agent harness** (Hermes, Claude Code, Codex, OpenClaw): MCP
  stdio server dari repo GitHub (bukan plugin marketplace), latensi rendah,
  install mudah.

Pembagian bahasa per kekuatan (masing-masing menutup kelemahan lain):

| Bagian | Bahasa | Alasan |
|---|---|---|
| Kernel parsing/extraction (jalur panas) | **Rust** (crate `kys-kernel`, tree-sitter first-class bindings) | Parsing AST adalah bottleneck terukur codegraph; Rust menghapus overhead FFI per-node; satu codebase Rust melayani dua jalur: binding PyO3 (jalan 2, via maturin) + binary CLI standalone (jalan 1) |
| Core service, storage, kontrak, retrieval, MCP/HTTP | **Python 3.14** (sudah ada) | Ekosistem Hermes/OpenClaw Python; presisi Decimal; audit; sqlite3 matang |
| Dokumen PDF | **pypdf** (Python murni) | Tidak ada hotspot; kesederhanaan |
| Viewer | HTML/JS mandiri (sudah ada) | Tanpa build step |

Routing deterministik: extractor mencoba kernel Rust; bila grammar tidak
tersedia atau kernel gagal → fallback tree-sitter Python (W2, tetap ada).
Keduanya diuji byte-identik pada fixture yang sama (kesetaraan wajib).

Distribusi: `pip install know-your-soul` membawa wheel dengan kernel Rust
prebuilt (maturin, matrix build CI); instalasi dari source tanpa toolchain
Rust tetap jalan via fallback Python murni — tidak ada pengguna yang terkunci
keluar.
5. **Boundary no-AI diperluas**: extractor baru tetap dilarang
   memanggil model/provider/embedding; runtime guard diperluas ke paket baru.

## Gelombang build (TDD, sub-agent, aturan kolam 3–4)

- **W1 — Domain model v2 + storage**: node kinds kode/dokumen, edge
  `bridges`, hirarki depth arbitrer, migrasi schema v3 transaksional,
  unresolved_refs. Blokir W2/W3.
- **W2 — Ingestion kode**: registry language extractor deklaratif, node id
  stabil, resolver dua fase, incremental (sha256 + mtime), file besar/
  generated. Bahasa fase 1: python, javascript, typescript, go, rust, java,
  c, cpp, c#, ruby, php, bash.
- **W3 — Ingestion dokumen**: PDF (pypdf), markdown structure-aware,
  plaintext; chunking deterministik; primary auto-creation saat dokumen
  besar ter-dekomposisi.
- **W4 — Retrieval v2**: symbol lookup, call hierarchy (callers/callees),
  FTS5 hybrid + rescoring multi-sinyal, token budgeting, context assembly
  dengan skeletonization.
- **W5 — Operasi + kualitas**: watcher, benchmark suite baru (kode +
  dokumen), audit penuh, review arsitektur, release v0.2.0 (PyPI + GitHub).

## Kill criteria

- Jika tree-sitter binding tidak tersedia/stabil di Python 3.14 → fallback:
  grammar lewat `tree-sitter-language-pack` (wheel prebuilt) atau parser
  regex terbatas per bahasa; keputusan setelah spike W2.
- Jika PDF extraction flaky di fixture nyata → batasi ke PDF text-layer,
  dokumenkan, jangan paksakan OCR (butuh model → dilarang).
- 3 iterasi tanpa artefak baru pada satu wave → berhenti, ubah pendekatan.

## Verifikasi akhir (gate v0.2.0)

- Suite hijau penuh + pyright/ruff/bandit/pip-audit/license_guard exit 0.
- Benchmark institusional tetap 8/8; benchmark memori tidak regresi.
- Benchmark baru: ingest repo kode nyata (ukuran terukur), query symbol,
  call hierarchy, determinisme byte-identik 2 run.
- Kontrak v1/v2 byte-identik; v3 addendum terdokumentasi.
