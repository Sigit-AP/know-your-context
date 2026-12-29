# L1 — Index

**Rantai level:** [L1](../levels/L1.md) → [L2](../levels/L2.md) → [L3](../levels/L3.md) → [L4](../levels/L4.md) → [L5](../levels/L5.md) → [L6](../levels/L6.md) · **Indeks semua dokumen:** [`../INDEX.md`](../INDEX.md)

**Status level:** `OPEN` · **blocker class:** A (my own defect) · **levels closed:** 0/6 → 0.0 %
**Metrik primer:** SWE-bench-Lite **file localization**, MRR@10 · **N = 36** (35 berpasangan), seed 20261129
**Vonis saat ini:** KYC **kalah** dari graphify (signifikan) · **INDETERMINATE** vs codegraph

Navigasi: [rantai L1→L6](../levels/README.md) · [peta alamat](../level-addresses.md) · [dokumentasi L2–L6](../level-l2-to-l6.md) · [indeks semua dokumen](../INDEX.md).

Dokumen ini adalah **pintu masuk**. Setiap file di bawah punya satu tugas dan tidak
mengulang tugas file lain. Angka yang sama tidak ditulis dua kali: satu file menjadi
sumbernya, file lain merujuk.

---

## 1. Peta dokumen — siapa menjelaskan apa

| File | Satu tugasnya | Sumber angka | Tidak membahas |
|---|---|---|---|
| [`l1-01-position.md`](l1-01-position.md) | Di mana L1 berdiri sekarang: skor 3 produk, 10 syarat, pecahan progres | Skor produk, tabel syarat | Sejarah, TODO |
| [`l1-02-blockers.md`](l1-02-blockers.md) | Kendala: mana kritikal, mana minor, sebab-akibatnya | Diagnosis, bukti per kendala | Rencana perbaikan |
| [`l1-03-defects.md`](l1-03-defects.md) | Kekurangan di luar dua kendala: buta instrumen, bias review, aset hilang | Daftar kekurangan + dampak | Cara menutupnya |
| [`l1-04-todo.md`](l1-04-todo.md) | TODO global dan pecahannya yang spesifik | ID tugas, status, gate | Diagnosis ulang |
| [`l1-05-plan.md`](l1-05-plan.md) | Rencana pengguna (verbatim) + cara dokumen ini mematuhinya | Kutipan §0 | Angka hasil |
| [`l1-06-evidence.md`](l1-06-evidence.md) | Perintah reproduksi + artefak + exit code | Semua perintah | Interpretasi |
| [`../level-l2-to-l6.md`](../level-l2-to-l6.md) | L2–L6: kenapa belum dikerjakan, kontrak, apa yang sudah ada, flow, alamat folder | Kontrak `levels.py`, shortfall, state | Angka L1 |
| [`l1-07-minor-backlog.md`](l1-07-minor-backlog.md) | Pekerjaan minor yang **sengaja tidak** dikerjakan sekarang | Daftar minor + definisi selesai untuk nanti | K-1, K-2 |

Aturan anti-duplikasi yang dipakai:

- **Angka** hanya hidup di `l1-01` (skor) dan `l1-06` (perintah + berkas). `l1-02` mengutip
  angka yang sudah ada di `l1-01` dengan rujukan, tidak menulis ulang tabelnya.
- **Diagnosis** hanya di `l1-02`/`l1-03`. `l1-04` merujuk ID kendala, tidak menjelaskan ulang.
- **Rencana** hanya di `l1-05`. File lain merujuk §3/§4/§5 dari `docs/plans/LEVEL-LOOP-V4.md`.

---

## 2. Alur baca

```
l1-05-plan.md        ← kenapa L1 ada, aturan mainnya
      ↓
l1-01-position.md    ← di mana kita sekarang (skor + 10 syarat + persen)
      ↓
l1-02-blockers.md    ← apa yang menahan, kritikal atau minor
      ↓
l1-03-defects.md     ← kekurangan lain yang belum jadi kendala
      ↓
l1-04-todo.md        ← apa yang harus dikerjakan, global → spesifik
      ↓
l1-06-evidence.md    ← bagaimana membuktikan tiap klaim di atas
```

Kalau dua file bertentangan, urutan otoritasnya: `l1-05` (rencana pengguna) → `l1-01`
(angka terukur) → `l1-06` (perintah) → file lain.

---

## 3. Ringkasan tiga baris

1. L1 **belum selesai**: 0 dari 10 syarat CLOSED-WON terpenuhi penuh; 6 terpenuhi, 4 tidak.
2. Kendala **kritikal** ada **dua** dan keduanya soal kualitas pencarian, bukan efisiensi —
   efisiensi sudah menang di semua sel.
3. Tidak ada satu pun angka di dokumen ini yang berasal dari proyeksi: setiap angka punya
   berkas mentah di `l1-06`.
