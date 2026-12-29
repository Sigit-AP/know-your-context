# Parity FINAL pasca-ATM — SUB-71 (read-only, metode IDENTIK dengan SUB-38/49/56)

- Date: 2026-10-26 ~22:10 UTC
- Repo: `/root/know-your-soul` @ `a4c19d2` (branch `main`, tree bersih, `origin/main` = HEAD). Graphify reference `/root/src/graphify` @ `10130e7` (0.9.91) — SAMA dengan SUB-38/49/56.
- Formula: SAMA PERSIS — 10 dimensi, masing-masing % (soul/Graphify), agregat = rata-rata berbobot sama.
- Kalibrasi ulang: perintah identik pada Graphify mereproduksi angka SUB-38 persis (86,216 LOC / 95 file src; 131,349 LOC / 6,559 def test_, exit 0) → metode pengukuran terbukti sama.

## 0. LEVEL PENYIMPANAN/KNOWLEDGE — **≈98% (≥90%: YA)** — G1 tetap CLOSED + analitik ATM terukur

Verifikasi fresh @a4c19d2:

- **14 operasi produk terverifikasi** via grep definisi di `src/know_your_soul/service.py` (exit 0): `query` (L618), `get_node` (L788), `get_subtree` (L826), **`path` (L963), `explain` (L1015), `affected` (L1085), `god_nodes` (L1151)**, `log_event`, `record_outcome`, `evaluate`, `review`, `propose_improvement`, `apply_improvement`, `rollback` (+ `relearn_status/offer/preview/apply`). G1 verbs tetap terekspos dan teruji: **`pytest tests/test_retrieval_verbs_v2.py` → 18 passed, exit 0** (4.69s).
- **Analitik ATM baru**: 10 modul di `src/know_your_soul/analytics/` (bridges 8.2K, centrality 14.5K, communities 11.4K, components 9.6K, cycles 6.1K, generation_diff 16.6K, health 8.7K, query_trace 6.2K, review_signals 9.2K, timeline 21.3K) + 6 eksportir + viz/layout + report v2; **185 fungsi test** di `tests/test_analytics_*.py` (17+18+35+13+15+26+15+18+28). Terekspos sebagai **CLI ops** (`analytics` subcommand, cli.py:178 — penulis artifact, bukan knowledge verb — sesuai desain).
- Full suite fresh lokal: **2025 passed, exit 0** (249–251s); dengan coverage: **97.71%** (10,912 stmt, 250 missed), `--cov-fail-under=93` exit 0.
- Analitik ATM menambah permukaan artifact/ops, BUKAN verb knowledge baru → denominator parity knowledge tidak berubah; diskon kejujuran SUB-38 (denominator self-derived) tetap berlaku → **≈98%**, bukan 100%.

## 1. LEVEL CODEBASE/SCRIPT — tabel 10 dimensi (semua angka dari perintah fresh @a4c19d2)

| Dim | Graphify 0.9.91 | Know Your Soul @a4c19d2 | % | Bukti fresh (perintah → angka → exit) |
|---|---|---|---|---|
| 1. Src LOC / files | 86,216 / 95 py | **25,734 / 57 py** | **30%** (29.8) | `find src -name '*.py' \| wc -l` → 57; `-exec cat {} + \| wc -l` → 25,734 (exit 0). Was 17,904/29 (21%) |
| 2. Test LOC / fungsi | 131,349 / 6,559 | **37,985 / 1,854** def test_ (2,025 item) | **29%** (LOC 28.9, fn 28.3) | `find tests` → 90 file / 37,985 LOC; `grep -r 'def test_' tests \| wc -l` → 1,854; `pytest tests/ -q --no-cov` → **2025 passed, exit 0** (249.09s) |
| 3. Rasio test:kode (LOC) | 1.523 | **1.476** (37,985/25,734) | **97%** (96.9; was 100 @1.71) | aritmetika dari angka di atas — wave ATM menambah src lebih cepat dari test |
| 4. Test density (fungsi/kLOC) | 76.1 | **72.0** (1,854/25.734) | **95%** (94.7; was 100 @76.4) | aritmetika |
| 5. Type checking | pyright basic, py3.10 | pyright basic, py3.14 | **100%** | `uv run --frozen pyright` → **0 errors, 0 warnings, exit 0** |
| 6. Lint + security gates | ruff `E9,F63,F7,F82` + bandit/pip-audit non-blocking | ruff exit 0; ruff format exit 0 (177 files); `uv lock --check` exit 0; pip-audit exit 0 (0 vuln); **`bandit -ll -r src` exit 1 — 2× B314 Medium/High (xml.etree.fromstring) di `exporters/graphml_svg.py:294,450` TANPA `# nosec`** | **80%** (was 100) | `uv run --frozen bandit -ll -r src` (tanpa pipe) → exit **1**; regresi masuk di `65bb301` (wave b/c); CI security job red karenanya |
| 7. CI enforcement | 5 workflow (matrix **py3.10–3.14**, publish, release, pr-management, welcome) | 2 workflow, 7 job (lint/types/test×OS-matrix/security/bench-check/docker) + release.yml; **matrix OS ubuntu+macos landed (G7a)**; **RUN HISTORY via API: 9 runs — HEAD a4c19d2 RED (run 40408324480 failure), 275bb827 RED (40384796554), hijau terakhir 300d7a54 (40381315706)** | **70%** (was 90) | `curl api.github.com/.../actions/runs` → total_count 9; job logs (auth): test ubuntu+macos gagal — `test_bench_impact_uses_real_ledger` + `test_assets_are_byte_deterministic` bergantung `bench/results/ledger-20261026T185954Z.json` yang **gitignored** (`git check-ignore` exit 0 → ignored); security gagal = B314. Klaim konteks "run history hijau" TIDAK berlaku di HEAD |
| 8. Packaging/release | pyproject + uv.lock + Dockerfile + **PyPI `graphifyy` 200** + installer multi-platform + CHANGELOG 516K | pyproject + uv.lock + deploy/Dockerfile + **PyPI `know-your-soul` 0.1.0 LIVE (HTTP 200): wheel 212,139 B + sdist 878,135 B** + **GitHub Release v0.1.0 non-draft (2 assets, verified via API)** | **92%** (was 88) | `curl -s -o /dev/null -w %{http_code} pypi.org/pypi/know-your-soul/json` → **200**; `.../releases` → v0.1.0 draft=false. Kurang: installer multi-platform, changelog tipis |
| 9. Struktur modul | 95 modul, monolit (extract.py 501K, cli.py 258K) | 57 file py layered (analytics/, exporters/, viz/, report/, ops/, migrations/); terbesar service.py 85.4K (~6× lebih kecil dari monolit Graphify) | **~parity+ (100)** | `wc -c src/know_your_soul/*.py` — tak ada monolit baru |
| 10. Dokumentasi | README 33.6K, ARCHITECTURE, BENCHMARKS, CONTRIBUTING, SECURITY, CHANGELOG 516K | docs/ **83 md** + README + recovery docs | **~parity+ (100)** | `find docs -name '*.md' \| wc -l` → 83 (was 72) |

### Agregat (formula SUB-38, rata-rata berbobot sama)

(30 + 29 + 97 + 95 + 100 + 80 + 70 + 92 + 100 + 100) / 10 = **79.2% ≈ ~79%** (rentang jujur 78–81% tergantung penilaian dim 6/7 ±3)

Delta per dimensi vs SUB-56 (82.1%): d1 21→**30** (+9), d2 22→**29** (+7), d3 100→**97** (−3), d4 100→**95** (−5), d6 100→**80** (−20, bandit red), d7 90→**70** (−20, CI red @HEAD), d8 88→**92** (+4, PyPI live), d5/d9/d10 tetap 100.

## 2. JAWABAN: apakah ≥90%?

- **Level penyimpanan/knowledge: YA — ≈98%** (G1 closed tetap terbukti; 14 ops + 18 test verb fresh-pass; analitik ATM +185 test).
- **Level codebase/script: TIDAK — ~79.2%.** Kurang ~108 poin dari 900. **Turun dari 82.1%** meski skala naik — karena dua gate yang sebelumnya hijau sekarang MERAH di HEAD (bandit B314, CI test+security).

**Fakta struktural formula (tak berubah):** dengan dim 1 (30%) dan dim 2 (29%) — breadth LOC yang operator eksplisit de-scope — skor maksimum yang mungkin = (30+29+800)/10 = **85.9%**. ≥90% pada formula penuh mustahil tanpa mengejar breadth LOC. Rata-rata 8 dimensi non-skala = (97+95+100+80+70+92+100+100)/8 = **91.75%** — ≥90% HANYA jika 2 dimensi skala-absolut dikeluarkan DAN gate merah diperbaiki.

## 3. Verifikasi klaim konteks (semua dicek, bukan dipercaya)

| Klaim | Status | Bukti |
|---|---|---|
| src 17,904→25,734 LOC | **TERKONFIRMASI** | 25,734 / 57 file (exit 0) |
| test 1,368→1,854 fungsi; suite 2,025 passed | **TERKONFIRMASI** | grep 1,854; pytest 2025 passed exit 0 (lokal) |
| 9 modul analytics + 6 eksportir + viz + viewer + book + diff + timeline + retensi + license guard | **TERKONFIRMASI** | 10 file analytics/ (185 test fn), 8 file exporters/, viz/layout.py, ops/, test_license_guard/test_ops_retention ada |
| CI matrix OS ubuntu+macos | **TERKONFIRMASI** | ci.yml:63-64 `os: [ubuntu-latest, macos-latest]` |
| CI run history hijau | **DITOLAK di HEAD** | API: run 40408324480 @a4c19d2 = **failure** (test×2 OS + security); 275bb827 juga failure; hijau terakhir 300d7a54 |
| PyPI know-your-soul 0.1.0 published | **TERKONFIRMASI** | pypi.org JSON → 200, wheel+sdist (G8a dari SUB-56 TERTUTUP) |
| GitHub Release v0.1.0 | **TERKONFIRMASI** | API releases: draft=false, 2 assets |

## 4. Gap tersisa (final)

| ID | Gap | Kategori | Menahan dim |
|---|---|---|---|
| G1 | **CLOSED** — 4 verb retrieval terekspos + teruji (re-verified @a4c19d2) | Fitur | — |
| G8a-pypi | **CLOSED** — PyPI 0.1.0 live (HTTP 200) | Codebase | — |
| GF-1 | Dim 1/2 skala-absolut (30%/29%): breadth fitur Graphify ~3.3× = permukaan sengaja dieksklusi by-design | Struktural | 1, 2 (ceiling agregat 85.9%) |
| G6a | **BARU** — bandit B314 ×2 Medium/High di `exporters/graphml_svg.py:294,450` tanpa `# nosec` beralasan → gate security blocking MERAH lokal + CI | Codebase (regresi wave b/c `65bb301`) | 6 |
| G7b | **BARU** — CI red @HEAD: 2 test visual-assets bergantung ledger gitignored (`bench/results/ledger-20261026T185954Z.json`); matrix hanya OS (bukan versi Python seperti Graphify py3.10–3.14); tak ada pr-management/welcome | Codebase (regresi sejak `a7f331a`) | 7 |
| G8b | Installer multi-platform + changelog tipis vs Graphify | Codebase | 8 |
| G3/G4 | Ratio 1.476 & density 72.0 turun di bawah baseline Graphify (test tak tumbuh secepat src di wave ATM) | Codebase | 3, 4 |

**Prioritas perbaikan termurah → skor:** fix G6a (2 `# nosec` beralasan atau defusedxml) + G7b (commit ledger fixture atau mock; tambah matrix versi Python) ≈ +35 poin dim → agregat ~82.7%; +G3/G4 (test untuk modul ATM baru) → ~84%; sisanya struktural GF-1.

TIDAK ada commit. Edit repo hanya: file report ini + 1 baris board milestone.
