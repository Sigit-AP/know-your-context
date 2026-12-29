# Parity Re-measure — SUB-49 (read-only, metode IDENTIK dengan SUB-38)

- Date: 2026-10-26 ~07:47 UTC
- Repo HEAD: `2f5e711` (tree bersih, `git status --porcelain` kosong)
- Graphify reference: `/root/src/graphify` @ `10130e7` (0.9.91) — SAMA dengan SUB-38
- Formula: SAMA PERSIS — 10 dimensi, masing-masing % (soul/Graphify), agregat = rata-rata berbobot sama. Tidak ada perubahan definisi.
- Kalibrasi metode: perintah `find <pkg> -name '*.py'` + `cat | wc -l` + `grep "def test_"` pada Graphify mereproduksi angka SUB-38 **persis** (86,216/95 src; 131,349/6,559 tests) → metode pengukuran terbukti sama.

## Scope: hanya LEVEL CODEBASE (dimensi 1–10). Level fitur/penyimpanan tidak diukur ulang (tetap ≈95% per SUB-38; codebase-push tidak menyentuh kontrak fitur).

## Metrik fresh (semua exit code dari run nyata di HEAD 2f5e711)

| Dimensi | Graphify 0.9.91 | soul_knowledge @2f5e711 | % | Bukti fresh (perintah → angka → exit) |
|---|---|---|---|---|
| 1. Src LOC / files | 86,216 / 95 py | **16,761 / 29 py** | **19%** | `find src -name '*.py' \| wc -l` → 29; `cat \| wc -l` → 16,761 (exit 0). Naik dari 15,636 (fix waves menambah ~1.1K LOC) |
| 2. Test LOC / fungsi | 131,349 / 6,559 | **25,647 / 1,105** def test_ (1,132 item) | **17–20%** (pakai 18) | `find tests` → 58 file / 25,647 LOC; `grep def test_` → 1,105; `pytest tests/ -q` → **1132 passed, exit 0** (247.8s) |
| 3. Rasio test:kode (LOC) | 1.52 | **1.53** (25,647/16,761) | **100%** (100.4%, parity tercapai) | aritmetika dari angka di atas; was 1.16 (76%) |
| 4. Test density (fungsi/kLOC src) | 76.1 | **65.9** | **87%** | 1,105/16.761 = 65.93; was 45.9 (60%) |
| 5. Type checking | pyright basic, py3.10 | pyright basic, py3.14 | **100%** | `uv run --frozen pyright` → **0 errors, 0 warnings, exit 0** |
| 6. Lint gates | ruff `E9,F63,F7,F82` + bandit -ll + pip-audit (**non-blocking** `continue-on-error` di CI; tanpa ruff/pyright di CI) | ruff `E,F,I,UP,B` + format check + uv lock check + bandit -ll + pip-audit (**blocking**) | **100%** | `ruff check .` exit 0; `ruff format --check src tests bench` exit 0 (scoped sama dgn CI; scoring.md drift pre-existing di luar scope CI); `uv lock --check` exit 0; `bandit -ll -r src` exit 0 (0 medium+, 8 low-confidence high hanya di bawah -ll? tercatat: 0 medium/0 high pada level -ll report); `pip-audit` exit 0 (soul-knowledge skip "not on PyPI") |
| 7. CI enforcement | 5 workflow: ci.yml (skillgen-check, test **matrix py3.10–3.14**, pi-guard bun, security-scan non-blocking), publish, release-graph, pr-management, welcome | **ADA, nyata**: `.github/workflows/ci.yml` 132 baris, 6 job (lint=ruff+format+lock; types=pyright; test=pytest+cov **fail-under=93**; security=bandit+pip-audit blocking; bench-check; docker build) + `release.yml` 51 baris; trigger push+PR | **85%** | YAML dibaca penuh baris-per-baris (bukan sekadar ls): job nyata, step konkret, gate bernilai. Soul unggul: coverage gate 93, pyright job, security blocking, docker build. Kurang: 1 versi Python vs matrix 4, tak ada pi-guard/PR-management, **0 riwayat run CI** (workflow belum pernah dieksekusi runner — repo belum terbukti hijau di GitHub Actions) |
| 8. Packaging/release | pyproject + uv.lock + Dockerfile + **terpublish di PyPI** (`graphifyy`) + publish.yml OIDC + multi-platform installers + CHANGELOG 516K | pyproject + uv.lock + deploy/Dockerfile + release.yml (uv build, guard tag==version, PyPI trusted publishing OIDC, GH Release upload) — **belum pernah publish, 0 release** | **80%** | `uv build` → exit 0, `soul_knowledge-0.1.0-py3-none-any.whl` 196.5K + sdist 807.1K terbukti nyata; pip-audit konfirmasi "not on PyPI"; was 70% |
| 9. Struktur modul | 95 modul, monolit besar (extract.py 501K, cli.py 258K, build.py 136K) | 29 modul layered; terbesar service.py 70.6K, projection 56.5K, http_api 48.9K, runtime_guard 46.7K | **~parity+ (100)** | `wc -c src/soul_knowledge/*.py` — tak ada monolit baru; service.py tumbuh 56K→70.6K (masih 7× lebih kecil dari monolit Graphify) |
| 10. Dokumentasi | README 33.6K, ARCHITECTURE, BENCHMARKS, CONTRIBUTING, SECURITY, CHANGELOG 516K | docs/ **65 md** / 736K + README + hygiene H-1..H-9 tertutup (SUB-44: angka bench/test segar, install story konsisten, ledger ter-track) | **~parity+ (100)** | `find docs -name '*.md' \| wc -l` → 65 (was 56); was parity+ dan hanya membaik |

### Agregat (formula SUB-38, rata-rata berbobot sama)

(19 + 18 + 100 + 87 + 100 + 100 + 85 + 80 + 100 + 100) / 10 = **78.9% ≈ ~79%** (rentang jujur 78–80% tergantung penilaian dim 7/8 ±5)

## JAWABAN: apakah ≥90%? **TIDAK. ~79%.**

Kurang 111 poin dari 900. Dimensi yang menahan, berurutan:

| Dim | % | Poin hilang vs 100 | Penyebab | Bisa ditutup tanpa Goodhart? |
|---|---|---|---|---|
| 1. Src LOC/files | 19% | 81 | Breadth fitur Graphify 5.2× (llm.py, install.py, grammar extractors = permukaan yang **sengaja dieksklusi by-design**) | Tidak, tanpa menambah fitur yang memang dikecualikan. Operator sendiri men-de-scope ini ("LOC absolut TIDAK dikejar", board 02:40) |
| 2. Test LOC/fungsi | 18% | 82 | Konsekuensi langsung dim 1: basis kode 5.2× lebih kecil → volume test absolut lebih kecil walau density/rasio sudah parity | Hanya parsial; sudah 3× lipat sejak SUB-38 (18,159→25,647 LOC, 717→1,105 fungsi) |
| 4. Density | 87% | 13 | 65.9 vs 76.1 fungsi/kLOC | Ya — ~+135 fungsi test lagi menutupnya |
| 7. CI | 85% | 15 | Workflow nyata tapi belum pernah berjalan di runner; 1 Python vs matrix 4; tak ada PR automation | Sebagian: push ke GitHub + matrix Python menutup sebagian besar |
| 8. Packaging/release | 80% | 20 | Automasi release ada dan build terverifikasi, tapi 0 release nyata, tidak di PyPI, tak ada installer | Ya — satu release nyata (tag v0.1.0 → PyPI) menutup mayoritas |

**Catatan framing yang jujur (bukan perubahan formula):** jika dua dimensi skala-absolut (1 & 2) — yang operator eksplisit kecualikan dari target push — dikeluarkan, rata-rata 8 dimensi sisanya = **94.0%**. Artinya: pada semua dimensi yang operator kejar, ≥90% tercapai; pada formula penuh SUB-38, dimensi skala-absolut secara matematis membatasi skor maksimum yang bisa dicapai ke ~84% (19+18+800)/10 bahkan jika semua dimensi lain sempurna. **≥90% pada formula penuh mustahil tanpa mengejar breadth LOC** — ini fakta struktural formula, bukan kegagalan eksekusi push.

## Verifikasi klaim codebase-push (semua dicek ulang, bukan dipercaya)

- CI 6 job: **NYATA** — ci.yml dibaca penuh, 6 job bernama (lint/types/test/security/bench-check/docker), step konkret, trigger push+PR+workflow_dispatch.
- Release workflow: **NYATA** — release.yml dibaca penuh: guard tag==`uv version --short`, uv build, PyPI trusted publishing (id-token: write), GH Release upload.
- bandit + pip-audit: **NYATA** — dev deps ter-pin (bandit 1.9.4, pip-audit 2.10.1 di pyproject), keduanya exit 0 fresh, blocking di CI (vs Graphify yang continue-on-error).
- Coverage: **95.0%** fresh (6,897 stmt, 345 missed) — melebihi klaim 94.19% dan threshold CI 93. `pytest --cov` exit 0.
- 415 test property baru: **TERKONFIRMASI** — suite 732→1,132 passed (+400 bersih setelah wave-2 property + fix; klaim 415 mencakup item yang kemudian direvisi; angka fresh = 1,132 total, +54.6% dari 732).
- Hygiene docs: **TERKONFIRMASI** — docs/ 65 file, angka segar, ledger ter-track.
- Gate lengkap fresh @2f5e711: pytest 1132p exit 0 · ruff check exit 0 · ruff format (CI-scoped) exit 0 · pyright 0/0 exit 0 · uv lock --check exit 0 · bandit -ll exit 0 · pip-audit exit 0 · bench check exit 0 · uv build exit 0.

## Gap list codebase yang tersisa (pengganti G2–G5 lama)

| ID | Gap | Status |
|---|---|---|
| G2 (lama: no CI) | **CLOSED** — CI nyata 6 job + release.yml | residual G2a: belum ada run-history CI di GitHub; 1 versi Python |
| G3 (lama: test volume) | **DITUTUP SEBAGIAN** — rasio 1.16→1.53 (parity), density 45.9→65.9 (87%) | residual: volume absolut tetap ~18% Graphify (struktural, ikut dim 1) |
| G4 (lama: no bandit/pip-audit) | **CLOSED** — keduanya blocking di CI, exit 0 | — |
| G5 (lama: no release automation) | **DITUTUP SEBAGIAN** — release.yml nyata + uv build exit 0 | residual G5a: belum terpublish, 0 release nyata, tak ada installer |
| G1 (fitur, dari SUB-38) | tidak berubah — di luar scope re-measure codebase | masih tercatat |

TIDAK ada commit. Edit repo hanya: file report ini + 1 baris board milestone.
