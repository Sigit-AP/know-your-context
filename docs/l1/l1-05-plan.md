# L1 — Rencana pengguna yang mengikat

Dokumen ini **hanya** memuat rencana dan cara dokumen L1 mematuhinya. Angka hasil ada di
[`l1-01`](l1-01-position.md); eksekusinya di [`l1-04`](l1-04-todo.md).

Sumber otoritas penuh: `docs/plans/LEVEL-LOOP-V4.md`. File ini adalah ringkasan yang
mengikat untuk lingkup L1 — bila berbeda, `LEVEL-LOOP-V4.md` menang.

---

## 1. Rencana, kutipan apa adanya

> "dari hasil level 1 sampai level 6 itu saya buat untuk stresstest 1 produk kita 2
> kompetitor dengan tujuan produk kita menjadi pemenang di masing2 level dengan ciri tau
> kelemahan+kekurangan+efek negatif yg menjadi minus lalu lakukan langkah peningkatan:
> riset-rencana planning-penggambaran prototype-bagian development dari build dan
> lainnya-bagian review+cek kualitas = hasil akhir"

> "jika masih terdapat efek negatif apapun itu ambil pelajaran knp bisa terjadi dan apa
> sebab-akibat dan pertanyaan kenapa, jadikan pelajaran untuk menjadi wawasan+ilmu seperti
> profesional level lalu improve+tingkatkan dari hasil akhir itu yg masih minus"

> "pastikan mengikuti arahan saya agar kamu tidak mengerjakannya lompat2 karena hambatan
> apapun itu ... yg tidak selesai 100% per level"

> "setiap ada hambatan kamu ambil pelajaran menjadi materi yg harus di riset dulu agar tau
> akar masalah dan kesalahan dimana"

> "setiap mengambil keputusan lakukan brainstroming+mengukur baik berserta buruknya ...
> cari tau dan riset sampai kebaikan di atas keburukan agar semua efek positif bisa kamu
> ambil dan menekan efek negatif"

---

## 2. Apa yang rencana itu larang, dan bagaimana dokumen ini mematuhinya

| Aturan rencana | Konsekuensi untuk L1 | Di mana dipatuhi |
|---|---|---|
| Level harus **pemenang** atas 2 kompetitor | KYC harus unggul dari graphify **dan** codegraph, bukan salah satu | `l1-01` §3 syarat 1 |
| Tidak boleh lompat level | L2 tidak boleh dinilai; pengukuran L2 yang sempat ada **tidak** dihitung sebagai progres L1 | `l1-01` §4 (level tertutup 0 %) |
| Siklus 5 langkah per perbaikan | Setiap lever wajib punya riset → rencana → prototipe → build → review sebelum diukur | `l1-04` G1/G2, tiap tugas menyebut langkahnya |
| Minus harus jadi pelajaran, bukan dihapus | Keempat lever yang gagal tetap tercatat | ledger L-017, L-018, L-019, L-022 |
| Keputusan harus diskor baik/buruk | Setiap lever baru wajib punya blok GOOD/BAD/Net dan kill criterion | `l1-04` T-1.5, T-2.3 |
| Kebaikan harus di atas keburukan sebelum dieksekusi | Lever yang menaikkan MRR tapi merusak artifact **ditolak** | L-017 (body-text ditolak meski +0.0267 MRR) |
| Hambatan diriset dulu, bukan dilewati | K-1 dan K-2 didiagnosis sampai baris kode sebelum ada perubahan | `l1-02` §K-1, §K-2 |

---

## 3. Siklus L1 yang sudah dijalankan

Rencana menuntut siklus berulang sampai satu level tertutup. Yang sudah berjalan di L1:

| Siklus | Hipotesis (lever) | Hasil | Pelajaran |
|---|---|---|---|
| 1 | RepoBench sebagai metrik primer | KYC tidak punya daya resolusi; gold identifier verbatim 484/484 | metrik yang mengukur pencarian nama tidak menguji pemahaman kode → metrik dipindah |
| 2 | Body-text index | +0.0267 MRR, tapi artifact MENANG→KALAH | kemenangan kualitas yang merusak sel lain bukan kemenangan (L-017) |
| 3 | Reranker terlatih | +0.0294, p 0.268 | model kecil tidak menutup gap besar (L-018) |
| 4 | Perbaikan urutan + hipotesis impor | −0.0007 | urutan bukan bottleneck (L-018) |
| 5 | Global candidate pass (G) | R@10 +0.000, 2.238 ms | menambah kandidat tanpa bukti = biaya tanpa hasil (L-022) |
| 6 | Agregasi skor per file (H) | MRR +0.0133, p 0.931 | menyentuh urutan, bukan kandidat (L-024) |

Enam siklus, **nol** yang menutup gap. Itu bukan alasan mengubah rencana — itu alasan
mengubah **sasaran**: dari urutan ke kandidat (K-1) dan bukti peringkat (K-2).

---

## 4. Protokol keputusan yang mengikat pekerjaan berikutnya

Setiap lever G1/G2 wajib ditulis sebelum diukur:

```
DECISION: <perubahan>
GOOD (0-100): <perolehan yang diharapkan + mekanismenya>
BAD  (0-100): <biaya: byte artifact, latensi, token, risiko regresi>
Net: GOOD − BAD
Reversible: yes/no
KILL CRITERION: <kondisi terukur yang menghentikan jalur ini>
```

Aturan tambahan yang sudah mengikat dari sesi sebelumnya:

- Net di bawah 10 poin → **belum siap dikerjakan**; riset ditambah.
- Proyeksi dari <10 instance tetap berlabel **proyeksi**, tidak boleh masuk tabel hasil.
- INDETERMINATE tidak pernah menjadi kemenangan.
- Ambang, k, sampel, dan metrik **tidak boleh** berubah setelah hasil terlihat.

---

## 5. Definisi "selesai" untuk L1

L1 selesai hanya bila **kesepuluh** syarat di [`l1-01`](l1-01-position.md) §3 terpenuhi,
termasuk verifikasi independen dan tidak adanya minus terbuka. "Sebagian besar" bukan status
yang sah menurut rencana — levelnya tetap **OPEN**.

Konsekuensi yang sudah diterima: **angka 60 % syarat bukan alasan menyebut L1 hampir
selesai.** Yang mengukur kemajuan adalah penutupan gap (7.6 %), dan itu masih jauh.

---

## 6. Batas kewenangan saya

| Kelas | Contoh di L1 | Siapa memutuskan |
|---|---|---|
| A — cacat saya | K-1, K-2, D-1…D-3 | saya perbaiki tanpa izin |
| B — arsitektur produk | kanal teks yang menambah byte artifact | saya prototipe + skor, **pengguna memutuskan** |
| C — hardware | tidak ada di L1 (L1 berjalan penuh di 2 core) | — |
| D — eksternal | tidak ada di L1 | — |
| E — statistik | MDE n=35; memperbesar sampel | saya perbesar atau nyatakan INDETERMINATE |

Karena K-1 dan K-2 keduanya kelas A, pekerjaan berikutnya **tidak** menunggu keputusan
pengguna. Yang menunggu keputusan pengguna hanya bila solusi K-2 menuntut byte artifact baru
(kelas B).

→ Perintah verifikasi: [`l1-06-evidence.md`](l1-06-evidence.md)
→ Kembali ke peta: [`l1-00-index.md`](l1-00-index.md)
