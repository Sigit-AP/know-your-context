# Level 2–6 — peta kerja, alasan, flow, dan alamat folder

**Status proyek:** L1 `OPEN` (0/6 level tertutup → 0,0 %). **L2–L6 belum boleh mulai** — plan
bidding: `L1 → CLOSED-WON → L2 → … → L6`, tidak ada pengecualian
(`docs/plans/LEVEL-LOOP-V4.md` §2).

Navigasi: [rantai L1→L6](levels/README.md) · [peta alamat](level-addresses.md) · [indeks semua dokumen](INDEX.md)

Dokumen ini menjawab pertanyaan: "L2 sampai L6 belum dikerjakan — kenapa, apa yang sudah ada,
di mana berkasnya, dan bagaimana urutan kerjanya nanti". Tidak ada angka baru di sini: semua
angka mengutip berkas yang sudah ada, dan alamatnya ditulis lengkap.

---

## 0. Alamat-alamat utama (satu tempat)

| Alamat | Isi |
|---|---|
| `/root/know-your-context/docs/plans/LEVEL-LOOP-V4.md` | plan induk (otoritas tertinggi): urutan level, 10 syarat CLOSED-WON, siklus 6 langkah, protokol keputusan §5 |
| `/root/know-your-context/docs/plans/per-level-improvement-loop-v3.md` | siklus 7 langkah per level + tabel "apa yang harus dibuktikan" tiap level |
| `/root/know-your-context/.superpowers/finish-loop/LOOP-V4-STATE.json` | state mesin: kondisi 10 syarat per level, blocker class, hasil siklus 1–4 |
| `/root/know-your-context/tools/level_gate.py` | gate: `status` menolak level yang belum boleh mulai (`L1 OPEN blocker=E`, `REFUSED: L2 may not start`) |
| `/root/know-your-context/bench/competitive/levels.py` | **kontrak workload** L1–L6 (corpus, concurrency, query, hardware) |
| `/root/know-your-context/bench/competitive/host_admission.py` | pemeriksa host vs kontrak (`admission_check`, `physical_cores`, `ram_bytes`, `free_disk_bytes`) |
| `/root/know-your-context/docs/l1/` | dokumen L1: `l1-00-index` … `l1-08-cycle4-thinking` |
| `/root/know-your-context/docs/institutional/` | laporan siklus 4 + lever C–H + pra-registrasi |
| `/root/know-your-context/docs/frameworks/LEDGER.md` | ledger pelajaran (L-001 … L-029) |
| `/root/know-your-context/docs/frameworks/records/` | blok keputusan (GOOD/BAD/Net) tiap lever |
| `/root/know-your-context/bench/institutional/` | harness SWE-bench-Lite & RepoBench (`swebench.py`, `repobench.py`, `stats.py`) |
| `/root/know-your-context/bench/institutional/results/` | hasil mentah + ringkasan (run1, run2, repobench-run1) |
| `/root/know-your-context/.cache/institutional/swebench-localization/` | segmen SWE-bench-Lite yang di-pin (300 instance, 297 tree) |
| `/root/know-your-context/.cache/competitive-acquisition/benchmarks/L1/` | korpus L1 (528 MB) |
| `/root/know-your-context/.cache/competitive-acquisition/benchmarks/L2/` | korpus L2 + run1–run4 (716 MB) |
| `/root/know-your-context/.cache/competitive-acquisition/benchmarks/L3/` | korpus L3 (2,8 GB) |
| `/root/know-your-context/.cache/competitive-acquisition/20261122-l4/` | staging L4 (`STAGED_NOT_ADMITTED`, 253 MB) |
| `/root/know-your-context/scratch/` | prototipe: `l1-cycle4/`, `heldout/`, `heldout-g/`, `heldout-h/`, `g-replay/`, `h-replay/`, `l1-candidates/`, `candidate-proto/` |

---

## 1. Mengapa L2–L6 belum dikerjakan (bukan karena lupa)

Tiga sebab, semuanya tercatat:

1. **Aturan urutan.** Plan §2: level berikutnya tidak boleh dimulai selama ada level lebih
   awal yang belum CLOSED-WON. L1 masih `OPEN` (4 dari 10 syarat belum terpenuhi:
   `ahead_of_both_opponents`, `statistically_significant`, `effect_size_adequate`,
   `no_open_minus`). `tools/level_gate.py` menolak start: `REFUSED: L2 may not start`.
2. **L2 pernah diukur di luar urutan → pelanggaran protokol.** Matriks engineering L2
   (9/9 sel exit 0) sudah ada di disk tetapi **tidak dihitung sebagai kemajuan** —
   `LOOP-V4-STATE.json` → `L2.protocol_violation`. Angkanya disimpan sebagai bukti, bukan skor.
3. **Kontrak host tidak terpenuhi** (terukur, bukan asumsi): L2 kurang **193.654.784 B =
   184,7 MiB** RAM terpasang (host 4.101.312.512 B vs kontrak 4.294.967.296 B); L3–L5 kurang
   **2 core + 4.280,7 MiB**; L6 kurang **6 core + 12.472,7 MiB (12,18 GiB)**. Detail di
   `docs/research/l1-run11-report.md` §6.

---

## 2. Kontrak tiap level (angka persis dari `bench/competitive/levels.py`)

| Level | Nama | file | LOC | bytes | concurrency | query (total / per agent / W1 / W2) | cores / RAM / disk |
|---|---|---:|---:|---:|---:|---|---|
| L1 | LOW | 100 | 5.843 | 400.000 | 1 | 10 / 10 / 6 / 4 | 1 / 2 GiB / 1 GiB |
| L2 | MEDIUM | 1.000 | 58.295 | 4.000.000 | 10 | 60 / 6 / 40 / 20 | 2 / 4 GiB / 2 GiB |
| L3 | HIGH | 5.000 | 294.082 | 20.000.000 | 50 | 100 / 2 / 50 / 50 | 4 / 8 GiB / 4 GiB |
| L4 | SUPER-COMPLEX | 5.137 | 2.117.598 | 76.800.000 | 50 | 100 / 2 / 50 / 50 | 4 / 8 GiB / 4 GiB |
| L5 | EXTREME-1 | 10.274 | 4.235.196 | 153.600.000 | 100 | 200 / 2 / 100 / 100 | 4 / 8 GiB / 8 GiB |
| L6 | EXTREME-2 | 20.548 | 8.470.392 | 307.200.000 | 200 | 400 / 2 / 200 / 200 | 8 / 16 GiB / 16 GiB |

Pertanyaan inti tiap level (`per-level-improvement-loop-v3.md`): L1 "apakah produk bekerja
benar dan murah"; L2 "apakah skalanya linear dan query masih menjawab"; L3 "apakah tahan ukuran
repo nyata tanpa plafon"; L4 "apakah tahan kepadatan patologis (generated code)";
L5 "apakah bertahan di 2× L4"; L6 "apakah bertahan di kontrak terbesar".

---

## 3. Apa yang sudah ada vs belum, per level

### L2 — MEDIUM

**Sudah ada:**
- Korpus fair-share terverifikasi: 1.000 file / 230.681 LOC / 10.186.372 B, digest `232e1dba…`,
  `verify_materialized --level L2` PASS — `.cache/competitive-acquisition/benchmarks/L2/fair-share/L2`
- Keputusan admission: `admission-L2.json` → `admitted: false`, satu alasan (`ram_bytes`)
- 4 putaran run: `run1/`, `run2/`, `run3/`, `run4/` (+ `fair-share-run/`)
- Laporan: `docs/research/l2-run1-report.md`, `docs/research/l2-run2-report.md`
- Angka run2 (3 rep × 3 produk, 9/9 exit 0, 0 OOM): kyc 335,6 s / 191,8 MiB / 9,26 MiB artefak /
  coverage 845/1.000 (84,5 %); graphify 47,6 s / 269,2 MiB / 7,16 MiB / 481 (48,1 %);
  codegraph 34,1 s / 480,6 MiB / 32,01 MiB / 411 (41,1 %)
- Artefak per file: kyc 11.488 B, graphify 15.617 B, codegraph 81.671 B

**Belum ada (jadi syarat sebelum L2 bisa dinilai):**
- admission (kurang 184,7 MiB RAM) — blocker class C, keputusan pengguna
- penilaian kualitas L2 yang sah: W1 yang di-resolve terhadap digest `232e1dba…`,
  subset bersama yang dideklarasikan (coverage 84,5 / 48,1 / 41,1 % tidak sebanding tanpa itu),
  dan perbandingan 3 produk pada metrik kualitas L2
- `verify_materialized` untuk korpus L2 sudah PASS (ada), tetapi **verdict kualitas belum**

**Kenapa belum boleh lanjut:** L1 belum tertutup + host kurang RAM.

### L3 — HIGH

**Sudah ada:**
- Pohon korpus 5.000 file di `.cache/competitive-acquisition/benchmarks/L2/admitted/L3`
  (5.000 file / 2.120.254 LOC / 193.197.047 B) — memenuhi minimum, **tanpa catatan verifikasi**
- Run L3 sebagian: `benchmarks/L3/run1/{rep1,rep2,rep3}` + `aggregate.json`
- Pengukuran blocker: kyc ingest **exit 1** setelah **21.578 s**, `peak_agg_rss_mb 1957,6`,
  pesan `nodes has 140819 entries; max is 131072` (batas `FRAGMENT_GATE_NODE_CEILING` di
  `src/know_your_context/projection.py:623`); store diukur **520,3 MiB** vs
  `ARTIFACT_MAX_BYTES_CEILING = 256 MiB` (`projection.py:153`)

**Belum ada:**
- korpus L3 terverifikasi (`verify_materialized` PASS) — pohonnya ada, catatannya tidak
- kenaikan batas produk: ceiling artefak 256 MiB → ≥520 MiB **dan** batas node fragmen
  (131.072 → ≥140.819) — blocker class **B** (arsitektur produk), keputusan pengguna
- host: ≥4 core fisik + ≥8 GiB RAM (host ini 2 core / 3.911,3 MiB → kurang 2 core + 4.280,7 MiB)

### L4 — SUPER-COMPLEX

**Sudah ada:**
- Staging `20261122-l4/staging/L4`: 12.939 file / 4.698.899 LOC / 219.223.954 B (di atas semua
  minimum), status **`STAGED_NOT_ADMITTED`**, `benchmark_authorized: false`
- Review penutupan: `docs/research/l4-admission-closure-review.md` — enam gate yang belum
  terpenuhi: declared totals (ada), license/security review (belum), ancestor L1–L3 accepted
  (belum), anti-padding review (belum), admission signature (belum, `null`), atomic
  publication/rollback (belum)
- Runbook/next wave: `docs/research/l4-admission-{gap-review,next-wave,closure-review}.md`,
  `l4-first-allocation-{runbook,execution-wave}.md`, `l4-first-blocker-review.md`
- Konflik kapasitas tercatat: alokasi global L1–L3 menyisakan hanya **384 file** untuk L4
  (butuh ≥5.137) → `docs/research/l1-l3-admission-decision.md`

**Belum ada:** korpus L4 admitted (butuh re-cut + verifikasi + 6 gate di atas) dan host
≥4 core / 8 GiB.

### L5 — EXTREME-1 dan L6 — EXTREME-2

**Sudah ada:** hanya kontrak di `levels.py` dan baris shortfall di
`docs/research/l1-run11-report.md` §6. **Tidak ada korpus** (L5/L6 terdaftar "absent").
L5 butuh 10.274 file / 4.235.196 LOC / 153,6 MB, concurrency 100, 200 query; L6 20.548 file /
8.470.392 LOC / 307,2 MB, concurrency 200, 400 query. Keduanya butuh host ≥4 core / 8 GiB
(L5) dan ≥8 core / 16 GiB (L6).

---

## 4. Flow kerja bila L2 dimulai (urutan wajib, dari plan)

```
(0) L1 CLOSED-WON  ──►  syarat mutlak; tools/level_gate.py harus mengizinkan
        │
(1) R E S E T  ADMISSION : materialize + verify_materialized L2  →  admission_check("L2")
        │            gagal → catat shortfall (class C) → berhenti, lapor pengguna
        ▼
(2) UKUR (institutional stress test) : semua produk, semua sel, N + seed + CI dicatat
        │            produk yang tidak bisa → UNSUPPORTED (bukan nol)
        ▼
(3) NAMAI MINUS : daftar sel kalah/seri + mekanisme (bukan gejala)
        ▼
(4) RISET : apa yang lawan lakukan berbeda + hipotesis dengan prediksi terukur
        ▼
(5) RENCANA : scope, DoD berisi perintah, kill criterion, skor §5 (GOOD/BAD/Net)
        ▼
(6) PROTOTIPE : artefak terkecil yang menguji hipotesis (throwaway atau promotable)
        ▼
(7) BUILD + REVIEW : perubahan + test (RED→GREEN), ruff/pyright bersih, tidak menurunkan ambang
        ▼
(8) PELAJARAN : entri LEDGER (gejala → bukti → sebab → aturan → di mana diterapkan)
        │
        └──► ukur ulang. Minus tertutup? level berikutnya / tutup level.
             Belum? kembali ke (4) dengan bukti baru — bukan lever yang sama (aturan anti-loop).
```

Gate quality check (plan §3 langkah 5 — wajib, bukan opsional):

```bash
.venv/bin/pytest -q bench/institutional/ tests/test_institutional_*.py
.venv/bin/python bench/institutional/repobench.py --render-only
.venv/bin/pytest -q tests/
.venv/bin/ruff check src tests tools bench
.venv/bin/pyright src
```

Syarat CLOSED-WON untuk level mana pun (10 syarat, plan §2): (1) unggul dari **kedua** lawan
pada metrik primer level itu; (2) signifikan (Wilcoxon berpasangan, Holm); (3) |Cliff| ≥ 0,147;
(4) `power_note` ADEQUATE; (5) tidak ada minus terbuka di ledger level itu; (6) sel artefak/engineering
tidak mundur; (7) semua suite institusional hijau; (8) reproducible (korpus + instrumen di-pin,
baris mentah disimpan); (9) verifikasi independen nol divergensi; (10) tidak ada ambang diturunkan.

---

## 5. Aturan yang mengikat untuk L2–L6 (jangan dilanggar)

- **Tidak ada lompatan level.** Mengukur level lebih awal = pelanggaran protokol; angkanya tidak
  dihitung (sudah terjadi pada L2 — `L2.protocol_violation`).
- **Tidak ada ambang/kontrak diturunkan** untuk meloloskan admission.
- **Produk yang tidak bisa mencoba segmen = `UNSUPPORTED`**, bukan skor nol.
- **Coverage wajib dideklarasikan** berdampingan dengan skor (tiga produk mengindeks subset
  berbeda: 84,5 / 48,1 / 41,1 % di L2 → tanpa itu total mentah tidak sebanding).
- **Sampel tidak pernah dipresentasikan sebagai set penuh**; selalu N, seed, CI.
- **Setiap siklus berakhir di entri LEDGER**, termasuk yang gagal.
- **Blocker class:** A (cacat saya) → saya selesaikan; B (arsitektur produk) dan C (hardware) →
  saya prototipe + skor dulu, **pengguna yang memutuskan**; D (eksternal) → saya laporkan.

---

## 6. Blocked saat ini — angka shortfall persis

| Level | butuh (kontrak) | host terukur | kekurangan | kelas |
|---|---|---|---|---|
| L2 | 2 core / 4 GiB RAM / 2 GiB disk | 2 core / 3.911,3 MiB / 84,30 GiB | **RAM −193.654.784 B (−184,7 MiB)** | C |
| L3 | 4 core / 8 GiB / 4 GiB | sama | **−2 core; RAM −4.488.622.080 B (−4.280,7 MiB)** | B + C |
| L4 | 4 core / 8 GiB / 4 GiB | sama | **−2 core; RAM −4.280,7 MiB** | C |
| L5 | 4 core / 8 GiB / 8 GiB | sama | **−2 core; RAM −4.280,7 MiB**; concurrency 100 belum terbukti | C |
| L6 | 8 core / 16 GiB / 16 GiB | sama | **−6 core; RAM −12.472,7 MiB (12,18 GiB)** | C |

Host terukur: 2 core fisik, 4.101.312.512 B RAM (3.911,3 MiB), 90.515.689.472 B disk bebas
(84,30 GiB). Tidak pernah disk yang menahan. Sumber: `docs/research/l1-run11-report.md` §6.

---

## 7. Kalimat penutup yang jujur

L2–L6 **belum dikerjakan** karena aturan plan (L1 belum tertutup) dan karena kontrak host
belum terpenuhi (L2 kurang 184,7 MiB RAM; L3–L6 kurang core dan RAM jauh lebih besar). Yang
sudah ada: kontrak, korpus L1–L3, staging L4, keputusan admission, pengukuran blocker, dan
run L2/L3 yang tercatat — semuanya dengan alamat di §0. Yang belum ada: korpus L4 admitted,
korpus L5–L6, korpus L3 terverifikasi, dan verdict kualitas L2. Tidak ada yang disembunyikan
dan tidak ada angka yang dihitung sebagai kemajuan di luar aturan plan.
