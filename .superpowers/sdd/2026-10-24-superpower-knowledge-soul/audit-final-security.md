# SUB-37b — Audit FINAL keamanan (maksimal, adversarial)

- **Tanggal**: 2026-10-26 ~02:00–02:35 UTC — **Auditor**: SUB-37b (read-only, adversarial)
- **Target**: `feature/superpower-knowledge-soul` @ `51565d3`, worktree fresh `/tmp/sub37b-wt`, venv fresh `uv sync --frozen`. Tree utama tidak disentuh. Probe: `/root/.hermes/cache/scratch/sub37b/probe_*.py`.
- **Metode**: membaca ulang audit wave 1–3 + review SUB-27/SUB-33/SUB-35 + recovery doc SUB-36 agar tidak mengulang temuan lama; menyerang hanya permukaan yang lahir dari fix waves (kuarantina F7, redaksi pasca-SUB-36, skema id injektif W3-2, boundary/auth pasca-F1/F2/F3/F4/W3-7/W3-9, supply chain, rantai audit).

## Gate dasar (fresh, worktree @ `51565d3`)

| Gate | Hasil |
|------|-------|
| `pytest tests/ -q` | **732 passed, 0 skipped** in 200.75s, exit 0 |
| `ruff check .` | exit 0, all checks passed |
| `pyright` | 0 errors / 0 warnings, exit 0 |
| `uv lock --check` | exit 0 (73 packages) |

## Verdict: **NEEDS PATCH — 2 Important, 4 Minor; tidak ada Critical**

Tidak ada secret plaintext yang menembus artifact lewat jalur yang sudah diperbaiki (Cf/Cc/Zs semua tertutup — diverifikasi ulang). Tetapi lubang split-secret yang sama masih terbuka lewat **dua** jalur yang tidak dicakup fix SUB-36: pemisah Unicode **Zl/Zp** (satu kategori di sebelah Zs yang baru ditutup) dan **split lintas field/enrichment** (dua paruh secret dalam satu node/label yang diterbitkan). Keduanya mengakibatkan materi kunci lengkap terbit di `graph.json`, dapat dipulihkan utuh. Ditambah satu cacat operasional pada transport default (socket unix tidak bisa di-restart).

---

## Temuan

### S-1 (Important) — Split-secret via pemisah Zl/Zp (U+2028/U+2029) menembus redaksi + kuarantina + validator; kunci terbit utuh dipisah satu spasi

- **Di mana**: `src/soul_knowledge/security.py:217-233` (`_redaction_match_view` hanya membuang `Zs` — bukan `Zl`/`Zp`), `src/soul_knowledge/projection.py:136` (`_WHITESPACE_RE = re.compile(r"\s+")` — `\s` Python **mencakup** Zl/Zp), `projection.py:560-577` (`_secret_category` mewarisi match view yang sama).
- **Apa**: `AKIA\u2028IOSFODNN7EXAMPLE` tidak cocok dengan pola manapun di raw pass maupun match view (Zl bukan Zs; NFKC tidak melipatnya; bukan Cf/Cc). Publish sanitization (W3-6) lalu melipat Zl/Zp menjadi **spasi ASCII** — bentuk yang sengaja dipertahankan match view — sehingga kuarantina (raw_fields + node_dicts) dan validator read-model sama-sama lolos. Artifact menerbitkan kunci lengkap yang dapat dipulihkan dengan menghapus spasi.
- **Bukti** (`probe_quarantine.py` A2, exit 0):
  ```
  A2 Zl U+2028: published label='key AKIA IOSFODNN7EXAMPLE here'
  A2 Zl U+2028: recoverable by space-strip: True
  A2 Zp U+2029: published label='key AKIA IOSFODNN7EXAMPLE here'
  A2 Zp U+2029: recoverable by space-strip: True
  ```
  Jalur enrichment (body sentence, bukan heading) sama bocornya (`probe_quarantine2.py` B1): `node 'lesson.Details' label='Details — The deploy key is AKIA IOSFODNN7EXAMPLE rotate weekly.'` — node **tidak** terkarantina, kunci dapat dipulihkan dari `graph.json` dengan space-strip. `probe_redaction.py`: `PASSTHROUGH Zl U+2028 split`, `PASSTHROUGH Zp U+2029 split`, `PASSTHROUGH mixed Zl+Zs`, `PASSTHROUGH mixed Zl+Cf` (satu Zl saja cukup mengalahkan join Zs/Cf).
- **Mengapa lolos dari SUB-36**: fix F2 menutup **daftar Zs lengkap** dan recovery doc `docs/recovery/sub35-F1-F2-redaction-residuals.md:44-50` secara akurat hanya mengklaim Zs — tetapi test penutup bernama `test_full_split_secret_bypass_matrix_stays_closed` mengesankan matriks "penuh" padahal Zl/Zp tidak diuji. Kelas serangannya identik dengan SUB-35-F2 yang dianggap layak diperbaiki.
- **Arah fix**: perlakukan Zl/Zp seperti Zs di `_redaction_match_view` (buang sebelum NFKC). Satu baris + 2 test.
- **Severity**: prerequisite sama dengan SUB-35-F2 (tulis corpus/field) dan hasilnya sama persis (kunci utuh di artifact, dipisah spasi terlihat) — tetapi ia membatalkan klaim penutupan lubang split-secret yang baru saja dirilis. Important (kelengkapan fix), bukan Critical.

### S-2 (Important) — Secret terbelah lintas field / lintas heading+kalimat-pertama: kedua paruh terbit dalam satu node/label, kuarantina buta karena scan bersifat per-field

- **Di mana**: `src/soul_knowledge/projection.py:599-636` (`_quarantine_secret_nodes` men-scan setiap field **terpisah** — tidak pernah ada join lintas field), `:727` (enrichment menggabung heading + kalimat pertama dengan pemisah `" — "` **setelah** masing-masing dibersihkan per bagian).
- **Apa**:
  - (a) Paruh pertama di `summary`, paruh kedua di `context_tags`: tidak ada field tunggal yang cocok pola; kedua paruh terbit dalam satu objek node di `graph.json`, sebelah-menyebelah — dipulihkan trivially oleh pembaca artifact.
  - (b) Paruh di heading section + paruh di kalimat pertama body: `enriched_summary` menggabung keduanya menjadi **satu label** `'AKIAIOSFOD — NN7EXAMPLE is the rest of the sentence.'` — dipulihkan dengan menghapus non-alfanumerik.
- **Bukti** (`probe_quarantine.py` A1 + `probe_quarantine2.py` B2, exit 0):
  ```
  A1 node published: True; label='note about AKIAIOSFOD' tags=['NN7EXAMPLE']
  A1 both halves in artifact: True
  B2 node 'two.AKIAIOSFOD' label='AKIAIOSFOD — NN7EXAMPLE is the rest of the sentence.'
  B2 both halves in one label: True
  ```
- **Arah fix**: untuk kuarantina, scan string gabungan deterministik per node (mis. `"\n".join(field_values)`) di samping scan per-field; untuk enrichment, scan label final juga terhadap bentuk "strip-semua-pemisah" (drop spasi + `" — "`) — atau terima dan dokumentasikan sebagai batas desain (split-N-way tidak akan pernah tertutup penuh oleh pola). Minimal: dokumentasikan batasnya secara eksplisit.
- **Severity**: prerequisite tulis corpus; kedua paruh berada dalam satu artifact sehingga pemulihan tidak butuh korelasi lintas node. Important.

### S-3 (Important, operasional) — Socket unix tidak pernah bisa di-restart: `_bind_unix_socket` tidak `unlink` path lama; setiap restart gagal `EADDRINUSE`

- **Di mana**: `src/soul_knowledge/http_api.py:892-909` (`_bind_unix_socket`: bind→chmod→listen, tanpa `unlink` stale file) dan `:951-955` (`finally` menutup listener tanpa menghapus socket file). `grep -n unlink src/soul_knowledge/http_api.py src/soul_knowledge/cli.py` → 0 hit.
- **Apa**: shutdown bersih sekalipun meninggalkan file socket; start berikutnya (restart daemon, crash recovery, watchdog) gagal dengan `OSError: [Errno 98] Address already in use` mentah. Ini adalah **mode deployment default** (`cli.py:53,122-123` — `DEFAULT_SOCKET_PATH`, unix default) dan regresi terhadap jalur `uvicorn uds=` pra-F2 yang menangani unlink.
- **Bukti** (probe inline, exit 0):
  ```
  socket file remains after close: True
  rebind after clean shutdown: OSError errno=98 (Address already in use)
  E2 stale socket path: OSError errno=98 (Address already in use)
  ```
- **Arah fix**: `path.unlink(missing_ok=True)` sebelum bind **plus** verifikasi path adalah socket (bukan file reguler korban), dan unlink di `finally`. Tambahkan test restart ganda.
- **Severity**: bukan eksploitasi, tetapi mematikan satu-satunya transport default pada restart — bar yang sama dengan W3-1 (operasi yang dikirim gagal di jalur satu-satunya). Important.

### S-4 (Minor) — Jendela bind→chmod pada `_bind_unix_socket`: `os.chmod` mengikuti symlink; docstring "race-free" terbantahkan

- **Di mana**: `src/soul_knowledge/http_api.py:893-909`.
- **Bukti** (`probe_boundary.py`, exit 0):
  ```
  E1 umask=0o000: mode seen at chmod-time (post-bind, pre-chmod) = 0o777
  E1 connect_ex to world-writable not-yet-listening socket -> errno ECONNREFUSED
  E3 victim mode after swapped chmod: 0o600 (was 0o644)
  ```
- **Penilaian**: jendela 0o777 **tidak dapat dieksploitasi untuk koneksi** (connect sebelum `listen()` ditolak; pemeriksaan izin terjadi saat connect) — jadi klaim keamanan inti berdiri secara praktis. Tetapi: (a) docstring "race-free … regardless of the ambient umask" salah secara harfiah; (b) penyerang dengan akses tulis ke **direktori** socket dapat menukar path dengan symlink di antara bind dan chmod → server men-chmod `0o600` file korban milik service-user (DoS kecil terarah, mis. file konfigurasi grup-readable). Arah fix: `os.umask(0o177)` sementara di sekitar bind, atau fchmod via fd; koreksi docstring. Minor.

### S-5 (Minor) — Spam 401 tanpa autentikasi menggelembungkan event log tanpa batas (~683 B/request, tanpa rate limit)

- **Di mana**: `src/soul_knowledge/http_api.py:626-658` (`_record_security_denial` — satu event hash-chained per 401/403; tidak ada throttling/dedup).
- **Bukti** (`probe_denial.py` F1, exit 0): 300 request salah-kunci → `statuses={401}, audit events +300`, db `4096 -> 208896 bytes (683 B/req)`, `chain still ok: True`.
- **Penilaian**: pada bind non-loopback (yang memerlukan API key), penyerang remote **tanpa kunci** dapat menumbuhkan `soul.sqlite3` tanpa batas dan mengencerkan audit trail (ribuan denial mengubur sinyal). Integritas rantai tetap; ini murni availability/observability. Event berisi hanya metadata ter-sanitize — tidak ada kebocoran. Minor (pertimbangkan dedup berjendela waktu atau cap harian).

### S-6 (Minor) — Transport MCP `--transport http` tidak mencatat boundary-denial audit (tidak konsisten dengan HTTP API)

- **Di mana**: `src/soul_knowledge/mcp_server.py:884-892` — `BoundaryMiddleware(...)` dipasang **tanpa** `denial_recorder`; bandingkan `http_api.py:846` (`denial_recorder=lambda ... _record_security_denial(...)`).
- **Bukti** (probe live ASGI, exit 0): `MCP-http wrong-key: status=401, audit events delta=0 (HTTP API records +1)`.
- **Penilaian**: F9(a) menjanjikan jejak audit tamper-evident untuk penolakan boundary; permukaan MCP-http menolak identik (401) tetapi diam di log. Satu baris wiring. Minor.

### S-7 (Minor, batas desain — didokumentasikan di sini) — Rantai hash mendeteksi tamper parsial, bukan rewrite menyeluruh; anchor berada di DB yang sama

- **Bukti** (`probe_chain.py`, exit 0, tamper via drop-trigger + SQL langsung, verifikasi lewat `EventStore.verify_chain()` asli):
  ```
  T1 payload byte-flip (seq 2): ok=False checked=1 first_bad_seq=2      ✓ terdeteksi
  T2 actor rewrite (seq 3): ok=False first_bad_seq=3                     ✓ terdeteksi
  T3 tail delete, anchor stale: ok=False first_bad_seq=4                 ✓ terdeteksi
  T4 tail delete + anchor recompute: ok=True                             ✗ tak terdeteksi
  T5 forged boundary-denial, chain-consistent: ok=True                   ✗ tak terdeteksi
  T6 journal audit_seq repoint (non-vacuous): ok=False first_bad_seq=3   ✓ terdeteksi
  ```
- **Penilaian**: sha256 chain tanpa anchor eksternal tidak bisa melawan penyerang yang memiliki tulis-file DB penuh (operator level). Boundary-denial events juga tidak bisa dipalsukan **dari luar** (satu-satunya cara membuatnya via jaringan adalah memicu penolakan nyata; payload di-sanitize, tanpa materi kunci). Bukan temuan baru — dicatat sebagai batas desain yang harus eksplisit di docs (eksternalisasi `chain_head_hash` berkala jika ancamannya mencakup penulis-DB).

---

## Permukaan yang DISERANG dan BERTAHAN (tanpa temuan)

- **Kuarantina F7 (selain S-1/S-2)**: node multi-field beracun terkarantina penuh (`A3 present=False` + 1 event `security.projection_quarantine`); edge ke node terkarantina gugur tanpa dangling (`A4 edges=[]`, node bersih bertahan); **quorum poisoning**: 5/5 child diracuni → publish tetap jalan, graph melayani 2 root, `verify_chain ok=True`; bahkan seluruh node (KROOT+P1) diracuni → graph 0-node terbit (first-gen), chain ok, `get_node` → typed `NodeNotFound`. Tidak ada threshold — by design (kuantitas kuarantina masuk shrink budget, `projection.py:813-817`); sinyal operator = warning log + audit event. Diterima sebagai desain; dicatat.
- **Redaksi pasca-SUB-36 (matriks baru)**: Zs figure/en-quad, soft-hyphen (Cf), word-joiner, fullwidth+Zl credential, newline credential-assignment, double-base64 (entropy run) — semua **ter-redaksi**. rot13/url-encoded/single-base64 (<40 char)/binary/morse → PASSTHROUGH = batas "known secret shapes" yang didokumentasikan (`security.py:236-249`, recovery doc §"Documented boundary"), bukan regresi. **False positive**: 29/29 file bench corpus byte-identik; 87 repo docs → hanya 2 termodifikasi dan keduanya **true positive** (recovery docs yang sengaja memuat contoh secret: `admin@example.com`, `password：hunter2secret` fullwidth). Nol FP baru.
- **Skema id injektif W3-3/SUB-33**: 8 pasangan escape-mimicry (`a-2d-b.md`, `x-2d-2d-y.md`, `foo-2e-md.md`, `-2d-.md`, …) semuanya distinct; fuzz 23 457 path alfabet adversarial → **0 kolisi di luar ekuivalensi normalisasi terdeklarasi** (709 dalam kelas `..`-collapse yang didokumentasikan `importer.py:149-151`); path ~2,6 KB → `FragmentValidationError` typed (578>256 chars); unicode NFC/NFD `café` → id distinct (`café` vs `cafe-301-`); `ß`/`SS` distinct; wikilink legacy ambiguous (`a-b.md`+`a_b.md` live bersamaan, link `[[a-b]]`) → `unresolved=('a_b',)` — fail-safe, tak pernah menebak.
- **Boundary/auth**: Host allowlist + key ordering benar (auth sebelum body stream; 413 setelah auth); key compare via `hmac.compare_digest` atas digest SHA-256 (panjang tak bocor via timing); `body_timeout_seconds<=0` (incl. NaN) ditolak di konstruktor; symlink chain `a→b→/etc/passwd` di ops_root → `PathEscapeError`; hardlink dest → refused via `st_nlink>1` (lapis HTTP, `http_api.py:337-358`); `resolve_within_root` tetap path-only (diketahui, terdokumentasi).
- **Supply chain**: `uv lock --check` exit 0; grep forbidden imports (`openai|anthropic|transformers|graphify.llm`) di `src/` bersih; tidak ada `urllib/requests/httpx` di `src/`; satu-satunya socket = unix listener. Guard bypass probe: `__import__` dan `importlib.import_module` **terblokir** (`ForbiddenImportError`); `SourceFileLoader` langsung mengeksekusi file tapi import `tiktoken` di dalamnya terblokir guard (dan memang tak terinstal — kontrol sesungguhnya adalah dependency pin); pre-seed `sys.modules` melewati meta-path (kontrol kompensasi: `assert_not_loaded` saat startup); **ctypes dapat membuat AF_INET socket mentah** di bawah socket guard (`libc.socket` fd=4) — guard adalah tingkat-Python, bukan sandbox; batas proses-in-memory yang harus diakui docs. Import guard sengaja tidak dipasang permanen di MCP server (komentar `mcp_server.py:857-860`) — diverifikasi sebagai keputusan terdokumentasi.
- **Chain integrity (parsial)**: flip payload, rewrite actor, tail-delete dengan anchor basi, repoint journal linkage — semua terdeteksi pada seq yang benar (lihat S-7 untuk batasnya).

## Prioritas tindak lanjut

1. **S-1**: buang Zl/Zp di `_redaction_match_view` (satu kategori di sebelah fix SUB-36) + test U+2028/U+2029 e2e kuarantina.
2. **S-2**: scan gabungan per-node di kuarantina + dokumentasikan batas split-N-way.
3. **S-3**: unlink stale socket (dengan verifikasi tipe file) di `_bind_unix_socket` + `finally` + test restart.
4. S-4/S-5/S-6/S-7: perbaikan satu-baris / dokumentasi batas desain pada kesempatan berikutnya.
