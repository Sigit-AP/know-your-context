<div align="center">

[🇬🇧 English](README.md) | **🇮🇩 Bahasa Indonesia**

# Know Your Context

**Konteks untuk agent, dibangun di atas tiga pilar — pengetahuan multi-modal, kecerdasan kode deterministik, dan memori teraudit. Semua lokal. Tanpa model di dalam.**

[![CI](https://github.com/Sigit-AP/know-your-context/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Sigit-AP/know-your-context/actions/workflows/ci.yml)
[![Python 3.14](https://img.shields.io/badge/python-3.14-blue)](https://www.python.org/)
[![Lisensi: Apache 2.0](https://img.shields.io/badge/Lisensi-Apache%202.0-blue)](LICENSE)

</div>

## Daftar Isi

- [Kenapa](#kenapa)
- [Instalasi](#instalasi)
- [Mulai Cepat](#mulai-cepat)
- [Benchmark](#benchmark)
- [Fitur Utama](#fitur-utama)
- [Web View](#web-view)
- [Cara Kerja](#cara-kerja)
- [Referensi CLI](#referensi-cli)
- [MCP Tools](#mcp-tools)
- [Konfigurasi](#konfigurasi)
- [Keamanan](#keamanan)
- [Development](#development)
- [Benchmark Kompetitif](#benchmark-kompetitif)
- [Lisensi](#lisensi)

## Kenapa

Agent membaca ulang dokumen yang sama di setiap sesi dan membayar harga token
penuh untuk itu. Lebih buruk lagi, apa yang dipelajari agent hari ini hilang
besok — tidak ada yang dinilai, berversi, atau teraudit.

Know Your Context adalah memori yang memperbaiki keduanya. Ia menjawab dari graph
lokal, bukan dari korpus mentah (**terukur: 466× lebih sedikit token pada korpus
campuran 52 file**), setiap jawaban membawa provenance dan id audit, dan store
berperilaku seperti disk — tulisan langsung mendarat dan lolos auto-review
pasca-tulis yang wajib dan deterministik, dengan rollback byte-exact.

Batasannya keras dan ditegakkan saat runtime: tidak ada model, embedding, atau
panggilan provider di dalam. AI tetap di sisi agent. Ini bagian yang tidak
pernah menebak.

> Agent dengan model vision tidak dikunci keluar: mereka membaca gambar atau
> PDF hasil scan di sisi mereka, lalu men-submit hasil ekstraksi lewat kontrak
> `submit_extraction` — terikat hash file sumber, bertanda `agent-extracted`,
> disaring oleh auto-review deterministik. Produknya sendiri tidak pernah
> memanggil model.

Know Your Context memberi agent konteksnya dari tiga pilar:

- **Knowledge** — pengetahuan multi-modal lintas domain: markdown, PDF,
  teks biasa, dan gambar atau dokumen hasil scan lewat ekstraksi agent
  eksternal (kontrak `submit_extraction`).
- **Code intelligence** — pemahaman kode deterministik: ekstraksi AST,
  symbol lookup, call hierarchy, lintas 33 bahasa.
- **Auditable memory** — memori pembelajaran yang deterministik, ternilai,
  berversi, dan rollback-exact. Pilar ini milik kita; belum ada yang lain
  mengirimkannya.

## Instalasi

**Butuh:** Python 3.14

Paket saat ini bernama `know-your-context` (console script
`know-your-context`). Paket ini belum ada di PyPI:
`pypi.org/pypi/know-your-context/json` mengembalikan 404. Satu-satunya
distribusi yang terbit adalah `know-your-soul` 0.3.0, rilis sebelum rename
yang masih membawa modul `know_your_soul` dan perintah `know-your-soul`.
Sampai rename itu terbit, pasang dari source:

```bash
git clone https://github.com/Sigit-AP/know-your-context.git
cd know-your-context
uv sync --frozen
.venv/bin/know-your-context --version    # know-your-context 0.3.0
```

Kernel ekstraksi Rust bersifat opsional. Instalasi tanpa toolchain Rust otomatis
fallback ke extractor Python — kedua engine menghasilkan graph yang byte-identik
(dibuktikan oleh test).

## Mulai Cepat

```bash
# catat pengetahuan (teraudit, ternilai)
know-your-context --store demo.sqlite3 log-event \
  '{"node_id":"n1","parent_id":"p1-root","domain":"P1",
    "summary":"Selalu verifikasi sebelum mengklaim selesai",
    "provenance":["context://demo"],"source_version_id":"demo-v1"}'

know-your-context --store demo.sqlite3 rebuild
know-your-context --store demo.sqlite3 query \
  '{"purpose":"verify before claiming done","token_budget":400}'

# ingest kode dan dokumen (tulisan disk-mode, kontrak v3/v5)
know-your-context ingest-directory ./my-project
know-your-context watch ./my-project --interval 2

# lihat semuanya
know-your-context webview                 # web view interaktif, loopback + token
know-your-context serve --daemon          # superpower server 50-agent
know-your-context report                  # god nodes, koneksi mengejutkan, pertanyaan
know-your-context diagnose                # self-check, exit code mencerminkan kesehatan
```

## Benchmark

Semua angka berasal dari suite benchmark yang ter-commit dan reproduksibel di
`bench/`. Setiap suite deterministik; suite yang butuh dataset atau CLI
kompetitor menyebutkannya di deskripsinya.

**Reduksi token** (`bench/tokens/`, korpus campuran ter-pin, estimator beku):

| Ukuran korpus | File | Token mentah | Token per jawaban | Reduksi | Cakupan rubric |
|---|---|---|---|---|---|
| Kecil | 6 | 8.940 | 321 | 27,9× | 100% |
| Sedang | 26 | 62.442 | 320 | 195,4× | 87% |
| Besar | 52 | 151.606 | 325 | **466,4×** | 97% |

**Retrieval memori** (`bench/memory/`, dataset LOCOMO asli, diunduh dan
diverifikasi sha256 saat run pertama, 5.882 turn / 1.982 pertanyaan): recall@10
= **0,5433** pada sampel 300 pertanyaan ber-seed, **0,5419** pada seluruh
1.982.

**Retrieval kode pada repo nyata** (`bench/codebase/`, psf/requests + chalk +
tree-sitter-python ter-pin): symbol lookup **15/15 top-1**, call hierarchy
**7/7 eksak** terhadap ground truth terverifikasi manual. 120 file yang
ditolak pipeline dicatat beserta alasannya, tidak disembunyikan: 119 ekstensi
tak terdaftar (`.yml`, `.png`, file `license` tanpa ekstensi) dan satu
`FILE_TOO_LARGE` (`src/parser.c`).

**Beban multi-agent** (50 agent, 16 operasi campuran, terukur): group commit
menaikkan throughput tulis **7,04×**, spammer 10× memangkas throughput agent
sopan 14,2% (85,8% tetap tersimpan), kill -9 di tengah burst kehilangan **nol**
tulisan yang ter-ack.

**Algoritma graph** (`bench/institutional/`, gaya GAPBS/LDBC-Graphalytics):
**8/8 kernel yang tersedia lolos** kebenaran terhadap implementasi referensi.
BFS dan SSSP dilaporkan sebagai skipped dengan alasan tertulis, bukan dinilai
nol.

**Kompetitif** (`bench/competitive/`, head-to-head lawan codegraph dan graphify
pada korpus ter-pin yang sama): lihat bagian di akhir file ini.

## Fitur Utama

**Deterministik di bagian yang penting.** Input sama menghasilkan ukuran artifact,
jumlah halaman, dan isi pengetahuan terurut yang sama, setiap run — di dua engine
ekstraksi (Rust + Python), lintas proses, lintas hash seed. Store juga membawa audit
ledger tamper-evident (timestamp, invocation id), jadi lima tabel provenance berbeda
secara desain dan byte file-nya *tidak* identik — tidak mungkin identik tanpa
memalsukan provenance. Kalau ukuran, jumlah halaman, atau angka pengetahuan berubah,
inputnya yang berubah.

**Ingestion pengetahuan.** Markdown structure-aware, text layer PDF, dan teks
biasa. PDF hasil scan ditandai jujur (`no_text_layer`), tidak dipalsukan, dan
agent dengan model vision men-submit ekstraksi gambar/scan lewat
`submit_extraction` — terikat hash, ter-auto-review, terbatas di tier
`agent-extracted`.

**Code intelligence.** Tiga puluh tiga bahasa pemrograman via tree-sitter:
kernel Rust di jalur panas dan fallback Python byte-identik menutup sisanya.
Symbol lookup FTS5, call hierarchy, dan retrieval berbudget token di atas
graph yang dihasilkan.

**Hierarki yang mengenal dirinya.** Node primary memegang tanggung jawab
tunggal, turun ke kedalaman arbitrer, dan terhubung ke primary lain lewat
bridge. Graph memberitahumu kapan subtree anak butuh perbaikan — sebagai
proposal, tidak pernah menulis ulang diam-diam.

**Tulisan disk-mode, ter-auto-review.** Tulisan langsung mendarat — tanpa
antrian approval. Setiap perubahan lolos auto-review pasca-tulis yang wajib
(kontrak v5): verifikasi round-trip plus pemindaian deterministik untuk prompt
injection, secret, dan markup aktif. Reject dikompensasi append-only; verdict
tercatat di audit trail. Alur approval lama kembali dengan
`KNOW_YOUR_CONTEXT_MANUAL_GATES=1`.

**Ekstraksi eksternal, bertingkat jujur.** Agent men-submit ekstraksi
vision/LLM lewat `submit_extraction`: terikat sha256 file sumber, bertanda
`agent-extracted` dengan plafon confidence lebih rendah, dan dikoroborasi atau
dikontradiksi agent lain.

**Superpower server.** Satu daemon detached per store melayani hingga 50 agent:
read pool di atas snapshot WAL, writer tunggal dengan group commit, token bucket
per-agent, jalur weighted-fair-queuing, session lease, graceful drain, dan stop
bereskalasi (graceful → forced → SIGKILL + pembersihan artifak).

**Analitik dan laporan.** PageRank, HITS, Katz, Louvain, cycles, bridges, skor
kesehatan — plus laporan komposit (god nodes, koneksi mengejutkan dengan
penjelasan terstruktur, suggested questions yang terbukti bisa dijawab).

**Tiga belas format ekspor.** DOT, Mermaid, CSV, GraphML, GEXF, Cytoscape, D3,
SVG, TGF, adjacency, node index, HTML, dan buku markdown per domain. Setiap
artifak lolos validasi round-trip dan cek cap, dan setiap run mencetak sha256,
ukuran, dan versinya sendiri di ringkasan JSON perintahnya.

## Web View

`know-your-context webview` menjalankan viewer loopback-only (token di URL, cookie
sesi setelah load pertama, anti DNS-rebinding, tanpa CORS). Empat belas tab:

<p align="center">
  <img src="docs/assets/screenshots/tab-graph.png" alt="Tab Graph: layout radial interaktif" width="860"/>
</p>

| Tab | Isinya |
|---|---|
| Graph | Kanvas interaktif — pan/zoom/klik untuk detail node (skor, provenance) |
| Search | Pencarian simbol FTS5 dengan filter `kind:`/`lang:`, plus mode browse |
| Activity | Stream event langsung dengan filter level/agent dan node lease aktif |
| Analytics | Centrality, communities, bridges atas graph live |
| Code Intel | Callers, callees, impact, dependency path, co-change, pelanggaran boundary |
| Proposals | Jurnal auto-review: verdict pass/reject, saran split, sinyal review |
| Debt | Antrian knowledge debt dan burn-down-nya |
| Extractions | Submission ekstraksi eksternal dan status koroborasinya |
| Metrics | Hitungan store, latensi per operasi, kapasitas publish, skor kesehatan |
| Audit | Log event berantai-hash (teredaksi), verify chain, ledger health/debt/experience |
| Exports | Bundle subgraph dan node in-memory dari store live |
| Contracts | Permukaan operasi beku: empat belas ops plus adendum v3/v4/v5 |
| System | Segmen: Health (self-check, 7 tanpa proyeksi sampai 11 dengan proyeksi), Store (tabel, versi skema), Ops (profil hardware, relearn gate, kill switch, config, route API) |
| Setup | Progres instalasi dan lifecycle webview on/off |

<p align="center">
  <img src="docs/assets/screenshots/tab-analytics.png" alt="Tab Analytics" width="700"/>
</p>

## Cara Kerja

```
sumber (kode, dokumen, pengetahuan) ──▶ extractor (kernel Rust / fallback Python)
                                        │  deterministik, terbatas, fail-closed
                                        ▼
                          event store SQLite (append-only, berantai-hash)
                                        │  skema v6, WAL
                                        ▼
                  proyeksi (read model) ──▶ retrieval + analitik + ekspor
                                        │
              superpower server: 50 agent, jalur, kuota, group commit
```

Tulisan langsung mendarat sebagai event teraudit (disk-mode, kontrak v5).
Auto-review pasca-tulis yang wajib memverifikasi setiap perubahan — round-trip
baca-ulang plus pemindaian deterministik injeksi/secret/markup aktif; reject
dikompensasi append-only. Rollback memulihkan hash dan skor persis seperti
sebelum apply. Alur proposal/approval lama tetap tersedia lewat
`KNOW_YOUR_CONTEXT_MANUAL_GATES=1`.

## Referensi CLI

| Perintah | Fungsi |
|---|---|
| `query` / `get-node` / `get-subtree` | Baca graph pengetahuan (berbatas token) |
| `path` / `explain` / `affected` / `god-nodes` | Verb traversal dan analisis |
| `log-event` / `record-outcome` / `evaluate` / `review` | Siklus tulis + penilaian |
| `propose-improvement` / `apply-improvement` / `rollback` | Alur mutasi + rollback |
| `ingest-file` / `ingest-directory` / `ingest` | Ingestion kode/dokumen (kontrak v3/v5, disk-mode) |
| `submit-extraction` / `extraction review\|approve\|reject` | Ekstraksi agent eksternal (kontrak v4/v5) |
| `watch` | Watcher polling, re-ingestion incremental |
| `export` / `analytics` / `report` / `debt` | Format, metrik dalam, laporan komposit, antrian debt |
| `codeintel` | Query code-intelligence dalam: callers, callees, impact, path, co-change, boundary |
| `provenance` | Verifikasi rantai provenance lima tautan sebuah node |
| `serve --daemon\|--proxy\|--socket\|--http` | Superpower server + adapter |
| `daemon` / `capability` / `lease` | Kontrol daemon, token capability per-agent, node lease |
| `webview` | Web view interaktif |
| `setup` / `doctor` | Instalasi first-run; diagnostik environment dan integritas yang dalam |
| `config` / `metrics` / `diagnose` | Tooling ops (konfigurasi berlapis, metrik, self-check) |
| `lifecycle` / `watchtower` / `migrate` | Retensi dan kompaksi, rollup status banyak store, migrasi skema |
| `backup` / `restore` / `health` / `relearn-scan` / `relearn-apply` | Durabilitas, probe kesehatan, dan alur relearn |

## MCP Tools

MCP server mengekspos empat belas operasi knowledge beku (`knowledge_query`,
`knowledge_get_node`, … sampai `knowledge_god_nodes`) plus
`knowledge_ingest_file`, `knowledge_ingest_directory` (v3), dan
`knowledge_submit_extraction` (v4). Setup dengan Hermes:
[docs/integration/hermes.md](docs/integration/hermes.md).

## Konfigurasi

Berlapis: defaults → file TOML → environment variable (`KNOW_YOUR_CONTEXT_*`) →
flag CLI. `config describe` mencetak setiap key dengan provenance-nya; secret
teredaksi di semua permukaan. Kill switch tersedia untuk setiap optimasi
(`KNOW_YOUR_CONTEXT_NO_GROUP_COMMIT`, `KYS_DISABLE_RUST_KERNEL`, …).
`KNOW_YOUR_CONTEXT_MANUAL_GATES=1` mengembalikan alur tulis ter-gate approval
lama (kontrak v4); default-nya adalah disk-mode (kontrak v5).

## Keamanan

- Batas no-AI ditegakkan saat runtime: paket provider/vector gagal-tertutup,
  socket keluar ditolak, dan MCP server menolak start bila menemukan kredensial
  provider di environment-nya.
- Host allowlist di setiap request, perbandingan key dalam waktu konstan, body
  dibatasi, secret teredaksi, path terkurung.
- CI menjalankan bandit dan pip-audit sebagai gate blocking di setiap push.

## Development

### Kontrak agen (baca dulu)

`AGENTS.md` di root repo adalah kontrak operasional yang selalu aktif untuk
setiap agen — parent, sub-agen, maupun bot CI. Di dalamnya tertanam empat
framework dan invariant repo yang mengalahkan pertimbangan kepraktisan:

- **Karpathy** — pikir sebelum menulis kode, sederhana dulu, perubahan bedah,
  eksekusi berbasis tujuan (`docs/frameworks/karpathy.md`).
- **Superpowers** — reproduksi → diagnosis → perbaiki → verifikasi → review;
  hanya output perintah yang dikutip yang sah sebagai bukti selesai.
- **Matt Pocock** — diff terkecil yang benar, ikuti gaya sekitar, test mengunci
  perilaku bukan struktur internal.
- **PM** — tujuan, cakupan, Definition of Done, risiko, dan kebijakan blocker
  fail-closed ditulis sebelum pekerjaan dimulai.

Framework hidup sebagai file, bukan skill on-demand: `docs/frameworks/` memuat
satu dokumen per framework, plus `LEDGER.md` — catatan append-only atas
kegagalan nyata dan aturan yang lahir darinya. Setiap aturan bisa dilacak ke
satu entri ledger.

Kepatuhan mekanis ditegakkan, bukan diasumsikan:

```bash
uv run python tools/framework_gate.py docs/frameworks/records/<task>.json
# exit 0 = prasyarat terpenuhi, 1 = pelanggaran (disebut beserta aturannya),
# 2 = record tidak valid
```

Gate memeriksa bahwa sebuah task menyatakan Definition of Done yang terukur,
membuktikan tiap item dengan perintah, mengakui item gagal dengan entri ledger,
tetap di dalam cakupan yang dideklarasikan, mereproduksi kegagalan sebelum
memperbaikinya, dan tidak pernah menghapus atau diam-diam melewati test. Gate
tidak menilai kualitas — ia menolak mensertifikasi prasyarat mekanisnya.

```bash
uv sync --frozen
uv run pytest -q                 # 16.648 test
uv run pyright
uv run ruff check
uv run python bench/run.py run   # 24/24 diterima
```

Jalankan pytest dari checkout bersih: file `tests/__init__.py` yang nyasar
mengubah import helper gaya-bare di suite ini menjadi error koleksi.

Kernel Rust opsional dibangun dengan [maturin](https://maturin.rs):
`maturin build --release -m kernel-rust/Cargo.toml`.

CI menjalankan gate yang sama di Ubuntu dan macOS, plus bandit, pip-audit, dan
penjaga atribusi lisensi.

<details>
<summary>Kontribusi</summary>

Issue dan pull request diterima. Jalankan seluruh gate dulu. Jangan pernah
menambah dependensi model atau provider — penjaga runtime gagal-tertutup.
Perubahan perilaku kontrak beku hanya lewat versi kontrak baru.

</details>

## Benchmark Kompetitif

`bench/competitive/` menjalankan produk ini, codegraph, dan graphify pada korpus
ter-pin yang sama dengan set query yang sama. Ini loop perbaikan, bukan
papan skor: setiap kelemahan yang ditemukan menjadi perbaikan akar masalah dan
run ulang di level yang sama.

| Path | Isinya |
|---|---|
| `bench/competitive/run.py` | Harness, dengan tiga verb: `check` (self-check tanpa dataset plus discovery sistem), `verify` (integritas dataset ter-pin, didelegasikan ke `bench/codebase`), `run` (pengukuran penuh) |
| `bench/competitive/diff_tasks.py` | Driver differentiator. 11 task menjalankan satu kapabilitas end-to-end terhadap store yang di-seed dari ingest ter-pin: submit ekstraksi, verify audit-chain, rollback byte-exact, apply ber-gate operator, watermark read-your-writes, group-commit burst, retensi teraudit, verify contract-digest, karantina relearn, scan secret, kebijakan review |
| `bench/competitive/results/` | Tiga ledger ter-commit beserta laporan markdown-nya |

Enam task standar (ingest, cold-start, concurrent, crash, determinism, tokens)
berjalan di empat target (fixture, psf/requests, chalk, tree-sitter-python)
pada tiga sistem.

```bash
uv run python bench/competitive/run.py check                    # discovery + self-check
uv run python bench/competitive/run.py verify                   # integritas dataset ter-pin
uv run python bench/competitive/run.py run                      # pengukuran penuh
```

`check` terbukti lolos dari clone baru. `run` keluar dengan kode 1 pada task
`NOT_SUPPORTED` mana pun bila memakai `--strict`; tanpa itu, ledger mencatat
sel tersebut sebagai unsupported.

Status saat ini, dinyatakan apa adanya:

- **Run ter-commit terakhir bertanggal 2026-11-01**
  (`bench/competitive/results/ledger-20261101T174703Z.json`): 162 entri,
  96 `OK` dan 66 `NOT_SUPPORTED`, di 4 target dan 3 sistem. Keenam puluh enam
  entri `NOT_SUPPORTED` itu semuanya sisi lawan pada task differentiator yang
  produk ini dukung.
- **Tidak ada hasil kompetitif baru yang boleh diklaim dari tree saat ini.**
  Gelombang admission L1–L6 berstatus `STAGED_NOT_ADMITTED`
  (`docs/research/admission-wave-current-status.md`): manifest ancestor L4 dan
  tanda tangan admission belum ada, jadi runner wajib gagal sebelum memanggil
  adapter produk mana pun. Sel yang hilang tetap hilang.
- **`5×` / `500%` adalah target per metrik, bukan klaim produk.** Rasio
  terhadap nilai lawan yang nol atau tidak ada tidak punya penyebut, jadi
  rasionya tidak dilaporkan sama sekali.

Harness memerlukan CLI codegraph dan graphify terpasang dan versinya terverifikasi
sebelum satu sel bisa diukur; bila salah satunya tidak ada, sel itu dilewati dengan
perintah instalasi di log, bukan diisi dengan perkiraan.

## Level 1 — posisi sekarang

L1 **terbuka**: 6 dari 10 syarat CLOSED-WON terpenuhi, dan empat yang tidak justru
yang menentukan — KYC peringkat ketiga pada metrik primer (SWE-bench-Lite file
localization, MRR@10: graphify 0.3765, codegraph 0.3158, KYC 0.2137). Efisiensi
bukan masalahnya: KYC menang di artifact (729.088 B vs 773.363 dan 905.445), ingest
wall, query p50, dan RSS ingest.

Rantai level lengkap (L1 → L6, satu dokumen per level, tiap dokumen tertaut ke level berikutnya): [`docs/levels/README.md`](docs/levels/README.md). Semua dokumen: [`docs/INDEX.md`](docs/INDEX.md).

Rincian lengkap — skor, dua kendala kritikal, cacat yang lebih kecil, dan pohon TODO
— ada di [`docs/l1/l1-00-index.md`](docs/l1/l1-00-index.md). Mulai dari sana; setiap
angka di dalamnya bisa direproduksi dari
[`docs/l1/l1-06-evidence.md`](docs/l1/l1-06-evidence.md).

## Koreksi

| tanggal | teks | dikoreksi menjadi | bukti |
|---|---|---|---|
| 2026-11-28 | "Input sama, byte sama, setiap run … lintas hash seed" | deterministik pada **ukuran, jumlah halaman, dan isi pengetahuan terurut**; lima tabel provenance (timestamp, invocation id) berbeda secara desain, jadi byte file tidak identik | `docs/frameworks/LEDGER.md` L-012; tiga hash store kyc berbeda pada satu ukuran di `docs/research/l1-run10-verification.md` |

Catatan lengkap: `docs/research/audit-corrections-2026-11-28.md`.

## Lisensi

[Apache 2.0](LICENSE). Atribusi di [NOTICE](NOTICE).
