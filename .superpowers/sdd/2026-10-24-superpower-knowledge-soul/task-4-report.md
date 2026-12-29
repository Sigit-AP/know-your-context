# Task 4 report — Primary-Root Retrieval and Token-Bounded Query Service

Pemegang: Agent-2 (deepseek-v4.1-flash-1017). Supervisor: Sunny (kimi-k3).
Tanggal: 2026-10-25. Plan: `docs/superpowers/plans/2026-10-24-superpower-knowledge-soul.md` (Task 4).

## Outcome

SELESAI. Task 4 di-commit sebagai **`a1497d4` — "feat: add direct primary-node knowledge retrieval"** (6 file, 2.913 insertions; parent `5f27976`). Working tree bersih setelah commit.

Yang dikirim:
- `src/soul_knowledge/contracts.py` (494 baris) — kontrak beku request/response/error + access policy hash-pinned (`300e094d…764ad`, cocok dengan artifact).
- `src/soul_knowledge/retrieval.py` (531 baris) — `PrimaryRouter`, `LexicalIndex` (field-complete IDF), `BudgetedTraversal` (allowlist + guard node/edge/depth), sanitasi, estimator.
- `src/soul_knowledge/service.py` (777 baris) — `KnowledgeService.query/get_node/get_subtree/log_event/record_outcome`, satu Invocation ber-audit per operasi, snapshot cache ber-key (content hash, projection version), truncation sesuai budget, recommendation block tiga daftar.
- `src/soul_knowledge/access_policy.json` (16 baris) — artifact kebijakan akses lokal.
- `tests/test_retrieval.py` (21 tes) + `tests/test_service.py` (30 tes) = **51 tes kontrak**.

## Bukti gate (fresh, dijalankan pada tree yang di-commit)

| Gate | Perintah | Hasil | Exit |
|---|---|---|---|
| Tests (Task 4) | `pytest tests/test_retrieval.py tests/test_service.py -q` | 51 passed | 0 |
| Tests (full suite) | `pytest -q` | **268 passed** (24,64 s) | 0 |
| Lint | `ruff check src tests` | All checks passed! | 0 |
| Format | `ruff format --check src tests` | 30 files already formatted | 0 |
| Types | `pyright` | 0 errors, 0 warnings, 0 informations | 0 |
| Lock | `uv lock --check` | Resolved 73 packages | 0 |
| Tree | `git status --short` | kosong (0 entri) | 0 |

## Bukti TDD (RED → GREEN, angka nyata)

Kode Task 4 diwarisi setengah jadi; saya memverifikasi RED sebelum memperbaiki, bukan mengklaim TDD dari nol.

1. RED awal (serah terima): `pytest tests/test_retrieval.py tests/test_service.py -q` → **33 passed, 18 failed**; `ruff` 3× E501; `pyright` 2× `reportOptionalMemberAccess`.
2. Setelah C1+C2+C3: **48 passed, 3 failed** (sisa: fixture allowlist, budget 128, `ProjectorBusy`).
3. Setelah C4+C5: **51 passed**; full suite 268 passed; keempat gate statis hijau.
4. Perubahan C2 terakhir (multiplikatif, permintaan supervisor) diverifikasi ulang: 51 passed lalu full 268 passed, gate statis tetap hijau, lalu commit.

## Temuan dan perbaikan

### C1 — `confidence` dibaca dari field yang salah (13 dari 18 kegagalan RED)
- **Gejala:** `decimal.InvalidOperation` di `contracts.py:80` (`Decimal(str(value))`).
- **Bukti:** `pytest tests/test_service.py::test_get_node_and_get_subtree --showlocals` → `value = 'INFERRED'`.
- **Akar:** read-model membawa label Graphify pada `node["confidence"]`; skor numerik ada di `node["scores"]["confidence"]` (`projection.py` menulis `scores.quantized()`).
- **Perbaikan:** helper `KnowledgeService._scores_of()` + `scores.get("confidence", "0")` di `_result_node`/`_node_view`. Efek samping: 2 error pyright `reportOptionalMemberAccess` hilang karena narrowing eksplisit.

### C2 — ranking: field boost harus multiplikatif tetapi sub-linear
- **Gejala:** `test_field_complete_idf_counts_every_searchable_field` gagal (`'c' == 'a'`); satu term umum di alias mengalahkan dua term (termasuk term langka) di summary.
- **Akar:** skor aditif `idf × FIELD_WEIGHTS` (node_id 4, alias 3, tag 2, summary 1) membuat bobot field menenggelamkan coverage.
- **Perbaikan:** `score = Σ idf(term) × soft_boost(field)`, dengan `soft_boost = 1 + (weight - 1) × FIELD_BOOST_STEP`, `FIELD_BOOST_STEP = 0.05` (maksimum 1.15×). Coverage tetap dominan, sinyal field tetap masuk secara multiplikatif. `field_rank` dipertahankan sebagai tie-break ketiga: urutan `(-score, -field_rank, node_id)`, dan `service._query` memakai urutan rank dari index supaya tie-break tidak hilang saat menyusun hasil.
- **Verifikasi:** 4 tes ranking (`field_complete_idf`, `field_weights_order`, `ranking_ties`, `provenance zero relevance`) hijau; determinisme 12-desimal dijaga (Decimal prec 34, tanpa float).

### C3 — ranked routing tanpa domain (ruling: perbaiki router, bukan test)
- **Kutipan spec** `docs/superpowers/specs/2026-10-24-superpower-knowledge-soul-design.md`:
  - baris 114: "A supplied domain routes directly to its stable primary node. **Otherwise deterministic lexical ranking selects candidate roots** using Graphify query."
  - baris 205: "A supplied primary domain routes directly to its stable root. There is no global keyword fallback when the root is missing."
  - baris 208: "Ambiguity and no-match are typed results; a tie is never resolved to the first graph-order node."
- **Kesimpulan:** spec tidak diam dan tidak melarang ranked routing saat domain absen; larangan keyword fallback hanya mengikat kasus domain diberikan tapi root hilang. Karena itu test `test_query_ranked_route_and_respects_relation_allowlist` benar; implementasi diperbaiki. `missing_root` tetap fail-closed.
- **Perbaikan:** `PrimaryRouter` meng-index seluruh node; setiap hit dipetakan ke primary ancestor via link `parent_of` (fallback: primary id = nilai domain node); skor per root = jumlah skor hit; tie → `ambiguous` (candidates terurut, tidak pernah first graph-order); tanpa hit → `no_match`; domain diberikan + root ada → `direct`, root hilang → `missing_root`. `_Snapshot.router` meneruskan `traversal.links`; `BudgetedTraversal.links` diekspos deterministik.

### C4 — budget 128 token: lantai metadata 134 token (temuan baru, diselesaikan di test)
- **Bukti terukur:** response kanonik lengkap dengan `results=[]` tetap 134 estimated tokens (536 byte), jadi `token_budget=128` selalu `METADATA_EXCEEDS_BUDGET`.
- **Kontrak:** `docs/mathematics/token-budget-contract.md` baris 23: "If mandatory metadata cannot fit, the result is an error rather than an over-budget success." Spec §8: "undersized budgets return the specified error."
- **Keputusan:** test `test_complete_canonical_payload_satisfies_the_budget` diubah menjadi: 128 → wajib `METADATA_EXCEEDS_BUDGET` (typed, `code=METADATA_EXCEEDS_BUDGET`), 256/512 → wajib sukses dan `estimated_tokens ≤ budget` dengan paritas estimator. Alasannya kontrak beku, bukan kenyamanan implementasi.

### C5 — writer vs `ProjectorBusy` (temuan baru, diselesaikan di test + dicatat)
- **Bukti:** `test_concurrent_reader_writer_snapshot_freshness` gagal dengan `writer: ProjectorBusy: another projector holds the rebuild lock for this corpus root`; `repair_if_stale()` memegang `hold_lock()` yang sama dengan `rebuild()`.
- **Kontrak Task 3:** "A competing projector raises `ProjectorBusy` instead of interleaving; work committed while the lock is held is drained by the next rebuild." Jadi `ProjectorBusy` adalah perilaku yang didokumentasikan → writer di test diberi retry terbatas (300 × 10 ms) alih-alih menjatuhkan batch.
- **Tidak saya perbaiki di produk** karena di luar file Task 4 (lihat concern K2).

### Penyesuaian fixture (bukan pelunakan assertion)
`test_query_ranked_route_and_respects_relation_allowlist` menyatakan `n-linked` hanya tercapai lewat `depends_on`, padahal child dengan payload `parent="P6"` menghasilkan link `P6 -> n-linked parent_of` di `graph.json` (dibuktikan dengan dump link: `KROOT -> P6`, `P6 -> n-habit`, `P6 -> n-linked`, `n-habit -> n-linked`). Fixture dipindah ke domain P1/parent P1 sehingga assertion allowlist bisa benar; traversal tanpa allowlist tetap mencapai `n-linked` lewat `depends_on` (diverifikasi oleh tes).

## Concerns yang dibawa ke audit penuh

1. **K1 (Material, keputusan operator):** `MINIMUM_TOKEN_BUDGET = 128` secara praktis tidak bisa dipakai — lantai metadata 134 token. Pilihan: naikkan minimum ke 160/192, atau pangkas bentuk payload (buang `candidates`/`access_only` saat kosong, perpendek `projection_version`). Keduanya mengubah kontrak beku → butuh versi kontrak baru + persetujuan operator, jadi saya tidak memutuskan sendiri.
2. **K2 (Material, milik Task 3):** `update_pipeline.update_from_changes` tidak menangani `ProjectorBusy`, sehingga batch watcher bisa hilang saat reader memicu repair. Rekomendasi: retry berbatas atau drain antrean berikutnya di pipeline.
3. **K3 (Minor):** agregasi skor per root memakai penjumlahan; dua root dengan selisih sangat kecil tidak dianggap ambigu (hanya tie eksak). Perilaku deterministik dan terdokumentasi, tetapi sensitivitas ambang ini sebaiknya diuji benchmark Task 10.
4. **K4 (Minor):** fallback ancestor memakai konvensi "primary id == nilai domain". Bila projection kelak memberi id primary berbeda, node tanpa link `parent_of` akan diabaikan (fail-closed, tidak salah rute).
5. **K5 (Minor):** `FIELD_BOOST_STEP = 0.05` adalah pilihan desain tanpa benchmark relevansi; tes mengunci sifat kualitatif (coverage > field boost), bukan kualitas retrieval. Task 10 memiliki pengukuran.
6. **K6 (Info):** snapshot cache dibatasi jumlah entri (`_MAX_SNAPSHOT_CACHE`) tanpa TTL; eviction memakai urutan key terkecil (deterministik).
7. **K7 (Info):** `access_policy.json` di-pin hash-nya di `contracts.py`; rotasi kebijakan berarti mengubah kode + hash (by design, teruji `test_access_policy_artifact_is_hash_pinned`).

## Handoff ke Task 5 (Calibrated P/M/E Scoring)

- `KnowledgeService.evaluate` masih stub `OperationNotImplemented` yang tetap ter-audit (`test_evaluate_is_a_typed_audited_not_implemented`). Task 5 mengisi implementasinya; kontrak `EvaluateRequest`/`EvaluateResponse` sudah ada di `contracts.py`.
- Skor P/M/E wajib berasal dari `docs/mathematics/scoring-contract.md` + fixture beku Task 3A, **bukan** menyalin kode referensi tes (`tests/fixtures/…`); presisi `Decimal` 34 dan serialisasi 12-desimal (ROUND_HALF_EVEN) sudah dipakai konsisten.
- Recommendation block saat ini diturunkan dari `p` + jumlah evidence independen (`>=2` untuk promosi; `P>=0.70`). Task 5 harus menggantinya dengan kalibrasi resmi; jangan mengubah bentuk blok tiga daftar (`best_actions`, `recommendations`, `unnecessary_actions`) atau field item (node/source/version, evidence IDs, learned class, reason codes, expiry).
- `service.query` mengekspos `routing ∈ {direct, ranked, ambiguous, no_match, access_only}` + `missing_root` sebagai error; pertahankan semantik ini saat menambah operasi.
- Jalankan gate yang sama (pytest full, ruff check/format, pyright, uv lock --check) sebelum commit; jangan commit bila ada satu pun merah.

## Yang TIDAK saya lakukan

- Tidak mengubah `src/soul_knowledge/projection.py`, `store.py`, `audit.py`, atau modul Task 1–3 lainnya. (`update_pipeline.py` sempat saya sentuh hanya di fase WIRING, setelah Sunny menugaskan K2 secara eksplisit; `scoring.py` hanya setelah diizinkan untuk `evidence_scope`.)
- Tidak melakukan `git push`, tidak mengubah ledger `progress.md` (itu milik controller), tidak menandai Task 4 "reviewed" — itu tugas review pass Sunny.

---

# WIRING follow-up (permintaan Sunny 2026-10-25 11:22 UTC)

Commit: **`3a90f51` — "feat: wire evaluate and review lifecycle into knowledge service"** (7 file, 1.120 insertions, 47 deletions; parent `2b6b873`).

## Yang di-wire

1. **`evaluate` → `ScoreEngine`** (`scoring.py`, handoff `task-5-report.md`)
   - `KnowledgeService.__init__` membuat `ScoreEngine(store, evidence_scope=…)` sekali.
   - `aggregate_primary` dipakai saat `include_descendants=True`, `score_node` saat `False`; `at = request.at or now(UTC)`; `UnknownNodeError → NodeNotFound` yang membawa `audit_event_id`.
   - Response dibangun dari `assessment.to_contract_dict()` (12-dp) + `explanations`; tidak ada gating pada string terkuantisasi (concern SUB-2 dijaga: perbandingan tetap full precision).
   - **P/M/E dimaterialisasi**: bila vektor berubah, satu revisi `node.upsert` baru ditulis dengan payload `{"evaluate": …}`; bila identik, tidak ada tulis. Perbandingan memakai `quantize_score` karena batas store menyimpan 12-dp, jadi `evaluate` berulang tidak menggelembungkan revisi (`test_repeated_evaluate_does_not_inflate_revisions`).

2. **`review` / `propose_improvement` / `apply_improvement` / `rollback` → modul Task 6** (`review.py`, `improvement.py`, `scheduler.py`, `relearn.py`)
   - `review` menjalankan `ReviewEngine.review` (policy deterministik), mengembalikan decision + `due` (`DueReviewScheduler.scan_due` bila `include_due`) + **recommendation block tiga daftar** (spec 13.2) dan `relearn_pending` dari registry.
   - `propose_improvement` memakai `propose()` (validasi + zero knowledge weight); `apply_improvement` memakai `get_proposal()` + `apply_improvement(approval=…)` sehingga high-impact tanpa approval → `APPROVAL_REQUIRED`; `rollback` memilih jalur improvement (`rollback_improvement`) atau relearn (`RelearnEngine.rollback` — request shape yang membedakan, sesuai handoff).
   - Kontrak request/response baru di `contracts.py`: `ReviewRequest`, `ReviewDecisionView`, `DueReviewView`, `ReviewResponse`, `ProposeImprovementRequest`, `ProposalResponse`, `ApplyImprovementRequest`, `ImprovementResponse`, `RollbackRequest` (validator: tepat satu target), `RollbackResponse`, plus taksonomi error `LifecycleError`/`InvalidProposal`/`ApprovalRequiredError`/`RegressionGateError`/`ImprovementNotFound`/`UnknownRelearnError`/`OperatorDecisionRequiredError`/`MixedSourceVersionsError` (semua `extra="forbid"`, membawa `code` stabil + `audit_event_id`).

3. **`evidence_scope` ke jalur scoring** (concern #2 SUB-3, sekarang boleh edit `scoring.py`)
   - `ScoreEngine(store, evidence_scope=…)` menyaring `Evidence` sebelum `evidence_item`: evidence dari source version tidak kompatibel atau yang dikarantina tidak pernah masuk formula.
   - Hook yang sama dipakai `ReviewEngine`, jadi skor dan hitungan evidence review konsisten (`KnowledgeService._relearn_scope`).
   - Semantik "tanpa registry" eksplisit: bila tabel `source_version` masih kosong (belum pernah import) filter source-version tidak mengikat — kalau tidak, store baru tidak akan pernah bisa menskor apa pun. Begitu registry punya baris dan `active() is None` (semua CURRENT menunggu keputusan operator), scope fail-closed persis seperti kontrak relearn.

4. **K2 — `update_pipeline` menangani `ProjectorBusy`**
   - `update_from_changes(..., rebuild_attempts=20, rebuild_backoff_seconds=0.05)` melakukan retry berbatas pada `ProjectorBusy` dan hanya meneruskan error itu setelah budget habis; batch watcher tidak lagi hilang karena reader memegang lock.
   - Probe: `test_rebuild_retries_while_another_projector_holds_the_lock` (2 busy lalu sukses, `calls == 3`) dan `test_busy_lock_exhaustion_keeps_the_typed_error` (`rebuild_attempts=1` → `ProjectorBusy`).

5. **Audit tetap "exactly one final event per invocation"**
   - Modul Task 6 sudah membuat Invocation sendiri (`knowledge.review`, `knowledge.propose_improvement`, `knowledge.apply_improvement`, `knowledge.rollback`); service tidak menambah audit kedua pada jalur sukses, dan hanya membuat satu audit kegagalan (`_audit_lifecycle_failure`) bila engine gagal **sebelum** audit-nya.
   - `evaluate`: bila skor berubah, `store.commit` memiliki audit; bila tidak berubah, audit read-only via `_begin`/`_finish_success`.

## Gate (fresh, pada tree yang di-commit)

| Gate | Hasil | Exit |
|---|---|---|
| `pytest -q` | **511 passed, 30 skipped** (45,16 s) | 0 |
| `pytest tests/test_service_lifecycle.py -q` | 13 passed | 0 |
| `pytest tests/test_mcp_server.py tests/test_http_api.py tests/test_cli.py tests/test_service.py -q` | 92 passed | 0 |
| `ruff check` (7 file milik saya) | All checks passed | 0 |
| `ruff format --check` (file milik saya) | clean | 0 |
| `pyright` (7 file milik saya) | 0 errors | 0 |
| `uv lock --check` | Resolved 73 packages | 0 |
| `git status` setelah commit | hanya file untracked milik Task 7/8 | — |

**Residual di luar scope saya (dilaporkan, tidak saya sentuh):**
- `ruff check src tests` masih 2 error di `src/soul_knowledge/mcp_server.py` (`F841` unused local `error` baris 632, `F541` f-string tanpa placeholder baris 633) — file Task 7/8 yang sedang ditulis agent lain.
- `ruff format --check src tests` menandai 15 file milik agent lain (`cli.py`, `http_api.py`, `mcp_server.py`, `improvement.py`, `relearn.py`, `observability.py`, `security.py`, beberapa test) — bukan file saya.
- `pyright` repo-wide: 1 error, `tests/test_scoring.py:132` (`Literal['0']` ke `StrictDecimal`) — file Task 5 milik SUB-2, perbaikan satu baris `Decimal("0")` bila diizinkan.

## Keputusan desain yang perlu diketahui reviewer

- **D1 — API dual-accept.** `review`/`propose_improvement`/`apply_improvement`/`rollback` menerima request model **atau** keyword argument tool. Alasannya konkret: `http_api.py` memanggil dengan request model, `mcp_server.py` memanggil dengan kwargs; keduanya adapter Task 7/8 yang sudah ditulis. Jalur model tetap kanonik; jalur kwargs hanya normalisasi. Biaya: satu permukaan API ganda yang harus dijaga (kalau salah, `TypeError`/`InvalidProposal`, bukan korupsi data).
- **D2 — `evaluate` menulis skor.** Spec §relearn menyebut hanya `log_event`, `record_outcome`, `evaluate` yang boleh menggerakkan P/M/E; tanpa materialisasi, `review` (yang membaca `node.scores`) akan memutuskan atas vektor beku. Biaya: `evaluate` menjadi jalur tulis (butuh `expected_version`, sehingga tabrakan tulis memunculkan error typed, bukan clobber).
- **D3 — scope kosong vs pending.** Lihat butir 3: "registry kosong" ≠ "semua CURRENT pending". Yang pertama permisif-dengan-filter-identitas, yang kedua fail-closed.
- **D4 — `_meta_after` mereparasi sekali.** Response lifecycle membawa metadata generasi yang benar-benar mencakup watermark baru; bila repair gagal, response ditandai `stale=True` alih-alih menggagalkan tulisan yang sudah commit.

## Concerns baru

- **L1 (Minor):** `rollback` jalur relearn butuh `backup_root` (default `db_path.parent/relearn_backups`); pada `:memory:` store jalur ini akan `UNKNOWN_RELEARN` — sesuai desain engine, tapi CLI/API harus menyebutkannya di pesan error.
- **L2 (Minor):** materialisasi skor menaikkan versi node, dan policy review memakai cooldown 24 jam antar transisi. Urutan `evaluate` → `review` berulang pada hari yang sama akan tertahan cooldown (by design, tapi perlu diuji di acceptance).
- **L3 (Info):** `ReviewEngine` masih membuat audit sendiri; bila kelak review dipanggil dari dalam transaksi lain, kepemilikan audit harus tetap satu.
- **L4 (Info):** `_meta_after` memicu rebuild sinkron saat projection tertinggal; pada korpus besar ini biaya per operasi lifecycle (perf, bukan correctness).
- **L5 (Coordination):** mismatch `mcp_server` (kwargs) vs `http_api` (model) saya selesaikan di sisi service (D1) dan saya laporkan; idealnya kedua adapter memakai request model saja.