# L1 cycle 4 — pemikiran, audit pemikiran, rencana

**Identitas task:** `L1-C4` (cycle 4). **Ambang lulus:** skor profesional ≥ 90 per identitas.
**Tanggal:** 2026-12-27. **Otoritas:** `docs/plans/LEVEL-LOOP-V4.md` §3/§5.

Dokumen ini memuat **pemikiran** (bagian 1–3), **audit atas pemikiran itu** (bagian 4),
**revisi** (bagian 5), lalu **rencana** yang diturunkan darinya (bagian 6–7).
Ini bukan laporan hasil — hasil ada di `docs/institutional/cycle4-results.md`.

---

## 1. Titik awal yang tidak boleh diulang

Empat keluarga lever sudah diukur dan ditolak, semuanya menyentuh **urutan**:

| Lever | Hasil | Kenapa ditolak |
|---|---|---|
| body-text index | +0.0267 MRR | artifact MENANG→KALAH (L-017) |
| reranker terlatih | +0.0294, p 0.268 | tidak signifikan (L-018) |
| urutan + impor | −0.0007 | inert |
| agregasi per-file (H) | +0.0133, p 0.931 | tidak menutup gap (L-024) |
| global candidate pass | R@10 +0.000 | biaya tanpa hasil (L-022) |

Kesimpulan yang saya ambil dari tabel itu: **gap L1 bukan di peringkat, tapi di apakah file
gold pernah lahir sebagai kandidat**, dan **di bukti apa yang tersedia untuk menaikkannya**.

---

## 2. Pemikiran — tiga hipotesis yang belum diuji

### H-A · Tetangga edge (K-1)
Window kandidat hanya 1–15 node karena `max_edges=256` habis lebih dulu (L-023). Tapi store
punya edge `calls`/`imports` yang sudah di-resolve. Kalau file gold adalah **tetangga langsung**
dari file yang sudah menjadi kandidat, ia bisa masuk tanpa menambah satu byte pun.

**Pemikiran kritis:** ini sudah pernah dicoba sebagai *append* dan gagal karena token +39%
(L-027). Yang belum dicoba: **replace**, bukan append — jumlah kandidat tetap, yang terlemah
diganti. Itu mengubah biaya token dari "+39%" menjadi "±0%".

### H-B · Bukti path/nama (K-2)
Kanal teks (docstring) menurunkan MRR dan menambah 16.384 B (L-028). Yang **belum** dicoba:
memakai token path yang **sudah ada** di store — nol byte — tapi hanya untuk file yang
**symbol evidence-nya lemah**. Guard keras: tidak boleh menurunkan satu pun gold yang sudah
rank-1.

**Pemikiran kritis:** kontrol path-token di L-028 menaikkan MRR (+0.0665) tapi menurunkan
tiga rank-1. Guard itu ada persis untuk menutup mode kegagalan tersebut.

### H-C · Yang belum dipikirkan (cadangan)
Kalau A dan B keduanya gagal gate, keluarga berikutnya bukan "urutan" lagi, melainkan
**sumber kandidat ke-2 tanpa teks**: (c1) nama file di dalam teks issue (23% memuat basename
gold verbatim), (c2) test-file proximity (gold sering di sebelah file test yang disebut),
(c3) module path prefix dari nama yang disebut di issue.

**Pemikiran kritis:** (c1) sebenarnya sudah tercakup lexical search KYC. Kalau recall kita
48,6% sementara 23% query menyebut basename verbatim, artinya ada kasus "disebut tapi tetap
tidak ditemukan" — itu **bukan** masalah kandidat, itu bug pencarian. Ini yang harus diperiksa
sebelum menghabiskan siklus pada hipotesis baru.

---

## 3. Pemikiran tentang **jaminan** (bagian yang diminta eksplisit)

Pertanyaan: bagaimana saya **menjamin** hasil ini jujur, bukan AI slop?

| Risiko slop | Jaminan yang dipasang |
|---|---|
| angka dikarang | setiap angka berasal dari JSON mentah yang bisa dihitung ulang; verifier terpisah tidak mengimpor jalur skoring |
| gate dilonggarkan setelah lihat hasil | gate ditulis di `prereg-cycle4.md` **sebelum** run; berkasnya ber-timestamp 03:40:43Z |
| lever "kelihatan bagus" karena sampel dipilih | sampel = 36 instance yang sama dengan run-1/run-2, digest `4bd7e6ae…`; bukan sampel baru |
| baseline tidak sama dengan run-2 | runner **wajib** mereproduksi run-2 top-10; kalau tidak sama → `RuntimeError`, bukan dilanjutkan |
| regresi disembunyikan | `recall@10` per instance adalah gate keras: turun satu instance = kill |
| biaya disembunyikan | token per instance ≤ 105% baseline; byte artifact = 0 (diukur `dbstat` per tabel) |
| angka dibulatkan agar terlihat menang | verdict hanya `shipped` / `killed` / `indeterminate`, tanpa "sebagian" |

---

## 4. Audit atas pemikiran

Audit dilakukan terhadap pemikiran di §2, bukan terhadap hasil.

| # | Klaim dalam pemikiran | Kekurangan yang ditemukan saat audit | Tindakan |
|---|---|---|---|
| 1 | "replace akan menekan token ke ±0%" | **Salah kalau tetangga yang masuk punya banyak simbol.** Kandidat file sama banyak, tapi node per file bisa lebih besar → token bisa tetap naik | gate token ≤105% per instance dipertahankan; kalau gagal, lever kalah, bukan "hampir lolos" |
| 2 | "guard rank-1 melindungi B" | Guard hanya melindungi gold yang **sudah** rank-1; ia tidak menjamin B menaikkan MRR | gate tambahan: bila MRR tidak naik, B tidak di-ship meski semua guard lolos |
| 3 | "H-C (c1) bug pencarian" | Klaim ini **belum diukur**: saya belum menghitung berapa instance yang menyebut basename gold tapi tetap tidak menemukannya | jadi item pertama yang harus diukur sebelum siklus 5; kalau angkanya besar, itu bug, bukan hipotesis |
| 4 | "36 instance cukup untuk klaim" | n=35 berpasangan hanya punya daya untuk \|δ\| ≥ 0.47; efek 0.15 tidak akan terdeteksi | dinyatakan terbuka: hasil kecil = INDETERMINATE, bukan "tidak ada efek" |
| 5 | "audit ini sendiri" | Saya yang menulis pemikiran, audit, dan rencana — satu orang | dicatat sebagai D-6; mitigasi: angka mentah + verifier terpisah; bukan solusi penuh |

---

## 5. Revisi pemikiran (hasil audit)

1. **H-A** dipertahankan, tapi klaim "token ±0%" dicabut → diganti "token harus dibuktikan
   ≤105% per instance, kalau tidak, gagal".
2. **H-B** dipertahankan dengan gate ganda: guard rank-1 **dan** MRR harus naik.
3. **H-C** diturunkan dari "hipotesis cadangan" menjadi **pengukuran wajib lebih dulu**:
   hitung berapa instance yang menyebut basename gold tapi KYC tetap tidak menemukannya.
   Angka itu memutuskan apakah masalahnya bug pencarian atau sumber kandidat.
4. Ditambahkan **satu hal yang belum ada di pemikiran awal**: pengukuran **biaya token per
   kandidat tambahan** (token per file), supaya siklus berikutnya punya angka untuk
   memperkirakan dampak sebelum prototipe.

---

## 6. Rencana kerja yang diturunkan dari pemikiran

### Aspek kerja

| Aspek | Isi | Identitas |
|---|---|---|
| A1 membangun | lever `retrieval_levers.py` (A: replace tetangga, B: rerank path ber-guard) | `L1-C4-A1` |
| A2 mengukur | runner 36 instance, 3 rep, baseline fidelity wajib | `L1-C4-A2` |
| A3 memutuskan | gate keras → verdict per lever | `L1-C4-A3` |
| A4 memeriksa | QC: verifier terpisah, hitung ulang dari JSON mentah | `L1-C4-A4` |
| A5 mencatat | `cycle4-results.md` + LEDGER entry | `L1-C4-A5` |

### Langkah

1. **Pre-flight** — `tests/test_cycle4_levers.py` (7 test), `ruff` bersih. ✅
2. **Smoke 1 instance** — flask, pastikan baseline mereproduksi run-2 top-10. ✅ (fidelity True)
3. **Run 36** — `run_cycle4.py` penuh, resumable per instance.
4. **Verdict** — dari `summary.json`: per gate, per lever.
5. **QC** — verifier membandingkan angka summary dengan JSON mentah.
6. **Catat** — kalau di-ship: build ke `service.py` + test + ukur ulang. Kalau killed: LEDGER.

### Definisi selesai siklus ini

- [ ] 36 record instance ada, status OK atau alasan gagal yang tertulis
- [ ] baseline fidelity True untuk semua instance yang diproses
- [ ] verdict tiap lever keluar dari gate, bukan dari opini
- [ ] verifier terpisah PASS
- [ ] LEDGER entry baru untuk hasil yang menolak/menerima

---

## 7. Rubrik skor profesional per identitas (wajib ≥ 90)

Skor dihitung, bukan dinilai selera. Lima dimensi, 20 poin masing-masing:

| Dimensi | 0–20 | Bukti yang diminta |
|---|---|---|
| D1 kebenaran angka | | setiap angka punya berkas mentah + bisa dihitung ulang |
| D2 kejujuran gate | | gate ditulis sebelum hasil; kill dijalankan |
| D3 kelengkapan | | semua instance dilaporkan; tidak ada yang hilang diam-diam |
| D4 reproduksibilitas | | perintah + exit code ada di dokumen |
| D5 pelajaran | | ada aturan turunan, bukan hanya angka |

**Aturan:** skor < 90 → identitas itu diulang sebelum lanjut. Skor 100 = semua dimensi
penuh dengan bukti yang bisa dijalankan pihak ketiga.


---

## 8. Hasil audit pemikiran → temuan baru (2026-12-27)

Audit §4 memunculkan satu pengukuran wajib (H-C). Hasilnya mengubah gambaran:

| Pengukuran | Angka |
|---|---|
| query yang menyebut basename gold **verbatim** | **6** dari 35 |
| dari 6 itu, gold ditemukan di top-10 | **3** — hanya setengah |
| tanya: kenapa 3 gagal pada kasus termudah? | → lihat di bawah |

### Mekanisme yang ditemukan

1. Node proyeksi **tidak punya** `file:` id (0 dari 29.756). Yang ada: `leaf`, `branch`, `primary`.
2. `node_id` untuk symbol adalah **hash** (`function:4c0525…`), jadi nama file tidak pernah
   cocok lewat field `node_id`.
3. Setiap node membawa **`source_file`** (29.756/29.756) — dan field itu **tidak di-index**.
   Ini tertulis sengaja di kode: *"provenance and source_file are deliberately never read"*.

Jadi nama file hanya bisa cocok kalau kebetulan ada di `label`/`context_tags`. Itu menjelaskan
3 kegagalan pada 6 kasus yang menyebut nama file.

### Prototipe (5 store yang ada)

| instance | rank baseline | rank dengan `source_file` |
|---|---|---|
| astropy-12907 | 9 | **1** |
| astropy-14365 | 3 | **1** |
| astropy-14995 | — | — |
| django-11049 | — | — |
| flask-5063 | — | — |

Biaya artifact: **0 byte** (field sudah ada di proyeksi).

### Kenapa ini kelas B, bukan kelas A

Ada test yang mengunci aturan lama:
`tests/test_retrieval.py::test_ranking_ignores_provenance_and_source_paths` — "provenance must
contribute zero relevance". Membalik itu berarti mengubah kontrak retrival (spec 13.1),
bukan memperbaiki bug. Keputusan ada di pengguna.

Blok keputusan: `docs/frameworks/records/decision-source-file-index.json`
(GOOD 78 / BAD 40 / Net +38, reversible).

### Audit ulang atas pemikiran §2 setelah temuan ini

| Hipotesis awal | Status setelah pengukuran |
|---|---|
| H-A tetangga edge | diukur di siklus 4 (A) |
| H-B bukti path/nama | **evidennya sekarang nyata**: `source_file` tidak di-index |
| H-C "sekalian cek 23% basename" | **mengubah arah**: bukan bug pencarian, tapi field yang sengaja tidak di-index |

Revisi: H-B sekarang punya mekanisme konkret (bukan sekadar "path tokens"), dan ia kelas B
sehingga menunggu keputusan. H-A tetap berjalan.
