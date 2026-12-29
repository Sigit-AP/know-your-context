# L1 — Backlog minor (dokumentasi, bukan pekerjaan sekarang)

Dokumen ini sengaja **tidak** menyelesaikan apa pun. Tugas krusial ada di
[`l1-04-todo.md`](l1-04-todo.md) G1 dan G2. File ini memuat **semua** pekerjaan minor agar
tidak ada yang hilang, agar keputusan "tidak sekarang" bisa diaudit, dan agar orang lain bisa
mengerjakannya tanpa membaca ulang sesi.

Aturan penempatan: satu item masuk sini **hanya** bila ia tidak mengubah syarat 1–3 (unggul,
signifikan, efek cukup besar). Kalau suatu item ternyata mengubah itu, ia pindah ke
`l1-04` dan berhenti menjadi minor.

---

## 1. Daftar minor dan alasan penundaannya

| ID | Item | Kenapa bukan sekarang | Kapan harus naik kelas |
|---|---|---|---|
| G3 | Bukti tanpa trade-off tersembunyi | Tidak mengubah urutan produk; hanya memperkuat bukti | Begitu ada lever baru yang diusulkan |
| G4 | Window pengukuran certifiable | `max/min` 1.1981 > 1.15 menahan tiga probe, bukan syarat CLOSED-WON | Saat L1 hendak ditutup dan syarat 5 menghitungnya |
| G5 | Minus ledger (review independen, instrumentasi framework) | Bias, bukan cacat produk | Sebelum klaim kemenangan |
| G6 | Higiene gate (suite penuh, lint, berkas ambang tracked) | 30 temuan lint pre-existing bukan cacat L1 | Sebelum klaim kemenangan |
| D-4 | Teks issue dipotong 512 karakter | Adil untuk ketiga produk | Kalau hasil dibandingkan ke literatur |
| D-5 | Kandidat hanya `*.py` | Semua 300 gold `.py` | Kalau segmen diperluas ke bahasa lain |

---

## 2. G3 — Bukti tanpa trade-off tersembunyi

**Tujuan akhir:** tidak ada lever yang boleh disimpan kalau pengaruhnya pada metrik lain tidak
diketahui.

### T-3.1 Jalankan RepoBench di bawah H
- **Apa:** ulang RepoBench dengan lever H terpasang.
- **Kenapa:** aturan kill criterion H mensyaratkan "tidak boleh turun > 0.01 di RepoBench".
  Sekarang itu **tidak bisa** dievaluasi karena baris mentahnya hanya menyimpan daftar akhir.
- **Definisi selesai:** MRR@10 RepoBench baru vs 0.3535; delta muncul di baris verdict.
- **Risiko:** bila RepoBench turun, H harus ditolak — meski ia netral di SWE-bench.
- **Waktu:** satu run penuh, bukan rekomputasi.

### T-3.2 Simpan skor kandidat di raw RepoBench
- **Apa:** tambahkan `scores` (atau `candidates`) ke raw JSONL.
- **Definisi selesai:** run berikutnya bisa mengevaluasi perubahan urutan **tanpa** run baru.
- **Manfaat kedua:** menghapus kelas kegagalan D-1 secara permanen untuk RepoBench.

### T-3.3 Metrik "gold file anywhere in full list"
- **Apa:** metrik terpisah dari recall@10 yang menjawab "apakah file ini pernah lahir".
- **Definisi selesai:** angka untuk 3 produk pada 35 instance, dilaporkan bersama recall@10.
- **Catatan:** ini menutup buta D-1, dan itu yang membedakan "tidak ditemukan" dari
  "ditemukan tapi di bawah k".

---

## 3. G4 — Window certifiable (K-3)

**Gejala:** tiga run berturut meleset dari ambang stabilitas window: 1.1594 · 1.1594 · **1.1981**
terhadap ambang 1.15. Aritmetika P5/P6/P7 lolos, tapi statusnya INDETERMINATE.

### T-4.1 Cari sumber ketidakstabilan
- Dua hipotesis yang **harus** dipisah: cold-start per blok vs host drift.
- **Perintah:** jalankan 3 probe berturut pada host idle (tanpa benchmark paralel).
- **Definisi selesai:** `max/min` ≤ 1.15, **atau** bukti tertulis bahwa yang terukur adalah
  cold-start per blok, bukan host drift.

### T-4.2 Naikkan jumlah probe/repetisi, **bukan** ambang
- Ambang 1.15 tidak boleh berubah; yang boleh berubah hanya jumlah sampel.
- **Definisi selesai:** ambang di berkas ambang tidak berubah, jumlah probe naik, dan
  stabilitas diukur ulang.

---

## 4. G5 — Minus ledger (bias)

### T-5.1 Reviewer independen
- **Masalah:** saya menyusun brief, memilih lever, menulis pre-registrasi, dan menerima hasilnya.
  Tidak ada gate di repo yang menghapus bias itu.
- **Definisi selesai:** satu verdict tertulis dari sesi/agen terpisah yang **tidak** punya akses
  ke keputusan yang diambil, membandingkan angka mentah dengan klaim.

### T-5.2 Instrumentasi kepatuhan framework
- **Masalah:** angka kepatuhan framework (PM/Matt Pocock/Superpowers/Karpathy) adalah audit
  manual atas transkrip, bukan pengukuran.
- **Definisi selesai:** angka yang bisa direproduksi perintah (misalnya memindai brief untuk
  DoD, kill criterion, decision score) — bukan persentase yang dibaca orang.

---

## 5. G6 — Higiene gate

### T-6.1 Tangkap nama test yang gagal
- **Masalah:** 1 kegagalan suite dari 6 putaran tidak teridentifikasi karena output tersaring.
- **Definisi selesai:** log menyimpan `FAIL:` lengkap, bukan hanya hitungan.

### T-6.2 `ruff check src tests tools bench`
- **Masalah:** 30 temuan pre-existing di luar scope L1.
- **Definisi selesai:** exit 0, **atau** daftar pengecualian tertulis per file (bukan disapu
  dengan perubahan massal yang melebar).

### T-6.3 Suite penuh tanpa OOM
- **Masalah:** run sebelumnya ter-SIGKILL karena suite dan benchmark berjalan bersamaan.
- **Definisi selesai:** exit code + hitungan, dijalankan **tanpa** benchmark paralel.

### T-6.4 Commit berkas ambang
- **Masalah (D-10):** `levels.py` untracked → syarat 10 hanya bisa dibuktikan lewat mtime+sha.
- **Definisi selesai:** `levels.py` dan `test_levels.py` tracked, sehingga syarat 10 punya
  baseline diff yang bisa diaudit pihak ketiga.

---

## 6. Kendala instrumen pada lawan — bukan cacat kita, tapi harus didokumentasikan

| Item | Fakta | Kenapa tidak dikerjakan sekarang |
|---|---|---|
| `sympy__sympy-24066` keluar dari sampel | KYC kena plafon refs; graphify `update` macet >2.000 s pada betweenness centrality | Ini batas produk lawan, bukan kita; satu instance hilang tidak mengubah urutan |
| graphify butuh >2.000 s pada satu tree | proses dimatikan manual | sama |
| codegraph/graphify tidak di-run ulang di run-2 | kode mereka tidak berubah; skor dipakai ulang | hanya menambah risiko kondisi host; mitigasi: perbandingan berpasangan |

---

## 7. Batas kerja untuk tugas minor

Bila suatu saat item di atas dikerjakan:

- Tidak boleh ada ambang yang diturunkan.
- Tidak boleh ada perubahan pada `src/` untuk memperbaiki instrumen minor kecuali ada bukti
  bahwa instrumennya yang cacat.
- Setiap item harus punya definisi selesai yang bisa dijalankan, bukan "dokumentasikan".
- Yang boleh **tidak** selesai: item yang memerlukan keputusan pengguna (kelas B) atau
  sumber daya luar (kelas D) — itu tetap terbuka dan dinyatakan terbuka.

---

## 8. Yang sengaja ditinggalkan selamanya

- Lever body-text index: **ditolak** (L-017), bukan "ditunda".
- Reranker terlatih: **ditolak** (L-018).
- Global candidate pass: **ditolak** (L-022).
- Menurunkan ambang level: **tidak pernah**.

Item di bagian ini tidak akan dikerjakan ulang. Kalau ada argumen baru yang menolak alasan
penolakannya, itu riset baru, bukan "lanjutkan yang tertunda".

→ Kembali ke kendala: [`l1-02-blockers.md`](l1-02-blockers.md)
→ Kembali ke kerja utama: [`l1-04-todo.md`](l1-04-todo.md) (G1, G2)
