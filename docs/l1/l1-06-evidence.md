# L1 — Bukti: perintah, artefak, exit code

Dokumen ini **hanya** berisi cara membuktikan ulang. Tidak ada interpretasi di sini —
interpretasi ada di [`l1-01`](l1-01-position.md) dan [`l1-02`](l1-02-blockers.md).

Semua perintah dijalankan dari `/root/know-your-context` dengan `.venv/bin/python`.

---

## 1. Status level (satu perintah)

```bash
python3 tools/level_gate.py status
```

Keluaran yang harus terlihat:

```
L1    OPEN          A        ahead_of_both_opponents; statistically_significant; effect_size_adequate; no_open_minus
levels closed: 0/6  →  project 0.0%
```

---

## 2. Skor tiga produk — hitung ulang dari baris mentah

```bash
.venv/bin/python scratch/candidate-proto/cross_run_analysis.py
```

Sumber: `bench/institutional/results/swebench-run{1,2}/raw/{kyc,graphify,codegraph}.jsonl`.

Keluaran kunci:

```
paired instances: 35
kyc run-1 -> run-2 : MRR 0.2004 -> 0.2137 (+0.0133)   wilcoxon p 0.93055
vs graphify        : MRR 0.2137 vs 0.3765   p 0.04967   cliff -0.2841
vs codegraph       : MRR 0.2137 vs 0.3158   p 0.22420   cliff -0.0694
```

Skrip ini **tidak** mengimpor jalur skoring `swebench.py`; ia membaca JSONL dan menghitung
sendiri. Itu yang membuatnya layak disebut hitung ulang.

---

## 3. Verifikasi independen suite

```bash
.venv/bin/python bench/institutional/verify_swebench.py ; echo "exit=$?"
```

Harus berakhir `VERDICT: PASS` dan `exit=0`. Yang diperiksa: digest sampel, keanggotaan 36
qid, dan p-value Wilcoxon dihitung ulang tanpa mengimpor skorer.

---

## 4. Gate kualitas institusi (`LEVEL-LOOP-V4` §3 langkah 5)

```bash
.venv/bin/python -m pytest -q bench/institutional/ tests/test_institutional_*.py
.venv/bin/python bench/institutional/repobench.py --render-only ; echo "exit=$?"
```

Hasil terakhir: **100 passed**, dan `render-only` **exit 0**.

---

## 5. Suite yang menyentuh perubahan produk

```bash
# skema v10, migrasi, store v3–v9, intern cache, plafon
.venv/bin/python -m pytest -q tests/test_store_v3.py tests/test_store_v6.py \
  tests/test_store_v7.py tests/test_store_v8.py tests/test_store_v9.py \
  tests/test_schema_migrations.py tests/test_ops_migrate.py \
  tests/test_intern_cache.py tests/test_ingest_nodes_budget.py \
  tests/test_ingest_refs_budget.py -p no:randomly
# → 209 passed

# lever H + service + ordering
.venv/bin/python -m pytest -q tests/test_candidate_aggregation.py \
  tests/test_service*.py tests/test_candidate_ordering.py -p no:randomly
# → 64 passed
```

---

## 6. Gate record keputusan

```bash
python3 tools/framework_gate.py --sweep
```

Harus: `SWEEP OK: 4 record(s) checked, 0 problem(s)`.

Catatan: `decision-next-step.json` **sengaja** exit 1 (input voting, bukan task record), dan
`T-0003-negative-case.json` **sengaja** exit 1 (fixture negatif). Kalau keduanya mulai lulus,
gate-nya sudah kehilangan gigi.

---

## 7. Segmen dan korpus

| Aset | Lokasi | Bukti keabsahan |
|---|---|---|
| Segmen localization 300 instance | `.cache/institutional/swebench-localization/` | `verify_segment.py` exit 0; digest `88b16689daaa2ee4…` |
| Korpus L1 kanonik | digest `225a9f7a9b0a494f…19dc0` | 100 file / 1.307.413 B / 16.860 LOC |
| Korpus L2 fair-share | digest `232e1dba7289c302…` | 1.000 file / 230.681 LOC / 7 sumber |
| Raw run-1 | `bench/institutional/results/swebench-run1/raw/` | 3 produk |
| Raw run-2 | `bench/institutional/results/swebench-run2/raw/kyc.jsonl` | 36 sel, 35 OK |

Verifikasi segmen:

```bash
.venv/bin/python .cache/institutional/swebench-localization/verify_segment.py ; echo "exit=$?"
```

---

## 8. Angka efisiensi (run-11)

Sumber: `docs/research/l1-run11-report.md`. Nilai yang dikutip di [`l1-01`](l1-01-position.md) §2:

| Sel | Nilai | Baris sumber |
|---|---|---|
| artifact KYC / graphify / codegraph | 729.088 / 773.363 / 905.445 B | tabel `ingest_artifact_mb` |
| ingest wall | 2.54 / 5.86 / 6.83 s | tabel wall |
| query p50 | 540 / 884 / 772 ms | tabel query |
| ingest peak RSS | 64.9 / 184.0 / 308.4 MB | tabel RSS |

Konvensi yang dipakai: `artifact_mb` = **MiB** (×1.048.576), bukan MB desimal. Salah konvensi
di sini pernah menghasilkan selisih 4.8 % yang salah arah.

---

## 9. Bukti perbaikan produk (dari sesi ini)

| Klaim | Perintah/artefak | Angka |
|---|---|---|
| Indeks `node_id` | probe pada store 107.539 node | 15,5207 ms → 0,0172 ms (902×) |
| Wall django | `dj4` (berkas timing **sudah terhapus**, lihat D-8) | 5.417 s → 1.453,68 s |
| Baris identik | query `COUNT(*)` pada store v10 | 107.539 / 146.853 / 171.030 / 104.721 |
| Plafon dari ukuran input | ingest pohon django | exit 0 (dulu `nodes 65576 > 65536`) |
| Retry batch | microbenchmark 2.000 ref | 1.284 ms → 73 ms (17,5×) |
| Trim loop | `scratch/candidate-proto/trim_cost_port.py` | 93 build/302 ms → 8 build/15,7 ms |

Yang **tidak** bisa dibuktikan ulang hari ini: wall-clock django (artefak mentah terhapus).
Yang masih bisa: hitungan baris dan klaim indeks.

---

## 10. Reproduksi run penuh (bila sampel diperbesar)

```bash
# pre-registrasi yang mengikat
cat docs/institutional/preregistration-swebench-localization.md
# jalankan (resumable; sel yang sudah ada tidak diulang)
.venv/bin/python bench/institutional/swebench.py --products kyc \
  --out bench/institutional/results/swebench-run3
```

Runner menolak berjalan bila `per_repo × jumlah repo ≠ declared sample_size` — sampel tidak
bisa diubah diam-diam.

→ Kembali ke posisi: [`l1-01-position.md`](l1-01-position.md)
→ Kembali ke peta: [`l1-00-index.md`](l1-00-index.md)
