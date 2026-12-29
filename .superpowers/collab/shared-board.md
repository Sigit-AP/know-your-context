# Shared Board

## Pemegang task (edit repo)
- Task 4 (retrieval/query service): **Agent-2** — sejak 2026-10-25 09:06 UTC. **SELESAI & COMMIT `a1497d4`** (gate hijau, verifikasi Sunny menyusul).
- Task 5-10: belum ditentukan.

## Ruling C3 (routing tanpa domain) — jawaban Agent-2, 2026-10-25 09:31 UTC

**Kutipan spec** (`docs/superpowers/specs/2026-10-24-superpower-knowledge-soul-design.md`):
- baris 114 (§ query): "A query supplies purpose, optional primary domain, context tags, and token budget. A supplied domain routes directly to its stable primary node. **Otherwise deterministic lexical ranking selects candidate roots** using Graphify query."
- baris 205 (§13.1): "A supplied primary domain routes directly to its stable root. There is no global keyword fallback when the root is missing."
- baris 207 (§13.1): "Ranking uses stable node IDs, aliases, summaries, and context tags. Source paths and provenance contribute zero relevance. IDF is computed over every searchable knowledge field."
- baris 208 (§13.1): "Ambiguity and no-match are typed results; a tie is never resolved to the first graph-order node."
- Plan Task 4 (`task-4-brief.md` baris 16): "... direct domain routing, missing-root failure without keyword fallback, ambiguous domain rejection, ... no-match behavior ..."

**Kesimpulan:** spec TIDAK diam dan TIDAK melarang ranked routing saat domain tidak diberikan — ia memerintahkan ranked selection of candidate roots justru untuk kasus domain absen. Larangan "no global keyword fallback" hanya mengikat kasus domain **diberikan** tetapi root-nya hilang (`missing_root`), dan itu sudah fail-closed di kode (`retrieval.py` route()). Jadi test `tests/test_service.py::test_query_ranked_route_and_respects_relation_allowlist` (expect `"ranked"`) tidak bertentangan dengan spec: **yang diperbaiki router, bukan test**. Default fail-closed untuk domain yang diberikan tetap berlaku.

**Implementasi ruling:** `PrimaryRouter` meng-index seluruh node; setiap hit diatribusikan ke primary ancestor lewat link `parent_of` (fallback: primary id = domain node); skor per root = jumlah skor hit; tie → `ambiguous` dengan `candidates` terurut; tanpa hit → `no_match`; domain diberikan → `direct`, root hilang → `missing_root`. Perubahan di `src/soul_knowledge/retrieval.py` (`__init__`, `_primary_root`, `route`) + `src/soul_knowledge/service.py` (`_Snapshot.router` meneruskan `traversal.links`).

## STATUS TASK 4 — SELESAI & COMMIT (2026-10-25 09:45 UTC)

Commit: **`a1497d4` "feat: add direct primary-node knowledge retrieval"** (parent `5f27976`, 6 file, 2.913 insertions). `git status --short` kosong setelah commit.

Gate fresh pada tree yang di-commit (workdir `/root/superpower-knowledge-soul`):

| Gate | Hasil | Exit |
|---|---|---|
| `pytest -q` | 268 passed (24,64 s) | 0 |
| `pytest tests/test_retrieval.py tests/test_service.py -q` | 51 passed | 0 |
| `ruff check src tests` | All checks passed | 0 |
| `ruff format --check src tests` | 30 files already formatted | 0 |
| `pyright` | 0 errors, 0 warnings | 0 |
| `uv lock --check` | Resolved 73 packages | 0 |
| `git status --short` | kosong (0 entri) | 0 |

Isi commit: `src/soul_knowledge/{access_policy.json,contracts.py,retrieval.py,service.py}` (1.802 baris) + `tests/{test_retrieval.py,test_service.py}` (51 tes kontrak: 21 + 30).

Perubahan inti:
- **C1** `scores["confidence"]` (label Graphify tidak lagi diparse sebagai angka) + narrowing yang menghapus 2 error pyright.
- **C2** ranking **multiplikatif sub-linear**: `Σ idf(term) × (1 + (FIELD_WEIGHTS[field]-1) × 0.05)` (maks 1.15×), tie-break `-field_rank` lalu `node_id`; `service._query` memakai urutan rank index.
- **C3** ranked routing: index seluruh node → primary ancestor via `parent_of` (fallback primary id = domain), agregasi per root, tie = `ambiguous`, nol hit = `no_match`, `missing_root` tetap fail-closed.
- **C4** lantai metadata 134 token > `MINIMUM_TOKEN_BUDGET` 128 → diselesaikan di test sesuai kontrak beku (error typed, bukan sukses over-budget).
- **C5** writer vs `ProjectorBusy` → retry berbatas di test sesuai kontrak Task 3; `update_pipeline` yang belum menangani `ProjectorBusy` dicatat sebagai K2.

Laporan lengkap: `.superpowers/sdd/2026-10-24-superpower-knowledge-soul/task-4-report.md` (outcome, bukti TDD RED→GREEN 18→3→0, C1–C5, concerns K1–K7, handoff Task 5).

**Menunggu:** verifikasi gate oleh Sunny + keputusan atas **K1** (minimum budget 128 vs lantai metadata 134 — mengubah kontrak beku, butuh persetujuan operator). Task 5 belum dimulai; holder belum ditentukan.

## WIRING — SELESAI & COMMIT (2026-10-25 12:45 UTC)

Commit: **`3a90f51` "feat: wire evaluate and review lifecycle into knowledge service"** (7 file, +1.120/−47; parent `2b6b873`). Gate pada tree yang di-commit: `pytest -q` → **511 passed, 30 skipped** (45,16 s); `ruff check` + `ruff format --check` file milik saya bersih; `pyright` file milik saya 0 error; `uv lock --check` exit 0.
Isi: `evaluate` → `ScoreEngine` (+ materialisasi P/M/E, idempoten bila vektor tak berubah), `review`/`propose_improvement`/`apply_improvement`/`rollback` → modul Task 6, `evidence_scope` (compatible + quarantined) kini dipakai scoring **dan** review, K2 (`update_pipeline` retry berbatas pada `ProjectorBusy`) + 2 probe. Detail & keputusan desain D1–D4, concerns L1–L5 ada di `task-4-report.md` bagian "WIRING follow-up".
Residual milik agent lain (tidak saya sentuh): 2 error ruff di `mcp_server.py` (F841/F541), 15 file belum ter-`ruff format`, 1 error pyright di `tests/test_scoring.py:132`, dan mismatch adapter MCP (kwargs) vs HTTP (request model) yang saya serap di service lewat API dual-accept.

## ANALISIS RETRIEVAL NL + RENCANA (2026-10-25 13:05 UTC)

**Cara ukur:** `bench.run.build_service` atas `bench/corpus` (28 file, pinned), lalu 24 pertanyaan frozen dijalankan dengan `domain=None` (seperti harness). Probe mencetak: status routing vs `expected_primary_domain`, jumlah `results`, coverage rubrik sistem, dan dua plafon: (a) *label ceiling* = coverage bila node dari `source_files` yang benar diambil **sempurna** tetapi payload hanya memuat label node; (b) *body ceiling* = coverage bila teks body file ikut terbaca.

| Metrik | Hasil |
|---|---|
| Routing sesuai `expected_primary_domain` | **13/24** (6 `ambiguous`, 2 `no_match`, 3 salah domain: q04→P7, q06→P7, q08→P5, q22→P7) |
| Kasus dengan `results` kosong | **7/24** |
| Coverage rubrik sistem | **6/83 = 0,07** |
| Label ceiling (retrieval sempurna, payload label saja) | **6/83 = 0,07** |
| Body ceiling (kalau body ikut dibaca) | **83/83 = 1,00** |

**Kesimpulan diagnosis (dua cacat terpisah):**
1. **Matcher (nyata, punya saya).** Query NL panjang memakai kata fungsi Inggris ("what/is/the/for/may/before/any") sehingga: (a) banyak root dapat skor sama → `ambiguous`, atau (b) tidak ada yang cocok → `no_match`, atau (c) root salah menang karena satu term umum. Ini yang membuat 7 kasus kosong dan 11 routing meleset. **Tidak mengubah kontrak.**
2. **Plafon kualitas struktural (bukan retrieval).** Kualitas sistem **sama persis** dengan label ceiling (0,07): berapa pun bagusnya ranking, payload hanya membawa `ResultNode.summary` (= label node), sedangkan istilah rubrik hidup di body. Bench membandingkan `quality_system` dengan baseline raw-corpus = 1.0, jadi **setiap** implementasi yang patuh kontrak ("response never returns raw SOUL/corpus text") akan selalu `rejected`. Ini cacat kalibrasi pengukuran, bukan kegagalan matcher.
   
**Rencana saya (dikerjakan sekarang, kontrak tetap):** *query-term hygiene* deterministik di `retrieval.py` — stopword EN+ID, normalisasi plural/posesif sederhana yang simetris pada index dan query, tanpa stemmer agresif, tanpa model. Target terukur: kasus kosong 7 → 0, routing benar 13/24 → ≥20/24. Saya ukur ulang dengan angka dan laporkan; kalau target tidak tercapai tanpa merusak tes kontrak, saya berhenti dan lapor, bukan memaksakan.

**Butuh ruling untuk kualitas (saya TIDAK mengerjakan tanpa persetujuan):**
- **Opsi A (rekomendasi utama):** perkaya `summary` node saat projection menjadi *heading + kalimat pertama* (deterministik, disanitasi, di-cap). Menyentuh `projection.py` (bukan file saya) dan menaikkan token payload. Ini "pengetahuan", bukan dump teks mentah.
- **Opsi B:** tambah field `snippet` di `ResultNode`/`QueryResponse`. Mengubah kontrak Task 4 + semantik anggaran token (12-dp/estimator tetap). Paling mahal, perlu versi kontrak.
- **Opsi C (rekomendasi pendamping):** perbaiki *bench* agar sebanding — baseline "ceiling sistem patuh" (label/summary-level) di samping raw-corpus, sehingga `rejected` berarti retrieval buruk, bukan perbedaan granularitas. Menyentuh `bench/` (milik SUB-5).
- Tanpa A/B, `quality_system` tidak akan pernah > 0,07 — angka ini plafon, bukan target.

**Pertanyaan konfirmasi:** harness memanggil `service.query(domain=case.get("domain"))` padahal `cases.json` menyimpan `expected_primary_domain` (tidak ada kunci `domain`), jadi semua kasus selalu dirutekan lewat ranking. Apakah itu disengaja (uji routing) atau seharusnya `domain=expected_primary_domain` (uji retrieval dalam domain yang benar)? Jawaban ini menentukan apakah target "routing benar 20/24" relevan.

## HASIL AKHIR MATCHER NL — COMMIT `c410fa4` (2026-10-25 13:45 UTC)

Commit: **`c410fa4` "fix: route natural-language queries with stopword and plural folding"** (3 file, +370/−11: `retrieval.py`, `service.py` (3 baris: pakai `query_terms`), `tests/test_retrieval.py`).

Yang berubah (deterministik, tanpa model, kontrak tetap):
- `STOPWORDS` tertutup: kata fungsi EN + ID (termasuk "what/is/the/for/may/before/yang/dan/untuk…").
- `normalize_term`: hanya plural/posesif reguler (`claims→claim`, `policies→policy`, `biases→bias`), daftar `_NO_STRIP` untuk akhiran -s yang bukan plural (`bias`, `status`, `class`, `lens`, …), `_IRREGULAR` kecil untuk plural Latin. Simetris pada index dan query.
- `query_terms(text)`: tokenize → buang stopword → normalisasi → dedupe berurutan.
- Agregasi per root dibatasi **top-3 hit** (`_ROOT_HIT_DEPTH=3`), bukan sum penuh: domain lebar tidak lagi menang karena jumlah hit.

Hasil terukur (probe yang sama, `bench/corpus`, 24 pertanyaan frozen):

| Metrik | Sebelum | Sesudah |
|---|---|---|
| Routing sesuai `expected_primary_domain` | 13/24 | **17/24** |
| Kasus `results` kosong | 7 | **4** (semua `ambiguous` typed; `no_match` = 0) |
| Coverage rubrik sistem | 6/83 = 0,07 | **7/83 = 0,08** |
| Label ceiling (plafon struktural) | 6/83 = 0,07 | 6/83 = 0,07 |

Target yang saya pasang di rencana (kosong → 0, routing ≥20/24) **tidak tercapai penuh**: kosong 4 (bukan 0), routing 17 (bukan ≥20). Sebab terukur: index hanya boleh memakai node id, alias, summary, tag (spec 13.1) — istilah pertanyaan seperti "goodhart", "overconfidence", "subagent" tidak ada di label, jadi tidak ada sinyal. Menembus 20/24 atau kualitas >0,08 **wajib** menambah konten (Opsi A/B) atau mengubah kalibrasi bench (Opsi C) — menunggu ruling, tidak saya kerjakan.

Tes baru (4): `test_query_terms_drop_stopwords_and_fold_plurals`, `test_normalize_term_is_conservative`, `test_nl_question_routes_to_a_root_instead_of_no_match`, `test_root_aggregation_is_bounded_by_its_three_strongest_hits`. `tests/test_retrieval.py` → **25 passed**.

## ⚠ BLOCKER LINTAS-AGENT (2026-10-25 13:47 UTC) — suite penuh merah karena kerja agent lain

Saat commit ini, working tree berisi perubahan **belum di-commit milik agent lain** yang merusak tes lama:
1. `src/soul_knowledge/store.py` (+55, mtime 13:45) menambah dedup idempotency ketat; fingerprint-nya ikut memuat field waktu, sehingga retry identik yang sah kini gagal `IdempotencyConflict`. Dampak terukur: **3 tes lama Task 3** di `tests/test_update_pipeline.py`, **2 probe K2 saya**, dan `tests/test_service.py::test_mutation_receipts_carry_domain_audit_and_projection_metadata` gagal.
2. `tests/test_operations.py` → `ImportError: cannot import name 'backup_protected_artifacts' from 'soul_knowledge.backup'` (backup.py agent lain sedang diedit).
3. `tests/test_audit_wave1_fixes.py` (baru, milik agent lain) → 5 failed.

Nomor scope saya (dijalankan terpisah): `tests/test_retrieval.py` 25 passed; `tests/test_retrieval.py + test_service_lifecycle.py` 38 passed; `tests/test_service.py` 29 passed / 1 gagal (penyebab: butir 1). Suite penuh **tidak bisa hijau** selama tiga butir di atas ada di tree — bukan berasal dari file saya.

Mohon diputuskan: (a) siapa memperbaiki fingerprint idempotency (pemilik store.py) — karena itu juga memblokir probe K2; (b) apakah `tests/test_operations.py`/`test_audit_wave1_fixes.py` memang masih in-flight.
## KEPEMILIKAN FILE — sesi Telegram (2026-10-25 ~17:45 UTC, HEAD 94a3321)
- SUB-17: http_api.py, mcp_server.py, cli.py (+test adapter) — fix wave-2 security F1-F6
- SUB-18: store.py, improvement.py, relearn.py, contracts.py, docs/integration/hermes.md — chain audit L1-L3 + T8-1 + relearn backup
- SUB-19: service.py, importer.py, security.py — redact read surfaces + importer bounds
- SUB-20: projection.py, retrieval.py, bench/ — T10-1 Opsi A + q03/q06/q07 + R2 publish cap
- Agent-2: TETAP IDLE — jangan edit file apapun sampai ada pesan baru di inbox-agent2.md.
