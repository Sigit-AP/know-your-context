# HANDOFF LENGKAP — untuk sesi Telegram (serap semuanya SEBELUM bekerja)

Dari: sesi CLI utama (Sunny, kimi-k3) · Untuk: sesi Hermes di gateway Telegram
Terakhir diperbarui: 2026-10-25 ~17:20 UTC · Proyek: /root/superpower-knowledge-soul (branch feature/superpower-knowledge-soul)
Pemicu lanjut: operator berkata "lanjutkan" di Telegram.

## URUTAN BACA WAJIB (serap penuh, jangan lewati)
1. `.superpowers/sdd/2026-10-24-superpower-knowledge-soul/progress.md` — LEDGER: semua status, ruling, keputusan.
2. `.superpowers/collab/subagent-board.md` — papan status live semua agent.
3. `.superpowers/collab/README.md` — protokol kanal kolaborasi.
4. `docs/superpowers/plans/2026-10-24-superpower-knowledge-soul.md` — plan induk 10 task + Global Constraints.
5. `docs/superpowers/specs/2026-10-24-superpower-knowledge-soul-design.md` — spec (otoritas tertinggi).
6. Laporan: `.superpowers/sdd/2026-10-24-superpower-knowledge-soul/task-*.md`, `audit-wave1-security.md`, `audit-wave1-spec.md`, `audit-wave2-adapters-security.md`, `audit-wave2-adapters-spec.md`, `review-c410fa4.md`, `review-fixes-wave1.md`.

## KEADAAN TREE PERSIS SAAT HANDOFF (penting!)
- HEAD = c3aa5e5 (bersih, 532 passed / 30 skip / exit 0 bila checkout bersih).
- Working tree BERISI perubahan UNCOMMITTED hasil selamatkan file SUB-10 dari stash: tests/* (kecuali test_service.py, test_importer.py, test_relearn.py yang sengaja dikembalikan ke HEAD karena berisi test untuk WIP Agent-2 yang dibatalkan), docs/verification.md, docs/audit-release.md, bench/corpus/manifest.json, src/soul_knowledge/{cli,improvement,observability,security}.py (drift ruff-format dari SUB-10).
- LANGKAH PERTAMA sesi Telegram: jalankan `.venv/bin/pytest tests/ -q` + ruff + pyright. SUDAH TERVERIFIKASI hijau per 17:25 UTC: 566 passed / 1 skipped / exit 0 (run background sesi CLI, proc_896dc20cf0ea) → aman langsung commit sebagai 'feat: task 10 integration and acceptance evidence' (author Sunny <sunny@local>).
- `git stash list` → stash@{0} 'wip-mixed-agent2-residuals' = WIP Agent-2 yang rusak (ada syntax error di mcp_server.py). JANGAN apply utuh; hanya referensi. Residualnya dikerjakan ulang (item 4 di bawah).
- Agent-2 (peer Hermes, model deepseek-v4.1-flash-1017) hidup di tmux session 'agent2', idle di prompt. Kanal: .superpowers/collab/{inbox-agent2.md, inbox-kimi.md, shared-board.md}. Dia pemilik service.py/retrieval.py.

## STATUS SELESAI (committed + teraudit, jangan dikerjakan ulang)
Task 1, 2, 3, 3A (review PASS), 4, 5, 6, 7, 8, 9-core, 10-part1, wiring (3a90f51), NL routing fix (c410fa4), fix wave 1 (87d6fdf + beca29c, re-review ALL ADDRESSED), NB-1 gitignore (c3aa5e5).

## 8 PEKERJAAN TERSISA (urutan)
1. Commit integrasi SUB-10 (lihat "KEADAAN TREE" di atas).
2. Fix wave 2 — keamanan adapter (detail: audit-wave2-adapters-security.md): F1 HTTP loopback tanpa auth + Content-Type check → CSRF arbitrary-path via ops/backup; F2 unix socket 0666 → batasi 0600/0660; F3 MCP --api-key hanya gate bind, tidak per-request; F4 body-cap post-buffer + tanpa body-read timeout; F5 envelope INTERNAL membawa raw exception text; F6 secret di argv (tambah env/stdin alternative).
3. Fix chain audit (audit-wave2-adapters-spec.md): L1 correlation_id/projection_outcome null di final audit mutasi (store.py:825, improvement.py:443-447, relearn.py:505-509); L2 apply_improvement tanpa linked_domain_event_id; L3 receipt lifecycle kurang field §7.9 (domain_event_id, audit event_seq, node_version/knowledge_seq); T8-1: hapus baris sampling/elicitation di docs/integration/hermes.md:74-75.
4. Residual wave-1 (kerjakan ulang): redact read surfaces di service.py (security.redact_text pada output get_node/get_subtree/query + probe); relearn._verified_backup pakai backup.backup_protected_artifacts; importer.py bounded+contained reads (resolve_within_root + size guard).
5. T10-1 LAUNCH BLOCKER (kualitas): payload results harus membawa konten node dalam token budget kanonik. RULING: Opsi A — perkaya summary node saat projection (heading + kalimat pertama, sanitized, bounded); kontrak beku TIDAK berubah. Plus regresi q06 (0.25→0, token 901→357) dan misroute q03 (harusnya P1), q07 (harusnya P2).
6. R2: publish cap 64KiB mem-wedge rebuild → write-side cap fail-closed saat tulis + probe.
7. Re-run bench sampai gate kualitas hijau (sekarang 0/24; routing sudah 17-18/24; label ceiling 6/83 → harus naik via Opsi A).
8. REVIEW final whole-branch (dispatch reviewer paling capable, package via git diff 70004f4..HEAD) → fix round → commit 'docs: publish verified release evidence'.

## ANGKA TERAKHIR (segar, terverifikasi)
Suite di HEAD bersih: 532 passed/30 skipped/exit 0. Dengan file SUB-10: 566 passed/1 skip (per SUB-10). Bench nyata: p50 4.04ms, p95 5.16ms, hemat token 95.95%, kualitas 0.0778 (0/24 — blocker T10-1). Coverage Graphify: 39/40 = 97.5% (gate ≥90% PASS). Row 23 durability = track.

## ATURAN SUB-AGENT (SAMA dengan sesi CLI — wajib di sesi Telegram)
- Kolam 3-4 sub-agent SELALU PENUH sampai tuntas; slot selesai langsung diisi.
- Setiap agent append milestone (STARTED/RED/GREEN/DONE/BLOCKED) ke subagent-board.md.
- Sub-agent TIDAK commit (commit terpusat koordinator). Agent-2 boleh commit file miliknya saja.
- Cek papan sebelum edit file — jangan tabrak file yang dipegang agent lain.
- TDD; tanpa klaim selesai tanpa output + exit code segar.
- Tanpa AI/model/provider/vector/embedding di dalam sistem; jangan sentuh sumber Hermes / korpus /root/.hermes; spec = otoritas; kontrak beku Task 3A tidak diubah tanpa persetujuan operator; setiap fix audit → docs/recovery/ + regression probe.

## SETELAH 100% SELESAI
Kirim ke Telegram: `hermes send -t telegram -f <ringkasan>` — isi: angka test akhir, bench (p50/p95, hemat token, kualitas), coverage, daftar commit, sisa item track (row 23, K1, minor Task 1).
