# Rencana ATM (Amati–Tiru–Modifikasi) — menutup gap breadth vs Graphify, jujur & applicable

- Penulis: SUB-57 (riset ATM, read-only). Tanggal: 2026-10-26 ~18:50 UTC.
- Repo kita: `/root/know-your-soul` @ `main` (brand Know Your Soul, package `know_your_soul`) — **tidak disentuh** selain dokumen ini + 1 baris board.
- Referensi: Graphify `/root/src/graphify` @ `10130e7` (tag v0.9.91, 86.216 LOC / 95 modul .py) — commit sama dengan SUB-38/49/56.
- Basis angka kita (fresh SUB-56 @e5bc724): src **17.904 LOC / 29 modul**, tests **30.622 LOC / 1.368 `def test_` (1.523 item)**, coverage 99.43%, ratio 1.71, density 76.4. Agregat parity **~82%** dengan ceiling struktural **84.3%** pada formula 10-dimensi (parity-final.md §2).
- Dokumen ini **tidak mengklaim implementasi apa pun**. Semua angka LOC/test di §3 adalah **estimasi rekayasa** dengan rentang ketidakpastian ±25%, bukan hasil build.

---

## 0. Ringkasan eksekutif

1. **Diagnosis gap (dari AMATI, §1).** 84% dari 86K LOC Graphify adalah tiga hal yang **benar-benar tidak applicable** bagi produk kita: extractor AST multi-bahasa (`extract.py` 10.974 + `extractors/*` ~25K), backend LLM (`llm.py` 3.747 + provider/prs/hooks/install/transcribe), dan orkestrasi CLI/watch/cache monolit `cli.py`/`watch.py`/`cache.py`. Yang **applicable dan belum kita punya** justru terkumpul di **delapan modul analitik/ekspor yang deterministik murni**: `analyze.py` (834), `cluster.py` (507), `affected.py` (393), `export.py` (1.432), `exporters/` (1.006), `wiki.py` (455), `report.py` (408), `reflect.py` (882), `diagnostics.py` (422), `serve.py` (3.007, hanya sub-bagian query/stats/path), `paths.py`+`file_slice.py` (842). Total permukaan applicable ≈ **9–10K LOC** — jauh lebih kecil dari 86K, tetapi persis di situlah "kemampuan graph" Graphify berada.
2. **Konsekuensi jujur.** Tidak mungkin (dan tidak etis) mengejar +20–25K LOC dengan meniru 86K LOC Graphify. Target tercapai hanya dengan **membangun kelas fitur baru di domain kita** (knowledge graph P/M/E berbahasa manusia) yang *ide-nya* diambil dari pola Graphify lalu **ditulis ulang** dengan arsitektur layered kita: analitik graph deterministik, keluarga exporter multi-format, visualisasi statis offline, diff antar generasi, timeline pembelajaran P/M/E, dan validasi/diagnostik artifact. Estimasi agregat §3: **+23.5K LOC src (rentang 20–27K) dan +1.9K `def test_` (rentang 1.6–2.2K)** — memenuhi target operator tanpa padding, dengan tiap modul wajib punya nilai pengguna yang bisa ditunjukkan.
3. **Proyeksi parity (aritmetika, bukan janji).** src 17.904 → **~42.9K pada target atas (+25K) = 49.8% Graphify**; test fn 1.368 → **~3.37K (target atas +2K) = 51.4%**. Dengan dim 3–6/9/10 tetap 100 (600 poin): dim 7 wajib 100 dan dim 8 ≥ 99 untuk menembus 900/900 → **90.1%**, tepat di garis. Dengan target bawah (+20K src, +1.5K fn) → 45.2% + 43.7% + 600 + (90 + 88 dim7/8 saat ini) = **~86.7%**. Kesimpulan jujur: **gelombang ATM ini menaruh produk di 87–90%**, dan ≥90% hanya tercapai bila breadth mencapai **target atas** *dan* G7a (matrix Python CI) + G8a (PyPI/installer) ditutup. Tidak ada jalan pintas: tidak ada satu fitur pun di §3 yang boleh dihitung dua kali atau dipadding untuk memaksa angka.
4. **Batas mutlak yang dihormati seluruh rencana** (§5): tanpa AI/LLM/provider/network di runtime, deterministik byte-identik, SQLite append-only sebagai SoT, fail-closed, **tidak ada verb/tool publik ke-15** (kontrak retrieval v2 beku: 14 operasi; sepuluh operasi inti + 4 verb v2), dan **tidak ada satu baris pun kode Graphify disalin verbatim** (§2).
5. **Lisensi (tambahan operator, §2).** Graphify = Apache-2.0 OR MIT (Copyright 2026 Safi Shamsi), `LICENSE` + `LICENSE-MIT` + `NOTICE`. Repo kita sudah Apache-2.0 + `NOTICE` yang menyebut Graphify — **sudah benar arahnya**; yang ditambahkan rencana ini adalah analisis kepatuhan per fitur, daftar permukaan berisiko salin (CSS/JS/palet/docstring), dan aturan plagiarsme-verify di CI.

---

## 1. AMATI — inventory modul Graphify yang applicable (dibaca kodenya, bukan README-nya)

Format: **modul (LOC)** — apa yang dilakukan · pola utama · verdict kita.

### 1.1 Analitik graph (deterministik murni) — paling applicable

**`analyze.py` (834 LOC)** — inti "kecerdasan struktural" Graphify tanpa LLM:
- `god_nodes()` L112-148: ranking degree, dengan *filter noise* bertingkat — buang file-node (`_is_file_node` L66), concept-node (`_is_concept_node` L183), JSON-key node (L103), label bawaan noise, dan opsional buang hub di atas persentil (`exclude_hubs_percentile`, L127-131). Pola: **ranking + penolakan kategori noise + tie-break deterministik**.
- `surprising_connections()` L151-180: dua strategi berbeda berdasarkan bentuk korpus — multi-sumber → edge lintas-file antar entitas nyata diurut AMBIGUOUS→INFERRED→EXTRACTED (`_cross_file_surprises` L324); satu-sumber → edge lintas-komunitas dengan **betweenness centrality pada edge** (`_cross_community_surprises` L387). Skor kejutan dirumuskan di `_surprise_score` L246.
- `suggest_questions()` L475-618: lima keluarga sinyal → pertanyaan (AMBIGUOUS edge, bridge node betweenness, INFERRED edge god-node, isolated node, komunitas kohesi <0.15), lalu **interleave round-robin antar tipe** (L609-617) supaya satu tipe tidak menelan kuota; `low_confidence` flag memisahkan hint dari temuan utama. Pola: **signal-catalog + diversifikasi kuota + penandaan kepercayaan** — ini resep review/curation kami.
- `graph_diff()` L621-719: node/edge added-removed antar dua snapshot; handle khusus **edge terbalik** (a→b jadi b→a) lewat marker `_src`/`_tgt` (L670-678) agar tidak terhitung dua kali; `summary` string. Pola: **diff berbasis kunci kanonik, bukan identitas objek**.
- `find_import_cycles()` L720-834: bangun file-graph, `nx.simple_cycles(length_bound=…)` dengan stop-early `top_n*10`, sort by length, **dedup rotasi** (normalisasi mulai dari elemen terkecil, L807-819), dan lewati edge `type_only`/`deferred`. Pola: **enumerasi siklus terbatas + normalisasi kanonik + guard biaya**.
- **Verdict: SANGAT applicable.** Ini analitik graph murni atas node-link JSON; kita sudah punya read model graph.json + `RelationalGraph` (retrieval.py), jadi dapat ditiru sebagai modul domain baru tanpa menyentuh kontrak.

**`cluster.py` (507 LOC)** — partisi komunitas:
- `_partition()` L106 memilih backend (Leiden native → graspologic → Louvain) — **backend-nya tidak applicable** (deps + non-determinisme relatif), tetapi **kontraknya** applicable: id komunitas stabil (0 = terbesar), split komunitas raksasa (`_split_community` L394), hub exclusion + `ambiguous_scale` L233-260 (AMBIGUOUS edge diturunkan bobotnya), `cohesion_score()` L412 (edges/(n·(n-1)/2), **self-loop dibuang** L419-428), `label_communities_by_hub()` L185 (**label deterministik tanpa LLM**: hub degree tertinggi, tie-break id, suffix `()` dibuang), `community_member_sigs()` L212 (sha256(sorted members) 16 char — fingerprint keanggotaan), `remap_communities_to_previous()` L434 (greedy one-to-one overlap, id baru deterministik), `label_still_applies()` L485 (label dipertahankan hanya bila sig sama atau overlap mayoritas ketat di KEDUA sisi).
- **Verdict: applicable pada level desain.** Kami tiru *semantik determinisme + stabilitas label antar generasi*, ganti mesin partisinya dengan **label propagation murni-Python dengan urutan kanonik** (tanpa scikit/graspologic, tanpa random tak-terkontrol).

**`affected.py` (393 LOC)** — reverse reachability:
- `affected_nodes()` L244-332: BFS mundur terbatas `depth`, filter relation allowlist (`DEFAULT_AFFECTED_RELATIONS`), **member-seeding** (kalau seed class, method-node-nya ikut jadi seed tapi bukan hit, L256-270), **stepping stone** untuk override method (L286-296), hit membawa `via_file`/`via_location` dari **edge dict yang lolos filter** (L325-330). `resolve_seed()` L151 = resolusi query→node dengan preferensi file-node.
- **Verdict: applicable** — kami sudah punya `affected` (Sub-50, reverse BFS depth [1,6] cycle-safe). Yang **belum** diambil: *member/stepping-stone seeding* dan *provenance hop* (`via_*`) sebagai metrik analitik (bukan perubahan kontrak).

### 1.2 Ekspor & visualisasi

**`export.py` (1.432) + `exporters/` (1.006)** — keluarga format:
- `to_json()` L287 (node-link kanonik + sorted + `built_at_commit`), `to_cypher()` L547 (**DB-sink → excluded**), `to_obsidian()` L755 (vault per-node markdown, manifest proteksi note, `_cap_filename` L604 cap 200 **byte** + hash 8 char saat truncate, `_obsidian_safe_stem`, dedup filename), `to_canvas()` L1108, `to_graphml()` L1287, `to_svg()` L1364, `_strip_xml_illegal()` L583 (buang C0 control yang membuat `nx.write_graphml` abort — pelajaran penting: 1 label buruk membatalkan seluruh ekspor).
- `exporters/html.py` (781): `to_html()` L508 dengan **satu dokumen self-contained** — `_html_styles()` L32 (CSS tema terang/gelap via CSS vars), `_html_script()` L153 (viewer vanilla: pencarian, panel info, daftar tetangga, legenda), `_hyperedge_script()` L86; guard `MAX_NODES_FOR_VIZ=5000` + env override (L17-30).
- `exporters/base.py`: `COMMUNITY_COLORS` (10 warna kategorikal dipakai HTML+SVG+Obsidian) — **nilai literal ini adalah materi tersalin** bila kita contek; lihat §2.
- **Verdict: applicable pada ide & disiplin**, bukan pada kode: (a) **setiap format punya pass sanitasi/cap sendiri** sebelum tulis; (b) viewer = satu file tanpa CDN; (c) filename cap berbasis BYTE. Yang kita tambahkan di luar Graphify: **DOT, Mermaid, CSV, dan layout statis tanpa JS**.

**`wiki.py` (455)** — `to_wiki()` L304: satu artikel per komunitas (`_community_article` L121) + artikel god-node (`_god_node_article` L202) + `_index_md` L248, semua link antar-artikel di-resolve (`_md_link` L65, `_cross_community_links` L110), filename di-cap (`_safe_filename` L39).
- **Verdict: applicable & bernilai tinggi** untuk kita: "buku" knowledge per domain/komunitas dapat dibaca manusia tanpa Hermes. Modifikasi: kita generate per-domain (P1..P7) + per-komunitas, seluruhnya artifact generasi (bukan SoT).

**`report.py` (408)** — `generate()` L96: laporan markdown dengan **disiplin definisi tunggal**: `_real_node()` (bukan file/concept/rationale) dan `_real_count()` dipakai untuk SEMUA angka yang dilaporkan (thin/shown/total), dengan komentar eksplisit soal bug lama salah hitung (L148-200). `_learning_section()` L65 menyuntik overlay pembelajaran; `_portable_root_label()` L9 membuang path absolut.
- **Verdict: applicable sebagai *pattern* (satu predikat untuk semua angka; tanpa path absolut)** — ini langsung menaikkan kejujuran GRAPH_REPORT.md kita.

### 1.3 Pembelajaran/refleksi (kelas fitur yang paling dekat dengan jiwa produk kita)

**`reflect.py` (882)** — memori → pelajaran:
- `parse_memory_doc()` L104, `load_memory_docs()` L133, `aggregate_lessons()` L364 (bucket per pertanyaan/node, `_decay()` L275 dengan half-life hari, dedup by question L350, `_finalize_sources` L327), `render_lessons_md()` L489, `build_learning_overlay()` L758 (overlay P/M/E-like dari sinyal +/− yang disitasi ulang ke graph, `_provenance_for` L741, `_code_fingerprint` L728, `_content_hash` L717), `lessons_fresh()` L527 (hanya tulis ulang bila berubah).
- **Verdict: applicable sebagai IDE, tidak applicable sebagai kode** (format memori YAML-nya milik Graphify, dan bagian overlay-nya berorientasi kode). Yang kita tiru: **timeline pembelajaran dengan peluruhan waktu + dedup by pertanyaan/konteks + "fresh-only write"** — dipetakan ke P/M/E kita (yang sudah punya decay di scoring §9) menjadi **seri waktu P/M/E per node/domain**.

### 1.4 Query/stats/path di `serve.py` (3.007 LOC; hanya sub-bagian applicable)

- `_compute_idf()` L370, `_node_search_text()` L416, `_score_query()` L568, `_query_graph_text()` L1402 (matcher + traversal + budget render), `_path_search_graph()` L1908, `_shortest_path_text()` L1956 (arah default, **ambiguitas endpoint → warning bila selisih top vs runner-up <10%**, L1990-2000), `_tool_graph_stats()` L2444 (nodes/edges/communities + **distribusi confidence** + baris staleness `built at commit` vs HEAD), resource `graphify://stats`/`god-nodes`/`surprises`/`audit` (L2593-2598).
- **Verdict: sebagian besar sudah diadopsi** (SUB-33/SUB-50: matcher, path, god-nodes, resource pola). Yang belum: **statistik kaya + laporan staleness/manifest** sebagai artifact, dan ambiguitas-warning sebagai *metrik kualitas matcher* (bukan pesan teks).

### 1.5 Diagnostik & util (pola kecil yang murah ditiru)

- `diagnostics.py` (422): `diagnose_extraction()` L156 / `diagnose_file()` L313 — sidik jari edge kanonik (`_canonical_edge` L45, `_exact_signature` L71), hitung **varian duplikat** (`_variant_group_count` L94), `_count_extra` L90; output `format_diagnostic_json` L345 / `format_diagnostic_report` L363.
- `paths.py` (593): `write_text_atomic` L188, `write_json_atomic` L216, `write_text_atomic_if_changed` L193 (**tulis hanya bila berubah** — sudah kita punya), `restore_arc_direction` L546, `load_node_link_graph` L565, `disambiguate_ambiguous_candidates` L367 (path-proximity winner L307) — ide "penyelesaian ambiguitas kandidat dengan aturan proximity" berguna untuk curation label kita.
- `file_slice.py` (249): `slice_boundaries()` L160 — pemotongan teks pada batas wajar (ide berguna untuk artifact per-halaman wiki/timeline).
- `watch.py`/`cache.py`/`build.py`/`dedup.py`: **sudah diadopsi** (rows 4–21 matriks fitur) — tidak ada penambahan ATM di sini.

### 1.6 Modul yang dinilai TIDAK applicable (dengan alasan, agar denominator jujur)

| Modul | LOC | Alasan tidak applicable |
|---|---|---|
| `extract.py`, `extractors/*`, `detect.py`, `symbol_resolution.py`, `*_resolution.py`, `cross_repo_*`, `scip_ingest.py`, `cargo_introspect.py`, `pg_introspect.py`, `interface_dispatch.py`, `semantic_cleanup.py` | ~33K | Ekstraksi AST multi-bahasa + resolusi simbol: produk kita bukan code-search; inti pengetahuan = dokumen/event. (Sudah exclusion resmi di matriks fitur §4.) |
| `llm.py`, `prs.py`, `hooks.py`, `install.py`, `transcribe.py`, `google_workspace.py`, `mcp_ingest.py`, `manifest_ingest.py` | ~11K | Backend model/provider, PR/`gh`, hook host, media/transkripsi, ingest eksternal — melanggar batas tanpa-AI/tanpa-network. |
| `serve.py` (bagian PR/tools ke-3), `cli.py`, `__main__.py`, `rcfile.py`, `watch.py` | ~9K | Permukaan CLI/watch Graphify spesifik repo; kita punya CLI/HTTP/MCP sendiri dengan kontrak beku. |
| `tree_html.py`, `callflow_html.py` | 2.6K | Navigasi kode (call flow/tree) — bukan artefak pengetahuan. |
| `global_graph.py`, `multigraph_compat.py` | 413 | Merge lintas-repo (out of scope, single-writer corpus) & kompat multigraph (kita simple-graph, row 39). |
| `affected.py` bagian `format_affected`, `report.py` bagian `--obsidian`, `wiki.py` link resolver kode | — | Rendered text kode-navigasi; kita hanya ambil *semantik*nya. |

**Ringkasan AMATI:** permukaan applicable nyata ≈ **9–10K LOC** di 11 modul; sisanya 76K LOC adalah ekstraksi kode + model + orkestrasi repo yang memang di luar produk kita. Gap breadth kita karena itu **bukan** "kurang meniru Graphify", melainkan **kurang membangun fitur deterministik di domain pengetahuan**. Rencana §3 dibangun dari kesimpulan itu.

---

## 2. Kepatuhan lisensi (wajib, dari operator)

**Fakta yang diverifikasi (`/root/src/graphify`):**
- `LICENSE` = Apache License 2.0 (teks lengkap); `LICENSE-MIT` = MIT, "Copyright (c) 2026 Safi Shamsi"; `NOTICE` = "Graphify — Copyright 2026 Safi Shamsi and the Graphify contributors… licensed under the Apache License, Version 2.0… Portions… contributed under the MIT License prior to the relicensing".
- Dual **Apache-2.0 OR MIT** → kita bebas memilih Apache-2.0; kewajiban Apache-2.0 §4: sertakan salinan lisensi, **pertahankan NOTICE**, tandai file yang diubah.
- Status repo kita (fresh): `pyproject.toml` → `license = "Apache-2.0"`, `license-files = ["LICENSE", "NOTICE"]`; `NOTICE` sudah menyebut Graphify + Safi Shamsi + "no Graphify source code is copied". **Arahnya sudah benar.**

**Analisis kepatuhan per kelas fitur (§3):**

| Kelas fitur | Materi yang diambil | Risiko hukum | Tindakan wajib |
|---|---|---|---|
| F-A1..F-A3, F-B2, F-B3, F-C1 (analitik: centrality, komponen, LPA, siklus, diff) | **Algoritma/ideas** (degree, betweenness, k-core, label propagation, simple-cycle enumeration). Ide & algoritma publik **tidak berhak cipta**; hanya *ekspresi* (kode/komentar) berhak cipta. | Sangat rendah — **asalkan tidak ada baris kode, docstring, nama helper privat, atau komentar Graphify yang disalin** | Tulis ulang dari nol: nama modul/kelas/fungsi berbeda, struktur argumen kita, dokumentasi kita sendiri. **Larang** menyalin komentar/`#`-narasi Graphify (contoh: komentar panjang di `cluster.py` L412-428, `report.py` L148-200) — itu ekspresi. |
| F-B1, F-B4 (eksportir DOT/Mermaid/CSV/GraphML/SVG) | **Format file** standar (DOT, Mermaid, CSV, GraphML, SVG) + ide urutan-kanonik | Rendah — format adalah spesifikasi publik | Implementasi dari spesifikasi format; JANGAN mengangkat template string Graphify (mis. `MERGE (n:{ftype} …)` di `to_cypher` L547-581) walau serupa. |
| F-B5 (HTML viewer statis) | Ide UI (pencarian, panel tetangga, legenda), palet warna | **Tinggi** — CSS/JS/HTML adalah ekspresi berhak cipta | **Wajib desain ulang total**: markup, CSS, JS vanilla, palet warna **milik kita sendiri**. `COMMUNITY_COLORS` (`exporters/base.py`) & `_html_styles()` (35 KB `html.py`) **dilarang disalin**; pilih palet sendiri atau (jika identik kebetulan) atribusi eksplisit di NOTICE. |
| F-B6 (wiki/book export) | Struktur "artikel per komunitas + index" | Rendah–sedang | Struktur/output markdown kita sendiri; tidak ada template Jinja/format Graphify yang diangkat. |
| F-D (timeline P/M/E, stats) | Ide laporan time-series & peluruhan | Rendah | Rumus & rendering kita sendiri (sudah ada di scoring §9); tidak menyalin `reflect.py` renderer. |
| Dependency `graphifyy==0.9.95` (pinned) | Distribusi biner/source dipakai sebagai library | Wajib: **pertahankan NOTICE Graphify** dalam distribusi kita bila kita membundel/vendor-nya | Kita **tidak** mem-bundel; kita consumen via dependency → kewajiban NOTICE tetap dipenuhi lewat `NOTICE` repo + metadata dependency `pyproject.toml`/`uv.lock` (dan NOTICE sudah menyebutnya). Tambahkan baris versi pin (`graphifyy==0.9.95`, `graphify_adapter`) agar atribusi dapat diaudit. |

**Rekomendasi struktur atribusi (final):**
1. `LICENSE` repo tetap **Apache-2.0** (teks penuh, sudah ada) — pilihan dari dual-license Graphify tidak memaksa apa pun, tetapi menyelaraskan karena kita memakai + memodifikasi karya Apache-2.0-lisensi (Graphify) dan mempertahankan NOTICE-nya.
2. `NOTICE` repo (sudah ada) — perkuat dengan: (a) nama & URL upstream yang benar, (b) pin versi `graphifyy==0.9.95` yang diobservasi, (c) pernyataan eksplisit *"no source code copied; all adaptations re-implemented"* (sudah ada), (d) **daftar modul Graphify yang idenya diadaptasi + titik masuk `file:line`** (tabel §3 kolom "sumber ide") — traceability = bukti kepatuhan sekaligus bukti kejujuran riset, (e) klausa MIT-portion: bila kelak ada materi yang dianggap berasal dari kontribusi era-MIT, sertakan `LICENSE-MIT` Graphify di direktori `third_party/graphify/`.
3. `third_party/graphify/{LICENSE,LICENSE-MIT,NOTICE}` — opsional tapi murah: salin hanya **berkas lisensi** (bukan kode) agar distribusi kita self-contained secara lisensi.
4. **Guard CI baru**: skrip `scripts/license_guard.py` (bagian dari F-E1) — (i) memverifikasi `NOTICE` masih memuat string "Graphify" + "Safi Shamsi" + pin versi; (ii) memverifikasi tidak ada header/frasa khas Graphify muncul di `src/` (mis. `"moved verbatim from graphify/"`, `"generated by /graphify"`); (iii) memverifikasi `pyproject.toml` `license-files` mencakup NOTICE. Nyata, murah, dan menutup risiko "copy tak sengaja".
5. **Aturan tegas untuk semua implementer ATM**: tidak ada `cp`/`sed` dari `/root/src/graphify`; dilarang mengambil docstring, komentar, nama privat (`_…`), atau konstanta literal Graphify; setiap PR ATM menyertakan baris "origin: idea from <file:line>; implementation original".

---

## 3. TIRU–MODIFIKASI — peta fitur baru untuk kita

**Aturan eksposur (berlaku semua fitur):** kontrak retrieval v2 (14 operasi, Task 3A/Sub-50) **beku — tidak ada tool/verb ke-15**. Setiap fitur baru mengalir lewat salah satu dari 4 kanal yang sudah ada:
- **ART** = artifact baru di direktori generasi (dihitung & divalidasi oleh read-model validator; masuk manifest + hash),
- **REP** = seksi baru di `GRAPH_REPORT.md` (dihitung validator dengan predikat tunggal, pola `report.py` §1.2),
- **REV** = sinyal baru yang masuk `knowledge.review`/blok `best_actions|recommendations|unnecessary_actions` (kontrak respons tidak berubah bentuknya),
- **OPS** = subcommand CLI operasional (`export`, `analytics`) yang **tidak** menyentuh 14 operasi knowledge dan tidak dibuka ke MCP.

Setiap fitur: nama · sumber ide (Graphify file:line) · modifikasi arsitektur kita · LOC src (est) · test fn (est) · value pengguna · kanal.

### Wave A — Analitik graph deterministik (domain + artifact)

| ID | Fitur | Sumber ide | Modifikasi ke arsitektur kita | src | test | Value pengguna | Kanal |
|---|---|---|---|---|---|---|---|
| F-A1 | `analytics/centrality.py` — suite sentralitas deterministik (degree, betweenness aproksimasi berbenih-tetap + guard `k`, closeness/harmonic terbatas, PageRank iterasi tetap urutan kanonik) | `analyze.py:112` (degree ranking), `analyze.py:513-522` (betweenness `k=min(100,n)`, `seed=42`) | Modul domain baru: input = read model dari SQLite (bukan nx graph mentah); output **skor terkuantisasi 12 desimal (string)** seperti kontrak skor §9 — tanpa float bocor; tiap hasil dipersistenkan sebagai bagian artifact generasi content-addressed; tidak ada API publik baru. | 1.300 | 130 | Menemukan "node paling berpengaruh" per domain P1–P7 & bridge antar domain: dasar kurasi & review | ART `analytics.json` + REP |
| F-A2 | `analytics/components.py` — komponen terhubung (lemah/kuat), titik artikulasi, bridge, k-core, daftar "pulau pengetahuan" | `analyze.py:568-583` (isolated nodes), pola konektivitas nx | Deterministik penuh (ordered BFS/Tarjan iteratif, tie-break id); klasifikasi node terisolasi kita = node tanpa evidence & tanpa relasi valid; hasil → **kandidat review** (bukan skor) | 850 | 85 | Menemukan node yatim (dokumen belum terhubung) — langsung menaikkan kualitas korpus | ART + REV |
| F-A3 | `analytics/communities.py` — komunitas via **label propagation murni-Python** + sig keanggotaan sha256 + remap antar generasi + label deterministik (hub degree, tie-break id) | `cluster.py:185,212,233,394,412,434,485` | Ganti mesin partisi (Leiden/graspologic) dengan LPA berurutan kanonik + `PYTHONHASHSEED=0` + batas iterasi; **id komunitas internal** (row 28), publikasi = sig + label + cohesion; remap memakai overlap greedy persis-semantik (bukan kode) Graphify; tidak ada dependency baru | 1.600 | 160 | Pengelompokan topik otomatis tanpa AI; label stabil antar rebuild → diff bermakna | ART `communities.json` + REP |
| F-A4 | `analytics/cycles.py` — deteksi siklus relasi `depends_on`/`contradicts`/`supersedes` (bounded, dedup rotasi, guard biaya) | `analyze.py:720-834` | Enumerasi siklus pada **relasi pengetahuan** (bukan import kode), length bound + stop-early + normalisasi rotasi; hasil = temuan kontradiksi melingkar → review | 550 | 60 | Mendeteksi kontradiksi/lintasan logika antar node — nilai langsung untuk kualitas pengetahuan | ART + REV |
| F-A5 | `analytics/bridges.py` — "surprising connections" versi pengetahuan: edge antar-domain (P1↔P7 dsb) & antar-komunitas, skor kejutan deterministik | `analyze.py:151-180,246,324,387` | Skor kejutan kita sendiri: berbasis (jarak komunitas, kelangkaan tipe relasi, kebaruan bukti) — **bukan** `_surprise_score` Graphify; urutan & tie-break kanonik | 650 | 70 | Menemukan keterkaitan tidak terduga antar disiplin — insight bernilai tinggi | ART + REP |
| F-A6 | `analytics/review_signals.py` — katalog sinyal review (edge/low-confidence, node terisolasi, komunitas kohesi rendah, evidence basi, node tanpa provenance) + diversifikasi kuota round-robin + flag `low_confidence` | `analyze.py:475-618` | Katalog sinyal kita (mengacu kehidupan nyata P/M/E: cooldown, hysteresis §10); keluaran = item `knowledge.review` dengan reason codes + sumber+versi (kontrak §13.2 sudah mensyaratkan itu) | 750 | 85 | Review jadi berbasis sinyal, bukan feeling; terhubung ke scheduler deterministik | REV |

### Wave B — Eksportir multi-format (adapter keluar, artifact generasi)

| ID | Fitur | Sumber ide | Modifikasi | src | test | Value | Kanal |
|---|---|---|---|---|---|---|---|
| F-B1 | `exporters/dot.py` — Graphviz DOT kanonik (sorted node/edge, label disanitasi, atribut komunitas/warna deterministik) | `export.py:1287` (GraphML), `export.py:1364` (SVG) sebagai *kelas fitur* "format graph" | Format standar DOT; penulis string sendiri; warna dari palet kita; cap ukuran artifact | 480 | 85 | Render grafis via alat apa pun (graphviz) untuk README/deck | ART `graph.dot` |
| F-B2 | `exporters/mermaid.py` — Mermaid flowchart (batas node, elision eksplisit bila > N) | ide "format teks grafik" dari kelas eksportir yang sama | Struktur kita: subgraph per domain P1–P7; elision ditandai (tidak menyembunyikan) | 420 | 75 | Diagram langsung tempel ke Markdown/GitHub — visual kebanggaan tanpa AI | ART `graph.mmd` |
| F-B3 | `exporters/tabular.py` — `nodes.csv` + `edges.csv` (RFC 4180, escaping benar, UTF-8 BOM opsional) | `diagnostics.py` sebagai pola "keluaran untuk analisis lanjutan" | Kolom kita (id, domain, level, P/M/E, U, versi, status, degree…); tanpa field rahasia; deterministik byte | 380 | 65 | Analisis spreadsheet/BI oleh operator; interoperabilitas | ART |
| F-B4 | `exporters/graphml_svg.py` — GraphML + SVG statis, dengan `strip_xml_illegal` (buang C0 control) & cap filename byte | `export.py:583-631` (`_strip_xml_illegal`, `_cap_filename`), `export.py:1287,1364` | Implementasi sendiri; guard XML illegal kita (kita sudah punya sanitizer di `security.py`) | 800 | 95 | Format pertukaran akademik/Gephi + gambar vektor untuk dokumen | ART |
| F-B5 | `exporters/html_view.py` — viewer statis **satu file, tanpa CDN/JS eksternal**: pencarian (index tertanam), panel info node (P/M/E, bukti, versi), daftar tetangga, legenda domain, tema terang/gelap | `exporters/html.py:17-30,32,86,153,508` | **Desain ulang total** (§2): markup/CSS/JS/palet milik kita; layout dari mesin layout kita sendiri (F-B7); render server-side (tanpa fetch, tanpa eval); semua data tertanam sebagai JSON kanonik + escaping ketat | 1.700 | 160 | "Visual kebanggaan": grafik formasi node (task visual SUB-58 memakai ini) | ART `graph.html` (upgrade) |
| F-B6 | `exporters/book.py` — ekspor "buku" per domain + per komunitas: `book/index.md`, `book/P1..P7.md`, `book/C*.md` (link antar-artikel ter-resolve, filename di-cap) | `wiki.py:39,65,110,121,202,248,304` | Satu file per halaman (bukan 1 direktori sembarang): daftar halaman **terdaftar eksplisit di manifest** supaya validator tetap fail-closed; struktur bab kita (P1..P7 → node → bukti → skor) | 950 | 105 | Korpus jadi bisa dibaca manusia & di-commit sebagai docs — nilai nyata | ART (set halaman terdaftar) |
| F-B7 | `viz/layout.py` — mesin layout gaya force-directed deterministik murni-Python (seed tetap, urutan iterasi kanonik, jumlah iterasi tetap, kvantisasi koordinat) | ide "posisi node untuk render" dari `exporters/html.py`/`export.py:1364` | Tidak memakai random global: RNG ber-seed eksplisit + urutan node kanonik; koordinat dibulatkan agar byte-stabil | 1.200 | 120 | Visual formasi node (README) yang **reproducible** — tanpa JS di runtime | dipakai F-B4/F-B5 |
| F-B8 | `exporters/orchestrator.py` — batch ekspor + registry format + validasi round-trip per format + entri manifest (nama, hash, cap) | pola `ARTIFACT_NAMES`/hash + `export.py` orkestrasi `--formats` | Registry kita; tiap format punya validator round-trip (parse kembali → assert struktur) sehingga artifact cacat gagal-closed sebelum aktivasi | 700 | 75 | Menjamin semua artefak ekspor benar & ter-hash; satu titik perluasan | ART + manifest |

### Wave C — Diff, timeline, statistik (kemampuan yang Graphify tidak punya dalam bentuk ini)

| ID | Fitur | Sumber ide | Modifikasi | src | test | Value | Kanal |
|---|---|---|---|---|---|---|---|
| F-C1 | `analytics/generation_diff.py` — diff antar dua generasi (node/edge tambah/hapus, edge berbalik, perubahan skor P/M/E, perubahan komunitas & label) + ringkasan deterministik | `analyze.py:621-719` (`graph_diff`, handle edge terbalik) | Diff berbasis **kunci kanonik + versi node** (kita punya `node_version`); ditambah dimensi skor P/M/E (Graphify tidak punya); artifact `DIFF.md` untuk generasi terbaru vs sebelumnya | 1.050 | 110 | "Apa yang berubah sejak kemarin" — audit & trust; wajib untuk korpus yang hidup | ART + REP |
| F-C2 | `analytics/timeline.py` — timeline pembelajaran P/M/E: seri waktu per node/domain dari event log append-only (perubahan skor, bukti masuk, level naik/turun, utilization bin terpilih), peluruhan & dedup by context | `reflect.py:275,364,489,527,758` (decay, aggregate, render, fresh-only) + `report.py:65` (learning section) | Sumber data = **event log SQLite** (SSOT), bukan overlay file; agregasi deterministik dengan Decimal & urutan kanonik; rendering md + JSON + SVG sparkline (F-B7) | 1.350 | 140 | Menunjukkan pembelajaran berjalan (nilai inti produk) — bahan visual SUB-58 & README | ART `timeline.json`/`TIMELINE.md` + REP |
| F-C3 | `report/report_v2.py` — GRAPH_REPORT.md kaya: distribusi confidence, thin/shown dengan **predikat tunggal**, per-domain ringkasan P/M/E+U, staleness (manifest vs CURRENT), daftar sinyal review teratas | `report.py:9,65,96-200`, `serve.py:2444-2478` (`graph_stats` + commit staleness) | Semua angka lewat satu predikat (pola jujur report.py) tapi dihitung dari SQLite/read model kita; staleness kita = `source_knowledge_high_watermark` vs manifest (bukan git HEAD) | 850 | 90 | Laporan yang tidak bisa "bohong soal dirinya sendiri" — kejujuran operasional | REP + ART |
| F-C4 | `analytics/health.py` — skor kesehatan korpus + temuan (node junk, arc menggantung, label duplikat, evidence tanpa provenance, kontradiksi tanpa resolusi, komunitas kosong) | `diagnostics.py:45,71,94,156,313` (edge kanonik, varian duplikat, diagnose) | Klasifikasi junk kita (validator sudah punya `_junk_node_reasons`); hasil → temuan bergaya audit (severity + bukti), fail-closed untuk temuan berat | 900 | 95 | Menjaga korpus tetap bersih seiring pertumbuhan; masukan langsung ke backup/rollback | ART + REV |
| F-C5 | `analytics/query_trace.py` — jejak penjelasan retrieval: term yang dipakai, IDF, kandidat peringkat, pemotongan kuota, jalur traversal, alasan penolakan — sebagai artifact (bukan perubahan respons) | `serve.py:370,416,568,1402,1956` (IDF/score/traversal; warning ambiguitas L1990-2000) | Kita tidak mengubah bentuk respons query (kontrak beku); jejak ditulis ke artifact audit generasi + ringkasan agregat (metrik kualitas matcher: tingkat ambiguitas, no-match) → observability | 900 | 90 | Debugging & kalibrasi ranking dengan bukti, bukan dugaan | ART + OPS |

### Wave D — Operasional, retensi, dan penguatan kualitas (murah, menutup risiko)

| ID | Fitur | Sumber ide | Modifikasi | src | test | Value | Kanal |
|---|---|---|---|---|---|---|---|
| F-D1 | `ops/export_cli.py` — subcommand CLI `export`/`analytics` (menulis artifact & mencetak ringkasan; **bukan** operasi knowledge ke-15; tidak diekspos ke MCP/HTTP knowledge) | kelas permukaan CLI `cli.py` (format subcommand) | Validasi argumen ketat, semua path lewat containment `resolve_within`, output ke stderr terstruktur | 650 | 70 | Operator bisa menghasilkan artifact tanpa menjalankan server | OPS |
| F-D2 | `ops/retention.py` — kebijakan retensi generasi & GC artifact deterministik (keep N + pinned + audit tiap penghapusan; tidak pernah menyentuh SoT) | `paths.py:188-259` (atomic write), pola manifest generasi kita | Kapasitas terbatas, hapus hanya generasi non-CURRENT/non-pinned yang tidak direferensikan backup, dengan audit event | 800 | 80 | Disk tidak tumbuh tanpa batas saat analitik/ekspor makin banyak | OPS |
| F-D3 | `analytics/subgraph_export.py` — ego-net/ego-graf per domain atau per node (JSON+Mermaid) untuk README/deck | `export.py` bagian `--scope`/canvas | Bounded (N node, depth), kanonik, terdaftar di manifest | 600 | 65 | Bahan visual spesifik (mis. "P7 Level Profesional") | ART + OPS |
| F-D4 | `quality/property_suite.py` (tests) — properti analytics & eksportir: komutativitas input, determinisme 3 seed, idempotensi ekspor, round-trip format, invariant cap | `docstring` disiplin Graphify + kontrak §9 kita (property tests sudah ada untuk scoring) | Diperluas ke modul baru; hypothesis dipakai hanya di test (bukan runtime) | 0 (test-only) | 150 | Menjamin determinisme byte-identik untuk 8+ format baru — harga kepercayaan | tests |
| F-D5 | `quality/license_guard.py` + hook CI (§2 butir 4) | kepatuhan lisensi | Skrip mandiri + entri CI; gagal-closed bila NOTICE hilang atau frasa Graphify muncul di src | 200 | 25 | Menutup risiko salin tak sengaja; bukti kepatuhan di CI | OPS/CI |

### Agregat estimasi (bukan hasil build)

| Wave | src LOC (est) | test fn (est) |
|---|---|---|
| A (analitik core, 6 fitur) | 5.700 | 590 |
| B (eksportir & visual, 8 fitur) | 6.630 | 780 |
| C (diff/timeline/stats, 5 fitur) | 5.050 | 525 |
| D (ops/retensi/quality, 5 fitur) | 2.250 | 390 (+150 test-only) |
| **Total** | **≈19.6K** (+ 4K deviasi implementasi nyata → **20–24K**) | **≈2.285K fn** → setelah dedup/densifikasi realistis **1.6–2.0K fn** |

Kontrol aritmetika (dijalankan sebagai perhitungan, bukan estimasi kepala):
- **Target atas** (+25K src, +2K test fn): src 42.904 → dim 1 = **49.8%**; test fn 3.368 → dim 2 = **51.4%**; agregat dengan dim 3–6/9/10 = 100 dan dim 7 = 100, dim 8 = 88 → (49.8+51.4+600+100+88)/10 = **88.9%**; dengan dim 8 → 95 (PyPI/installer diperbaiki) → **89.6%**; dim 8 = 100 → **90.1%**.
- **Target bawah** (+20K src, +1.5K fn): 37.904/86.216 = **44.0%**; 2.868/6.559 = **43.7%**; agregat (44+43.7+600+90+88)/10 = **86.6%**.
- **Rentang jujur: 87–90%.** ≥90% mensyaratkan sekaligus: breadth pada target atas, dim 7 naik ke 100 (matrix Python 3.10–3.14 + pr-management/pi-guard) **dan** dim 8 ≥ ~99 (PyPI trusted publishing berhasil + installer + changelog). Rencana ini mengusulkan GM-1 (tutup G7a) & GM-2 (tutup G8a) sebagai paket paralel non-LOC agar garis itu benar-benar terlewati — bukan diklaim di atas kertas.
- Catatan: dim 1/2 dihitung absolut (formula SUB-38/56 tetap), sehingga kenaikan LOC/fungsi test **adalah** satu-satunya jalan menaikkan agregat; tidak ada rekayasa formula yang diperbolehkan.

---

## 4. PRIORITAS (value/effort, urutan implementasi)

Prinsip urutan: **(1) nilai pengguna dulu, (2) fitur yang memperkuat fitur lain lebih awal (visual & report bergantung analitik), (3) risiko determinisme/kontrak diselesaikan sebelum volume bertambah.**

| Urut | Paket | Fitur | Value | Effort | Justifikasi |
|---|---|---|---|---|---|
| 1 | **Analitik dasar + report jujur** | F-A1, F-A2, F-A6, F-C3 | Tinggi | S–M | Menghasilkan nilai langsung (kurasi, pulau pengetahuan, review berbasis sinyal) sambil menegakkan disiplin "satu predikat untuk semua angka". Semua fitur lain (visual, diff, timeline) membaca output ini. |
| 2 | **Komunitas & siklus** | F-A3, F-A4 | Tinggi | M | Label & sig komunitas adalah fondasi diff (F-C1), book (F-B6), dan reviewer. Siklus kontradiksi adalah temuan berkualitas tinggi yang tidak dimiliki Graphify untuk domain pengetahuan. |
| 3 | **Timeline P/M/E** | F-C2 | **Tertinggi** (inti jiwa produk) | M | Menunjukkan pembelajaran; bahan SUB-58 + README bilingual. Bergantung event log (sudah ada) → bisa paralel dengan 2. |
| 4 | **Ekspor teks ringan** | F-B1, F-B2, F-B3 | Sedang | S | Murah, cepat menghasilkan "visual kebanggaan" awal + interoperabilitas. |
| 5 | **Layout + HTML viewer** | F-B7, F-B5 | Tinggi (aset README) | L | Setelah analitik & layout deterministik siap; wajib desain ulang total untuk lisensi. |
| 6 | **Diff & health** | F-C1, F-C4, F-C5 | Tinggi | M | Diff membutuhkan komunitas+versi (paket 2); health memakai validator yang sudah ada; trace menutup observability. |
| 7 | **Book & format berat** | F-B6, F-B4, F-B8 | Sedang–tinggi | M | Book & GraphML/SVG bernilai publikasi; orkestrator+round-trip menjaga semua artifact benar. |
| 8 | **Ops, retensi, kepatuhan** | F-D1, F-D2, F-D3, F-D5, F-D4(berjalan sepanjang) | Sedang | S–M | Retensi wajib sebelum volume artifact membesar; license guard + property suite mengawal seluruh gelombang. |

**Saran eksekusi TDD & audit:** tiap paket = 1 task (brief → TDD RED→GREEN → gates `pytest/ruff/pyright/uv lock/bench` → recovery doc), sesuai §12 spec. Gate tambahan khusus gelombang ini:
1. **Determinisme bentuk baru**: tiap artifact baru wajib lulus uji "3 seed + 2 urutan input → byte identik" dan "rebuild → artifact hash identik".
2. **Kontrak beku terbukti**: uji regresi `test_mcp_server.py::test_exactly_ten_tools…` + pin 14 operasi tetap hijau **tanpa** modifikasi; tidak ada artifact baru yang bocor ke MCP resources kecuali yang disengaja & berizin.
3. **Cap & fail-closed**: setiap artifact baru punya cap sendiri (bukan menaikkan `ARTIFACT_MAX_BYTES` 64 KiB diam-diam); artifact melebihi cap → gagal-closed bertipe, read lama tetap hidup.
4. **Read-model validator diperluas**: format baru wajib punya validator (F-B8) + `graph.dot`/`mmd`/`csv`/`book/*` masuk manifest & hash set; validator harus lulus "unknown schema fail-closed".
5. **Lisensi**: `license_guard` hijau + tinjauan manual sampel kode (tidak ada CSS/JS/palet/docstring Graphify).

---

## 5. Batas & risiko (harus dipertahankan sepanjang gelombang)

1. **Tanpa AI/LLM/provider/network di runtime** — semua fitur di §3 murni algoritmik (BFS/DFS, Tarjan, label propagation, iterasi matriks, penulisan teks). Tidak ada dependency baru di runtime; `hypothesis` hanya di test. Grafik HTML **tidak boleh** memuat CDN/font/JS eksternal, dan **tidak boleh** `fetch()` ke mana pun.
2. **Determinisme** — urutan iterasi kanonik, `PYTHONHASHSEED=0`, RNG ber-seed eksplisit (analitik & layout), koordinat/skor terkuantisasi, JSON kanonik, tanpa waktu/durasi di dalam artifact yang di-hash.
3. **SQLite tetap SSOT & append-only** — analitik/timeline/diff/hasil ekspor adalah **turunan**; hanya dibaca dari event log/read model, tidak pernah menulis ke tabel domain; artifact = projection, tidak pernah sumber kebenaran.
4. **Kontrak beku** — 14 operasi retrieval v2 + 10 operasi inti tidak berubah; tidak ada tool/verb/field baru pada MCP/HTTP knowledge. Semua eksposur lewat ART/REP/REV/OPS (§3 aturan eksposur).
5. **Ukuran artifact & sanitasi** — semua label/text lewat `security.sanitize_text`; cap per-artifact eksplisit; filename di-cap byte; XML-illegal dibuang (pelajaran `export.py:583`).
6. **Risiko "analitik jadi kosmetik"** — setiap modul analitik **wajib** punya konsumen nyata: dirender di REP/ART/REV/visual, atau ia tidak dibangun (anti-padding). Ukuran: tiap fitur punya minimal 1 bukti pemakaian di laporan/README/timeline.
7. **Risiko drift dari Graphify** (pin 0.9.95): kita tidak memanggil fungsi Graphify baru; dependensi tetap `graphifyy` untuk loader/penerjemah read model yang sudah diadopsi saja.
8. **Risiko lisensi** — ditutup oleh §2 (NOTICE, license guard, larangan verbatim).

---

## 6. Praktik terbaik yang dipakai sebagai acuan (dari bacaan, tanpa mengimpor kode)

- **Format & standar publik** (tidak berlisensi khusus): Graphviz DOT language, Mermaid flowchart syntax, CSV RFC 4180 (escaping kutip/CRLF), GraphML spec (XML 1.0 chars), SVG 1.1 statis.
- **SSOT & determinisme**: satu penulis serialisasi per root; manifest content-addressed + pointer atomik (sudah kita punya); "tulis hanya bila berubah" (idempotensi, `paths.py:193` sebagai ide, sudah kita implementasi); canonical JSON (sorted keys) untuk hash.
- **Analitik**: PageRank/betweenness dengan **guard biaya + aproksimasi berbenih** (pelajaran `analyze.py:513`), k-core sebagai peringkat pentingnya hub, label propagation = LPA dengan urutan kanonik (praktik standar literatur komunitas, tanpa random global).
- **Diff & identitas**: kunci kanonik (u,v,relasi) + normalisasi rotasi siklus + penanganan arah (`_src`/`_tgt` pola) + tie-break leksikografis — pelajaran `analyze.py:621`.
- **Kejujuran metrik**: satu predikat untuk setiap angka yang dilaporkan (`report.py:148-200` pola) — langsung kita adopsi di F-C3.
- **Pelajaran bug Graphify yang kita hindari**: (a) satu label XML-illegal membatalkan seluruh ekspor → strip lebih dulu; (b) filename berbasis karakter memecah limit 255 byte → cap byte + hash; (c) `thin+shown` salah hitung karena dua definisi "real node" → satu definisi; (d) self-loop pada kohesi menaikkan skor >1 → buang self-loop; (e) edge terbalik terhitung 2× di diff → bandingkan arah eksplisit; (f) ekspor graf besar menggantung → bound + env/CLI limit eksplisit. Semua ini kita pin sebagai test di F-D4.

---

## 7. Cara mengukur hasil (agar klaim tidak overclaim)

1. Setelah setiap paket: `find src -name '*.py' | xargs wc -l` dan `grep -rc 'def test_' tests` **fresh**, serta `pytest -q` exit code, `ruff`, `pyright`, `uv lock --check`, `bench check`. Angka dimasukkan ke `parity-remeasure` berikutnya.
2. Klaim kenaikan hanya boleh menyebut angka fresh + commit SHA; rentang estimasi di §3 ditandai sebagai estimasi sampai ada build.
3. Setelah Wave A–D: jalankan ulang formula 10-dimensi SUB-56 dengan metode identik; ekspektasi jujur **87–90%**, ≥90% hanya jika G7a/G8a juga ditutup.
4. Bukti beban "bukan padding": setiap fitur menunjuk satu artifact/REP/REV/visual yang benar-benar dibuat + 1 baris nilai pengguna di README/verification.md.

---

## 8. Yang TIDAK dikerjakan (agar tak melanggar batas)

Ekstraksi AST multi-bahasa, backend model/provider, transkripsi/media, DB-push (Neo4j/FalkorDB), PR/`gh`, hook/installer host, merge lintas-repo, navigasi kode (callflow/tree), tool/verb ke-15, perubahan bentuk respons kontrak, penyimpanan nilai turunan analitik sebagai sumber kebenaran, dan penyalinan kode/CSS/JS/palet/docstring Graphify.