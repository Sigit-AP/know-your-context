# Audit Final v0.2.0 — Universal Knowledge Graph (SUB-96, auditor independen)

Tanggal: 2026-10-28 (UTC) · Repo: `/root/know-your-soul` @ `12f16db` (main, bersih) ·
Auditor: SUB-96 (bukan pembangun; tidak ada perubahan pada `src/`, tidak ada commit).

Metode: baca MASTER-PLAN + kontrak v3 + recovery w1..w5, lalu verifikasi perilaku
pada **kode nyata** via probe independen di `/root/.hermes/cache/scratch/sub96/`
(probe1_operator.py, probe2_ingest.py, probe3_signals.py, probe5_boundary.py,
probe7b_retrieval.py) + dua run suite penuh + run benchmark. Bukan checklist dokumen.

## VERDICT: **NOT-CONFORM** (2 kriteria wajib gagal, 6 kriteria lain conform terbukti)

Inti fungsional v0.2.0 (ingest 12 bahasa + dokumen, resolver dua fase, retrieval v2,
hierarki depth arbitrer, determinisme per-engine, boundary no-AI, fallback Rust→Python)
**bekerja dan terverifikasi nyata**. Verdict NOT-CONFORM karena dua kriteria wajib
MASTER-PLAN/kontrak tidak terpenuhi (F1, F2) plus satu invariant kontrak tanpa
penegak (F3). Semua temuan punya bukti perintah di bawah.

---

## Temuan

### F1 — IMPORTANT: gate paritas Rust↔Python tautologis; store beda engine TIDAK byte-identik

**Bukti.**

1. `extract_source()` me-route ke kernel Rust bila kernel tersedia
   (`src/know_your_soul/ingest/extractor.py:770-774`). Akibatnya test paritas utama
   `tests/test_kernel_rust.py:66-69` (`python_result = extract_file(...)` vs
   `rust_result = extract_file_via_kernel(...)` → `assert rust_result == python_result`)
   **membandingkan kernel dengan dirinya sendiri** — tautologi. Hal yang sama untuk
   `test_cli_matches_python_byte_identical` (canonical_json dari `extract_file` yang
   ter-route). Test hijau (46 passed) tanpa pernah membandingkan walker Python.
2. Perbandingan nyata (kill-switch `KYS_DISABLE_RUST_KERNEL=1` untuk walker Python vs
   kernel via bridge) menunjukkan **`ExtractionResult` mentah BERBEDA urutan edge**
   (walker Python: urutan emisi scope; bridge kernel: urutan canonical ter-sort dari
   artifact dict): probe pada `tests/fixtures/ingest/bash/sample.sh` →
   `rust == true python walker: False`, `raw edge order equal: False`,
   `canonical equal: True`.
3. Konsekuensi terukur di store: pipeline men-insert dalam urutan emisi → rowid
   `edge_id`/`ref_id` dan `ref_id` yang tertanam di metadata edge berbeda antar engine.
   Ingest `tests/fixtures/ingest` dari nol: dump with-kernel sha256
   `a0471cff…83a` vs dump no-kernel `6b4ef3d2…f4de` — **MISMATCH**, bahkan pada
   `canonical_ingestion_dump(include_ids=False)` (`e2a4b864…` vs `0ab5b9e1…`).
   Divergensi **murni penomoran** — set `(source,target,kind,line,col)` edge identik
   (132=132), set logis ref identik, files/symbols identik byte-per-byte, dan semua
   edge menjadi identik setelah ref_id di metadata dinormalisasi (probe diff).

**Penilaian.** Kesetaraan *semantik* antar engine: TERBUKTI (konten identik).
Kesetaraan *byte-identik* yang diamanatkan MASTER-PLAN ("Keduanya diuji byte-identik
pada fixture yang sama (kesetaraan wajib)"): hanya ditegakkan pada bentuk canonical
(`to_artifact()` men-sort koleksi), tidak pada artefak mentah yang dipersist pipeline —
dan gate-nya tautologis sehingga divergensi urutan ini tidak pernah terlihat hijau/merah.
Dampak operasional hari ini rendah (id konten-stabil, resolusi identik), tapi klaim
"byte-identical dual-engine" tidak berlaku untuk store hasil ingest: repo yang sama
di-host ber-kernel dan tanpa-kernel menghasilkan DB berbeda-byte.

**Rekomendasi.** (a) Perbaiki test paritas agar sisi Python memakai
`TreeSitterExtractor(get_spec(...)).extract(...)` langsung (pola yang sudah dipakai
`test_kernel_rust_bridge.py:26`) — bukan `extract_file` yang ter-route; (b) samakan
urutan emisi (canonical-sort artefak mentah di satu sisi) atau deklarasikan eksplisit
bahwa kesetaraan wajib = bentuk canonical; (c) tambahkan test cross-engine
`canonical_ingestion_dump(include_ids=False)` pada fixture.

### F2 — IMPORTANT: adapter mapping kontrak v3 beku tidak diimplementasikan

Kontrak beku `docs/contracts/ingestion-contract-v3.md:126-133` memetakan
`ingest_file`/`ingest_directory` → CLI `know-your-soul ingest-file`/`ingest-directory`,
HTTP `POST /v1/knowledge/ingest/file|directory`, MCP `knowledge_ingest_file`/
`knowledge_ingest_directory` (dengan schema tertutup dan rentang yang dipin).

**Bukti** (grep pada HEAD):
- `grep -n "ingest" src/know_your_soul/mcp_server.py` → 0 hit; `grep -c knowledge_ingest` = 0.
- `grep -n "v1/knowledge/ingest" src/know_your_soul/http_api.py` → 0 hit.
- CLI hanya punya satu subcommand ops `ingest` (`cli.py:259`, "OPS surface only — NOT a
  knowledge op"), bukan `ingest-file`/`ingest-directory`.
- Satu-satunya test yang "menjaga" mapping ini adalah test bentuk-teks kontrak
  (`tests/test_contract_v3_shape.py` — grep string), bukan perilaku adapter.
- Tidak ada recovery doc yang mencatat deviasi ini sebagai keputusan.

**Penilaian.** Verbs kontrak v3 hanya bisa dijangkau lewat CLI ops lokal; dua dari tiga
permukaan adapter yang dijanjikan kontrak beku tidak ada. Karena kontrak dibekukan
sebagai addendum publik, ini divergensi kontrak↔implementasi (kontrak mendahului
kode tanpa catatan), bukan sekadar fitur belum jadi.

### F3 — IMPORTANT: invariant "primary tidak pernah di-contain primary" tanpa penegak; `INVALID_BRIDGE_ENDPOINT` tidak ada di kode

Kontrak v3: "A primary is never contained by another primary" (baris 120) dan bridge
dengan endpoint non-primary "fails typed with `INVALID_BRIDGE_ENDPOINT` at apply time"
(baris 101).

**Bukti.**
- Probe1: `UniversalGraph.add_edge(contains, primary→primary)` **diterima**;
  `validate()` ikut lolos (`FINDING model ACCEPTS primary-contained-by-primary,
  depth(c)=1`). `_check_contains` (graph_model.py:560) hanya menegakkan
  single-parent/acyclic; `validate()` (655) hanya forest integrity — keduanya buta kind.
- `grep -rn INVALID_BRIDGE_ENDPOINT src/` → 0 hit. Tidak ada apply path v3: store v3
  (`store.add_graph_edges`, store.py:1379) menerima edge apa pun tanpa validasi
  kind/endpoint; tidak ada kode yang membuat node primary atau edge bridges di store
  (extractor hanya mengemit `contains`; split bersifat saran dalam laporan).

**Penilaian.** In-memory `add_bridge` menegakkan primary↔primary dengan benar
(probe1: non-primary/self-loop/float-weight/reason-kosong semua ditolak), jadi semantik
bridge *model* conform. Tapi invariant kontrak untuk graph **tersimpan** tidak ditegakkan
di layer mana pun, dan error-code yang dijanjikan kontrak tidak eksis. Latent hari ini
(tidak ada penulis primary/bridge ke store), menjadi lubang begitu apply path v3 mendarat.

### F4 — MINOR: alasan kegagalan resolver tidak dipersist

`unresolved_refs` hanya menyimpan status/attempts (PRAGMA table_info: ref_id,
source_node_id, target_name, name_tail, kind, status, first_seen, attempts). Kosakata
alasan deterministik (`no_resolution`, `ambiguous_*`, …) hidup hanya di `BatchReport`
in-memory (probe2: `(4, 'failed', 'no_resolution')`). Auditability pasca-hoc atas
*mengapa* ref gagal tidak mungkin dari DB. Tidak diminta kontrak; dicatat sebagai minor.

### F5 — MINOR: kernel Rust (.so) berada di luar jangkauan scan statis no-AI

Scan AST `tests/test_no_ai_runtime.py:485` mencakup seluruh `src/**/*.py` (16 modul
baru tercakup — probe5a), dan import-guard runtime memblokir import terlarang dari
modul baru (probe5b/5c: `import openai`, `from anthropic import …`,
`sentence_transformers`, `graphify.llm` → DETECTED/DITOLAK; `tree_sitter` tetap boleh).
Tapi binary kernel tidak bisa discan AST; mitigasi yang ada: `Cargo.toml` hanya
tree-sitter/serde/regex/sha2/pyo3 (probe5e, 0 crate network/AI), Cargo.lock ter-pin,
kernel tidak bisa import modul Python. Risiko residual: supply-chain crate grammar
git-pin. Tercatat; tidak ada pelanggaran hari ini.

---

## Kriteria yang CONFORM (terverifikasi nyata, bukan klaim)

1. **Konsep operator — primary single-responsibility + bridge** (probe1, exit 0):
   primary tanpa `domain`/`purpose` → ValidationError ("exactly one domain",
   "non-empty purpose (single responsibility)"); bridge primary↔primary tercipta
   berbobot Decimal [0,1] dengan reason wajib; non-primary endpoint/self-loop/float
   weight/weight>1/reason kosong → BridgeError/ValidationError; bridge simetris kanonik
   (source<target); bridge **tidak** masuk `contains` (`subtree_ids(primary)` tak
   berubah setelah add_bridge).
2. **Ibu→anak→keturunan depth arbitrer pada graph nyata** (probe2, exit 0): ingest
   markdown nyata (H1–H6 + paragraf) → **max contains depth = 8** terukur via recursive
   CTE atas `graph_edges`; fixtures 12 bahasa: depth 3, 111 simbol, 0 gagal. Model:
   rantai 200 edge → `depth=200`, tanpa cap; single-parent dan siklus ditolak eager
   (`MultipleParentsError`, `ContainsCycleError`); `validate()` hijau.
3. **Sinyal improve/upgrade nyata & proposal-only** (probe3, exit 0): pipeline dengan
   `SplitThresholds(max_subtree_nodes=10, max_distinct_kinds=4)` atas batch nyata →
   `primary_suggestions=[ingest-root:part-1 | reasons=[kind_heterogeneity] |
   members=10 | metrics terlampir]`; non-primary root → PrimaryError.
   `review_candidates` pada graph dengan drift/low/stale → alasan persis
   `content_drift`/`low_score`/`stale`, node bersih terkecuali, **canonical_dump graph
   byte-identik sebelum/sesudah** (proposal-only terbukti, bukan klaim).
4. **90% pola codegraph — kesetaraan perilaku** (probe2/7b):
   - *node id*: `make_node_id("src/utils.ts","function","normalizePath",12)` =
     `function:c1a23b8765bedac66f0d6e29332c2041` — **MATCH** vektor terdokumentasi
     codegraph.
   - *unresolved refs dua fase*: korpus nyata a.py→b.py: `from b import helper`
     resolved (edge `calls` terbentuk), `nonexistent_xyz` → failed `no_resolution`,
     **tidak ada tebakan**; alasan dari kosakata deterministik.
   - *FTS5*: `retrieval_v2_symbols_fts` (external-content) terbentuk; lookup `helper`
     → hit b.py skor 92.28; query negatif → 0 hasil.
   - *hierarki = edge*: `PRAGMA table_info(symbols|files)` — **tanpa kolom
     parent/depth**; hierarki hanya di `graph_edges`.
   - *incremental*: re-ingest → 0 proposed/4 skipped; sentuh mtime saja → tetap
     skipped (konfirmasi sha256); ubah konten → 1 re-ingest.
   - *retrieval v2* (probe7b): callers/callees transitif cross-file benar
     (`main→run→helper`, d1/d2), context assembly invariant budget
     (39 ≤ 64; budget < 16 → ContextError fail-closed).
5. **Boundary no-AI fail-closed pada modul baru** (probe5, exit 0) — lihat F5;
   20/20 injeksi terdeteksi statis + 2/2 diblokir runtime; src nyata 0 offender.
6. **Determinisme**: 2 ingest from-scratch → `canonical_ingestion_dump` byte-identik
   (sha256 `a0471cff…83a` = `a0471cff…83a`, 55.413 byte), lintas proses
   (`6b4ef3d2…` = `6b4ef3d2…` pada dua proses terpisah, engine Python). Batas: hanya
   per-engine — lihat F1.
7. **Rust kernel fallback**: kedua `.so` dicabut → `kernel_available()=False`
   ("module know_your_soul_kernel not found"), ekstraksi Python jalan, **suite penuh
   hijau: 5357 passed + 31 skipped (30 byte-identity + 1 bridge), exit 0, 578s**.
   `.so` direstore (md5 `76b1d0c5…` cocok dengan cadangan), kernel aktif kembali.
8. **Gate rilis lain**: suite baseline independen **5388 passed, exit 0 (636s)** —
   klaim 5388 terverifikasi. `bench/run.py check` OK; `bench/codebase/run.py check`
   OK;   `bench/institutional/run.py --strict` **8/8 kernel PASS, exit 0**.
   Kontrak v1/v2 byte-beku: pin test hijau di kedua run suite.

## Catatan proses audit

- Python 3.14 melegalkan `except A, B:` (PEP 758) di `pipeline.py:1000,1011` —
  diverifikasi bukan bug (`ast.parse` OK, `compile()` OK pada 3.14.9).
- Re-ingest (bukan from-scratch) menaikkan counter `attempts` pada ref — perubahan dump
  terjelaskan dan deterministik; bukan temuan.
- Selama audit berlangsung tidak ada file `src/`, `tests/`, atau kontrak yang diubah;
  probe tinggal di `/root/.hermes/cache/scratch/sub96/`.
