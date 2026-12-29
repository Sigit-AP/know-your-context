# Rantai level L1 → L6

**Status:** L1 `OPEN` · L2–L6 `NOT_STARTED` · level tertutup **0/6 → 0,0 %**
**Otoritas:** [`../plans/LEVEL-LOOP-V4.md`](../plans/LEVEL-LOOP-V4.md) (plan induk, §2 aturan urutan)
**Kontrak angka:** [`../../bench/competitive/levels.py`](../../bench/competitive/levels.py)
**State mesin:** [`../../.superpowers/finish-loop/LOOP-V4-STATE.json`](../../.superpowers/finish-loop/LOOP-V4-STATE.json)
**Indeks semua dokumen:** [`../INDEX.md`](../INDEX.md) · **Peta alamat:** [`../level-addresses.md`](../level-addresses.md)

---

## Rantai (satu arah, tidak boleh loncat)

```
L1 ──▶ L2 ──▶ L3 ──▶ L4 ──▶ L5 ──▶ L6
OPEN   NOT        NOT     NOT     NOT     NOT
       STARTED    STARTED STARTED STARTED STARTED
```

Aturannya (`LEVEL-LOOP-V4.md` §2): **sebuah level tidak boleh dimulai selama level sebelumnya
belum `CLOSED-WON`.** Mengukur level lebih awal = pelanggaran protokol; angkanya tidak
dihitung. `tools/level_gate.py` menegakkan ini: `REFUSED: L2 may not start`.

## Dokumen tiap level (klik untuk masuk)

| Level | Dokumen | State | Metrik / fokus level | Penahan utama |
|---|---|---|---|---|
| **L1** | [`L1.md`](L1.md) | `OPEN` | SWE-bench-Lite file localization, MRR@10 | 4 dari 10 syarat CLOSED-WON belum terpenuhi |
| **L2** | [`L2.md`](L2.md) | `NOT_STARTED` | skala 1.000 file, query masih menjawab | host kurang **184,7 MiB** RAM; L1 belum tertutup |
| **L3** | [`L3.md`](L3.md) | `NOT_STARTED` | 5.000 file, tanpa plafon artefak | ceiling 256 MiB vs store 520,3 MiB; host kurang 2 core + 4.280,7 MiB |
| **L4** | [`L4.md`](L4.md) | `NOT_STARTED` | 5.137 file, kepadatan patologis | staging belum admitted (6 gate); host |
| **L5** | [`L5.md`](L5.md) | `NOT_STARTED` | 10.274 file (2× L4) | tidak ada korpus; host |
| **L6** | [`L6.md`](L6.md) | `NOT_STARTED` | 20.548 file (kontrak terbesar) | tidak ada korpus; host |

Tiap dokumen level punya tombol **← sebelumnya** dan **→ berikutnya**, jadi rantainya bisa
ditelusuri dua arah tanpa kembali ke halaman ini.

## Syarat `CLOSED-WON` — sama untuk semua level (10 syarat)

1. unggul dari **kedua** lawan pada metrik primer level itu
2. signifikan — Wilcoxon berpasangan, Holm
3. efek cukup — |Cliff| ≥ 0,147
4. sampel cukup — `power_note` = ADEQUATE
5. tidak ada minus terbuka di ledger level itu
6. sel artefak/engineering tidak mundur
7. semua suite institusional hijau
8. reproducible — korpus + instrumen di-pin, baris mentah disimpan
9. verifikasi independen nol divergensi
10. tidak ada ambang diturunkan

Level yang tidak bisa mencapai CLOSED-WON dilaporkan **OPEN** dengan kelas blocker-nya; tidak
pernah dibulatkan.

## Siklus kerja per level (6 langkah, `LEVEL-LOOP-V4.md` §3)

```
1 Riset → 2 Rencana (DoD + kill criterion + skor §5) → 3 Prototipe
   → 4 Build + test (RED→GREEN) → 5 Review + quality check (suite penuh)
   → 6 Hasil + pelajaran (entri LEDGER) → ukur ulang
```

Blocker class: **A** cacat saya (selesai sendiri) · **B** arsitektur produk (prototipe + skor,
pengguna memutuskan) · **C** hardware (ukur shortfall, pengguna memutuskan) · **D** eksternal
(pengguna menyediakan).

## Peta ke berkas pendukung

| Apa | Di mana |
|---|---|
| plan induk | [`../plans/LEVEL-LOOP-V4.md`](../plans/LEVEL-LOOP-V4.md) |
| siklus 7 langkah + tabel kebutuhan tiap level | [`../plans/per-level-improvement-loop-v3.md`](../plans/per-level-improvement-loop-v3.md) |
| kontrak workload L1–L6 | [`../../bench/competitive/levels.py`](../../bench/competitive/levels.py) |
| pemeriksa host vs kontrak | [`../../bench/competitive/host_admission.py`](../../bench/competitive/host_admission.py) |
| gate level (menolak loncat) | [`../../tools/level_gate.py`](../../tools/level_gate.py) |
| state semua level | [`../../.superpowers/finish-loop/LOOP-V4-STATE.json`](../../.superpowers/finish-loop/LOOP-V4-STATE.json) |
| dokumen L1 (9 file) | [`../l1/l1-00-index.md`](../l1/l1-00-index.md) |
| laporan siklus 4 + lever C–H | [`../institutional/`](../institutional/) |
| ledger pelajaran L-001…L-029 | [`../frameworks/LEDGER.md`](../frameworks/LEDGER.md) |
| shortfall hardware L2–L6 | [`../research/l1-run11-report.md`](../research/l1-run11-report.md) §6 |
