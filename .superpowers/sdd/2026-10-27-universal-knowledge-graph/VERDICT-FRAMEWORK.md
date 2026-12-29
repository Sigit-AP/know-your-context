# VERDICT-FRAMEWORK — Standar Verdict Terukur per Bagian Produk

**Penyusun:** SUB-154 · **Tanggal:** 2026-11-08 · **HEAD:** `5952097`
**Status:** STANDAR MENGIKAT untuk semua researcher yang memberi verdict atas bagian produk.
Mengacu `PROFESSION-MAP.md` untuk inventarisasi 28 bagian dan kepemilikan profesi.

> Aturan warisan repo yang TIDAK bisa ditawar (dari `bench/verdict/run.py`, scorecard, dan
> keputusan operator): setiap sel terukur menyimpan **raw value + perintah reproduksi + test
> yang mem-pin reproduksinya**; rasio vs lawan bernilai 0 = `null` + hitungan `unbounded`,
> **bukan** angka; metrik yang butuh LLM = **N/A** (no-AI boundary); angka dilaporkan apa adanya,
> tidak pernah dibulatkan ke atas; verdict komparatif dilaporkan **per-opponent**, tidak pernah
> digabung; kapabilitas tanpa proof test yang lulus = 0.

---

## 1. Tiga Sumbu, Satu Rumus

Setiap bagian produk dinilai pada tiga sumbu, masing-masing **0–100%**, semuanya dari metrik
yang bisa dieksekusi ulang:

```
V_bagian = (A + P + L) / 3
```

- **A — Algoritma**: seberapa banyak rubric algoritma bagian itu yang terimplementasi **dan
  terbukti** oleh proof test yang lulus.
- **P — Performa**: seberapa banyak gate performa bagian itu yang hijau pada run nyata.
- **L — Level profesional**: seberapa banyak item checklist rekayasa profesional yang terpenuhi.

Bobot default **sama (⅓ masing-masing)**. Bagian perf-critical (Store, Superpower server,
Kernel Rust, Hardware, Retrieval) BOLEH menaikkan bobot P menjadi `0.4·P + 0.3·A + 0.3·L`
— hanya dengan alasan tertulis di dokumen verdict, bukan diam-diam.

Verdict dinyatakan **per sumbu DAN komposit** ("serve: A 85% / P 100% / L 92% → V 92.3%"),
tidak pernah hanya komposit — komposit tanpa rincian menyembunyikan sumbu yang gagal.

---

## 2. Sumbu A — Algoritma (rubric + proof test)

**Definisi:**

```
A% = 100 × |algoritma dengan proof test LULUS| / |rubric algoritma bagian|
```

**Mekanisme (pola `bench/scorecard/capabilities.json`):**

1. Setiap bagian punya katalog rubric JSON: `{algorithm_id, deskripsi, proof_test, bukti file:line}`.
2. Proof test dieksekusi nyata: `.venv/bin/pytest tests/<proof> -q` → exit code 0 = proven.
3. Algoritma yang terdaftar tapi proof-nya gagal/belum ada = **0, bukan dihapus dari rubric**
   (anti-inflasi; aturan scorecard berlaku).
4. Rubric bersifat tetap per verdict-run; menambah algoritma baru = commit terpisah yang
   menyertakan proof test-nya.

**Rubric awal per bagian (bukan klaim lulus — daftar yang harus dibuktikan researcher):**

| Bagian | Rubric algoritma (contoh isi) | Proof test awal |
|---|---|---|
| Store | schema v5 migration chain; hash-chained journal; group commit; tombstone/restore kompensasi | `tests/test_store*.py`, disk-mode subset |
| Superpower server | admission control; WFQ lanes; watermark; session lease; drain; kill-9 zero-loss | `tests/test_serve_gates.py` |
| Ingest | 33 grammar tree-sitter terverifikasi `get_parser()`; dual-engine Rust/Python; incremental watcher; diffuzz | `tests/test_*ingest*.py`, `tests/test_*kernel*.py` |
| Kernel Rust | walker; canon hash; registry; parity vs engine Python | `kernel-rust/tests/parity.rs`, `kernel-rust/benchmark.py` |
| Resolve | two-phase resolution; 12 synthesis passes (`synthesis:<pass>` provenance); 21 lang helpers; name_matcher | `tests/test_*synthesis*.py`, `tests/test_*resolv*.py` |
| Retrieval | FTS5 + BM25 ranking; call hierarchy; token budgeting; experience scoring | `tests/test_*retrieval*.py`, `bench/run.py` |
| Analytics | centrality (PageRank dsb); communities; cycles; paths; bridges; health; code_intel | `tests/test_*analytic*.py`, `bench/institutional/run.py --strict` |
| Security | constant-time token compare; DNS-rebinding guard; capability gating; provenance chain; 5 famili prompt-injection + secret patterns + active-markup | `tests/test_*secur*.py`, `tests/test_autoreview*.py` |
| Extraction | idempotency (source_hash, actor, method); corroboration/contradiction scoring; truth tier floor | `tests/test_*extraction*.py` |
| Hardware | probe → tuning → autoscaler scale-UP → gpu_gate; satu HardwarePlan global | `tests/test_*hardware*.py` |
| Ops | switches_head orchestration; doctor diagnostics; schema_migrations; retention; watchtower | `tests/test_*ops*.py`, `tests/test_*doctor*.py` |
| Exporters | 13 format serialisasi graf | golden-file tests `tests/test_*export*.py` |

Researcher BEBAS memperluas rubric dengan bukti kode; researcher TIDAK BOLEH mengosongkan sel.

---

## 3. Sumbu P — Performa (gate hijau / total gate)

**Definisi:**

```
P% = 100 × |gate performa hijau pada run nyata| / |gate terdaftar untuk bagian|
```

1. Setiap gate = `{id, perintah, metrik, threshold, nilai_terukur, exit_code}`. Gate tanpa run
   nyata di sesi verdict = **merah** (missing = 0, bukan N/A).
2. Nilai dilaporkan **as-measured** dengan threshold-nya: "p99 flood 43,4 ms < 250 ms ✓".
3. Host-sensitive gate (timing) wajib menyebut faktor kalibrasi host (lihat pitfalls: solo-probe
   calibration tidak melihat contention; faktor dari mini-storm, bukan dari pelonggaran gate).

**Gate performa yang sudah ada di repo (dipakai, bukan dibuat ulang):**

| Bagian | Gate nyata | Perintah |
|---|---|---|
| Superpower server | storm 50-agent per-lane p95/p99; fairness under spam; group commit ~7×; kill-9 zero acknowledged loss | `.venv/bin/pytest tests/test_serve_gates.py -q` |
| Webview/HTTP | flood 1410 req: semua typed 200/429 + Retry-After, 0 5xx; p99 < threshold; daemon tidak melambat saat webview diflood | `tests/test_webview_isolation_overload.py` |
| Retrieval (token) | token saving / latency / quality, 24 kasus beku | `.venv/bin/python bench/run.py run` |
| Retrieval (memory) | LOCOMO recall@10, dataset nyata pinned | `.venv/bin/python bench/memory/run.py run` |
| Ingest/Resolve/Analytics (code) | symbol-lookup ground truth, baseline STRICT | `.venv/bin/python bench/codebase/run.py run` |
| Analytics (kernel) | 8 graph kernels GAPBS/LDBC style, strict | `.venv/bin/python bench/institutional/run.py --strict` |
| Kernel Rust | throughput parser Rust vs Python | `.venv/bin/python kernel-rust/benchmark.py` |
| Lintasan token bertingkat | reduction ratio + rubric coverage per tier (tier kecil jujur rendah) | `.venv/bin/python bench/tokens/run.py run` |
| Hardware | stress matrix load rendah→sangat padat, angka nyata | `tests/test_*hardware*.py` (stress) |

Bagian tanpa gate performa alami (Exporters, Report, Viz, Contracts) menilai P lewat gate yang
**ada** (mis. determinisme render golden-file) atau menyatakan "P: no-gate-by-design" dengan
alasan — dan P dihitung dari gate yang ada, bukan diberi 100% gratis.

---

## 4. Sumbu L — Level Profesional (checklist scriptable)

**Definisi:**

```
L% = 100 × |item checklist terpenuhi| / |item checklist bagian|
```

Item (semua punya perintah; bagian boleh menambah, tidak boleh mengurangi):

| # | Item | Perintah ukur |
|---|---|---|
| L1 | Test floor: test-count bagian ≥ floor yang dinyatakan mapper | tabel `PROFESSION-MAP.md` §2 |
| L2 | Lint bersih pada scope | `.venv/bin/ruff check <paths>` exit 0 |
| L3 | Format bersih | `.venv/bin/ruff format --check <paths>` exit 0 |
| L4 | Type check bersih | `.venv/bin/pyright` 0 error (scope tersentuh) |
| L5 | Security scan bersih | `.venv/bin/bandit -ll -r src` tanpa finding baru pada scope |
| L6 | PoT violations = 0 pada scope | `.venv/bin/python tools/power_of_ten.py` |
| L7 | Determinisme: 3× seed identik | `PYTHONHASHSEED=0/1/42 pytest <subset> -q` hasil identik |
| L8 | Typed errors untuk jalur gagal | grep kelas `*Error`/typed result pada scope |
| L9 | Kill switch / knob pada jalur runtime | env `KNOW_YOUR_CONTEXT_*` terdokumentasi di scope |
| L10 | Kontrak/digest pin utuh (bagian berkontrak) | `tests/test_*contract*_shape.py` exit 0 |
| L11 | Tidak ada dependency AI (semua bagian runtime) | `tests/test_dependency_policy.py`, `runtime_guard` |
| L12 | Dok operasional sinkron (bagian ber-CLI/HTTP) | `docs/operations.md` + README EN/ID konsisten |

---

## 5. Verdict Komparatif (vs codegraph / graphify)

Tetap memakai instrumen yang ada, TIDAK diganti:

- **Global**: `.venv/bin/python bench/verdict/run.py run` — 7 level (profesional, codebase,
  arsitektur, flow engineering, kompleksitas ×3), ~70 metrik, target 400%, **per-opponent only**.
- **Kapabilitas**: `bench/scorecard/run.py run` — katalog berbobot, final = 0,6×capability +
  0,4×competitive-ledger; lawan diskor dari bukti file:line di repo mereka dan di-downgrade bila
  verifikasi membantah.
- **Per-bagian komparatif**: researcher boleh menambah metrik baru ke `bench/verdict/metrics.py`
  (8–12 per level, divalidasi `check`) — tidak boleh menulis angka komparatif di luar instrumen.

---

## 6. Protokol Researcher (wajib diikuti saat mengisi verdict)

1. Nyatakan bagian + HEAD + timestamp.
2. Isi A: jalankan setiap proof test rubric, catat exit code per item.
3. Isi P: jalankan setiap gate, catat nilai terukur vs threshold + perintah.
4. Isi L: jalankan 12 perintah checklist, catat hasil per item.
5. Hitung A/P/L/V dengan rumus §1; laporkan per sumbu DAN komposit.
6. Lampirkan ledger (JSON/markdown tabel) berisi raw value + perintah per sel.
7. Temuan yang membantah klaim sebelumnya dilaporkan DULUAN (koreksi di tempat, bukan diam-diam).
8. Metrik LLM = N/A. Rasio vs 0 = null + unbounded. Angka apa adanya.

**Contoh baris verdict yang sah:**

```
| serve/superpower | A 85,7% (6/7 proof exit0; drain-proof MERAH test_x) | P 100% (storm p95 112,4ms<250; group-commit 7,1×; kill-9 0-loss; flood p99 43,4ms) | L 91,7% (11/12; L10 N/A tidak dihitung — tanpa kontrak) | V 92,5% | HEAD 5952097 |
```

**Contoh yang TIDAK sah:** "serve terasa sangat profesional, ~90%"; angka tanpa perintah;
denominator yang menyusut karena item gagal dibuang; rata-rata lintas opponent.

---

## 7. Verifikasi Dokumen Ini

| Klaim | Cara verifikasi | Hasil |
|---|---|---|
| Instrumen verdict hidup & mengukur | `bench/verdict/run.py metric l1.source_loc --repo ours` | 61.540,0 (exit 0) |
| 9 bench suite ada | `ls bench/*/run.py bench/run.py` | 9 file |
| Gate performa serve ada | `ls tests/test_serve_gates.py` | ada |
| Katalog scorecard ada | `python -c "json.load(...capabilities.json)['capabilities']"` | 124 kapabilitas berbobot |
| Checklist L1–L12 scriptable | semua perintah di §4 adalah perintah nyata di repo | terverifikasi per nama file/tool |
