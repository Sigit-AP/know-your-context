# Audit Closure v0.2.0 — verifikasi penutupan F1–F5 (SUB-99, auditor closure independen)

Tanggal: 2026-10-28 (UTC) · Repo: `/root/know-your-soul` @ `12f16db` (main) +
perubahan belum ter-commit dari SUB-97/98 (+ fix fuzz keyword) ·
Auditor: SUB-99 (bukan pembangun; read-only pada `src/`, probe di `/tmp/sub99/`,
tanpa commit) · Acuan: `audit-final-v020.md` (SUB-96), `docs/recovery/w6-f1-parity.md`,
`docs/recovery/w6-f2f4.md`.

Metode: setiap temuan diverifikasi dengan probe independen milik SUB-99
(`/tmp/sub99/probe_f1.py`, `probe_f2.py`, `probe_f3.py`, `probe_f4.py`) yang
memanggil permukaan nyata — bukan sekadar menjalankan test milik pembangun.
Test pembangun juga dijalankan sebagai bukti pendukung.

## VERDICT: **CONFORM** — F1, F2, F3, F4 tertutup terbukti; F5 mitigasi utuh; regresi hijau

---

## F1 — TERTUTUP (gate paritas jujur + store byte-identik lintas engine)

**Probe sendiri (bukan test mereka).** Dua proses terpisah, ingest
`tests/fixtures/ingest` (12 bahasa) dari nol:
`probe_f1.py kernel` (routing default) vs `probe_f1.py nokernel`
(`KYS_DISABLE_RUST_KERNEL=1` sebelum import):

- kernel-mode: `kernel_available=true`, bridge state `ready`, modul kernel
  termuat (routing nyata ke Rust, dikonfirmasi terpisah via `kernel_bridge._state`).
- nokernel-mode: `kernel_available=False` (kill-switch bekerja).
- `canonical_ingestion_dump` (rowid termasuk) **byte-identik lintas proses**:
  sha256 `d5eb7aa8b9f7fb93380a2b14fc2d8cc244ba41c61ef0606e5c59e4aabe311e6f`
  = `d5eb7aa8…1e6f`, 57.235 byte; `cmp` byte-per-byte: identik.
  (Hash berbeda dari `a0471cff…` milik SUB-97 karena kolom `failure_reason`
  F4 kini ikut dump — perubahan terjelaskan, bukan divergensi.)
- Paritas **mentah** (urutan emisi termasuk): `TreeSitterExtractor(get_spec(...))
  .extract(...)` langsung vs `kernel_bridge.extract_source_via_kernel(...)` pada
  12 fixture → `raw_parity.checked=12, mismatches=[]` (dataclass equality).

**Test pembangun**: `tests/test_kernel_rust.py` + `_bridge` → 55 passed, exit 0;
`test_cross_engine_store_byte_identical` + 12 parametri
`test_bridge_matches_python_byte_identical` → 13 passed. Sisi Python memakai
`_python_walker_reference()` (walker langsung, bukan `extract_file` ter-route) —
tautologi lama hilang.

**Residual terverifikasi & terdokumentasi** (bukan penutupan F1 yang gagal):
pada sumber INVALID (`def else():`), walker Python mengemit node
`function else`, kernel Rust menjatuhkannya → `raw equal: False` (probe SUB-99,
direplikasi). Sesuai catatan residual `w6-f1-parity.md`: divergensi
error-recovery core tree-sitter pada sumber invalid, deterministik per-engine,
di luar kontrak byte-identity untuk sumber valid. Fix fuzz keyword
(`_IDENTIFIER` memfilter `keyword.kwlist` di `test_ingest_properties.py`)
konsisten dengan residual ini.

## F2 — TERTUTUP (adapter mapping kontrak v3 nyata di ketiga permukaan)

**Probe sendiri** (`probe_f2.py`, exit 0) pada korpus nyata:

- **MCP via JSON-RPC nyata** (in-memory client session): 16 tool terdaftar,
  `knowledge_ingest_file`/`knowledge_ingest_directory` ada, schema tertutup
  (`additionalProperties:false`, properti tepat `path`+`token_budget` /
  +`recursive`+`max_files`). Happy path → `status:"proposal"`, stats
  `proposed:1`. Typed errors: `../outside.py` → `PATH_OUTSIDE_ROOT`;
  `ghost.py` → `PATH_NOT_FOUND`; `token_budget:64` / `10**9` →
  `INVALID_ARGUMENTS` (schema-bounds — perbedaan D1/D5 yang terdokumentasi di
  `docs/recovery/arch-review-F2-adapter-validation-parity.md:64,82-84`, bukan
  cacat); unknown key → `INVALID_ARGUMENTS`. **6 invokasi → tepat 6 audit
  rows** bernama `knowledge.ingest_file` (dibaca langsung dari `event_log`).
- **HTTP via ASGI nyata** (`POST /v1/knowledge/ingest/file|directory`):
  happy → 200 `status:"proposal"` `proposed:1`; escape → 400
  `PATH_OUTSIDE_ROOT`; missing → 404 `PATH_NOT_FOUND`; `token_budget:64` →
  400 `BUDGET_TOO_SMALL`; `10**9` → 400 `BUDGET_EXCEEDS_MAX`; unknown key →
  400 `VALIDATION_ERROR`; directory → 200 `proposal`, `proposed:2`.
  **7 invokasi → tepat 7 audit rows** dengan nama event yang benar.
  Probe tambahan: payload over-budget → 400 `METADATA_EXCEEDS_BUDGET` dengan
  `audit_event_id`, dan **tepat 1 audit row** (jalur pipeline-journaled tidak
  double-audit — klaim `already_journaled` terverifikasi).
- **CLI nyata** (`main([...])`): `ingest-file` exit 0, stdout =
  payload `status:"proposal"`; `../escape.py` → exit 1 `PATH_OUTSIDE_ROOT`;
  `corpus/ghost.py` → exit 1 `PATH_NOT_FOUND`; `--token-budget 64` →
  `BUDGET_TOO_SMALL`; `999999999` → `BUDGET_EXCEEDS_MAX` (probe terpisah).
  **3 invokasi → tepat 3 audit rows.**
- **Proposal-only**: tidak ada event non-audit yang ditambahkan ke
  `event_log` oleh ingest (dump event log operator sebelum/sesudah identik)
  pada ketiga permukaan.

**Test pembangun**: `tests/test_ingest_adapter_v3.py` 33 passed, exit 0.

## F3 — TERTUTUP (invariant ditegakkan + kode typed kontrak eksis)

**Probe sendiri** (`probe_f3.py`, exit 0) pada `graph_model` publik:

- `add_edge(contains, primary→primary)` → **ditolak eager**:
  `PrimaryContainmentError`, `code="PRIMARY_CONTAINED_BY_PRIMARY"`.
- Defense-in-depth: edge pelanggar disuntik langsung ke `_edges` (bypass
  `add_edge`) → `validate()` **menangkap** dengan kode yang sama.
- `add_bridge(primary, non-primary)` → `InvalidBridgeEndpointError`,
  `code="INVALID_BRIDGE_ENDPOINT"` — kode yang dinamai kontrak kini eksis
  (`grep src/`: `graph_model.py:148,160`).
- Bentuk sah tetap jalan: primary→non-primary contains (hierarki ber-root
  primary), rantai non-primary, non-primary→primary contains, bridge
  primary↔primary berbobot Decimal + reason — semua diterima, `validate()`
  pass.

## F4 — TERTUTUP (alasan resolver dipersist; dibaca via SQL mentah)

**Probe sendiri** (`probe_f4.py` + varian): ingest korpus nyata
(`a.py` memanggil `missing_call_qqq`), lalu baca via koneksi **sqlite3 mentah**
(bypass semua API store):

- `SCHEMA_VERSION=4`; `schema_versions` berisi baris v1..v4 (v4:
  "unresolved_refs.failure_reason: persisted resolver failure reasons
  (audit F4)").
- `PRAGMA table_info(unresolved_refs)` → kolom `failure_reason` ada.
- Ref gagal: `{target_name: "missing_call_qqq", kind: "calls",
  status: "failed", attempts: 1, failure_reason: "no_resolution"}` —
  **alasan deterministik tertulis di store**; ref resolved ber-
  `failure_reason NULL` (state terminal bersih).

**Test pembangun**: `test_store_v3.py` + `test_resolve_resolver.py` +
`test_event_store.py` hijau (bagian dari batch 797 passed).

## F5 — TERTUTUP (mitigasi .so utuh)

- `kernel-rust/Cargo.toml`: dependencies hanya tree-sitter (12 grammar),
  serde/serde_json, regex, sha2, pyo3(optional); semua crates.io dep di-pin
  `=`, tiga grammar di-pin git rev eksplisit (sesuai rasional pinning di
  Cargo.toml).
- `Cargo.lock`: 57 paket; 53 checksum registry + 3 git source rev-pinned yang
  **cocok persis** dengan rev di Cargo.toml; `cargo metadata --locked
  --offline` exit 0 (lockfile konsisten & lengkap); `cargo verify-project
  --locked` success.
- Scan kosakata network/AI atas seluruh lock (reqwest/tokio/hyper/openai/
  anthropic/curl/ureq/onnx/torch/candle/rustls/openssl/sqlx/dst.) → **0 hit**.
  Satu nama tak lazim `zmij v1.0.23` diverifikasi via `cargo tree -i zmij`:
  dependency `serde_json` (rename `ryu`), bukan crate network/AI.
- `tests/test_no_ai_runtime.py` + `test_dependency_policy.py` hijau.

## Regresi (kontrak v1/v2 & gate beku)

- Batch pin terpengaruh (graph_model, store_v3, resolve_resolver,
  ingest_adapter_v3, mcp_server, mcp_stdio_e2e, property_mcp_server,
  adapter_validation_parity, acceptance_e2e, final_adapter_fixes,
  retrieval_verbs_v2, event_store): **797 passed**, exit 0.
- `test_contract_v3_shape.py` + `test_measurement_contracts.py` +
  `test_no_ai_runtime.py`: 163 passed.
- `docs/contracts/`: `git diff` kosong — kontrak v1/v2/v3 **tidak disentuh**
  (byte-beku terjaga).
- **Suite penuh: `pytest tests/ -q` → 5445 passed, 1 warning, exit 0
  (457s)** — naik dari baseline audit 5388 (57 test baru: adapter v3, F3, F4,
  paritas jujur).

## Catatan proses audit

- Transient teramati: `test_dependency_policy.py::
  test_reachable_packages_match_the_installed_environment` gagal sekali
  ("locked 0.2.0 != installed 0.1.0") tepat setelah bump versi 0.1.0→0.2.0
  di `pyproject.toml`; metadata editable-install `.venv` basi. Setelah
  refresh (run pertama memicu rebuild editable), test **pass stabil 3×
  berturut-turut** dan hijau di suite penuh. Bukan defect kode; lingkungan
  dev harus re-sync setelah bump versi (`uv sync`).
- 0 file `src/`, `tests/`, atau kontrak diubah oleh SUB-99; probe tinggal di
  `/tmp/sub99/` (probe_f1/f2/f3/f4.py + dump_kernel.txt/dump_nokernel.txt +
  f2_out.json).
