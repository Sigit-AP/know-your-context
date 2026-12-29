# L1 — Kendala: kritikal dan minor

Dokumen ini **hanya** mendiagnosis. Angka mentah dirujuk ke [`l1-01`](l1-01-position.md),
perintahnya ke [`l1-06`](l1-06-evidence.md), dan cara menutupnya ke
[`l1-04`](l1-04-todo.md).

Kelas kendala mengikuti `docs/plans/LEVEL-LOOP-V4.md` §4:
**A** = cacat saya · **B** = arsitektur produk (keputusan pengguna) ·
**C** = hardware · **D** = eksternal · **E** = statistik.

---

## Ringkasan

| ID | Kendala | Kelas | Tingkat | Menahan L1? |
|---|---|---|---|---|
| K-1 | 18 dari 35 instance: file gold tidak muncul di top-10 | A | **KRITIKAL** | ya — syarat 1, 2, 3 |
| K-2 | Ketika gold ditemukan, peringkatnya lebih buruk dari codegraph | A | **KRITIKAL** | ya — syarat 1, 2, 3 |
| K-3 | Window P5/P6/P7 tidak certifiable (`max/min` 1.1981 > 1.15) | C/E | **MINOR** | tidak — aritmetika lolos |
| K-4 | 4 minus terbuka di ledger | A | **MINOR** | ya — syarat 5 |

Dua kritikal. Itu jawaban langsung untuk pertanyaan "ada berapa kesalahan".

---

## K-1 — File gold tidak masuk top-10 pada 18 dari 35 instance

**Tingkat: KRITIKAL.** Kelas A (cacat saya, bukan batas hardware atau lisensi).

**Gejala terukur.** KYC menemukan gold di top-10 pada 17/35 (47.2 %). graphify 24/35
(66.7 %). Selisih **7 instance** adalah separuh gap recall.

**Mekanisme, dilacak sampai baris kode.** Bukan peringkat — ini *candidate generation*:

1. Kandidat berasal dari window traversal berbatas `max_edges` (256). Diukur pada lima
   instance: window efektif hanya **1–15 node** (`guards_hit=['max_edges']` di semua
   instance), bukan 128 seperti yang saya duga semula.
2. Gate `primary_root_of` **tidak** mengikat: `gate_blocked_hits = 0`, dan mematikannya
   mereproduksi daftar yang dikirim persis 5/5.
3. Menaikkan `max_nodes` 128 → 1024 **tidak mengubah** window maupun posisi gold, dan pada
   xarray/sphinx/matplotlib justru gagal `MetadataExceedsBudget` (8.458 / 12.070 / 11.911
   token metadata wajib).

Jadi file gold sering tidak pernah menjadi kandidat, dan memperbesar plafon yang salah tidak
menolong. Diagnosis awal saya ("window 128 node terlalu kecil") **salah** dan sudah
dikoreksi di ledger L-023.

**Sebab-akibat.** Karena gold tidak ada di kandidat, berapa pun baiknya peringkat, hasilnya
tetap meleset. Ini menjelaskan kenapa lever pengurutan (L-017, L-018) dan lever agregasi
(H) hanya menghasilkan perubahan kecil: ketiganya bekerja pada himpunan kandidat yang sudah
terlanjur kurang.

**Apa yang **bukan** penyebabnya** (sudah diuji dan disingkirkan):

- pencocokan nama: subset tanpa-nama (n=29) menunjukkan urutan sama;
- gate root primer: inert, 0 blokir;
- plafon `max_nodes`: melepasnya tidak menggeser apa pun;
- ukuran plafon artifact: KYC menang 5.72 % di sel itu.

---

## K-2 — Peringkat terlalu rendah saat gold ditemukan

**Tingkat: KRITIKAL.** Kelas A.

**Gejala terukur.** MRR@10 **dibatasi penemuan** (`MRR | ditemukan`):

| Produk | Ditemukan | MRR \| ditemukan |
|---|---|---|
| codegraph | 18 | **0.6502** |
| graphify | 24 | 0.5490 |
| KYC | 18 | **0.4399** |

KYC dan codegraph menemukan jumlah yang **sama** (18), tapi codegraph menempatkan gold di
peringkat jauh lebih tinggi (0.6502 vs 0.4399). Selisih MRR total vs codegraph (−0.1021)
hampir seluruhnya berasal dari sini, bukan dari recall — **recall@10 keduanya identik
0.4857** pada n=35.

**Mekanisme yang sudah diuji.** Tiga lever peringkat dicoba dan diukur:

| Lever | Hasil | Status |
|---|---|---|
| Body-text index | +0.0267 MRR, Cliff 0.039, p_holm 0.408, **biaya: artifact MENANG→KALAH** | ditolak (L-017) |
| Reranker terlatih | +0.0294 out-of-fold, Cliff 0.0365, p 0.268 | ditolak (L-018) |
| Perbaikan urutan + impor | −0.0007 (inert) | ditolak |
| Agregasi skor per file (H) | MRR +0.0133, **p 0.931** | terpasang, tidak menutup gap |

Keempatnya menyentuh **urutan**, dan keempatnya kecil. Itu konsisten dengan K-1: mengurutkan
ulang kandidat yang salah tidak menghasilkan lompatan.

**Kenapa codegraph bisa 0.6502.** Codegraph menyimpan `docstring + signature` di FTS5
(`bm25(nodes_fts,0,20,5,1,2)`) dan mengindeks seluruh file; KYC menyimpan simbol dan edge.
Pada instance di mana gold **adalah** kandidat, codegraph punya bukti teks yang KYC tidak
punya. Ini bukan hipotesis — sudah diukur di `docs/institutional/l1-blocker-research.md`.

---

## K-3 — Window pengukuran tidak certifiable (MINOR)

**Tingkat: MINOR.** Kelas C/E. **Tidak** menahan L1.

Tiga run berturut-turut gagal ambang stabilitas window: `max/min` 1.1594 · 1.1594 · **1.1981**
terhadap ambang 1.15. Konsekuensinya P5/P6/P7 berstatus INDETERMINATE **walaupun aritmetikanya
lolos** (2.2066 ≤ 3.29 · 469.14 ≤ 685 · 458.64 ≤ 723).

Kenapa minor: syarat CLOSED-WON tidak menyebut tiga probe itu; yang menahan level adalah
K-1 dan K-2. Probe ini akan menjadi kritikal hanya bila L1 hendak ditutup dan `no_open_minus`
menghitungnya.

---

## K-4 — Empat minus terbuka di ledger (MINOR, menahan syarat 5)

**Tingkat: MINOR secara diagnosis, tapi mengikat syarat 5** (`no_open_minus`).

| Minus | Status | Dampak ke L1 |
|---|---|---|
| Framework adherence tidak terinstrumentasi | terbuka | tidak langsung |
| Kualitas keputusan tidak terukur dari artefak | terbuka | tidak langsung |
| Biaya token/waktu per framework tidak diukur | terbuka | tidak langsung |
| Review tidak independen (perencana = penyetuju) | terbuka | **bias struktural** pada verdict |

Yang terakhir paling serius: saya yang menyusun pekerjaan sekaligus menerimanya. Tidak ada
gate di repo ini yang menghapus bias itu. → dibahas di [`l1-03`](l1-03-defects.md) §2.

---

## Yang **bukan** kendala (penting supaya tidak salah kerja)

| Dugaan | Fakta | Bukti |
|---|---|---|
| Hardware kurang untuk L1 | L1 berjalan penuh di 2 core / 3.9 GiB | semua sel run-11 selesai |
| Artifact terlalu besar | KYC **terkecil** dari tiga | 729.088 B |
| Latensi terlalu tinggi | KYC **tercepat** di ingest dan query p50 | 2.54 s / 540 ms |
| Ingest gagal skala repo | diperbaiki: 107.539 node, exit 0 | L-026 |
| Plafon 65.536 node | sudah diturunkan dari ukuran input | L-021 |

Kesalahan kerja yang mungkin terjadi berikutnya: mengejar efisiensi lagi. Efisiensi sudah
menang di semua sel; **satu-satunya jalan menutup L1 adalah kualitas pencarian.**

→ Kekurangan lain yang belum jadi kendala: [`l1-03-defects.md`](l1-03-defects.md)
### Tambahan bukti (2026-12-27) — field `source_file` tidak di-index

Diukur pada 35 instance run-2: **6 query menyebut basename gold verbatim, 3 di antaranya
tetap tidak menemukannya.** Penelusuran sampai akar:

1. node proyeksi tidak punya `file:` id (0 dari 29.756);
2. `node_id` symbol adalah hash (`function:4c0525…`), jadi nama file tidak bisa cocok lewat
   field `node_id`;
3. setiap node membawa `source_file` (29.756/29.756) — **dan field itu tidak di-index**;
   tertulis sengaja di `retrieval.py`: *"provenance and source_file are deliberately never
   read"*.

Prototipe (5 store yang ada): astropy-12907 **9 → 1**, astropy-14365 **3 → 1**, biaya
**0 byte**. Ini **kelas B**: ada test yang mengunci kontrak itu
(`test_ranking_ignores_provenance_and_source_paths`), jadi keputusan ada di pengguna.
Blok skor: `docs/frameworks/records/decision-source-file-index.json` (GOOD 78 / BAD 40 /
Net +38).

→ Rencana menutup K-1/K-2: [`l1-04-todo.md`](l1-04-todo.md)
