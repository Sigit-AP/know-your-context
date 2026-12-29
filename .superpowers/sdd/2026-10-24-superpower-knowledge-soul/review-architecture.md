# Architecture & Engineering Conformity Review — SUB-53

- Date: 2026-10-26 ~13:10 UTC
- Reviewer: SUB-53 (read-only; no repo edits besides this report + board milestone)
- Repo: `/root/superpower-knowledge-soul`, branch `feature/superpower-knowledge-soul`, HEAD `800fed0`
- Authority: `docs/superpowers/plans/2026-10-24-superpower-knowledge-soul.md` + `docs/superpowers/specs/2026-10-24-superpower-knowledge-soul-design.md`

## VERDICT: CONFORM (dengan catatan utang struktural — tidak ada temuan launch-blocking)

Implementasi setia pada core engineering, arsitektur berlapis, dan flow engineering
yang direncanakan. Semua invariant arsitektur Global Constraints terbukti berdiri
dengan perintah nyata. Semua penyimpangan permukaan dari spec tercakup oleh ruling
operator terdokumentasi. Temuan di bawah adalah utang arsitektur/struktural
(severity ≤ medium), bukan pelanggaran kontrak.

## Gate dasar (fresh, exit code nyata)

| Gate | Perintah | Hasil |
|------|----------|-------|
| Tests | `uv run pytest tests/ -q` | **1369 passed in 235.84s**, exit 0 |
| Lint | `uv run ruff check src tests bench` | No issues found, exit 0 |
| Format | `uv run ruff format --check src tests bench` | 121 files already formatted, exit 0 |
| Types | `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| Lock | `uv lock --check` | Resolved 101 packages, OK |
| Bench | `uv run python bench/run.py verify` + `run` | verify OK; run OK, ledger `ledger-20261026T130515Z.json`, exit 0 — 2 case-design-debt notes di-disclose (lihat F-10) |

## 1. Konformitas plan/spec (walk per bagian)

| Bagian spec/plan | Status | Bukti |
|---|---|---|
| Domain model (§6): 7 primary domain, 10 relasi, field minimum | CONFORM | `domain.py` `PrimaryDomain`/`RelationKind`/`Node`/`Evidence`/`LifecycleStatus` (7 status §10 term. `rollback`) |
| Event store append-only (§7, GC-19) | CONFORM | grep UPDATE/DELETE: hanya `invocation_journal` (operational, diizinkan §7.1), `system_state`, `source_version` supersede/delete-state (registry, §13.3 retention via state, bukan penghapusan). `event_log`/`node_revision`/`evidence` tak pernah di-UPDATE/DELETE |
| Watermark ganda event_seq/knowledge_seq | CONFORM | `store.py` + migrations 0001; read-linearization & stale-repair di `service.py` |
| Projection atomik, single projector, CURRENT manifest (§7.4, §13.5) | CONFORM | `projection.py:1` "Single serialized projector and content-addressed, atomically activated generations" |
| Scoring P/M/E frozen (§9) | CONFORM | `scoring_config.toml` persis spec: half-life 90/30/7; P-weights 0.30/0.25/0.20/0.15/0.10; M gate Q≥0.70 & ≥3 grup; E 0.4/0.4/0.2 baseline 1000/4000/1000; contract_version 1.0.0 FROZEN |
| Token budget (§8, §13.4) | CONFORM | `ceil(utf8/4)`, `BUDGET_TOO_SMALL` <128, `ACCESS_ONLY_TOKEN_CAP = 160` (contracts.py:91) |
| Recommendation block 3-list, no raw text (§13.2) | CONFORM | contracts.py:319-321 `best_actions`/`recommendations`/`unnecessary_actions` |
| Lifecycle review/improve/rollback (§10) | CONFORM | `review.py`, `improvement.py`, `scheduler.py` + hysteresis/cooldown (test_wave3 pin `promotion-criteria-lost`) |
| Relearn RESET/ACCUMULATE, RELEARN_PENDING, MIXED_SOURCE_VERSIONS (§13.3) | CONFORM | `relearn.py` — engine tak pernah memilih mode; `MIXED_SOURCE_VERSIONS` fail-closed; zero evidence weight |
| 10 tools → **14** (path/explain/affected/god_nodes) | DEVIASI TERDOKUMENTASI | ruling operator 2026-10-26: `docs/contracts/retrieval-verbs-v2.md` (contract v2 addendum, v1 beku tak berubah); pin 10→14 di acceptance tests dengan komentar ruling |
| Relearn surface via ops route, bukan knowledge op | DEVIASI TERDOKUMENTASI | final-audit F-4: `http_api.py:143-153` OPS_OPERATIONS `relearn_scan/status/preview/apply`; komentar eksplisit |
| No-AI boundary (GC-16, §5) | CONFORM | `runtime_guard.py`: FORBIDDEN_IMPORT_ROOTS/DISTRIBUTIONS/ENTRY_POINT_SCRIPTS/MCP_CAPABILITIES(sampling,prompts), socket guard, `scrubbed_env` PYTHONHASHSEED=0 |
| Adapters CLI/API/MCP satu service (§5) | CONFORM (dgn catatan F-5) | `KnowledgeService` tunggal; CLI & MCP ride `http_api` dispatch/boundary |
| Ops backup/restore/health/security (Task 9) | CONFORM | `backup.py`, `security.py`, `observability.py`, `deploy/Dockerfile` |

Penyimpangan tak terdokumentasi: **tidak ada** pada level kontrak. Yang tak terdokumentasi
bersifat struktural internal (F-1 s.d. F-7 di bawah).

## 2. Temuan bernomor (severity + bukti)

- **F-1 (MEDIUM) Flow mati: watcher → update_pipeline tak terwire.**
  `update_pipeline.py` (6.9K) dan `source_watcher.py` (4.7K) tidak diimpor oleh
  modul src mana pun selain dirinya sendiri (`grep -rn "update_pipeline\|source_watcher"
  src/ --include='*.py'` → kosong di luar kedua file itu). Tidak ada subcommand CLI,
  route API, tool MCP, atau metode service yang memanggil `update_from_changes` /
  `apply_approved_update` / `SourceWatcher.poll`. Path hidup untuk deteksi perubahan
  sumber adalah `ops/relearn_scan` → `offer_relearn` (http_api.py:511-523).
  `docs/operations.md` tidak menyebut watcher sama sekali. Spec §13.5 mewajibkan
  doc-change watcher memanggil deterministic update pipeline — mesinnya ada, offer-gated
  (sub41), teruji (test_update_pipeline.py), tapi tak ada pemanggil produksi. Efek:
  konsep ganda untuk "source-change detection" (satu mati, satu hidup) + ~370 LOC src
  + ratusan LOC test merawat flow yang tak pernah berjalan. Rekomendasi: wire ke ops
  surface (mis. `ops/watch` sekali-jalan) atau hapus dan catat ruling-nya.

- **F-2 (MEDIUM) Dua mekanisme validasi/dispatch adapter yang paralel.**
  http_api memvalidasi via pydantic `_OpSpec`/`_model_parse` (http_api.py:566+);
  mcp_server memvalidasi + mendispatch manual via `_op_*` handlers yang membangun
  request model satu per satu (mcp_server.py:576-605). Konsistensi dijaga oleh
  komentar cermin ("Mirrors the MCP adapter's `_validation_summary` (wave-2 F8)",
  http_api.py:575) dan parity tests — bukan oleh satu sumber kebenaran kode.
  Setiap perubahan kontrak menyentuh dua adapter; risiko drift ada dan hanya
  tertahan oleh test. Rekomendasi jangka menengah: ekstrak request-model builder
  bersama (parsimony: contracts.py sudah punya semua model).

- **F-3 (LOW) Siklus impor lunak store ↔ audit.**
  `audit.py:39` impor `store.EventStore` top-level; `store.py:942` impor
  `audit.AuditLog` secara lazy di dalam metode. Berfungsi (disengaja untuk komposisi
  transaksional journaled-write), tapi audit berada di dua sisi lapisan store.

- **F-4 (LOW) Impor melawan arah: projection → importer untuk skema ID.**
  `projection.py:63` impor `injective_file_id, injective_section_key` dari importer.
  Kepemilikan skema ID (hasil fix W3-2) seharusnya di domain/ids module, bukan di
  importer — kini dua modul lapisan berbeda berbagi milik importer. (`graphify_adapter`
  → projection hanya TYPE_CHECKING, bukan siklus runtime.)

- **F-5 (LOW) http_api menjadi hub adapter de-facto.**
  `cli.py:40-51` impor dispatch (`KNOWLEDGE_OPERATIONS`, `OPS_OPERATIONS`, `dispatch`,
  envelope) dari http_api; `mcp_server.py:70` impor `DEFAULT_HOST_ALLOWLIST`,
  `BoundaryDenialRecorder`, `BoundaryMiddleware` dari http_api. Plan menyatakan tiga
  adapter memanggil satu application service; implementasi menempatkan commons adapter
  di dalam adapter HTTP. Berfungsi dan konsisten, tapi layering murni menuntut modul
  netral (mis. `adapter_common.py`).

- **F-6 (LOW) Duplikasi helper formula beku & sanitizer.**
  `estimated_tokens` (retrieval.py:371, dengan lazy import) vs
  `estimated_tokens_of_payload` (contracts.py:98) — dua implementasi identik dari
  formula beku `ceil(utf8/4)`. `sanitize_text` ada dua: retrieval.py:365 (cap 512)
  vs security.py:106 (`DEFAULT_MAX_TEXT_LENGTH`) — dua sanitizer dengan default
  berbeda untuk kontrak sanitasi §13.1 yang sama. Belum divergen secara fungsional
  (tests mengunci), tapi ini persis titik di mana formula "beku" bisa berubah di
  satu tempat dan tidak di tempat lain.

- **F-7 (LOW) contracts → improvement (arah impor janggal).**
  `contracts.py:26` impor `ApprovalRecord, DiffOperation, ImprovementProposal` dari
  lifecycle module. Lapisan skema request/response bergantung pada modul lifecycle;
  seharusnya tipe itu tinggal di contracts/domain dan improvement mengimpornya.

- **F-8 (INFO) Private reach terdokumentasi.**
  `service.py` memakai `projector._output_root` (noqa SLF001, "same-package wiring
  (mcp_server precedent)"). Disengaja untuk cakupan backup relearn; tetap bau
  encapsulation.

- **F-9 (INFO) Modul besar namun kohesif.**
  service.py 1.929 LOC (orkestrator 14 knowledge op + 4 relearn op + snapshot/cache/
  repair), projection.py 1.237, http_api.py 1.259, runtime_guard.py 1.248,
  mcp_server.py 1.039. Tidak ada god-object tak terstruktur — masing-masing punya
  seksi bertanda dan delegasi jelas — tapi service.py sudah di batas atas; kandidat
  pemecahan per domain concern bila permukaan tumbuh lagi.

- **F-10 (INFO/debt) Bench case-design debt di-disclose.**
  `bench run` melaporkan q03-overconfidence-countermeasure "vacuous: rubric
  unreachable under expected routing" dan q07-goodhart "ceiling feasible only via
  the router's actual domain choice outside the expected primary domain". Transparan
  di output (bukan disembunyikan), tapi 2/24 kasus bench belum mengukur apa yang
  dimaksudkan — tercatat sebagai case-design debt.

## 3. Kesehatan arsitektur — invariant dibuktikan

| Invariant | Status | Bukti perintah |
|---|---|---|
| Single source of truth SQLite | BERDIRI | graph.json adalah read model; rebuild-from-replay teruji (test_projection, property suite); `bench verify` OK |
| Append-only | BERDIRI | grep UPDATE/DELETE §1 di atas — nol pada event_log/node_revision/evidence |
| Fail-closed | BERDIRI | read_model_validator fail-closed loader; runtime_guard `assert_clean`; MCP scrubbed-process + socket denial tests; typed errors menyeluruh (28 `except Exception` semuanya ber-noqa dengan alasan) |
| Determinisme | BERDIRI | Decimal prec/12-desimal ROUND_HALF_EVEN (scoring.py:14,277,514); PYTHONHASHSEED=0 di scrubbed env; anchor determinism fix 2f5e711; bench 24/24 zero-drift vs ledger (SUB-51/52) |
| No-AI boundary | BERDIRI | FORBIDDEN_IMPORT_ROOTS/DISTRIBUTIONS/ENTRY_POINTS; FORBIDDEN_MCP_CAPABILITIES={sampling,prompts}; socket guard; uv lock 101 paket tanpa provider |
| Layering domain←events←store←service←adapters | BERDIRI dgn catatan F-3/4/5/7 | import-graph penuh direkonstruksi (tidak ada siklus runtime keras) |
| Single projector | BERDIRI | projection.py:440 |
| Tepat-satu audit final per invokasi | BERDIRI | store.py:935-955 (heartbeat + outcome-assert + typed AuditOutcomeMismatch); parity tests di 3 adapter |

## 4. Flow engineering — direkonstruksi dari kode

- **Ingest**: SeedImporter.import_file/directory → domain mapping eksplisit →
  injective file-scoped IDs → store.append_domain (journaled, heartbeat) →
  projector publish content-addressed generation → atomic CURRENT. Sesuai §7.
- **Serve**: read linearize di `required_knowledge_watermark` → snapshot cache keyed
  (content_hash, projection_version) → bounded traversal → canonical payload ≤ budget
  → satu audit final. Stale → 1 repair + retry → typed STALE_PROJECTION. Sesuai §7.5-6.
- **Lifecycle**: evidence (log_event/record_outcome) → ScoreEngine (scope hook
  relearn-quarantine dibagi dengan review — service.py `_relearn_scope`) →
  ReviewEngine + DueReviewScheduler → proposal/diff/approval → apply →
  retain/rollback. Sesuai §10; satu-observasi-tak-promote dipin fixtures.
- **Relearn**: relearn_scan/offer → RELEARN_PENDING (tanpa auto-mode) → preview →
  apply (verified atomic backup: SQLite+CURRENT+generations) → rollback byte-exact.
  Sesuai §13.3. **Catatan**: flow watcher→update_pipeline paralel ada tapi mati (F-1).
- **Ops**: backup/restore/health/rebuild via OPS_OPERATIONS; path safety + hardlink
  TOCTOU guard hidup di http_api (wave-3 W3-7). Sesuai Task 9.

Flow ganda/tak terpakai: hanya F-1 (watcher) dan F-2 (dispatch ganda, keduanya hidup).

## 5. Dampak fix waves (10+ wave)

Positif: tidak ada konsep-setengah yang terlihat. Referensi wave ("wave-2 F1",
"wave-3 W3-7", "SUB48-1") berfungsi sebagai traceability ke 46 dok recovery;
nol TODO/FIXME/XXX/HACK di src; setiap fix membawa regression probe (1369 test,
coverage 99.47%). Negatif: residu struktural wave terlihat persis di tempat yang
diprediksi — F-1 (flow dibangun lama, digantikan path ops F-4 tanpa penghapusan),
F-2 (validasi adapter dicerminkan antar-wave alih-alih diekstrak), F-4 (skema ID
W3-2 mendarat di importer), F-6 (helper formula terduplikasi saat retrieval
ditambah wave G1). Semuanya kecil, terlokalisasi, dan tidak menyentuh invariant —
tapi polanya nyata: wave menambal ke modul terdekat, bukan ke pemilik konsep.

## 6. Skor per area (0–10, dengan justifikasi)

| Area | Skor | Justifikasi |
|---|---|---|
| **Core engineering** | **9.5/10** | Semua invariant inti terbukti (append-only, Decimal beku persis spec, fail-closed, determinisme, no-AI, satu-audit-final, idempotensi+watermark). Gates hijau penuh 1369 test, ruff+pyright+lock bersih, bench zero-drift. Pengurangan kecil: F-6 (formula beku punya dua implementasi) dan F-10 (2 kasus bench vacuous). |
| **Arsitektur** | **7.5/10** | Lapisan benar dan tidak ada siklus runtime keras; adapter berbagi satu service. Pengurangan: http_api jadi hub lintas-adapter (F-5), siklus lunak store↔audit (F-3), arah impor projection→importer dan contracts→improvement (F-4/F-7), private reach (F-8), service.py di batas atas ukuran sehat (F-9). |
| **Flow engineering** | **8/10** | Keempat flow utama sesuai spec dan teruji end-to-end; relearn ops surface terdokumentasi ruling. Pengurangan: satu flow spec §13.5 mati total tanpa pemanggil (F-1) dan dispatch adapter ganda (F-2) yang membuat biaya perubahan flow berlipat dua. |

## Rekomendasi (non-blocking, urutan prioritas)

1. F-1: wire atau hapus watcher/update_pipeline + dokumentasikan di operations.md (keputusan operator — menyentuh permukaan ops).
2. F-2: ekstrak request-builder bersama ke contracts.py sebelum permukaan tumbuh lagi.
3. F-6: satukan `estimated_tokens` dan `sanitize_text` ke satu implementasi (security.py/contracts.py).
4. F-3/F-4/F-7: pindahkan skema ID ke domain.py, pertimbangkan modul `adapter_common`, balik arah contracts↔improvement.
5. F-10: perbaiki 2 kasus bench (rubric reachable) agar paired measurement utuh.
