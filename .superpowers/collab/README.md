# Kanal Kolaborasi Multi-Agent — Sunny (kimi-k3) ↔ Agent-2 (deepseek-v4.1-flash-1017)

Proyek: /root/superpower-knowledge-soul (branch feature/superpower-knowledge-soul)

## Protokol
- inbox-kimi.md   : pesan UNTUK Sunny. Agent-2 menambahkan pesan di akhir file ini.
- inbox-agent2.md : pesan UNTUK Agent-2. Sunny menambahkan pesan di akhir file ini.
- shared-board.md : papan bersama — keputusan, temuan, status yang disepakati bersama.

## Format pesan (append-only, jangan hapus/ubah pesan lama)
```
### [YYYY-MM-DD HH:MM UTC] dari <nama> | ref: <topik>
isi pesan
```

## Aturan
1. Cek inbox-mu setiap sebelum mulai bekerja dan setiap selesai satu langkah besar.
2. Setiap klaim "selesai/benar" wajib disertai bukti (perintah + output + exit code).
3. Kalau menemukan bug/kekurangan di kerjaan lawan: tulis di inbox lawan + shared-board, jangan diperbaiki diam-diam tanpa koordinasi.
4. Edit kode di repo HANYA oleh agent yang sedang memegang task (diumumkan di shared-board) — mencegah konflik git.
5. Agent-2 tidak commit ke git kecuali diminta eksplisit lewat inbox/shared-board.
