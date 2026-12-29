# Peta alamat L1 → L6 (semua yang sudah & belum dikerjakan)

Navigasi: [rantai L1→L6](levels/README.md) · [dokumentasi L2–L6](level-l2-to-l6.md) · [indeks semua dokumen](INDEX.md)

Repo: `/root/know-your-context` · status: **L1 OPEN**, 0/6 level tertutup (0,0 %).
Setiap baris menyebut satu alamat nyata; semuanya diverifikasi ada di disk.

---

## L1 — sudah dikerjakan, masih OPEN

**Dokumen (pintu masuk: `docs/l1/l1-00-index.md`)**

| Alamat | Tugas |
|---|---|
| `docs/l1/l1-00-index.md` | index + peta dokumen + aturan anti-duplikasi |
| `docs/l1/l1-01-position.md` | posisi L1: skor 3 produk, 10 syarat, persen |
| `docs/l1/l1-02-blockers.md` | kendala kritikal vs minor + sebab-akibat |
| `docs/l1/l1-03-defects.md` | kekurangan lain (instrumen, bias review) |
| `docs/l1/l1-04-todo.md` | TODO global → spesifik |
| `docs/l1/l1-05-plan.md` | rencana pengguna verbatim |
| `docs/l1/l1-06-evidence.md` | perintah reproduksi + artefak + exit code |
| `docs/l1/l1-07-minor-backlog.md` | minor yang sengaja ditunda |
| `docs/l1/l1-08-cycle4-thinking.md` | pemikiran + audit + revisi siklus 4 |
| `docs/l1/check_links.py` | pemeriksa tautan dokumen L1 |

**Laporan pengukuran + pra-registrasi**

| Alamat | Isi |
|---|---|
| `docs/institutional/preregistration-swebench-localization.md` | pra-registrasi metrik primer (N=36, seed 20261129) |
| `docs/institutional/swebench-localization-run1.md` | hasil run-1 (35 berpasangan) |
| `docs/institutional/swebench-localization-segment.md` | segmen 300 instance (leakage 23,0/16,0/77,0 %) |
| `docs/institutional/segments.md` | koreksi klasifikasi segmen |
| `docs/institutional/prereg-cycle4.md` | pra-registrasi siklus 4 (lever A, B) |
| `docs/institutional/cycle4-results.md` | verdict siklus 4: A dan B KILLED |
| `docs/institutional/prereg-lever-c-source-file.md` | pra-registrasi lever C |
| `docs/institutional/lever-cd-results.md` | hasil lever C, D |
| `docs/institutional/lever-cdef-results.md` | hasil lever C–F (termasuk E, F) |
| `docs/institutional/prereg-lever-f-heldout.md` | pra-registrasi konfirmasi F |
| `docs/institutional/lever-f-heldout-results.md` | hasil konfirmasi F (32 sel) |
| `docs/institutional/prereg-lever-g-testpath-prior.md` | pra-registrasi lever G |
| `docs/institutional/lever-g-results.md` | hasil G (+ koreksi SUPERSEDED) |
| `docs/institutional/lever-g-comparison.md` | G vs lawan |
| `docs/institutional/prereg-lever-h-label-unique.md` | pra-registrasi lever H |
| `docs/institutional/lever-h-results.md` | hasil H: CONFIRMED (24 sel) |
| `docs/institutional/lever-h-comparison.md` | H vs lawan (59 sel gabungan) |
| `docs/institutional/name-anchor-implementation.md` | implementasi H di `src/` |
| `docs/institutional/k1-candidate-research.md`, `k2-ranking-research.md` | riset siklus 3 |
| `docs/institutional/candidate-generation-cycle2.md`, `candidate-aggregation-implementation.md` | leveraged H/agregasi |
| `docs/institutional/body-index-tradeoff.md`, `rerank-prototype.md`, `ordering-fix.md` | lever yang ditolak (L-017, L-018) |
| `docs/frameworks/LEDGER.md` | pelajaran L-001 … L-029 |
| `docs/frameworks/records/decision-*.json` | blok keputusan GOOD/BAD/Net |

**Kode + test**

| Alamat | Isi |
|---|---|
| `src/know_your_context/name_anchor.py` | lever H (baru) |
| `src/know_your_context/service.py` | `_ordered_candidates`, `_aggregate_candidates`, `label_file_counts` |
| `src/know_your_context/retrieval.py` | `LexicalIndex`, `SEARCHABLE_FIELDS`, bobot field |
| `src/know_your_context/store.py` | schema v10, `retry_failed_refs`, `idx_nodes_node_id` |
| `src/know_your_context/ingest/pipeline.py` | `_InternCache`, `_intern_batch` |
| `tests/test_name_anchor.py` | 12 test lever H |
| `tests/test_candidate_aggregation.py` | 12 test agregasi |
| `tests/test_intern_cache.py` | 7 test cache intern |
| `tests/test_schema_migrations.py`, `tests/test_store_v9.py` | migrasi/schema v10 |

**Harness + hasil mentah**

| Alamat | Isi |
|---|---|
| `bench/institutional/swebench.py` | driver SWE-bench-Lite (draw, run, ukur) |
| `bench/institutional/verify_swebench.py` | verifier independen |
| `bench/institutional/stats.py` | Wilcoxon, Cliff, power, Holm |
| `bench/institutional/results/swebench-run1/` | raw + summary + report run-1 (35 sel) |
| `bench/institutional/results/swebench-run2/` | raw run-2 (kyc) |
| `.cache/institutional/swebench-localization/` | segmen 300 instance + 297 tree + skrip build/verify |
| `scratch/l1-cycle4/` | runner siklus 4 + 35 sel A/B + QC |
| `scratch/h-replay/` | replay lever H (91 sel) |
| `scratch/heldout/`, `scratch/heldout-g/`, `scratch/heldout-h/` | tiga sampel konfirmasi (36/24/24) |
| `scratch/g-replay/` | replay lever G (67 sel) |
| `scratch/l1-candidates/`, `scratch/candidate-proto/`, `scratch/l1-ranking/` | prototipe riset |

**State + gate**

| Alamat | Isi |
|---|---|
| `.superpowers/finish-loop/LOOP-V4-STATE.json` | state mesin (kondisi 10 syarat, `cycle4_outcome` A–H) |
| `.superpowers/finish-loop/STATE.md`, `EVENTS.jsonl` | log state + event |
| `tools/level_gate.py` | gate level (`L1 OPEN blocker=A`, `REFUSED: L2 may not start`) |
| `docs/plans/LEVEL-LOOP-V4.md` | plan induk (otoreitas tertinggi) |
| `docs/plans/per-level-improvement-loop-v3.md` | siklus 7 langkah + tabel kebutuhan tiap level |

---

## L2 — belum dikerjakan (dokumen: `docs/level-l2-to-l6.md`)

| Alamat | Isi |
|---|---|
| `docs/level-l2-to-l6.md` | **dokumen lengkap L2–L6**: alasan, kontrak, yang sudah ada, flow, alamat, shortfall |
| `bench/competitive/levels.py` | kontrak workload L1–L6 (L2: 1.000 file / 58.295 LOC / 4 MB / conc 10 / 60 query / 2 core 4 GiB) |
| `bench/competitive/host_admission.py` | `admission_check`, physical cores, RAM, disk |
| `docs/research/l2-run1-report.md` | L2 run-1: contract REFUSED vs fisik COMPLETED |
| `docs/research/l2-run2-report.md` | L2 run-2: fair-share, 9/9 exit 0, coverage 84,5/48,1/41,1 % + addendum W1 resolved |
| `.cache/competitive-acquisition/benchmarks/L2/admission-L2.json` | keputusan admission: `admitted: false` (RAM kurang 184,7 MiB) |
| `.cache/competitive-acquisition/benchmarks/L2/fair-share/L2/` | korpus fair-share terverifikasi (digest `232e1dba…`) |
| `.cache/competitive-acquisition/benchmarks/L2/run1..run4/` | 4 putaran run (raw + manifest) |
| `docs/research/l1-run11-report.md` §6 | tabel shortfall L2–L6 (angka persis) |

## L3 — belum (blocker class B + C)

| Alamat | Isi |
|---|---|
| `.cache/competitive-acquisition/benchmarks/L3/run1/` | run L3: rep1–rep3, `aggregate.json`, log, `admission-L3.json`, `verification-L3.json` |
| `.cache/competitive-acquisition/benchmarks/L2/admitted/L3/` | pohon korpus 5.000 file (belum terverifikasi) |
| `src/know_your_context/projection.py` | `ARTIFACT_MAX_BYTES_CEILING` (256 MiB, line 153), `FRAGMENT_GATE_NODE_CEILING` (line 623) |
| `docs/institutional/l1-blocker-research.md` §158 | pesan `nodes has 140819 entries; max is 131072` |

## L4 — belum (staging ada, belum admitted)

| Alamat | Isi |
|---|---|
| `.cache/competitive-acquisition/20261122-l4/staging/L4/` | staging 12.939 file / 4,7M LOC / 219 MB, `STAGED_NOT_ADMITTED` |
| `docs/research/l4-admission-closure-review.md` | 6 gate penutupan yang belum terpenuhi |
| `docs/research/l4-admission-gap-review.md`, `l4-admission-next-wave.md`, `l4-first-blocker-review.md` | gap + next wave |
| `docs/research/l4-first-allocation-runbook.md`, `l4-first-allocation-execution-wave.md` | runbook alokasi L4 |
| `docs/research/l1-l3-admission-decision.md` | konflik kapasitas: L4 hanya sisa 384 file |

## L5 — belum (tidak ada korpus)

| Alamat | Isi |
|---|---|
| `bench/competitive/levels.py` | kontrak L5: 10.274 file / 4.235.196 LOC / 153,6 MB / conc 100 / 200 query / 4 core 8 GiB |
| `docs/research/l1-run11-report.md` §6 | shortfall: −2 core, −4.280,7 MiB; korpus "absent" |

## L6 — belum (tidak ada korpus)

| Alamat | Isi |
|---|---|
| `bench/competitive/levels.py` | kontrak L6: 20.548 file / 8.470.392 LOC / 307,2 MB / conc 200 / 400 query / 8 core 16 GiB |
| `docs/research/l1-run11-report.md` §6 | shortfall: −6 core, −12.472,7 MiB (12,18 GiB); korpus "absent" |

---

## Ringkasan status

| Level | State | Dokumen | Alasan belum/tidak tertutup |
|---|---|---|---|
| L1 | **OPEN** | `docs/l1/` | 4 dari 10 syarat CLOSED-WON belum: ahead, signifikan, efek, no_open_minus |
| L2 | NOT_STARTED (pelanggaran protokol tercatat) | `docs/level-l2-to-l6.md` | L1 belum tertutup + host kurang 184,7 MiB RAM |
| L3 | NOT_STARTED | `docs/level-l2-to-l6.md` | L1 + blocker B (ceiling artefak 256 MiB vs 520,3 MiB) + host kurang 2 core/4.280,7 MiB |
| L4 | NOT_STARTED | `docs/level-l2-to-l6.md` | L1 + staging belum admitted (6 gate) + host |
| L5 | NOT_STARTED | `docs/level-l2-to-l6.md` | L1 + tidak ada korpus + host |
| L6 | NOT_STARTED | `docs/level-l2-to-l6.md` | L1 + tidak ada korpus + host kelas lain (≥8 core, ≥16 GiB) |
