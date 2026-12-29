# SUB-48 — Re-review FINAL: verifikasi penutupan total (read-only, audit 100%)

- **Tanggal**: 2026-10-26 ~07:45–08:50 UTC — **Reviewer**: SUB-48 (final, read-only)
- **Target**: `feature/superpower-knowledge-soul` @ `2f5e711`, fresh worktree `/tmp/sub48-head`, fresh `uv sync --frozen`. Pre-fix worktrees: `/tmp/sub48-pre` @ `786acf4` (parent dari semua fix wave 8–10; `uv.lock` byte-identik dengan HEAD — diverifikasi via `git rev-parse`), `/tmp/sub48-pre45` @ `42a9a3e` (pre-fix SUB-47), `/tmp/sub48-pre-red` @ `5112339` (pre-fix redaksi SUB-36, lock lama, venv sendiri).
- **Metode**: setiap temuan dibuktikan dengan probe non-vakus yang SAMA dijalankan di kode lama (RED, exit 1) dan HEAD (GREEN, exit 0); invariant beku diverifikasi via git + ledger; breakage hunt race/determinisme; klaim docs dijalankan persis seperti tertulis. Probes: `/root/.hermes/cache/scratch/sub48/probe_{flow,f4,adapters,security,decimal,race,determinism}.py` + log per run. Repo utama tidak disentuh; satu-satunya tulisan = report ini + milestone board.

## Gate dasar (fresh, worktree @ `2f5e711`)

| Gate | Perintah | Hasil |
|------|----------|-------|
| pytest | `.venv/bin/python -m pytest tests/ -q` | **1132 passed, 0 skipped**, 1 warning, 256.79s, exit 0 |
| ruff | `ruff check .` | `All checks passed!`, exit 0 |
| pyright | `pyright` | `0 errors, 0 warnings, 0 informations`, exit 0 |
| lock | `uv lock --check` | `Resolved 101 packages`, exit 0 |
| bench | `bench/run.py check` + `run` | check OK; run exit 0, **24/24**, ledger `20261026T082405Z`, kedua case-debt notes tercetak |
| bandit | `bandit -ll -r src` | exit 0; 0 Medium/High severity; 3 `# nosec B608` ter-justifikasi (per SUB-39) |
| pip-audit | `pip-audit` | exit 0, `No known vulnerabilities found` (self-package skip terdokumentasi SUB-39) |

## Verdict: **NEEDS FIX — 2 temuan Minor baru (SUB48-1, SUB48-2)**

Semua 30 temuan dari audit final + wave-3 residuals + temuan property-test **TERBUKTI tertutup** dengan RED non-vakus di kode lama dan GREEN di HEAD; invariant beku utuh; tidak ada regresi race/determinisme dari fix-fix besar. Dua temuan Minor baru di bawah (satu celah validasi konfigurasi pada fix F-3, satu lag angka dokumentasi kelas H-4). Tidak ada Critical/Important. Dengan kedua minor ini ditutup, audit mencapai 100%.

### SUB48-1 (Minor) — override `publish_capacity_bytes` di atas cap 64 KiB diam-diam melucuti guard F-3 → mode outage F-3 kembali

- **Di mana**: `src/soul_knowledge/service.py:213-216` — konstruktor menerima `publish_capacity_bytes` apa adanya tanpa clamp/validasi terhadap `ARTIFACT_MAX_BYTES` (65536). Default (`95% × cap`) aman; nilai tidak di-wire ke `build_stack`/CLI/MCP (grep: 0 hit), jadi hanya tercapai via konstruksi API langsung.
- **Bukti (HEAD, exit 0)**: `probe_race.py` F7 dengan `publish_capacity_bytes=2**20` (pola yang sama dipakai test regresi F-7): writer melewati 64 KiB → reader repair gagal `OversizedArtifactError: artifact graph.json is 238600 bytes, over the 65536-byte publish cap` — persis mode outage permanen F-3 (typed 507, recoverable via restore, tapi guard tak melindungi). Dengan konfigurasi default (probe ulang tanpa override): guard memutus writer dengan `PublishCapacityExceeded` typed, 0 untyped error, semua read OK → fix bekerja sebagaimana dirancang.
- **Mengapa Minor**: hanya via misuse API eksplisit; permukaan shipped (CLI/HTTP/MCP) memakai default aman; kegagalan typed dan runbook recovery ada. Arah fix: clamp `min(value, int(ARTIFACT_MAX_BYTES * PUBLISH_CAPACITY_RATIO))` atau tolak typed saat konstruksi bila override > cap.

### SUB48-2 (Minor, dokumentasi) — `verification.md`/`audit-release.md` masih mengutip "898 passed / 162 files formatted" sebagai gate final; aktual HEAD 1132 passed / 182+1

- **Di mana**: `docs/verification.md:28,49` (`898 passed … 0 skipped`), `:53` (`162 files already formatted`), `docs/audit-release.md:76` (`898 passed`).
- **Bukti (dijalankan fresh)**: `pytest tests/ -q` → **1132 passed, 0 skipped**; `ruff format --check .` → `1 file would be reformatted, 182 files already formatted` (offender tetap hanya `docs/mathematics/scoring.md`, H-8). Delta = wave 9–10 (SUB-45 property wave 2 +169 test, SUB-46/47) yang landed setelah refresh SUB-44.
- **Penilaian**: kelas yang sama persis dengan H-4 (angka basi di dokumen bukti rilis). Update note verification.md:36-40 jujur menandai angka sebagai mid-wave ("the coordinator's final gate run supersedes them"), tetapi gate final itu tidak pernah ditulis ke dokumen — §1 masih berklaim "fresh command output … from the final gate run". Arah fix: refresh 2 angka (dan kalimat §1) ke 1132/182 dari run final.

---

## 1. Bukti per-temuan: RED (kode lama) → GREEN (HEAD)

### Flow audit (SUB-37a) — probe `probe_flow.py`, `probe_f4.py`, `probe_adapters.py`, `probe_race.py`

| Temuan | RED (pre-fix) | GREEN (HEAD) |
|--------|---------------|--------------|
| **F-1** restore-over-live chimera | @`786acf4`: fresh conn melihat `['KROOT','n-1','n-2','n-3','n-4']` setelah "restore" (WAL chimera — restore tak me-restore); handle wm=5≠2 | restore terkoordinasi: fresh conn = `['KROOT','n-1','n-4']`, handle koheren, tulis pasca-restore OK, chain ok. Race: 6 reader + 3 swap → 0 error, chain ok |
| **F-2** watermark masa depan | @`786acf4`: `rebuild(upto=10**9)` **diterima**; freeze permanen direproduksi — rebuild jujur berikutnya mati `StalePublicationError: watermark 2 cannot replace the active 1000000000` | typed `ProjectionValidationError` sebelum build; boundary `upto==watermark` tetap rebuild; heal tests (`test_lying_manifest_watermark_is_healed_on_read` dll.) dalam 57-test GREEN run |
| **F-3** publish cap vs growth | @`786acf4`: 600 tulis tanpa guard → read mati `OversizedArtifactError: graph.json is 463942 bytes`; race: 320 tulis → outage identik | guard memutus typed `PublishCapacityExceeded` di tulis #43 **sebelum** cap; reads tetap jalan setelah refusal; race 4-writer: `written=43 refused=4`, 0 untyped, chain ok |
| **F-4** watcher bypass relearn gate | @`786acf4`: `relearn_state=None`, watermark 23→27, graph berubah, baseline flip — tanpa keputusan operator | `RELEARN_PENDING` + offer deterministik; baseline/store/projection **byte-untouched**; `test_update_pipeline.py` + `test_service_relearn_api.py` GREEN |
| **F-5** envelope INTERNAL | @`786acf4`: `BackupError`→code `INTERNAL`; `ProjectorBusy`→`INTERNAL`/500 | `BackupError` 400 dengan pesan actionable; `ProjectorBusy` 503 retryable; `StalePublicationError` 409; `OversizedArtifactError` 507 |
| **F-6** rollback no-op flip | @`786acf4`: rollback ke current → `rolled_back`, version flip | typed `LifecycleError`, version tak bergerak |
| **F-7** reader starvation | @`786acf4`: storm 3s → **266/299 read = 503 stale (89%)**, 33 ok | storm konfigurasi default → **0 stale 503**, rebuilds=9 untuk 46 writes (track writes, bukan reads); `test_reader_storm_under_write_stream_bounds_repairs` GREEN |
| **F-8** ops/health selalu 200 | @`786acf4`: POST ops/health pada stack degraded → **200** (fixture terverifikasi `ok:false`) | **503**, selaras GET /v1/health |
| **F-9** health merah lazy | @`786acf4`: `check_readiness` pada proyeksi lagging → `ok:false` (`projection_watermark:false`) | proactive repair saat check → `ok:true`, watermark mengejar |
| **C1** duplikat 2-proses | `test_concurrency_twoprocess.py` **lulus juga di pre-fix** (2 passed) — mengonfirmasi investigasi SUB-41: exactly-once memang sudah hold (sinyal lama = artefak probe) | 2 passed; termasuk dalam 93-test wave-residual GREEN run |

### Security audit (SUB-37b) — probe `probe_security.py`, `probe_adapters.py`, `probe_race.py`

| Temuan | RED | GREEN |
|--------|-----|-------|
| **S-1** Zl/Zp split-secret | @`786acf4`: `redact_text("AKIA\u2028IOSFODNN7EXAMPLE")` **PASSTHROUGH** (Zl+Zp); e2e: node terbit di `graph.json`, 0 audit event | ter-redaksi `[REDACTED:aws access key]`; node terkarantina e2e; 1 audit event menamai kedua node + joined field set, **tanpa materi secret** (diverifikasi payload); chain ok |
| **S-2** split lintas field | @`786acf4`: `summary="…AKIAIOSFOD"` + `tags=("NN7EXAMPLE",)` → node terbit, kedua paruh di artifact | terkarantina via joined-view (`field: "context_tags+provenance+source_file+summary"`); node bersih tetap terbit; artifact bersih dari materi kunci |
| **S-3** socket EADDRINUSE | @`786acf4`: rebind setelah close → `OSError errno=98` | stale socket terverifikasi-tipe ter-unlink; rebind OK berulang; live listener **ditolak** (tak pernah di-unlink) |
| **S-4** jendela bind→chmod | @`786acf4`: `os.chmod` terpanggil pada path (jendela + symlink-follow) | socket **lahir 0o600** di bawah umask 0o000; **0 panggilan chmod** selama bind |
| **S-5** spam denial | @`786acf4`: 12 wrong-key → **12 event** | 12 wrong-key → **1 event**; race 8-thread ×50: **408/408 denial terhitung tepat sekali** (setelah flush jendela), 16 event, chain ok |
| **S-6** MCP http tanpa audit | @`786acf4`: wrong-key 401 → **delta audit 0** | delta **+1** `security.boundary_denial`, 401 |
| **S-7** full-rewrite chain | batas desain — tanpa perubahan kode | **terdokumentasi** `docs/audit-release.md:51` (CLOSED as documented, mitigasi anchor eksternal via backup) — terverifikasi ada |

### Wave-3 residuals (SUB-35-F1/F2) — probe `probe_security.py` + suite SUB-36

| Temuan | RED | GREEN |
|--------|-----|-------|
| **SUB-35-F1** entropy FP kebab | @`5112339`: `redact_text(kebab-path)` → `see [REDACTED:high-entropy token] for details`; suite: **21 failed / 3 passed** (persis rekor SUB-36) | byte-identikal @`786acf4` dan @HEAD |
| **SUB-35-F2** Zs split-secret | @`5112339`: kelima separator Zs (hair/thin/NNBSP/ideo/NBSP) **PASSTHROUGH** | kelimanya ter-redaksi @`786acf4` dan @HEAD |
| W3-1..W3-11, F7-F9, row-23, task-1 minors | RED asli oleh SUB-35 (instruksi: tidak diulang bila sudah terbukti) | GREEN re-run di HEAD: **93 passed** (`test_audit_wave3_residual` + `test_wave3_ids_sanitization` + `test_audit_wave3_ops_boundary` + `test_wave2_track_security` + `test_power_loss_recovery` + `test_sub35_redaction_residuals` + `test_concurrency_twoprocess` + `test_service_relearn_api` + `test_update_pipeline`) |

### Temuan property-test & residual

| Temuan | RED | GREEN |
|--------|-----|-------|
| **F-SUB40-1** Decimal shape | @`786acf4`: `'0E-12'`/`'1E-12'` (exit 1) | `format(quantize,"f")` == `serialize_score` untuk semua kasus (exit 0); fixtures Task 3A tak tersentuh |
| **F-SUB45-1** anchor nondeterminism | @`42a9a3e` seed 0: `test_anchor_path_prefers_the_longest_suffix_match` FAILED + cross-seed preview/apply divergen (10 failed total) | 11/11 @ seed 0, 42, 2026 |
| **F-SUB45-2** manifest guard untyped | @`42a9a3e`: 8 test manifest rusak → `AttributeError`/`UnicodeDecodeError` lolos | semua bentuk → `ImportManifestError` typed |

## 2. Invariant beku — diverifikasi, utuh

| Invariant | Bukti |
|-----------|-------|
| Kontrak beku byte-identik sejak `5f27976` | `git log 5f27976..2f5e711 -- docs/contracts/` = **0 commit**; `docs/mathematics/scoring.md` sole commit `724843c` (drift H-8 pre-existing, terdokumentasi); `tests/fixtures/` last touch `5f27976` |
| Frozen corpus tak tersentuh | `git diff 94a3321..2f5e711 -- bench/corpus bench/cases.json` **kosong**; `corpus_manifest_sha256` identik di ledger pinned vs fresh |
| 10 knowledge ops tetap 10 | `KNOWLEDGE_OPERATIONS` = 10 (query/get_node/get_subtree/log_event/record_outcome/evaluate/review/propose/apply/rollback); MCP tools = tepat 10; relearn hanya di permukaan **ops** (4 ops) + resource read-only — sesuai keputusan SUB-42 |
| Bench per-case tak bergeser | ledger fresh `082405Z` vs pinned `031852Z`: **0 diff** pada quality/ceiling/tokens/saving/gap/ceiling_node_ids/ceiling_method/verdict/regression di 24 kasus; 24/24 accepted |
| Determinisme | probe from-zero import+rebuild @ PYTHONHASHSEED 0/1/42 → **7/7 artifact byte-identik**, chain ok |
| Suite penuh deterministik | 1132 passed (run 1) — termasuk 169 property test derandomized + 12 crash-injection |

## 3. Breakage hunt pada fix besar (HEAD) — hasil

| Skenario | Hasil |
|----------|-------|
| Restore swap + live-store registry di bawah 6 reader konkuren (3 siklus swap+tulis) | **bersih**: 0 error untyped, chain ok setiap siklus |
| Publish-capacity guard di bawah 4 writer race | **bersih**: guard memutus typed, reads survive, chain ok |
| `BoundaryDenialRecorder` 8 thread × 50 denial | **bersih**: 408/408 terhitung tepat sekali (pasca-flush), event bounded, chain ok |
| Relearn gating di update_pipeline (F-4) | dua-fase by-design (deteksi pertama = baseline); probe dua-fase membuktikan gate; replay no-op (suite) |
| Joined-view quarantine FP | 0 FP baru: 24/24 bench per-case byte-identik vs ledger pinned (corpus tak ada yang terkarantina) |
| Sorted anchor (F-SUB45-1) | preview ≡ apply di 6 seed × 2 fase (child subprocess nyata), 3 seed re-run saya |
| **Catatan**: satu SIGBUS tak-tereproduksi pada run stress gabungan di kode **pre-fix** (rerun komponen standalone 4× bersih; HEAD bersih) — konsisten dengan kelas chimera F-1; dicatat untuk kejujuran, bukan temuan HEAD |

## 4. Klaim docs pasca-hygiene — dijalankan persis

| Klaim | Hasil |
|-------|-------|
| README install block (`uv sync --frozen`, `uv run python bench/run.py check\|run`) | **terverifikasi persis** di fresh worktree: check exit 0; run exit 0 24/24 |
| Angka bench (94.18% min 92.64%, tokens 420–968, quality/ceiling 0.4451/0.4042) | **reproduksi persis** dari ledger fresh 082405Z |
| 24 kasus / 7 domain / 28 file 52.604 B corpus / 83 terms | terverifikasi (cases.json + manifest) |
| 40/40 coverage | `pytest -k GraphifyCoverage` → **3 passed** fresh; audit-release konsisten 40/40 |
| e2e `49 passed, 0 skipped` | **49 passed in 45.19s** fresh (Hermes install check berjalan nyata) |
| `hermes mcp add --command/--args/--url` | flag diverifikasi vs CLI live v0.22.5 |
| H-6 (.gitignore + ledger pinned ter-track) | `git ls-files bench/results/` = tepat 1 file (ledger `031852Z`) |
| H-7 (`to_stream` dead code) | 0 hit di src/tests/bench |
| H-8 (format gate) | exit 1, sole offender `docs/mathematics/scoring.md:54` — persis seperti terdokumentasi |
| H-2/H-9 (prosa basi) | grep `exit 3`/`Tasks 7-8`/`pending` bersih di README/bench-README/operations.md |
| **H-4** | **REGRESI DOKUMEN** → temuan SUB48-2 (898→1132, 162→182) |
| Residual tercatat (bukan temuan baru): `deploy/Dockerfile:29` masih "delivered by Task 7 (cli.py)" — sudah dicatat SUB-44 sebagai out-of-scope; README access-path tidak menyebut relearn ops (terdokumentasi di `docs/integration/hermes.md` §5/§6) — observasi trivia |

## 5. Rekomendasi penutup

1. **SUB48-1**: clamp/tolak `publish_capacity_bytes > ARTIFACT_MAX_BYTES` saat konstruksi (1–3 baris + 1 test) — menutup satu-satunya jalur tersisa ke mode outage F-3.
2. **SUB48-2**: refresh `verification.md` §1 + `audit-release.md` §4 ke 1132 passed / 182 formatted (angka dari run gate di report ini, ledger `082405Z`).
3. Trivia (boleh ditunda): hapus prose "Task 7" di `deploy/Dockerfile:29`; sebut relearn ops di README access-path.

Dengan 1+2 landed dan gate ulang hijau: **ALL ADDRESSED (audit 100%)** tercapai.

## Lampiran bukti

- Probes: `/root/.hermes/cache/scratch/sub48/probe_*.py`; logs: `flow_head.log`, `adapters_{pre,head}.log`, `sec_{pre,prered,head}.log`, `race_{pre,head}.log`, `bandit.log`, `pipaudit.log`
- Worktrees dibiarkan untuk audit ulang: `/tmp/sub48-head` @`2f5e711`, `/tmp/sub48-pre` @`786acf4`, `/tmp/sub48-pre45` @`42a9a3e`, `/tmp/sub48-pre-red` @`5112339`
- Ledger fresh: `/tmp/sub48-head/bench/results/ledger-20261026T082405Z.json`
- Catatan lingkungan: repo utama memiliki 2 untracked file BUKAN milik review ini (`.coverage` sisa SUB-39; `tests/test_retrieval_verbs_v2.py` — WIP SUB-49 in-flight) — tidak disentuh.
