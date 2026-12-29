# L1 — Posisi sekarang

Dokumen ini **hanya** memuat keadaan terukur: skor tiga produk, status sepuluh syarat, dan
pecahan progres beserta metodenya. Sebab-sebabnya ada di [`l1-02`](l1-02-blockers.md).

Sumber mentah semua angka: [`l1-06`](l1-06-evidence.md).

---

## 1. Skor tiga produk — metrik primer L1

SWE-bench-Lite **file localization**, top-10, berpasangan **n = 35** dari 36 instance
(1 instance keluar: `sympy__sympy-24066`, kena plafon refs + graphify macet >2.000 s).

| Produk | MRR@10 | Recall@10 | MRR@10 \| ditemukan | Instance tanpa gold di top-10 |
|---|---|---|---|---|
| **graphify** | **0.3765** | **0.6667** (24/36) | 0.5490 | 11 |
| codegraph | 0.3158 | 0.5000 (18/36) | 0.6502 | 18 |
| KYC (kita) | 0.2137 | 0.4722 (17/36) | 0.4399 | 18 |

Urutan: **graphify > codegraph > KYC**.

Bayangan cermin yang penting: **ketika KYC menemukan file gold, peringkatnya lebih buruk
daripada codegraph** (0.4399 vs 0.6502), padahal codegraph menemukan jumlah yang sama (18).
Jadi kekalahan vs codegraph bukan soal "tidak menemukan", tapi soal **meletakkannya terlalu
rendah**.

### Uji signifikansi — per lawan, tidak digabung

| Lawan | Cliff's δ | Wilcoxon p | Holm p | Daya | Vonis |
|---|---|---|---|---|---|
| graphify | **−0.2841** | 0.04967 | **0.0209** | ADEQUATE | **KALAH** (signifikan) |
| codegraph | −0.0694 | 0.22420 | 0.0742 | ADEQUATE | **INDETERMINATE** |

Ambang yang dipakai: α = 0.05, Holm lintas dua lawan, MDE \|δ\| ≥ 0.2587 pada n = 35.
`−0.0694` berada **di bawah** MDE, jadi codegraph **tidak boleh** disebut kalah — itu batas
yang saya tulis sendiri sebelum mengukur.

### Subset tanpa petunjuk nama (n = 29)

Instance yang teks issue-nya tidak memuat nama file maupun path gold — di sinilah graph/edge
seharusnya menang:

| Produk | MRR@10 | Ditemukan |
|---|---|---|
| graphify | **0.4135** | 19/29 |
| codegraph | 0.3303 | 14/29 |
| KYC | 0.2027 | 14/29 |

Urutan sama. Kekalahan **bukan** artefak pencocokan nama.

---

## 2. Skor dimensi lain (korpus L1 kanonik, run-11)

Korpus `225a9f7a…19dc0` — 100 file, 1.307.413 B, 16.860 LOC.

| Sel | KYC | graphify | codegraph | Vonis |
|---|---|---|---|---|
| artifact | **729.088 B** | 773.363 B | 905.445 B | **MENANG** keduanya |
| ingest wall | **2.54 s** | 5.86 s | 6.83 s | **MENANG** keduanya |
| query p50 | **540 ms** | 884 ms | 772 ms | **MENANG** keduanya |
| ingest peak RSS | **64.9 MB** | 184.0 MB | 308.4 MB | **MENANG** keduanya |
| query peak agg RSS | 38.97 MB | 47.07 MB | 141.02 MB | SETARA vs graphify, **MENANG** vs codegraph |
| W1 / W2 / error | 6/6 · 4/4 · 0 | idem | idem | SETARA |
| P5/P6/P7 (latency gates) | aritmetika lolos | — | — | **INDETERMINATE** (window `max/min` 1.1981 > 1.15) |

Artifact per lawan, tidak dirata-rata: **−44.275 B (−5.72 %)** vs graphify,
**−176.357 B (−19.48 %)** vs codegraph.

**Ini inti masalahnya:** KYC menang di **semua** sel efisiensi dan kalah di **satu** sel
kualitas. Metrik primer L1 adalah kualitas, jadi efisiensi tidak menyelamatkan level.

---

## 3. Sepuluh syarat CLOSED-WON

| # | Syarat | Status | Bukti/angka |
|---|---|---|---|
| 1 | KYC unggul dari **kedua** lawan di metrik primer | ❌ | 0.2137 < 0.3158 < 0.3765 |
| 2 | Keunggulan signifikan (Wilcoxon, Holm) | ❌ | tidak ada keunggulan; yang ada kekalahan |
| 3 | Efek cukup besar (\|δ\| ≥ 0.147) | ❌ | δ negatif → tidak ada keunggulan untuk diukur |
| 4 | Sampel memadai (`power_note` ADEQUATE) | ✅ | ADEQUATE pada n=35 untuk \|δ\| ≥ 0.47 |
| 5 | Tidak ada minus terbuka di ledger | ❌ | lihat [`l1-02`](l1-02-blockers.md) §4 |
| 6 | Sel artifact/engineering tidak regresi | ✅ | 729.088 B, menang keduanya |
| 7 | Semua suite institusi lulus | ✅ | `bench/institutional` 100 passed; render-only exit 0 |
| 8 | Reproducible (korpus + instrumen + baris mentah) | ✅ | digest segmen `4bd7e6ae…`, raw JSONL tersimpan |
| 9 | Verifikasi independen nol divergensi | ✅ | `verify_swebench.py` VERDICT: PASS, exit 0 |
| 10 | Tidak ada ambang diturunkan | ✅ | `levels.py` sha256 `89d5b9e1…`, mtime **2026-11-22 18:14:38** — mendahului seluruh run L1; file untracked sehingga diff git tidak tersedia (lihat `l1-03` D-10) |

**6 lulus · 4 gagal.**

---

## 4. Pecahan progres — empat metode, semuanya jujur

Satu angka persen untuk "L1" akan menyesatkan, jadi saya berikan empat dengan metodenya
masing-masing. Tidak ada yang boleh dikutip tanpa menyebut metodenya.

| Metode | Angka | Cara hitung | Kenapa ini bukan angka utama |
|---|---|---|---|
| **Syarat terpenuhi** | **60.0 %** | 6 dari 10 syarat CLOSED-WON | Bisa naik tanpa satu pun poin kualitas — 4 syaratnya teknis |
| **Penutupan gap ke graphify** | **7.6 %** | (0.2137 − 0.2004) ÷ (0.3765 − 0.2004) | Metrik paling jujur soal kemajuan, tapi bergantung pada satu lawan |
| **Penutupan gap recall ke graphify** | **28.5 %** | (0.4722 − 0.4167) ÷ (0.6667 − 0.4167) | Recall lebih mudah naik daripada peringkat |
| **Level tertutup** | **0 %** | 0 dari 6 level | Angka resmi yang dipakai `level_gate.py` |

**Untuk menjawab "berapa persen L1": 60 % syarat, tetapi 7.6 % dari gap yang sebenarnya
harus ditutup.** Syarat teknis mudah; gap-nya yang sulit. Kalau hanya satu angka yang boleh
dipakai, pakai **7.6 %** — itu yang mengukur kemajuan menuju menang, bukan kemajuan menuju
"rapi".

---

## 5. Sisa pekerjaan dalam satuan gap

| Dari → ke | Nilai | Artinya |
|---|---|---|
| MRR KYC sekarang | 0.2137 | — |
| MRR codegraph | 0.3158 | butuh **+0.1021** untuk menyalip |
| MRR graphify | 0.3765 | butuh **+0.1628** untuk menyalip |
| Recall KYC sekarang | 47.2 % | 17/36 |
| Recall graphify | 66.7 % | butuh **+7 instance** menemukan gold |

Dua angka terakhir menjelaskan mengapa pekerjaan berikutnya bukan "perbaiki peringkat" saja:
**18 instance tidak menemukan gold sama sekali**, dan itu tidak bisa diperbaiki dengan
mengubah urutan.

→ Rincian penyebab ada di [`l1-02-blockers.md`](l1-02-blockers.md).
→ Rencana kerja ada di [`l1-04-todo.md`](l1-04-todo.md).
