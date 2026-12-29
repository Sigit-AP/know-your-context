# Junk Sweep — SUB-73 (2026-10-27)

Repo: `know-your-soul` @ `fd60fe3` (main). Inventory: 301 tracked files → 286 setelah sweep.
Metode: `git ls-files` penuh, klasifikasi per item, verifikasi referensi via grep di seluruh repo
(src, tests, bench, docs produk, CI, README) sebelum hapus. **Tidak ada commit** (wewenang coordinator).

## Dihapus (15 file)

| Item | Klasifikasi | Keputusan | Bukti |
|------|-------------|-----------|-------|
| `know-your-soul-projection/` (9 file: CURRENT, projector.lock [kosong], generations/<sha>/{GRAPH_REPORT.md, analysis.json, graph.html, graph.json, labels.json, manifest.json, signatures.json}) | SAMPAH — artifact runtime ter-track | **HAPUS** + tambah `know-your-soul-projection/` ke `.gitignore` | Direktori output default CLI (`cli.py:57 DEFAULT_OUTPUT_ROOT = "know-your-soul-projection"`); satu-satunya referensi non-historis adalah konstanta default itu sendiri; tidak dirujuk README/docs produk/tests/CI/bench (`grep -rn know-your-soul-projection` di luar dir hanya: cli.py + docs/recovery/rename-know-your-soul.md [catatan historis rename]); `projector.lock` adalah file kosong; isi = output generated, bukan source |
| `docs/assets/architecture.svg` | PROSES-HISTORIS tak dirujuk | **HAPUS** | README.md/README.id.md hanya meng-embed `docs/assets/screenshots/*.png` (grep `assets` di kedua README: 8 hit, semuanya screenshots); SVG tidak dirujuk dokumen produk manapun; satu-satunya pemakai: generator + test-nya sendiri |
| `docs/assets/bench-impact.svg` | sama | **HAPUS** | sama |
| `docs/assets/graph-formation.svg` | sama | **HAPUS** | sama |
| `docs/assets/learning-timeline.svg` | sama | **HAPUS** | sama |
| `tools/generate_visual_assets.py` | SAMPAH — generator yatim | **HAPUS** | Satu-satunya konsumen adalah 4 SVG di atas + `tests/test_visual_assets.py`; tidak dirujuk CI (`.github/workflows/*.yml` tidak menyebut `tools/`), pyproject, atau dokumen produk; HEAD commit (`fd60fe3`) menyatakan screenshots menggantikan render |
| `tests/test_visual_assets.py` | TEST untuk aset yang dihapus | **HAPUS** | Hanya menguji keberadaan/byte-determinism 4 SVG di atas; tanpa aset+generator, test ini menguji artefak yang bukan produk |

## Dimodifikasi (bukan dihapus)

| Item | Keputusan | Bukti/alasan |
|------|-----------|--------------|
| `docs/assets/README.md` | **TULIS ULANG** → hanya dokumentasi screenshots | Versi lama mendokumentasikan pipeline SVG yang dihapus; screenshots tetap dipakai README |
| `.gitignore` | **TAMBAH** `know-your-soul-projection/` | Mencegah artifact runtime ter-track ulang |
| `src/know_your_soul/viz/layout.py` | **PATCH komentar** (hapus rujukan ke generator yang dihapus) | Docstring menyebut `tools/generate_visual_assets.py` — path yatim |
| `src/know_your_soul/exporters/graphml_svg.py` | **PATCH komentar** (idem) | Komentar menyebut path yang sama |

## Dipertahankan — area abu-abu dengan justifikasi

| Item | Klasifikasi | Keputusan | Bukti |
|------|-------------|-----------|-------|
| `docs/recovery/*` (65 file) | PROSES-HISTORIS (audit trail) | **KEEP** | Dirujuk oleh dokumen produk terlindungi: `docs/verification.md` menyebut 9 file by-name (atm-integration-final, sub46/sub52-final-residual-closures, task-10-ceiling-single-root-ruling-q03, task-10-retrieval-q03-q05-q16, task-10-T10-1-opsi-c-gate-recalibration, wave1-R2, wave2-F7-F8-F9, wave3-ops-timeout-rubric-external) + rujukan generik "docs/recovery/ row-23 durability record"; `docs/audit-release.md` mengutip recovery docs sebagai evidence closure untuk setiap track item; juga dirujuk `src/service.py`, `src/exporters/{builtin,orchestrator}.py`, dan 5 file test. Hapus parsial = dangling links di audit trail rilis |
| `docs/superpowers/plans+specs` (2 file) | PROSES-HISTORIS (plan/spec) | **KEEP** | Spec adalah *binding spec* yang dikutip verbatim oleh `docs/contracts/recommendation-contract.md` dan dirujuk `docs/contracts/*` (4 file), `docs/mathematics/*` (3 file), field `spec_reference` di ketiga `tests/fixtures/*.json`, docstring 23 modul `src/`, dan 11 file test. Menghapus = memutus traceability kontrak hidup |
| `docs/research/*` (7 file) | RISET | **KEEP** | `hermes-mcp-contract.md` disebut "binding adaptation contract" oleh `src/mcp_server.py`, `tests/test_mcp_server.py`, `test_mcp_stdio_e2e.py`, `test_property_mcp_server.py`, dan dokumen produk `docs/integration/hermes.md`; `graphify-feature-matrix.md` dirujuk `src/runtime_guard.py`, `tests/test_no_ai_runtime.py`, `test_dependency_policy.py`, `docs/verification.md` §171; `graphify-mcp-security-deep.md` dirujuk `src/runtime_guard.py` + tests; `docs/adr/0001` mengutip research sebagai evidence base |
| `docs/adr/0001,0002` | ADR | **KEEP** | `src/know_your_soul/__init__.py:5` docstring merujuk `docs/adr/0001-standalone-deterministic-monolith.md`; ADR adalah decision record arsitektur produk |
| `docs/assets/screenshots/*.png` (4 file) | DOCS-PRODUK | **KEEP** | Di-embed langsung oleh README.md (4×) dan README.id.md (4×) |
| `tests/_anchor_classify_child.py`, `tests/_crash_child.py` | TEST helper | **KEEP** | Dipakai `tests/test_sub47_wave2_fixes.py:43` dan `tests/test_power_loss_recovery.py:46` |
| `bench/results/ledger-20261026T{031852,185954}Z.json` | PRODUK (release evidence) | **KEEP** | 2 pinned ledger terlindungi, di-unignore eksplisit di `.gitignore`, dikutip `docs/verification.md` |

## Cek tambahan (semua bersih)

- File kosong ter-track: hanya `know-your-soul-projection/projector.lock` → ikut terhapus.
- `__pycache__`/`.pytest_cache`: tidak ter-track (gitignored).
- Tidak ada file duplikat konten di docs/ (scoring.md vs scoring-contract.md = dokumen berbeda, keduanya dirujuk).
- Tidak ada referensi menggantung ke path yang dihapus di luar dokumen historis recovery (yang memang mendokumentasikan keadaan masa lalu) — diverifikasi `grep -rn` pasca-hapus.

## Gates pasca-sweep (semua exit 0, dijalankan NYATA)

| Gate | Hasil |
|------|-------|
| `uv lock --check` | Resolved 101 packages, OK |
| `ruff check` | No issues found |
| `ruff format --check src tests bench` | 177 files already formatted |
| `pyright` | 0 errors, 0 warnings, 0 informations |
| `python scripts/license_guard.py` | license-guard: OK |
| `python bench/run.py check` | OK (cases schema, frozen corpus integrity, estimator parity) |
| `pytest tests/ -q` | **2017 passed in 242.05s** |

README.md / README.id.md tidak merujuk file yang dihapus (diverifikasi grep sebelum & sesudah).
