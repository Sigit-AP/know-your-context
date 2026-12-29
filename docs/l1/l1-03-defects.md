# L1 — Kekurangan di luar dua kendala kritikal

Dokumen ini mencatat hal-hal yang **melemahkan keyakinan** pada hasil L1 tanpa (belum)
menjadi kendala yang menahan level. Diagnosis kendala ada di
[`l1-02`](l1-02-blockers.md); file ini tidak mengulangnya.

Kategorinya: **buta instrumen** (kita tidak bisa melihat sesuatu), **bias** (yang kita lihat
miring), dan **aset hilang** (bukti yang tidak bisa diperiksa ulang).

---

## 1. Buta instrumen — lima hal yang tidak bisa kita ukur sekarang

### D-1 · Panjang daftar hasil dipotong di k, sehingga "tidak ditemukan" tidak bisa dibedakan dari "tidak ditampilkan"

Adapter menyimpan `ranked[:10]`. Artinya kolom "gold anywhere" **selalu** sama dengan
"gold in top-10" — bukan karena gold tidak ada, tapi karena daftarnya memang dipotong.
Diagnosis K-1 sempat salah total karena ini (ledger L-022).

**Dampak:** kita tahu gold tidak ada di 10 teratas, kita **tidak** tahu apakah ia ada di
peringkat 12 atau tidak ada sama sekali. Padahal kedua keadaan itu menuntut perbaikan berbeda.

**Sudah diperbaiki?** Tidak di run-2. Perbaikannya murah: simpan `len(ranked)` penuh dan
posisi gold bila ada di luar 10.

### D-2 · RepoBench tidak bisa dihitung ulang di bawah lever H

`bench/institutional/results/repobench-run1/raw/*.jsonl` hanya menyimpan daftar akhir, tanpa
skor kandidat dan tanpa himpunan kandidat. Konsekuensinya aturan kill criterion —
"tidak boleh turun > 0.01 di RepoBench" — **tidak bisa dievaluasi sama sekali** dari data
yang ada, hanya bisa dievaluasi dengan run baru.

**Dampak:** separuh syarat keputusan H tidak terverifikasi. H tetap terpasang dengan status
"tidak menutup gap", bukan "terbukti aman untuk RepoBench".

### D-3 · Kualitas tingkat simbol tidak diukur

H mengeluarkan **satu node per file**. Kalau jawaban sebenarnya adalah simbol kedua di file
itu, keluaran H menyembunyikannya. Tidak ada metrik "gold symbol ada di respons" yang
dihitung, hanya "gold file ada di top-10".

**Dampak:** kita bisa memenangkan file localization dan tetap merugikan pemakai yang butuh
simbol yang tepat.

### D-4 · Teks issue dipotong 512 karakter

`knowledge.query` membatasi `purpose` 512 karakter, jadi **ketiga produk** hanya melihat
prefiks issue. Adil antar-produk, tapi lossy: laporan bug panjang kehilangan bagian yang
mungkin menyebut nama file.

**Dampak:** recall semua produk under-stated secara seragam. Tidak mengubah urutan, tapi
membuat angka absolut tidak sebanding dengan literatur SWE-bench.

### D-5 · Kandidat hanya `*.py`

Semua 300 gold kebetulan `.py`, jadi tidak ada gold yang terbuang — tapi file non-Python
tidak pernah diranking. Kalau segmen diperluas, batas ini harus dinaikkan dulu.

---

## 2. Bias — dua hal yang membuat verdict lebih lemah dari angkanya

### D-6 · Perencana sekaligus penyetuju (bias struktural)

Saya yang menyusun brief, memilih lever, menulis pre-registrasi, **dan** menerima hasilnya.
Tidak ada gate di repo ini yang menghapus bias itu; `framework_gate.py` hanya memeriksa
prasyarat mekanis (DoD ada, bukti per item, scope cocok), bukan kualitas keputusan.

**Mitigasi yang sudah dipakai:** pre-registrasi bertimestamp sebelum pengukuran, MDE
dinyatakan di depan, kill criterion ditulis sebelum hasil, verifier terpisah yang tidak
mengimpor jalur skoring.

**Yang belum:** reviewer independen yang tidak punya kepentingan pada hasil.

### D-7 · Framework adherence tidak terinstrumentasi

Persentase kepatuhan framework (PM/Matt Pocock/Superpowers/Karpathy) yang pernah dilaporkan
adalah **audit manual atas transkrip**, bukan pengukuran otomatis. Angkanya bisa berubah bila
auditnya diulang oleh orang lain.

---

## 3. Aset hilang — bukti yang tidak bisa diperiksa ulang

### D-8 · Berkas timing mentah v10 sudah terhapus

Angka **5.417 s → 1.453,68 s** (django 3.404 file) tercatat di ledger L-026 saat diukur, tapi
`dj4.out` sudah hilang oleh pembersihan scratch 24 jam.

**Yang masih bisa diverifikasi:** hitungan baris identik (107.539 node / 146.853 edge /
171.030 ref / 104.721 simbol) dari store, dan klaim indeks (15,5207 ms → 0,0172 ms) karena
skrip probe-nya masih ada.

**Yang tidak bisa:** mengulang wall-clock tanpa menjalankan ulang 24 menit.

### D-9 · Satu kegagalan suite tanpa identitas

Dari 6 putaran penuh suite surplus (129 test), **1 gagal sekali** dan nama test-nya tidak
tertangkap karena output tersaring `grep`. Tidak terulang di 5 putaran berikutnya + 5 putaran
fokus.

**Dampak:** tidak ada bukti flakiness yang bisa diperbaiki, hanya catatan bahwa ia pernah
terjadi — kemungkinan bentrok port/CPU saat benchmark hidup berjalan bersamaan.

### D-10 · Berkas ambang tidak ter-track, sehingga "ambang tidak diturunkan" hanya bisa dibuktikan separuh

`bench/competitive/levels.py` — berkas yang memuat ambang level — berstatus **untracked** (`??`)
di git. Konsekuensinya:

- **bisa** dibuktikan: sha256 `89d5b9e1…` dan mtime `2026-11-22 18:14:38`, yang mendahului
  semua run L1 (run-7…run-11, akhir November);
- **tidak bisa** dibuktikan: bahwa nilai di dalamnya identik dengan versi yang dipakai run-1.
  Tidak ada baseline commit untuk dibandingkan.

**Dampak:** syarat 10 dinyatakan lulus atas dasar waktu + hash, bukan atas dasar diff. Untuk
level berikutnya, berkas ambang harus di-commit lebih dulu supaya syarat ini punya bukti
yang bisa diaudit orang lain.

---

## 4. Kendala instrumen pada lawan (bukan cacat kita, tapi memengaruhi angka)

| Hal | Fakta | Dampak |
|---|---|---|
| `sympy__sympy-24066` dikeluarkan | KYC kena plafon refs; graphify `update` macet >2.000 s di betweenness centrality | n = 35, bukan 36 |
| graphify macet pada satu tree | proses dimatikan manual setelah >2.000 s | satu sel hilang, bukan hasil palsu |
| codegraph & graphify tidak dijalankan ulang di run-2 | kode mereka tidak berubah; skor dipakai ulang | risiko: kondisi host berbeda antar run |
| window P5/P6/P7 tidak stabil | `max/min` 1.1981 > 1.15 | tiga probe INDETERMINATE (K-3) |

---

## 5. Yang **bukan** kekurangan (dicek, ternyata bersih)

- **Ambang tidak diturunkan di sesi ini**: `levels.py` sha256 `89d5b9e1…` dengan mtime
  **2026-11-22 18:14:38**, jauh sebelum run L1 mana pun berjalan. Catatan jujur: file itu
  **untracked** di git, jadi yang tersedia adalah mtime + sha, bukan diff (lihat D-10).
- **Korpus tidak diganti demi angka**: korpus kanonik `225a9f7a` dipilih karena itu digest
  ter-pin yang ter-track, bukan karena angkanya bagus; korpus wave5 yang lebih kecil
  dikecualikan.
- **Verifikasi independen**: `verify_swebench.py` PASS, exit 0, menghitung ulang Wilcoxon tanpa
  mengimpor jalur skoring.
- **Prompt tidak dipotong** pada pekerjaan surplus: test memastikan `messages` sampai ke
  provider byte-identik.

→ Cara menutup D-1…D-5 ada di [`l1-04-todo.md`](l1-04-todo.md) (T-1.4, T-2.5, T-3.x).
→ Perintah verifikasi ada di [`l1-06-evidence.md`](l1-06-evidence.md).
