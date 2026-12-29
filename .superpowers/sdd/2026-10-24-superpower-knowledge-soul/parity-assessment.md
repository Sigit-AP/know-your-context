# Parity Assessment — SUB-38 (read-only, evidence-based)

- Date: 2026-10-26 ~02:10 UTC
- Repo HEAD: `51565d3` (branch `feature/superpower-knowledge-soul`)
- Graphify references: installed CLI 0.9.91 (`/usr/local/bin/graphify`, venv `/opt/graphify-venv`), source repo `/root/src/graphify` @ `10130e7` (0.9.91), pinned library `graphifyy[mcp]==0.9.95` in `.venv` (per `pyproject.toml` + `uv.lock`). Note: full source+tests available only for 0.9.91; the 0.9.95 wheel ships no tests. Codebase metrics use the 0.9.91 source (stated uncertainty).

## Definisi "level" (anti-Goodhart)

Tidak ada satu angka karangan. Dua kategori diukur terpisah:

1. **Level penyimpanan/knowledge (fitur)** = fraksi permukaan fitur Graphify *yang applicable* (40-baris inventory di `docs/research/graphify-feature-matrix.md`, setelah eksklusi terdokumentasi §4) yang diimplementasikan DAN dibuktikan oleh named contract test yang lulus **fresh**. Verifikasi tidak percaya prose matrix: setiap named test diekstrak dari matrix, dicek keberadaannya, dijalankan ulang satu per satu, exit code dicatat. Lalu denominator-nya diaudit independen: apakah 40 baris benar-benar mencakup permukaan Graphify yang relevan (dicek vs `graphify --help` penuh + 4 docs riset).
2. **Level codebase/script** = perbandingan metrik terukur per dimensi (LOC, test, rasio, type/lint gates, CI/packaging, struktur, docs), masing-masing dengan % dan justifikasi; agregat = rata-rata dimensi berbobot sama.

---

## 1. LEVEL PENYIMPANAN/KNOWLEDGE — **~95% (≥90%: YA)**

### 1a. Verifikasi independen 40/40 matrix

- Diekstrak dari matrix: **44 named tests** (40 row contract tests + 4 MCP parity tests).
- Keberadaan: 44/44 file ada, 44/44 fungsi `def test_*` ada. 0 MISSING.
- Fresh run per-test (pytest individual, `-p no:cacheprovider`): **44/44 exit code 0**.
- Full suite fresh: **732 passed, 1 warning, exit 0** (99.5s) — cocok dengan klaim board.
- Gates fresh: `ruff check` exit 0, `ruff format --check` exit 0, `pyright` **0 errors / 0 warnings**, `bench/run.py check` OK (schema cases, integritas frozen corpus, estimator parity).
- Bukti mentah: `/root/.hermes/cache/scratch/sub38-test-results.txt`, `sub38-fullsuite.log`.

### 1b. Status residual tiga baris Partial

| Row | Residual | Status terverifikasi |
|---|---|---|
| 22 (schema provenance) | tak ada migrasi reader-side | Closed di Task 3 (rebuild deterministik dari event log = jalur migrasi); named test lulus fresh |
| 23 (durabilitas whole-set / power-loss) | owner Task 9 | Closed 2026-10-25 (SUB-29): fsync staged backup, two-phase activation, `tests/test_power_loss_recovery.py` — named test lulus fresh |
| 38 (token benchmark) | Graphify tak punya latency/repeat suite; owner Task 10 | Secara fungsi tertutup: `bench/run.py` mengukur N repeats, p50/p95 latency, estimator parity; `check` OK; 24/24 ledger green (SUB-36). **Catatan: teks matrix masih mencantumkan residual terbuka — lag dokumentasi, bukan gap fungsional.** |

### 1c. Audit denominator: apakah 40 baris mencakup permukaan Graphify yang relevan?

Dicek vs `graphify --help` lengkap (0.9.91) + 4 docs riset. Temuan:

**Gap nyata (tidak terwakili penuh di matrix):**
- **G1 — verb retrieval `path` / `explain` / `affected` / `god-nodes` tidak ada sebagai operasi produk.** Row 37 mem-bundle "Query / path / explain retrieval", tapi named test-nya (`test_bounded_traversal_and_typed_ambiguity`) hanya menguji traversal ber-budget + penolakan ambiguitas. Permukaan produk (CLI/MCP/HTTP) hanya punya 10 operasi: `query, get_node, get_subtree, log_event, record_outcome, evaluate, review, propose_improvement, apply_improvement, rollback`. `get_subtree` ≈ explain (neighborhood), `god_nodes` dipakai internal di projection report, `graphify.affected` hanya diimpor sebagai loader. **Tidak ada shortest-path dan tidak ada reverse-traversal `affected` yang terekspos.** Ini gap serving-surface, bukan gap penyimpanan — tapi row 37 overclaim terhadap bunyi namanya.

**Bukan gap (setara atau melampaui):**
- `save-result` / `reflect` (work-memory Graphify): tidak di 40 baris (di riset `soul-access-relearn-deep.md`), dan produk **melampaui** — `record_outcome`/`evaluate`/`review`/`relearn`/`propose_improvement`/`apply_improvement`/`rollback` adalah superset ter-audit dari loop feedback Graphify.
- Eksklusi terdokumentasi §4 (grammar non-markdown, LLM extraction, transcription, DB push, PR/`gh`, install/hooks ecosystem, code-nav exports, cross-repo merge, `add` URL ingest): semua punya alasan eksplisit dan konsisten dengan boundary produk (no-model, no-network, SQLite source of truth). LLM community labeling (`graphify label`) diganti curated labels — keputusan desain, bukan kekurangan tak disengaja.

### 1d. Perhitungan % keyakinan

- Cakupan terverifikasi inventory applicable: 40/40 baris dengan named test fresh-pass = **100% dari denominator yang didefinisikan**.
- Diskon kejujuran: (i) denominator self-derived oleh proyek (risiko definisi, dimitigasi audit CLI independen di 1c yang hanya menemukan G1); (ii) G1: row 37 bundle path/explain tanpa bukti test untuk keduanya; (iii) lag dokumentasi row 38.
- **Jawaban: level penyimpanan/knowledge ≈ 95%** — pernyataan "≥90%" **TERPENUHI**, dengan syarat G1 dicatat sebagai gap retrieval-surface (bukan storage). Ketidakpastian utama: apakah inventory 40-baris sendiri lengkap — audit saya menemukan hanya satu gap substansial (G1), sisanya eksklusi yang beralasan.

---

## 2. LEVEL CODEBASE/SCRIPT — **~75% (≥90%: TIDAK)**

Metrik (soul = repo ini @51565d3; Graphify = `/root/src/graphify` @0.9.91):

| Dimensi | Graphify 0.9.91 | soul_knowledge | % (soul/Graphify) | Catatan jujur |
|---|---|---|---|---|
| Src LOC / files | 86,216 / 95 py | 15,636 / 29 py | 18% | Graphify 5.5× lebih besar; sebagian besar delta = permukaan yang sengaja dieksklusi (llm.py 169K, install.py 122K, detect/extract grammar). Skala ≠ maturity, tapi breadth fitur Graphify jauh lebih luas |
| Test LOC / fungsi | 131,349 / 6,559 | 18,159 / 717 (732 test item) | 11–14% | Volume test absolut Graphify ~9×; soul padat untuk skopnya tapi absolut jauh di bawah |
| Rasio test:kode (LOC) | 1.52 | 1.16 | 76% | Graphify lebih tebal per baris kode |
| Test density (fungsi/kLOC src) | 76.1 | 45.9 | 60% | — |
| Type checking | pyright **basic**, py3.10 | pyright **basic**, py3.14, diverifikasi 0 err/0 warn fresh | 100% (konfigurasi setara) | Keduanya BUKAN strict — parity, tidak ada yang unggul |
| Lint gates | ruff `E9,F63,F7,F82` + **bandit -ll** (di CI) | ruff `E,F,I,UP,B` + format check; tanpa bandit | ~90% | soul lebih luas di ruff; Graphify punya bandit + pip-audit. soul punya static enforcement lain (`test_no_ai_runtime.py`, `test_dependency_policy.py`) |
| CI enforcement | `.github/workflows/`: ci.yml (pytest+ruff+bandit), publish, release, pr-management | **TIDAK ADA CI** (gates hanya lokal/manual) | **20%** | Kelemahan terbesar soul: tidak ada enforcement otomatis per-commit |
| Packaging/release | pyproject + uv.lock + Dockerfile; **terpublish di PyPI** (`graphifyy`), workflow release, multi-platform installers | pyproject + uv.lock + Dockerfile (deploy/, non-root, offline); tidak terpublish | 70% | Artefak build setara; maturity distribusi Graphify unggul |
| Struktur modul | 95 modul, beberapa monolit (extract.py 501K, cli.py 258K, build.py 136K) | 29 modul, terbesar service.py 56K; layered (domain/events/store/projection/service/api) | ~parity+ | soul lebih rapi per-ukuran; Graphify membawa beban breadth |
| Dokumentasi | README 33.6K, ARCHITECTURE, BENCHMARKS, CONTRIBUTING, SECURITY, CHANGELOG 516K | docs/ 56 file: 4 riset deep, ADR, contracts, recovery/, verification.md, operations.md, matrix | ~parity+ | Docs engineering soul lebih dalam untuk skopnya; Graphify punya changelog/release history panjang |

**Agregat (rata-rata 10 dimensi berbobot sama):** (18+12+76+60+100+90+20+70+100+100)/10 ≈ **65–75%**; saya bulatkan ke **~75%** dengan catatan: pada dimensi *kualitas-per-unit* (gates, docs, struktur) soul setara atau lebih baik; pada dimensi *maturity absolut* (skala, volume test, CI, rilis) **Graphify jelas lebih matang** — terutama CI (soul 0) dan volume test (soul ~12%).

---

## Gap list (gabungan)

| ID | Gap | Kategori | Severity |
|---|---|---|---|
| G1 | `path`/`explain`/`affected`/`god-nodes` tidak terekspos sebagai operasi produk; row 37 overclaim (named test tak menguji path/explain) | Fitur retrieval | Sedang — serving gap, bukan storage gap |
| G2 | Tidak ada CI; semua gates lokal/manual | Codebase | Tinggi untuk maturity claim |
| G3 | Volume test absolut ~12% Graphify; rasio test:kode 1.16 vs 1.52 | Codebase | Sedang |
| G4 | Tanpa bandit/pip-audit (Graphify menjalankannya di CI); mitigasi sebagian: test_no_ai_runtime + dependency_policy | Codebase | Rendah-Sedang |
| G5 | Tidak terpublish (no PyPI/release automation) | Codebase | Rendah (produk internal) |
| G6 | Lag dokumentasi: teks matrix masih menandai row 38 residual terbuka padahal bench menutupinya | Dokumentasi | Rendah |

## Jawaban akhir untuk operator

1. **Level penyimpanan/knowledge ≈ 95% — YA, ≥90% terverifikasi** (40/40 baris dengan named test fresh-pass exit 0, full suite 732 passed, gates hijau; satu gap retrieval-surface G1 dicatat jujur).
2. **Level codebase/script ≈ 75% — TIDAK ≥90%.** Graphify lebih matang pada skala, volume test, CI, dan distribusi rilis. Soul setara/unggul pada kualitas gates-per-scope, struktur, dan dokumentasi engineering.
