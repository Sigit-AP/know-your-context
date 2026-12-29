# L1 — TODO: yang sudah selesai, dan yang tersisa (global → spesifik)

Dokumen ini satu-satunya tempat daftar kerja. Alasan tiap tugas **tidak** diulang di sini:
kendala dirujuk lewat ID ke [`l1-02`](l1-02-blockers.md), kekurangan lewat ID ke
[`l1-03`](l1-03-defects.md). Aturan siklus: `docs/plans/LEVEL-LOOP-V4.md` §3.

Status: `[x]` selesai · `[~]` berjalan · `[ ]` belum · `[!]` terhalang (dengan sebab).

---

## Bagian A — Sudah selesai (dengan bukti, bukan klaim)

### A.1 Instrumen ukur

| ID | Selesai | Bukti |
|---|---|---|
| T-0.1 | Segmen SWE-bench-Lite 300 instance, 12 repo, gold ada 300/300 | `verify_segment.py` exit 0; digest `88b16689…` |
| T-0.2 | Pre-registrasi sebelum pengukuran | `preregistration-swebench-localization.md`, timestamp 16:39:38Z |
| T-0.3 | Runner + adapter 3 produk, 108 sel | `bench/institutional/swebench.py` |
| T-0.4 | Verifier independen | `verify_swebench.py` → VERDICT: PASS, exit 0 |
| T-0.5 | Tiga cacat instrumen diperbaiki (output-root, timeout 300 s, gold sebagai `str`) | ledger L-020 |
| T-0.6 | Metrik primer dipindah ke file localization (keputusan diskor) | `decision-l1-primary-metric.json`, GOOD 86 / BAD 28 / Net +58 |

### A.2 Cacat produk yang ditemukan dan diperbaiki

| ID | Selesai | Bukti terukur |
|---|---|---|
| T-0.7 | Plafon `max_nodes`/`max_edges` diturunkan dari ukuran input | pohon 107.539 node, exit 0 (sebelumnya ditolak di 65.576) |
| T-0.8 | Cacat orde-dua: resolusi plafon hanya di cabang `max_refs == 0` | resolusi sekarang tanpa syarat |
| T-0.9 | `nodes.node_id` tidak terindeks → full scan tiap intern | 15,5207 ms → **0,0172 ms** (902×), plan `SEARCH … COVERING INDEX` |
| T-0.10 | Migrasi v10 + registry + rollback | 209 test lulus |
| T-0.11 | Retry sweep commit per ref → batch | 1.284 ms → **73 ms** / 2.000 ref (17,5×) |
| T-0.12 | Intern cache per run (bukan baca seluruh tabel per batch) | 7 test determinisme |
| T-0.13 | Trim-loop kuadratik → satu build + binary search | 93 build/302 ms → 8 build/15,7 ms pada sphinx |
| T-0.14 | Agregasi skor per file (lever H) | MRR 0.2004 → 0.2137, p 0.931 → **tidak menutup gap**, tetap terpasang |

### A.3 Pengukuran dan pelajaran

| ID | Selesai | Bukti |
|---|---|---|
| T-0.15 | Run-1 tiga produk | MRR graphify 0.3765 · codegraph 0.3158 · KYC 0.2004 |
| T-0.16 | Run-2 KYC dengan H | MRR 0.2137, recall 0.4722, n=35 |
| T-0.17 | Koreksi diagnosis saya sendiri (window 128 vs `max_edges`) | ledger L-022, L-023 |
| T-0.18 | Koreksi diagnosis "gold tidak pernah jadi kandidat" | L-022: daftar dipotong di k |
| T-0.19 | Ledger L-019…L-026 ditulis | `docs/frameworks/LEDGER.md` |
| T-0.20 | Level gate mekanis (10 syarat) | `tools/level_gate.py`, 9 test |

**Hitungan: 20 tugas selesai.**

---

## Bagian B — TODO global (6 grup)

| ID | Tujuan | Menutup | Kelas | Prioritas |
|---|---|---|---|---|
| **G1** | Tutup gap kandidat: gold harus masuk himpunan kandidat | K-1 | A | **1 · [~] berjalan** |
| **G2** | Tutup gap peringkat: gold yang ditemukan harus naik | K-2 | A/B | **2 · [~] berjalan** |
| **G3** | Buktikan tidak ada trade-off tersembunyi | D-1, D-2, D-3 | A | 3 |
| **G4** | Buat window pengukuran certifiable | K-3 | C/E | 4 |
| **G5** | Tutup minus ledger (review independen, instrumentasi) | K-4, D-6, D-7 | A | 5 |
| **G6** | Higiene gate: suite penuh, lint, flaky | D-9 | A | 6 |

G1 dan G2 sedang berjalan paralel (riset + prototipe di `scratch/`, tanpa perubahan `src/`).
Semua pekerjaan minor dipindahkan ke [`l1-07-minor-backlog.md`](l1-07-minor-backlog.md).

Urutan ini **tidak boleh dilompati**: G1 dan G2 adalah satu-satunya yang menaikkan syarat
1–3. G3–G6 membuat klaimnya bisa dipercaya, tapi tidak membuat KYC menang.

---

## Bagian C — Pecahan spesifik tiap TODO global

### G1 — Gap kandidat (K-1) · prioritas 1

| ID | Tugas spesifik | Definisi selesai | Depends |
|---|---|---|---|
| T-1.1 | Simpan `len(ranked)` penuh + posisi gold di luar top-10 | kolom baru di raw JSONL; run-2 bisa dijawab "gold ada di peringkat N atau tidak ada" | — |
| T-1.2 | Ukur funnel per instance: file → node → kandidat → collapse → top-10 | tabel funnel untuk 35 instance; setiap instance punya angka di tiap tahap | T-1.1 |
| T-1.3 | Pisahkan dua kelas kegagalan: (a) gold bukan kandidat, (b) kandidat tapi peringkat >10 | jumlah instance per kelas, tidak boleh tumpang tindih | T-1.2 |
| T-1.4 | Riset sumber kandidat alternatif yang **bukan** body-text (agar artifact tetap menang) | minimal 3 hipotesis dengan mekanisme + biaya byte masing-masing | T-1.3 |
| T-1.5 | Prototipe hipotesis teratas pada 5 instance gagal | recall@10 sebelum/sesudah + biaya token/latensi/byte; kill criterion ditulis sebelum ukur | T-1.4 |
| T-1.6 | Build + test bila prototipe lolos | RED→GREEN dikutip; `ruff`/`pyright` 0 pada file tersentuh | T-1.5 |
| T-1.7 | Ukur ulang 35 instance + statistik sesuai pre-registrasi | MRR/recall/Cliff/p/Holm baru, dibandingkan ke 0.2137 | T-1.6 |

**Kill criterion G1:** bila dua hipotesis berturut-turut menaikkan recall < 1 instance,
hentikan jalur itu dan tulis pelajaran — jangan mencoba hipotesis ketiga dari keluarga yang
sama.

### G2 — Gap peringkat (K-2) · prioritas 2

| ID | Tugas spesifik | Definisi selesai | Depends |
|---|---|---|---|
| T-2.1 | Ukur mengapa codegraph 0.6502 vs KYC 0.4399 pada himpunan yang sama | analisis 18 instance yang keduanya temukan: apa bukti yang dipakai codegraph dan KYC tidak | — |
| T-2.2 | Uji hipotesis "bukti teks (docstring/signature) yang KYC tidak simpan" | pengukuran: berapa dari 18 instance gold punya docstring yang menyebut istilah issue | T-2.1 |
| T-2.3 | Bila terbukti: desain kanal teks berbiaya byte mendekati nol (bukan index penuh) | keputusan §5 diskor GOOD/BAD/Net, kill criterion ditulis | T-2.2 |
| T-2.4 | Prototipe + ukur dampak artifact **dan** MRR bersamaan | dua kolom: MRR delta dan artifact delta; tidak boleh salah satu disembunyikan | T-2.3 |
| T-2.5 | Metrik tingkat simbol (gold symbol, bukan hanya gold file) | metrik baru dihitung untuk 3 produk pada 35 instance | T-2.1 |

**Kill criterion G2:** bila kanal teks menaikkan MRR tetapi membuat artifact kalah dari
salah satu lawan, lever ditolak — sama seperti L-017, tanpa negosiasi ulang ambang.

### G3 — Bukti tanpa trade-off tersembunyi (D-1, D-2, D-3)

| ID | Tugas | Definisi selesai |
|---|---|---|
| T-3.1 | Jalankan RepoBench di bawah H | MRR@10 baru vs 0.3535; delta dilaporkan di baris verdict, bukan catatan kaki |
| T-3.2 | Simpan skor kandidat di raw RepoBench agar bisa dihitung ulang offline | run berikutnya bisa mengevaluasi perubahan urutan tanpa run baru |
| T-3.3 | Tambah metrik "gold file anywhere in full list" | menggantikan D-1 untuk run berikutnya |

### G4 — Window certifiable (K-3)

| ID | Tugas | Definisi selesai |
|---|---|---|
| T-4.1 | Ukur sumber ketidakstabilan (cold-start per blok vs host drift) | profil 3 run berturut, `max/min` ≤ 1.15 atau sebabnya terbukti |
| T-4.2 | Bila perlu: naikkan jumlah probe/repetisi, bukan ambang | ambang **tidak** diubah; jumlah sampel yang naik |

### G5 — Minus ledger (K-4, D-6, D-7)

| ID | Tugas | Definisi selesai |
|---|---|---|
| T-5.1 | Reviewer independen untuk verdict L1 (sesi/agen terpisah tanpa akses ke keputusan) | satu verdict tertulis yang tidak berasal dari penyusun brief |
| T-5.2 | Instrumentasi kepatuhan framework (bukan audit manual) | angka kepatuhan bisa direproduksi perintah, bukan dibaca manual |

### G6 — Higiene gate (D-9, D-10)

| ID | Tugas | Definisi selesai |
|---|---|---|
| T-6.1 | Tangkap nama test yang gagal pada suite penuh | log menyimpan `FAIL:` lengkap, bukan tersaring |
| T-6.2 | `ruff check src tests tools bench` → 0 temuan (30 pre-existing) | exit 0 atau daftar pengecualian tertulis per file |
| T-6.3 | `pytest -q tests/` penuh selesai tanpa OOM | exit code + hitungan, dijalankan tanpa benchmark paralel |
| T-6.4 | Commit berkas ambang (`levels.py`, `test_levels.py`) | tracked di git, sehingga syarat 10 punya baseline diff yang bisa diaudit |

---

## Bagian D — Papan status ringkas

| Grup | Selesai | Total | % |
|---|---|---|---|
| A — pekerjaan sudah selesai | 20 | 20 | 100 % |
| G1 kandidat | 0 | 7 | 0 % |
| G2 peringkat | 0 | 5 | 0 % |
| G3 bukti | 0 | 3 | 0 % |
| G4 window | 0 | 2 | 0 % |
| G5 minus ledger | 0 | 2 | 0 % |
| G6 higiene | 0 | 3 | 0 % |

Beban tersisa: **22 tugas**. Yang menentukan L1: **12 tugas pertama** (G1+G2).

→ Rencana pengguna yang mengikat urutan ini: [`l1-05-plan.md`](l1-05-plan.md)
→ Perintah untuk tiap definisi selesai: [`l1-06-evidence.md`](l1-06-evidence.md)
