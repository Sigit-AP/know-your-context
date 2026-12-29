# Parity FINAL — SUB-56 (read-only, metode IDENTIK dengan SUB-38/SUB-49)

- Date: 2026-10-26 ~17:05 UTC
- Repo: `/root/know-your-soul` @ `e5bc724` (branch `main`, tree bersih). Rename brand Know Your Soul (package `know_your_soul`) sudah masuk; Graphify reference `/root/src/graphify` @ `10130e7` (0.9.91) — SAMA dengan SUB-38/49.
- Formula: SAMA PERSIS — 10 dimensi, masing-masing % (soul/Graphify), agregat = rata-rata berbobot sama.
- Kalibrasi ulang: perintah identik pada Graphify mereproduksi angka SUB-38 persis (86,216/95 src; 131,349/6,559 tests, exit 0) → metode pengukuran terbukti sama.

## 0. LEVEL PENYIMPANAN/KNOWLEDGE — **≈98% (≥90%: YA)** — G1 CLOSED

SUB-38 menetapkan ≈95% dengan SATU gap substansial: G1 (verb `path`/`explain`/`affected`/`god-nodes` tidak terekspos; row 37 overclaim). Verifikasi fresh sekarang:

- **14 operasi produk terverifikasi** via grep definisi di `src/know_your_soul/service.py` (exit 0): `query, get_node, get_subtree, log_event, record_outcome, evaluate, review, propose_improvement, apply_improvement, rollback` + **`path` (L963), `explain` (L1015), `affected` (L1085), `god_nodes` (L1151)**. Terekspos di 3 permukaan: HTTP dispatch (`_call_path/_call_explain/_call_affected/_call_god_nodes` di http_api.py), CLI, MCP.
- **18 test kontrak verb baru** (`tests/test_retrieval_verbs_v2.py`): shortest-path deterministik + tie-break, self/cycle-safety, explain relational (bukan subtree), affected reverse-BFS depth-bound, god-nodes degree ranking, budget honored tanpa truncation tidak jujur, audit tepat-1× per invokasi, eksposur HTTP/CLI/MCP — **fresh run: 18 passed, exit 0** (5.4s).
- Full suite fresh: **1523 passed, 1 warning, exit 0** (249.9s).
- Sisa diskon kejujuran SUB-38 (denominator self-derived) tetap berlaku → **≈98%**, bukan 100%.

## 1. LEVEL CODEBASE/SCRIPT — tabel 10 dimensi (semua angka dari perintah fresh @e5bc724)

| Dim | Graphify 0.9.91 | Know Your Soul @e5bc724 | % | Bukti fresh (perintah → angka → exit) |
|---|---|---|---|---|
| 1. Src LOC / files | 86,216 / 95 py | **17,904 / 29 py** | **21%** | `find src -name '*.py' \| wc -l` → 29; `cat \| wc -l` → 17,904 (exit 0) |
| 2. Test LOC / fungsi | 131,349 / 6,559 | **30,622 / 1,368** def test_ (1,523 item) | **21–23%** (pakai 22) | `find tests` → 64 file / 30,622 LOC; `grep def test_` → 1,368; `pytest tests/ -q` → **1523 passed, exit 0** (249.9s) |
| 3. Rasio test:kode (LOC) | 1.52 | **1.71** (30,622/17,904) | **100%** (112.5%, cap parity) | aritmetika dari angka di atas; was 1.53 @SUB-49 |
| 4. Test density (fungsi/kLOC) | 76.1 | **76.4** | **100%** (100.4%, parity terlampaui) | 1,368/17.904 = 76.41 |
| 5. Type checking | pyright basic, py3.10 | pyright basic, py3.14 | **100%** | `uv run --frozen pyright` → **0 errors, 0 warnings, exit 0** |
| 6. Lint gates | ruff `E9,F63,F7,F82` + bandit/pip-audit **non-blocking** di CI | ruff `E,F,I,UP,B` + format + uv lock + bandit -ll + pip-audit **blocking** | **100%** | ruff check exit 0; ruff format (src tests bench) exit 0; `uv lock --check` exit 0; `bandit -ll -r src` exit 0 (0 medium+; 8 high low-confidence di bawah threshold — sama dgn temuan SUB-49); `pip-audit` exit 0 (0 vuln; know-your-soul skip "not on PyPI") |
| 7. CI enforcement | 5 workflow (ci matrix **py3.10–3.14**, publish, release, pr-management, welcome) | 2 workflow, 6 job CI (lint/types/test cov-fail-under=93/security blocking/bench-check/docker) + release.yml; **RUN HISTORY NYATA: 4 runs via GitHub API — CI success @e5bc724 (main + tag v0.1.0), 1 failure awal @03e3909 (diperbaiki)** | **90%** | `curl api.github.com/repos/Sigit-AP/know-your-soul/actions/runs` → total_count 4; run 40360886222 CI main success; 40362133850 CI v0.1.0 success. Kurang: 1 versi Python vs matrix 4, tak ada pr-management/pi-guard, Release workflow run 40362133874 **failure** (step PyPI publish) |
| 8. Packaging/release | pyproject + uv.lock + Dockerfile + **PyPI `graphifyy` (HTTP 200)** + installers multi-platform + CHANGELOG 516K | pyproject + uv.lock + deploy/Dockerfile + **GitHub Release v0.1.0 NYATA (draft=false): wheel `know_your_soul-0.1.0-py3-none-any.whl` 212,139 B + sdist 872,264 B, terverifikasi via API releases**; `uv build` lokal exit 0 (wheel 212,139 B + sdist 878,135 B) | **88%** | `curl .../releases` → v0.1.0 + 2 assets; **tapi: PyPI publish GAGAL** (step "Publish to PyPI (trusted publishing)" failure; `pypi.org/pypi/know-your-soul/json` → **404**), tak ada installer, tak ada changelog panjang |
| 9. Struktur modul | 95 modul, monolit (extract.py 501K, cli.py 258K) | 29 modul layered; terbesar service.py 85.4K (masih ~6× lebih kecil dari monolit Graphify) | **~parity+ (100)** | `wc -c src/know_your_soul/*.py` — tak ada monolit baru |
| 10. Dokumentasi | README 33.6K, ARCHITECTURE, BENCHMARKS, CONTRIBUTING, SECURITY, CHANGELOG 516K | docs/ **72 md** + README + recovery/rename-know-your-soul.md | **~parity+ (100)** | `find docs -name '*.md' \| wc -l` → 72 (was 65) |

### Agregat (formula SUB-38, rata-rata berbobot sama)

(21 + 22 + 100 + 100 + 100 + 100 + 90 + 88 + 100 + 100) / 10 = **82.1% ≈ ~82%** (rentang jujur 81–83% tergantung penilaian dim 7/8 ±2)

## 2. JAWABAN: apakah ≥90%?

- **Level penyimpanan/knowledge: YA — ≈98%** (G1 closed, 14 ops + 18 test verb fresh-pass).
- **Level codebase/script: TIDAK — ~82%.** Kurang ~79 poin dari 900.

**Fakta struktural formula (bukan kegagalan eksekusi):** dengan dim 1 (21%) dan dim 2 (22%) — breadth LOC yang operator eksplisit de-scope — skor maksimum yang mungkin = (21+22+800)/10 = **84.3%**. ≥90% pada formula penuh mustahil tanpa mengejar breadth LOC. Rata-rata 8 dimensi non-skala = (100+100+100+100+90+88+100+100)/8 = **97.3%**.

## 3. Verifikasi klaim baru sejak 79% (semua dicek, bukan dipercaya)

| Klaim | Status | Bukti |
|---|---|---|
| G1 verbs terimplementasi (14 ops) | **TERKONFIRMASI** | 14 def di service.py; 3 permukaan (HTTP/CLI/MCP); 18/18 test exit 0 |
| Test wave 3 | **TERKONFIRMASI (lebih)** | 1,132 → **1,523 passed** (+391 item; klaim +213 terlampaui) |
| Coverage 99.47% | **TERKONFIRMASI (koreksi kecil)** | fresh: **99.43%** (7,362 stmt, 42 missed), `--cov-fail-under=93` exit 0 |
| Density 76.3 / ratio 1.69 | **TERKONFIRMASI (sedikit lebih baik)** | 76.4 / 1.71 |
| Watcher wired | **TERKONFIRMASI** | `SourceWatcher` diimpor+diinstansiasi di http_api.py:100/1114 + update_pipeline.py (SourceWatchLoop); test_serve_watcher.py ada |
| CI run history hijau nyata | **TERKONFIRMASI** | API: 4 runs; CI success @e5bc724 (main + tag); 1 failure awal diperbaiki |
| Release v0.1.0 + artifacts | **TERKONFIRMASI** | API releases: v0.1.0 non-draft, wheel 212,139 B + sdist 872,264 B |
| (Tidak diklaim, ditemukan) PyPI publish | **GAGAL** | Release run 40362133874 failure di step trusted publishing; PyPI 404 |

## 4. Gap tersisa (final)

| ID | Gap | Kategori | Menahan dim |
|---|---|---|---|
| G1 | **CLOSED** — 4 verb retrieval terekspos + teruji | Fitur | — |
| GF-1 | Dim 1/2 skala-absolut (21%/22%): breadth fitur Graphify 4.8× = permukaan sengaja dieksklusi by-design | Struktural | 1, 2 (ceiling agregat 84.3%) |
| G7a | CI: 1 versi Python vs matrix 4; tak ada pr-management/pi-guard | Codebase | 7 |
| G8a | **PyPI trusted publishing gagal** di release run (paket 404 di PyPI); tak ada installer multi-platform; changelog tipis | Codebase | 8 |

TIDAK ada commit. Edit repo hanya: file report ini + 1 baris board milestone.
