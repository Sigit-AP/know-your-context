# Audit FINAL — Hygiene, Dokumentasi, Konsistensi (SUB-37c)

- Tanggal: 2026-10-26 ~02:20 UTC
- Repo: `/root/superpower-knowledge-soul`, branch `feature/superpower-knowledge-soul`, HEAD `51565d3` (bersih)
- Sifat: read-only terhadap repo; satu-satunya tulisan = report ini + milestone board.
- Repro dari nol di `/tmp/sub37c-repro` (fresh clone HEAD).

## Verdict

**HYGIENE PASS DENGAN 5 TEMUAN DOKUMENTASI (2 Important, 3 Minor) + 4 Minor hygiene.**
Semua gate dasar hijau; tidak ada dead code berbahaya, tidak ada TODO/FIXME, tidak ada
file yatim, git hygiene bersih. Temuan terkonsentrasi di dokumen: angka basi pasca
fix-wave terakhir dan satu perintah README yang gagal persis-seperti-ditulis pada
clone baru.

## Gate dasar (fresh, HEAD `51565d3`)

| Gate | Perintah | Exit | Bukti |
|------|----------|------|-------|
| pytest | `.venv/bin/python -m pytest tests/ -q` | 0 | `732 passed, 1 warning in 184.56s` |
| ruff check | `ruff check .` | 0 | `All checks passed!` |
| ruff format | `ruff format --check .` | **1** | 1 offender: `docs/mathematics/scoring.md` (pre-existing sejak `724843c`, diverifikasi via `git log --follow`) |
| pyright | `pyright` | 0 | `0 errors, 0 warnings, 0 informations` |
| uv lock | `uv lock --check` | 0 | `Resolved 73 packages` |
| bench check | `python bench/run.py check` | 0 | `check: OK (cases schema, frozen corpus integrity, estimator parity)` |
| bench run | `python bench/run.py run` | 0 | 24/24 accepted, ledger `bench/results/ledger-20261026T020755Z.json` |

## 1. DOCS vs KODE — hasil verifikasi klaim

### Terverifikasi BENAR (claim → bukti fresh)

| Klaim | Lokasi | Bukti |
|-------|--------|-------|
| 24 frozen questions, 7 domain P1–P7 | README.md:90, bench/README.md:13 | `bench/cases.json` = 24 kasus, domain {P1..P7} |
| Korpus 28 file, 52,604 bytes = 13,151 est. tokens | bench/README.md:14, verification.md:98 | manifest.json: 28 entri, 52,604 bytes; 52604/4 = 13151 |
| 10 operasi `knowledge_*` + nama tool MCP persis | README.md:43-58, hermes.md:52-57 | mcp_server.py:95-104 — 10 nama cocok satu per satu |
| Resource `soul://projection/{manifest,stats,nodes}`, cap 64 KiB | hermes.md:117-122 | mcp_server.py:123,666-668; `DEFAULT_RESOURCE_MAX_BYTES = 65_536` (mcp_server.py:88) |
| Error codes INVALID_ARGUMENTS/BUDGET_*/NODE_NOT_FOUND/STALE_PROJECTION/UNKNOWN_TOOL | hermes.md:108-110 | semua ada di mcp_server.py |
| depth `[1,6]` get_subtree | README.md:51 | contracts.py:227 `Field(default=2, ge=1, le=6)` |
| access_only cap 160 est. tokens | README.md:63, access-policy.md:19 | contracts.py:85 `ACCESS_ONLY_TOKEN_CAP = 160` |
| Fixture access: 5 L1 + 2 ambiguous + 1 required | access-policy.md:28-31 | fixtures: 8 access_cases (acc-001..008) persis |
| q03 ceiling 0.0, `ceiling_unrestricted_2.0.0: 0.333333`, gap 1.0, anotasi vacuous; q07 note | verification.md:53-55,74-79 | ledger fresh 020755Z: cocok persis |
| quality mean 0.4451, ceiling mean 0.4042, 18/24 below-floor, gap_vs_raw mean 0.5549, max ceiling payload ≈360 (365) | verification.md:102-106, bench/README.md:61 | direproduksi persis dari ledger fresh |
| Total rubric terms 83 (klaim "34/83 ≈ 0.41") | verification.md:61 | cases.json: 83 terms (34 = angka historis gate 1.0.0, dicatat sebagai historis) |
| 14 commit-hash yang dikutip docs (e1835b8, 87d6fdf, beca29c, 4b4286c, eebe06e, 71f7547, f9a3237, 3a90f51, 4091aef, 5f27976, c410fa4, 2cd51ea, 560705c, ff06e3d) | verification.md, audit-release.md | semua ada (`git cat-file -t` OK) |
| Hermes install check: HEAD == `v0.22.5^{commit}` == `bf0203a7…`, clean, stash kosong | verification.md:187-196, audit-release.md:105 | diverifikasi live di `/root/.hermes/hermes-agent` — cocok |
| e2e `49 passed, 0 skipped` | verification.md:36,144-145 | fresh: `49 passed in 31.35s` |
| `hermes mcp add --command … --args …` / `--url` | hermes.md:36-49,96 | flag diverifikasi vs `hermes mcp add --help` live (v0.22.5) — semua flag ada; registrasi end-to-end tidak dieksekusi (akan menulis config operator) |
| Entry point `soul-knowledge` | README.md:67, heredoc | pyproject.toml:21 `[project.scripts]` |

### TEMUAN (bernomor)

**H-1 (Important — repro gagal persis-seperti-ditulis).** README.md:83-84 memerintahkan
`python bench/run.py check` / `python bench/run.py run` dengan `python` polos. Pada fresh
clone (`uv sync --frozen` tidak mengaktifkan venv), `python bench/run.py run` **gagal**:
`ModuleNotFoundError: No module named 'soul_knowledge'` (bench/run.py:562-567 mengimpor
paket di dalam `run`). Lebih halus: `python bench/run.py check` **exit 0 tetapi diam-diam
melewati leg parity terhadap `soul_knowledge.contracts`** (bench/run.py:806-809,
`except Exception … "best-effort pre-integration"`) — fresh user mendapat check hijau yang
lebih lemah dari yang didokumentasikan. `uv run python bench/run.py run` berhasil (exit 0,
24/24 — diverifikasi di `/tmp/sub37c-repro`). Bukti: log repro `/tmp/sub37c-bench.log`.

**H-2 (Important — klaim basi).** README.md:84: "`python bench/run.py run` … (exit 3 while
integration is pending)" — integrasi selesai sejak Task 10; bench exit 0 24/24. Basi serupa:
bench/README.md:104-113 (exit-code 3 + "The gate opens automatically when Tasks 7-8 land" —
Tasks 7-8 sudah landed; ketiga modul adapter ada, gate tak lagi tercapai).

**H-3 (Important — angka bench basi pasca-W3-2).** docs/verification.md:96-107 menampilkan
metrik ledger `20261025T202627Z` sebagai tabel "Source of truth": token saving **94.26%**
(min 92.45%), system tokens **412–993**, p50 **6.43 ms**, p95 **7.43 ms**. Setelah W3-2
(injective ids, `c1165b5`) angka itu tidak lagi direproduksi kode HEAD: run fresh
(ledger `20261026T020755Z`) memberi saving **94.18%** (min 92.64%), tokens **420–968**
(latency bervariasi per host: p50 median 7.96 ms). Mean quality/ceiling (0.4451/0.4042)
tidak berubah. Dokumen tidak pernah di-refresh setelah SUB-33/SUB-36; header verification.md
masih "Status: INTEGRATED (Task 10, SUB-10 …)" dengan base `e1835b8`, dan update notes
berhenti di SUB-34.

**H-4 (Important — jumlah test basi).** verification.md:33-36 (`632 passed, 1 skipped` /
`690 passed`) dan audit-release.md:71-75 (idem) vs HEAD **732 passed, 0 skipped** (fresh
audit ini). verification.md:39 "139 files already formatted" vs aktual **154** (155 total,
1 offender). Baris-baris ini berlabel tanggal, tetapi §1 mengklaim "fresh command output
from the final gate run" — bukan lagi final.

**H-5 (Important — kontradiksi internal).** audit-release.md:90 menyatakan coverage
"**(39/40 = 97.5%)**" — kontradiksi dengan verification.md:127-128 (**40/40 = 100%**) dan
dengan audit-release.md:40 sendiri (T10-2: "coverage now counted 40/40"). Matrix aktual:
semua 40 baris `yes` (38 exact `| yes |` + baris 37/38 `yes (verified fresh …)`, 0 `| no |`).

**H-6 (Minor — bukti tak tereproduksi dari repo).** Ledger yang dikutip docs
(`ledger-20261025T190544Z/192059Z/200345Z/202627Z/233953Z/235210Z`) berada di
`bench/results/` yang **di-gitignore**; fresh clone tidak memilikinya. Sebaliknya **8
ledger awal berstatus `skipped`** (110519Z–112325Z, era gate 1.0.0) justru ter-track di
bawah path yang di-ignore — artefak basi ter-commit.

**H-7 (Minor — dead code).** `StructuredLogger.to_stream`
(src/soul_knowledge/observability.py:213-218): classmethod publik tanpa satu pun call site
di `src/` maupun `tests/` (test mengonstruksi `StructuredLogger()` langsung,
tests/test_operations.py:141,156). Tidak ada TODO/FIXME/XXX/HACK di seluruh `.py`.
`tests/_crash_child.py` **dipakai** (tests/test_power_loss_recovery.py:46) — bukan yatim.
`tests/test_dbg_tmp.py` (sisa debug yang dilaporkan SUB-29/30) sudah tidak ada.
`FragmentCache` unwired disengaja + guard test (terdokumentasi
docs/recovery/wave3-W3-10-fragment-cache-prune.md) — bukan temuan.

**H-8 (Minor — format gate merah).** `ruff format --check .` exit 1, satu-satunya offender
`docs/mathematics/scoring.md` (alignment komentar di code block) — drift committed sejak
`724843c`, pre-existing semua fix wave (diverifikasi `git log --follow`).

**H-9 (Minor — prosa basi tambahan).**
- docs/operations.md:3-6,106 + deploy/Dockerfile:29-30: forward-reference era task
  ("Task 9 core", "wiring lands in Task 7", "delivered by Task 7 (cli.py)") — semua landed.
- docs/operations.md:103-104 "locked dependency install at build time" **kontradiksi** dengan
  deploy/Dockerfile:7-9 (`pip install .` membaca pyproject ranges, **bukan** uv.lock —
  diakui komentar Dockerfile sendiri).
- docs/research/graphify-feature-matrix.md:9,21: header masih berbingkai "Verified adopted
  coverage at Task 1 | 0/40 = 0%" tanpa baris status kini 40/40 (berlabel "at Task 1",
  jadi historis-by-design, tapi tak ada status terkini).
- Docker build **tidak dapat diuji** di host ini (docker daemon tidak ada); review statis
  Dockerfile konsisten dengan pyproject hatchling (`packages = ["src/soul_knowledge"]`).

## 2. Git hygiene

- `git status --porcelain -uall` = 0 baris (bersih total).
- `.gitignore` benar: `.venv/`, caches, `.superpowers/`, `bench/results/`, WAL/SHM.
  `.hypothesis/` self-ignoring via `.hypothesis/.gitignore` (`*`) — tidak bocor ke status.
- `stash@{0}: wip-mixed-agent2-residuals` masih ada dan **terdokumentasi**:
  `.superpowers/collab/TELEGRAM-HANDOFF.md:19` (dengan peringatan JANGAN apply utuh).
- Ukuran: `.git` 5.3 MiB (603 objek, loose); file ter-track terbesar `uv.lock` (193 KB),
  `tests/fixtures/scoring_cases.json` (183 KB) — tidak ada file besar tak sengaja.
- 8 ledger `skipped` ter-track di bawah path ignored (lihat H-6).

## 3. Reproduksi dari nol (fresh clone `/tmp/sub37c-repro` @51565d3)

| Langkah | Hasil |
|---------|-------|
| `git clone` + checkout branch | OK |
| `uv sync --frozen` | OK (73 paket, Python 3.14.9) |
| `uv run pytest -q` | OK — `732 passed, 1 warning in 111.49s` |
| `uv run pyright` / `uv run ruff check` | OK / OK |
| `python bench/run.py check` (persis README) | exit 0 **tapi parity-leg diskip diam-diam** (H-1) |
| `python bench/run.py run` (persis README) | **GAGAL ModuleNotFoundError** (H-1) |
| `uv run python bench/run.py run` | OK — exit 0, 24/24 accepted |
| Docker build | Tidak dapat diuji (no docker daemon); review statis saja (H-9) |
| MCP registration (hermes.md) | Flag `hermes mcp add/test/list` diverifikasi vs CLI live v0.22.5; registrasi aktual tidak dieksekusi (menulis config operator) |

## 4. Inventarisasi brand (untuk keputusan rename; TIDAK ada yang diubah)

Pola dicari di **semua file ter-track** (`git ls-files`): `superpower[ -]knowledge[ -]soul`
(case-insens.), `Super Power Knowledge SOUL`, `soul_knowledge`, `soul-knowledge`,
`soul://`/`knowledge.soul`, token `SOUL`, `Know Your Soul` (calon brand baru).

| Varian | Klasifikasi | Kemunculan | File |
|--------|-------------|-----------|------|
| `Know Your Soul` | calon brand baru | **0** | — (tidak ada rename prematur) |
| `Super Power Knowledge SOUL` | prose brand (judul) | 9 | README.md:1 · docs/audit-release.md:1 · docs/verification.md:1 · docs/research/depth-rubric.md:3 · docs/research/graphify-feature-matrix.md:3 · docs/research/soul-access-relearn-deep.md:5 · docs/superpowers/plans/2026-10-24-superpower-knowledge-soul.md:1 · docs/superpowers/specs/2026-10-24-superpower-knowledge-soul-design.md:1 · src/soul_knowledge/__init__.py:1 (docstring) |
| `superpower-knowledge-soul` (slug) | nama proyek/path dalam prose+docstring header | 108 / 74 file | README.md:8,9 · docs/adr/0001:6,15 · docs/adr/0002 (via path? tidak — lihat rincian) · docs/audit-release.md:21,22,54,101 · docs/contracts/{access-policy,recommendation-contract,relearn-contract}.md:5 · docs/integration/hermes.md:28,29,38,40,41,69,70,72,86,87,88 (path absolut `/root/superpower-knowledge-soul/...`) · docs/mathematics/{evidence-schema,scoring-contract,token-budget-contract}.md:5 · docs/recovery/* (14 file, kebanyakan baris 3-5) · docs/research/* (matrix:4,5; lifecycle:3; mcp-security ×7; retrieval ×6; hermes-mcp-contract:3,70,71; soul-access:7,8) · docs/superpowers/{plans:11,15; specs:34} · docs/verification.md:174 · **semua 28 file `src/soul_knowledge/*.py` + 2 migrations .sql** (header docstring baris 3, runtime_guard.py:3,4) · 3 fixtures JSON baris 4-5 · 17 file tests baris 3-5 (+test_sub35:56) |
| `soul-knowledge` | identifier mesin (nama paket PyPI, console script, nama server MCP) | 45 / 18 file | pyproject.toml:6 (`name = "soul-knowledge"`), uv.lock:754 · pyproject.toml:21 + src/soul_knowledge/cli.py:1,51,52,53,58 (console script) · mcp_server.py:89,93,778,821,852,870+ (nama server) · docs/integration/hermes.md:37,47,52,68,96 (nama server MCP di config Hermes) · deploy/Dockerfile:2,29,30,31 (ENTRYPOINT) · docs/operations.md:1,105 · bench/README.md (tidak — bench memakai `soul_knowledge`) · README.md:67 · docs/{recovery/wave2-F6 ×4, research/hermes-mcp-contract:69,78, superpowers plan:231, spec:52} · src/{fragment_generator.py:60, observability.py:206,214 (component default), projection.py:844} · tests/{test_cli.py:1, test_dependency_policy.py:38, test_no_ai_runtime.py ×5} |
| `soul_knowledge` | identifier mesin (modul Python) | 492 / 93 file | paket `src/soul_knowledge/` (seluruh impor internal), `pythonpath = ["src"]`, semua tests, bench/run.py ×11, bench/README.md:109,110,119, 8 ledger ter-track baris 136, pyproject.toml:21,32, docs (ADR, operations, research, plan ×29) — murni identifier mesin |
| `soul://` (+ `knowledge.soul` event types) | identifier mesin (URI scheme resource MCP + prefix event audit) | 320 / 31 file | mcp_server.py:123,666-668,706,716 (3 resource URI) · importer.py:288,289,300,301,458 (provenance URI) · projection.py:729 · bench/run.py:316,358,578,639 · docs/integration/hermes.md:120-122 · tests/fixtures/scoring_cases.json ×182 · tests (20 file) — event `knowledge.*` dan URI `soul://` |
| `SOUL` (token caps) | prose/brand korpus ("SOUL corpus", "SOUL.md") + nama env `SOUL_STORE` | 286 / 66 file | seluruh `bench/corpus/*.md` (konten korpus itu sendiri) · README.md:4,61,89,92 · docs (research, contracts, verification) · src (contracts.py:266, projection.py:856,921,923, source_registry.py:56,57,184) · deploy/Dockerfile:28 (`ENV SOUL_STORE`) · tests — campuran prose-korpus dan identifier |

**Ringkasan untuk keputusan rename:** permukaan brand-prose murni kecil dan terlokalisasi
(9 judul + slug path di docstring header/docs). Yang **mahal** di-rename: nama paket
`soul-knowledge`/`soul_knowledge` (pyproject, uv.lock, seluruh impor, console script,
ENTRYPOINT Docker), nama server MCP `soul-knowledge` (terdaftar di config Hermes user),
URI scheme `soul://` (ter-pin di fixtures + ledger), event prefix `knowledge.*`, env
`SOUL_STORE`, dan path absolut `/root/superpower-knowledge-soul/...` di
docs/integration/hermes.md (akan berubah jika repo pindah path).
