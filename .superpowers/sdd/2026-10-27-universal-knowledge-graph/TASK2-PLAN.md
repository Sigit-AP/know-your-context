# TASK2-PLAN — Rencana Eksekusi Penutupan Temuan Verdict (Semua < 90% → Target Operator)

**Penyusun:** SUB-158 (planner) · **Tanggal:** 2026-11-08 · **HEAD dasar:** `5952097` (cluster A/C) / `b786c42` (cluster B)
**Sumber:** `docs/research/cluster-a-verdict.md`, `docs/research/cluster-b-verdict.md`, `docs/research/cluster-c-verdict.md`, `VERDICT-FRAMEWORK.md`, `PROFESSION-MAP.md`
**Target operator:** setiap temuan di bawah 90% ditutup sampai verdict ≥200% relatif referensi pada dimensi terkait, level profesional ≥95%.
**Aturan keras (dari VERDICT-FRAMEWORK + kontrak):** kontrak beku v1–v5 tidak disentuh; no-AI boundary; setiap fix membawa proof test yang lulus + angka before/after dengan perintah reproduksi; rasio vs 0 = null/unbounded; missing gate = merah, bukan N/A.

---

## 1. Inventarisasi SEMUA Temuan + Prioritas RICE

Skala RICE yang dipakai konsisten di seluruh tabel:
- **R (Reach)** = estimasi frekuensi jalur tereksekusi per hari operasi normal (write/query/ingest/resolve/audit).
- **I (Impact)** = 3 (blocker skala / liveness / ≥10× perf), 2 (degradasi permanen / ≥2×), 1 (terukur tapi sempit), 0.5 (kosmetik/by-design documented).
- **C (Confidence)** = keyakinan dari bukti verdict (semua ≥80% karena semua terukur).
- **E (Effort)** = person-day builder (termasuk test + gate).
- **RICE = R×I×C/E.**

### 1A. Cluster A (store / superpower / serve flow / audit-journal)

| ID | Temuan | Bukti terukur (dari verdict) | Severity | R | I | C | E | RICE |
|---|---|---|---|---|---|---|---|---|
| S1 | `insert_event` menjalankan `SELECT COUNT(*) FROM event_log` per insert → O(N)/tulis, O(N²) seumur store | `store.py:874`; EXPLAIN SCAN covering index; 73,4 ms cold @160k; lane A 645→290 ops/s (5k→160k) | Sedang | 500 | 2 | 95% | 0,5 | **1900** |
| S2/A1 | `verify_chain` `fetchall()` seluruh event_log → O(N) memori | `store.py:921`; 12,71 s + RSS 951 MiB @160k; ekstrapolasi ~1M event → ~6 GiB → OOM di host 3 GiB | Sedang-tinggi | 10 | 3 | 95% | 1 | **285** |
| D1 | Writer thread `_WriteArbiter._thread` TIDAK terdaftar di worker watchdog → daemon "setengah hidup" bila writer mati | `superpower.py:1683-1742` (4 register, tanpa writer); `_run` tanpa try/except terluar (`:979-1033`) | Sedang-tinggi | 1 | 3 | 90% | 0,5 | **540** |
| D3 | Publish per dirty-loop = full projection rebuild O(K) | `projection.py:817-825`; rebuild @seq=2010 = 300–540 ms/publish; p50 tulis M2 240 ms | Sedang | 100 | 2 | 90% | 3 | **600** |
| S3 | `invocation_journal.effective_idempotency_key` tanpa indeks (hanya jalur konflik) | `store.py:1057-1062`; EXPLAIN SCAN invocation_journal | Rendah | 5 | 0,5 | 90% | 0,25 | **90** |
| D2 | Token-bucket `clear()` me-reset SEMUA aktor saat >512 aktor | `superpower.py:2262-2268` | Rendah | 2 | 1 | 90% | 0,5 | **36** |
| F1 | FrameReader off-by-one: batas efektif max−1 byte | `rpc.py:144-152` (analisis perilaku `readline(limit)`) | Rendah | 100 | 0,5 | 85% | 0,25 | **170** |
| A2 | `recover_incomplete` menutup journal satu-per-satu (O(j) txn) | `audit.py:214-246` | Rendah | 1 | 1 | 90% | 0,5 | **18** |
| A3 | Double-`complete` konkuren → `sqlite3.IntegrityError` mentah bocor (bukan typed) | `audit.py:128-166` (analisis) | Rendah | 1 | 1 | 85% | 0,5 | **17** |
| F2 | Read path = 2 txn audit per read → ceiling read 72,7/s | `service.py:806-839`; terukur B3-M3 | Catatan arsitektur (by design) | — | — | — | — | **TIDAK dikerjakan** (harga kontrak audit; hanya didokumentasikan di ops doc) |
| F3 | Notifikasi JSON-RPC id=None ditelan (spek MCP) | `superpower.py:2038-2041` | By design | — | — | — | — | **TIDAK dikerjakan** |
| S4 | Head lookup `ORDER BY event_seq DESC LIMIT 1` tampil SCAN di EXPLAIN | diverifikasi rowid traversal, tidak degradasi | Bukan bug | — | — | — | — | **TIDAK dikerjakan** |

### 1B. Cluster B (ingest / resolve / synthesis / retrieval / analytics / kernel)

| ID | Temuan | Bukti terukur | Severity | R | I | C | E | RICE |
|---|---|---|---|---|---|---|---|---|
| Q1 | Freshness fingerprint FTS = `count(*)+sum(length())` SCAN `symbols` penuh per cold query | 1.701–2.004 ms @1,72 GB vs FTS match 50 ms; cold p95 37,5ms→932,7ms→**5.760 ms** (15k→477k→1,85M); ~97% waktu cold = penjaga freshness | Tinggi (blocker skala) | 1000 | 3 | 95% | 1,5 | **1900** |
| R1 | `_tail_candidates` = `name LIKE '%.tail'` full SCAN `symbols` per ref; tidak ada kolom/indeks `name_tail` | 6,7 ms @14.896 simbol → **879 ms @1.847.104 simbol per ref** | Tinggi (blocker ingest skala) | 500 | 3 | 90% | 2 | **675** |
| B4 | `propose_primary_splits` = 92% wall ingest (134,4s/145,4s; 56,8 juta akses enum `.value`; 10.859 `contains_children`) | cProfile 1 rep, store kecil; ingest 3,6→0,50 file/s | Tinggi | 100 | 3 | 95% | 2 | **1425** |
| B3/K2 | GIL ditahan sepanjang ekstraksi Rust (tanpa `py.allow_threads`) | 24 file: serial 123 ms vs ThreadPool(2) 151 ms → **0,81×**; workers dari HardwarePlan tak berguna | Tinggi (multi-core mati) | 200 | 3 | 90% | 1 | **540** |
| B1/K1 | Kernel Rust divergen di 5/36 file requests (13,9%): `name must be a non-empty string`; fallback +68%/file; parity test hanya fixture (K4) | `__init__.py`, `api.py`, `help.py`, `utils.py`, `test_requests.py`; help.py 10,98 vs 6,53 ms | Sedang-tinggi (klaim parity palsu) | 200 | 2 | 90% | 2 | **180** |
| B2/K3 | `spec.engine` tidak dibaca routing: 16/33 bahasa selalu coba-kernel-gagal-fallback (+27%/file) | Package.swift 1,55 vs 1,22 ms | Sedang | 200 | 1,5 | 95% | 0,5 | **570** |
| S1B | Synthesis N+1: `module_member_calls` per-ref `symbol_by_node`+`outgoing_edges`+`symbols_in_path` | **114,4 s** 12 pass @15k simbol; 13.410 kandidat → 0 insert | Sedang-tinggi | 50 | 2,5 | 90% | 2 | **562** |
| Q2 | Channel LIKE tanpa cap: miss cold = scan penuh + fuzzy 5000 | 110 ms @15k → **4.453 ms @1,85M** | Sedang | 50 | 1 | 85% | 0,5 | **85** |
| S2B | Yield synthesis kode 0,4% (13/3.547); biaya 114 s vs hasil 0 sebagai default ON perlu dievaluasi | fase A + C1 | Pertanyaan produk | — | — | — | — | **Diputuskan di WS-D**: tetap ON dengan N+1 dibatch; TIDAK mematikan pass tanpa persetujuan operator |
| R2 | `_module_file` suffix LIKE → SCAN files | murah hari ini (linear thd jumlah file) | Rendah | 50 | 0,5 | 90% | 0,5 | **45** |
| A1B | Pagerank 13,3–16× lebih lambat dari networkx (harga Decimal) | 149,7 vs 11,2 ms @n=512 | **By design (integritas)** | — | — | — | — | **TIDAK dikerjakan** |
| A2B | Cap keras Louvain 2048 / reachability 1024 / motif 256 | fail-closed `GraphCapExceededError` | **By design (titik integritas)** | — | — | — | — | **TIDAK dikerjakan** |
| BENCH | bench/codebase strict gate **MERAH**: edges 1561 vs pin 1557 (+4 drift deterministik) | cluster-b verdict §3 Detail; ledger 20261102T011633Z | **Release blocker** | ∞ | 3 | 90% | 1 | **P0** |

### 1C. Cluster C (security / hardware / ops / webview / kontrak)

| ID | Temuan | Bukti terukur | Severity | R | I | C | E | RICE |
|---|---|---|---|---|---|---|---|---|
| F1C | `CapabilityStore.audit()` O(n²): full-read log per append | `capabilities.py:544-578`; issue 50 token = 69,4 ms/op dan naik | Sedang (batas skala) | 10 | 1,5 | 90% | 1 | **135** |
| F2C | Hotspot kompleksitas: `_make_handler` C=68, `run_diagnostics` C=47, `run_doctor` C=38, `load_switches` C=23, `cli_scraping_violations` C=21, `_check_source_link` C=20, `verify_provenance`/`probe_gpu` C=19, `probe_disk_kind`/`_coerce_typed`/`watchdog.check_once` C=17 | cx_scan.py (AST McCabe) | Maintainability debt | 5 | 1 | 90% | 2 | **22,5** |
| F5C | `_auth_disabled` webview pakai `== "1"` mentah vs `parse_switch_bool` | `webview.py:539-543` (dev-only) | Rendah | 5 | 0,5 | 95% | 0,25 | **47,5** |
| F6C | Autoscaler tanpa hysteresis (flapping ceil(load1)) | `autoscaler.py` | Rendah | 10 | 0,5 | 85% | 0,5 | **42,5** |
| F3C | Prefix env `KYS_*` legacy di ≥6 lokasi | **dipin test — disengaja** | Naming debt terdokumentasi | — | — | — | — | **TIDAK dikerjakan** (ter-pin; migrasi butuh kontrak perubahan eksplisit) |
| F4C | Entropy-run boundary (base64url/hex/single-case lolos) | desain sadar, dok jujur | By design | — | — | — | — | **TIDAK dikerjakan** |

**Urutan prioritas gabungan (RICE):** S1 = Q1 (1900) > B4 (1425) > R1 (675) > D3 (600) > B2 (570) > S1B (562) > B3 = D1 (540) > B1 (180) > F1/F1C (170/135) > Q2 (85) > S3 (90) > F5C (47,5) > R2 (45) > F6C (42,5) > D2 (36) > F2C (22,5) > A2 (18) > A3 (17). **BENCH gate = P0 di luar RICE** (release blocker, dikerjakan sebagai diagnosis dini + gate akhir).

---

## 2. Rencana per Workstream (urutan dependensi)

Dependensi kunci yang menentukan urutan:
1. **WS-G (diagnosis) lebih dulu** — drift +4 edge harus dipahami SEBELUM fix kernel (WS-C) karena fix kernel mengubah output ekstraksi → mengubah edges → bentrok dengan pin bench yang sama.
2. **WS-B name_tail butuh migrasi skema v6 (additive)** → jadwalkan lebih awal agar backfill tidak menumpuk; migrasi v6 HARUS additive-only (kontrak beku v1–v5 tidak disentuh, digest 7/7 tetap MATCH).
3. **WS-C (kernel) sebelum WS-B final bench** — fix divergensi mengubah himpunan simbol/edge korpus; re-pin bench/codebase hanya SETELAH kernel stabil.
4. **WS-E (writer supervision D1) independen** tapi publish rebuild (D3) menyentuh `projection.py` yang sama dengan freshness watermark (Q1) — koordinasikan: Q1 memakai `event_high_watermark`; D3 incremental projection membaca watermark yang sama.
5. **WS-A (store) independen penuh** — bisa paralel dengan semua.
6. **WS-G (gate akhir) terakhir** — re-run semua gate setelah semua fix.

### WS-A — Store: COUNT(*) + indeks + verify_chain memori (S1, S2, S3)
**Target verdict:** Store profesional 88,6 → ≥95; serial-path throughput @160k kembali ≥90% dari throughput @5k (dari 45%).

| Item | Fix | Kill criteria (berhenti/rollback bila) | Ukur before/after (perintah persis) | Target angka |
|---|---|---|---|---|
| S1 | Anchor count dibaca dari `system_state.chain_event_count` lalu +1 dalam transaksi yang sama (bukan COUNT(*) per insert) | Chain verify gagal di SATU run, atau gate `tests/test_serve_gates.py` merah | Before: EXPLAIN `SELECT COUNT(*) FROM event_log` → `SCAN event_log USING COVERING INDEX`; lane A throughput 645→290 ops/s. After: EXPLAIN harus `SEARCH system_state`; re-run lane A → throughput @160k ≥580 ops/s (≥90% dari 645) | 0 SCAN di insert path; O(1) per tulis |
| S2 | `verify_chain` streaming (iterator per batch ter-paginasi, mis. 4096 event), RSS terbatas | RSS after > 200 MiB @160k event, atau waktu verify memburuk >20% | Before: `store.py:921` fetchall → 12,71 s / RSS 951 MiB @160k. After: ukur RSS puncak + wall di store yang sama | RSS puncak ≤150 MiB @160k; wall ≤15 s; linear-in-time, konstan-in-memory |
| S3 | Tambah indeks pada `invocation_journal.effective_idempotency_key` di migrasi v6 (bersama WS-B) | EXPLAIN tetap SCAN setelah migrasi | Before: EXPLAIN lookup konflik → `SCAN invocation_journal`. After: `SEARCH ... USING INDEX` | 0 SCAN di `_conflicting_reuse` |

### WS-B — Retrieval freshness event-driven + resolver name_tail (Q1, R1, Q2, R2)
**Target verdict:** cold p95 @1,85M simbol 5.760 ms → ≤150 ms (≥38×; melampaui syarat ≥200% dimensi performa); tail-tier per ref 879 ms → ≤1 ms.

| Item | Fix | Kill criteria | Ukur before/after | Target angka |
|---|---|---|---|---|
| Q1 | Fingerprint freshness diganti `event_high_watermark` (mekanisme LRU yang SUDAH ada); SCAN hanya saat watermark bergerak | Recall ground-truth turun: `bench/codebase/run.py run` hit@10 < 15/15 atau top-1 < 15/15 | Before: EXPLAIN fingerprint → SCAN symbols, 1.701–2.004 ms @1,72 GB; cold p95 5.760 ms @1,85M (measure_c2.py). After: ulangi 3 titik skala (15k/477k/1,85M) pada dataset ter-pin yang sama | cold p95 @1,85M ≤150 ms; fingerprint O(1) |
| R1 | Migrasi v6 additive: kolom `name_tail` ter-materialisasi + indeks; `_tail_candidates` memakai `name_tail = ?` | Determinisme rusak: bench/codebase 2 run tidak byte-identik; atau migrasi gagal fail-closed di store v5 lama | Before: EXPLAIN `_tail_candidates` → `SCAN symbols`; 879 ms/ref @1,85M. After: EXPLAIN → SEARCH idx; ukur per-ref di store yang sama | ≤1 ms/ref @1,85M (≥800×); EXPLAIN SEARCH |
| Q2 | Cap pada channel LIKE (reuse pola cap fuzzy 5000): hard limit kandidat + typed degradation note | Urutan tier berubah (fuzzy tidak boleh menyalip LIKE): ladder skor 1.0/0.9/0.8/0.5 vs 0.4/(1+d) harus tetap terpisah | Before: miss cold 4.453 ms @1,85M. After: ulangi miss cold di store sama | miss cold @1,85M ≤500 ms |
| R2 | (Bundel R1) indeks ekspresi suffix untuk `_module_file` bila biaya terukur >1 ms @13,8k files | EXPLAIN tetap SCAN dan >5 ms | Before: SCAN files. After: SEARCH atau terbukti ≤1 ms | ≤1 ms atau indeks |

### WS-C — Kernel Rust: routing + allow_threads + divergensi 5 file (B1, B2, B3, K4)
**Target verdict:** kernel melayani bahasa yang terkompilasi tanpa pajak fallback; paralelisme ekstraksi ≥1,8× di 2 thread; divergensi 5 file = 0; parity test menguji korpus nyata.

| Item | Fix | Kill criteria | Ukur before/after | Target angka |
|---|---|---|---|---|
| B1 | Perbaiki divergensi `name must be a non-empty string` di walker Rust untuk pola `__init__.py` dkk; tambah test parity atas korpus requests nyata (36 file) | Output Rust ≠ output Python di SATU file korpus setelah fix (harus byte-identical), atau `.so` butuh unsafe | Before: loop `extract_source_via_kernel` atas `corpus/requests/**/*.py` → 5/36 EXTRACTION_ERROR; help.py 10,98 vs 6,53 ms (+68%). After: loop sama | 0/36 divergen; pajak fallback 0%; test parity korpus-nyata hijau |
| B2 | Routing `extract_source()` menghormati `spec.engine` (python-engine → langsung Python walker) | Satu bahasa engine="python" malah dirutekan ke kernel (grep routing) | Before: Package.swift 1,55 vs 1,22 ms (+27%). After: ukur file swift sama | 0 attempt kernel untuk engine=python; +0% pajak |
| B3 | `py.allow_threads` di PyO3 wrapper (`kernel-rust/src/lib.rs`) | Speedup 2-thread tetap <1,3× (berarti GIL masih tertahan — cari titik tahan lain) | Before: ThreadPool(2) vs serial 24 file = 0,81× (123 vs 151 ms). After: ulangi | ≥1,8× di 2 thread; scaling ~linear di 4+ core |
| K4 | Test parity diperluas dari fixture per-bahasa ke korpus vendored ter-pin | Test baru flaky di 2 run (harus deterministik) | `pytest tests/test_kernel_rust.py -q` (16 test → +korpus) | exit 0, mencakup ≥36 file nyata |

### WS-D — Synthesis N+1 + propose_primary_splits (S1B, B4, S2B)
**Target verdict:** wall ingest 145,4 s → ≤15 s pada korpus yang sama (~13×); synthesis 12 pass @15k simbol 114,4 s → ≤3 s.

| Item | Fix | Kill criteria | Ukur before/after | Target angka |
|---|---|---|---|---|
| B4 | `propose_primary_splits`: hoist enum `.value` keluar loop; containment dihitung sekali per batch (bukan rekonstruksi per kandidat) | Output proposal berubah semantik (diff proposal sebelum/sesudah pada store sama harus kosong); atau cProfile after masih >30% di fungsi ini | Before: cProfile 1 rep → `_primary_suggestions` 134,4 s/145,4 s (92%), 56,8M akses enum. After: cProfile ulang korpus sama | `propose_primary_splits` ≤10% wall ingest; total ≤15 s (~13×) |
| S1B | Batch-kan kandidat synthesis berat (join set sekali per pass, bukan N+1 per ref) — pola prefetch yang sudah ada (SUB-135) | Edge hasil synthesis berubah (diff edge inserted pada store identik harus 0 perbedaan) | Before: 12 pass 114,4 s @15k simbol, 13.410 kandidat. After: ulangi di store sama | 12 pass ≤3 s @15k (≥38×); inserted edges identik |
| S2B | Evaluasi yield: dokumentasikan keputusan keep-ON (karena pass bernilai untuk graf pengetahuan; biaya sudah dibatch). TIDAK mematikan pass tanpa persetujuan operator | — | After S1B: biaya 12 pass ≤3 s menghapus urgensi mematikan | Keputusan tertulis di laporan |

### WS-E — Superpower: writer supervision + publish rebuild (D1, D3, D2)
**Target verdict:** superpower 91,6 → ≥95; celah liveness writer tertutup; publish O(K) → incremental atau ter-budget.

| Item | Fix | Kill criteria | Ukur before/after | Target angka |
|---|---|---|---|---|
| D1 | Daftarkan writer thread sebagai `SupervisedThread` (suspect→restart→dead berbujet, pola yang sama 4 thread lain) | Test kill-writer tidak membuktikan restart, atau supervisi writer mengubah semantik single-writer (assert watermark) | Before: `superpower.py:1683-1742` → 4 register tanpa writer. After: test baru suntik exception di `_run` → writer ter-restart, antrian tulis tidak menggantung | 5 thread teregistrasi; test restart hijau; kill-9 zero-loss gate tetap hijau |
| D3 | Publish incremental: hanya event knowledge sejak watermark terakhir (delta replay), bukan full rebuild O(K); fallback full rebuild bila delta gagal validasi | Validasi pasca-publish gagal di satu kasus, atau p50 tulis tidak membaik ≥30% | Before: rebuild @seq=2010 = 300–540 ms/publish; p50 tulis M2 240 ms. After: ukur publish di seq sama | p50 publish ≤100 ms @K=2010 (≥3×); konstan terhadap K untuk delta kecil |
| D2 | Eviction LRU per-aktor saat >512 (bukan `clear()` global) | Rate limiter bocor: spammer baru mendapat burst penuh setelah eviction | Before: `superpower.py:2262-2268` clear() global. After: test >512 aktor → budget aktor lama tidak ter-reset | Budget aktor eksisting bertahan saat aktor baru masuk |

### WS-F — Audit capability O(n²) + hotspot kompleksitas (F1C, F2C, F5C, F6C, A2, A3)
**Target verdict:** security 93 → ≥95; issue token O(1) amortized; tidak ada fungsi baru C>10 (hotspot lama diekstraksi tanpa mengubah perilaku).

| Item | Fix | Kill criteria | Ukur before/after | Target angka |
|---|---|---|---|---|
| F1C | Cache `(seq, prev_hash)` head di memori + verifikasi penuh berkala (pola anchor chain store); atau rotasi enforced | Hash-chain verify gagal di satu kasus; `verify_audit_chain` False | Before: `capabilities.py:544-578` full-read per append; issue 50 token = 69,4 ms/op. After: ukur issue di 50/500/5000 token | ms/op issue datar (tidak tumbuh dengan n); chain tetap verify True |
| F2C | Ekstraksi dispatch/check jadi tabel (data-driven) untuk `_make_handler` C=68, `run_diagnostics` C=47, `run_doctor` C=38 — murni refaktor, nol perubahan perilaku | SATU test di suite area terkait merah; ruff/pyright/bandit tidak bersih | Before: `python3 /root/.hermes/cache/scratch/cx_scan.py <files>` → C=68/47/38. After: cx_scan ulang | Semua fungsi ≤15; suite 700 ops + 670 webview + 353 security tetap hijau penuh |
| F5C | `_auth_disabled` → `parse_switch_bool` strict | Test webview auth merah | Before: `webview.py:539-543` `== "1"`. After: suite webview | 670 test webview hijau; parsing konsisten |
| F6C | Hysteresis autoscaler: band ±0,5 atau EMA load1 | Test autoscaler merah; flapping masih terbukti di probe | Before: ceil(load1) flapping 1↔2. After: test boundary | Tidak ada transisi di dalam band |
| A2 | Batch-kan penutupan journal di `recover_incomplete` (satu txn, pola W16) | Recovery storm berubah hasil (0 journal tak terrekonsiliasi harus tetap) | Before: `audit.py:214-246` O(j) txn. After: injeksi N journal crash → ukur txn | O(1) txn per recovery batch |
| A3 | Tangkap `sqlite3.IntegrityError` di double-complete → typed error | Test double-complete konkuren merah | Before: IntegrityError mentah bocor. After: test baru | Typed error, 0 kebocoran |

### WS-G — Bench gate merah (diagnosis P0 + gate akhir)
**Diagnosis (P0, sebelum WS-C merge):** drift +4 edge (1561 vs pin 1557) deterministik. Hipotesis terurut: (1) kernel fallback B1 mengubah hasil ekstraksi 5 file divergen → +4 edge; (2) perubahan resolver/synthesis sejak pin. **Cara bedakan:** re-run bench/codebase dengan `KYS_DISABLE_RUST_KERNEL=1` — bila edges kembali 1557, drift = kontribusi kernel; bila tetap 1561, diff edge-set vs pin untuk identifikasi edge baru.

| Item | Fix | Kill criteria | Ukur before/after | Target angka |
|---|---|---|---|---|
| G1 | Diagnosis drift via A/B kernel + diff edge-set | — | `.venv/bin/python bench/codebase/run.py run` ± `KYS_DISABLE_RUST_KERNEL=1`; bandingkan ledger vs pin 1557 | Penyebab +4 edge teridentifikasi dengan bukti |
| G2 | Re-pin HANYA setelah WS-C merge dan drift terbukti = perbaikan benar (edge yang hilang adalah artefak fallback); prosedur re-pin mengikuti aturan repo (pin diubah lewat commit terpisah terdokumentasi) | Drift tidak bisa dijelaskan per-edge | `.venv/bin/python bench/codebase/run.py check` → exit 0 | Strict gate HIJAU dengan pin yang benar |
| G3 | Gate akhir semua bench suite | — | `pytest tests/test_serve_gates.py -q`; `bench/run.py check`; `bench/codebase/run.py check`; `bench/institutional/run.py --strict`; `bench/verdict/run.py run` (per-opponent) | Semua hijau; verdict komposit vs codegraph ≥400% (target 200% pada dimensi terkait terlampaui jauh) |

---

## 3. Urutan eksekusi (dependency-respecting)

```
Fase 0: WS-G1 diagnosis drift (P0) — read-only, 1 hari
Fase 1 (paralel): WS-A (store) ∥ WS-C (kernel, gated oleh hasil G1) ∥ WS-F ringan (F5C/F6C/A3)
Fase 2: WS-B (migrasi v6: S3+name_tail bundle) + WS-E (D1 dulu, lalu D3)
Fase 3: WS-D (synthesis + primary splits) + WS-F berat (F1C, F2C)
Fase 4: WS-G2/G3 re-pin + semua gate + verdict re-run
```

Setiap workstream WAJIB sebelum merge: `.venv/bin/ruff check <scope>` exit 0 · `ruff format --check` · `pyright` 0 error · `bandit -ll` 0 medium/high baru · suite penuh `pytest -q` hijau · PoT violations 0 di scope · determinisme 2-run byte-identik untuk jalur yang disentuh.

---

## 4. Pre-mortem — 3 cara rencana ini gagal + mitigasi

1. **Fix kernel (B1) mengubah output byte ekstraksi → memecahkan pin determinisme, parity tests, dan bench/codebase secara bersamaan; builder "memperbaiki" dengan mengubah pin tanpa bukti.** Mitigasi: WS-G1 diagnosis drift DULUAN; aturan keras — pin hanya berubah lewat prosedur G2 (commit terpisah + justifikasi per-edge); setiap fix kernel diverifikasi byte-identical vs Python walker pada korpus vendored ter-pin SEBELUM merge.
2. **Host 2 vCPU/3 GiB membuat pengukuran after tidak stabil (noise menutupi regresi atau mengarang perbaikan), dan skrip ukur verdict hidup di `/root/.hermes/cache/scratch/` yang dipruning 24 jam.** Mitigasi: before/after diukur pada run yang sama dengan dataset ter-pin (`bench/codebase/data/`, store bench-c2 1,85M); pakai faktor kalibrasi host 2.35 yang sudah terdokumentasi; skrip ukur yang dipakai WS harus disalin ke `bench/` atau direkonstruksi dari perintah di verdict (jangan bergantung pada scratch); minimal 2 run per klaim angka.
3. **Migrasi skema v6 (name_tail + indeks S3) secara tak sengaja menyentuh perilaku kontrak beku atau memecahkan migrasi fail-closed di store lama → 7 digest kontrak / 300 test kontrak merah.** Mitigasi: v6 murni additive (kolom + indeks baru, nol perubahan tabel beku); jalankan `pytest tests/test_write_contract_v5_shape.py` + seluruh contract suite sebagai gate pertama WS-B; uji migrasi pada salinan store v5 nyata (upgrade path) dan downgrade-rejection; bila digest berubah satu byte pun → rollback, bukan re-pin.

---

## 5. Definisi selesai tugas 2 (acceptance)

- Semua item RICE > 0 di tabel §1 berstatus: FIXED (proof test hijau + angka after memenuhi target) atau WAIVED (by-design terdokumentasi — hanya F2/F3/S4/A1B/A2B/F3C/F4C).
- `bench/codebase/run.py check` exit 0 (strict gate hijau).
- Semua gate §3 WS-G3 hijau pada run nyata.
- Level profesional terdampak (store 88,6 / serve flow 89,6 / cluster B 84,6 / security 93) ≥95 pada re-verdict dengan rubrik VERDICT-FRAMEWORK yang sama.
- Ledger before/after per item tercatat di laporan penutupan dengan perintah reproduksi.
