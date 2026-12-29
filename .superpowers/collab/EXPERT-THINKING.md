# Pola Pikir Pakar — Wajib untuk Setiap Sub-Agent (berlaku permanen)

Terinspirasi dari cara tim Microsoft Research membangun TokenEconomizer:
masalah dulu, solusi belakangan; ukur dulu, klaim belakangan.

## Sebelum menulis satu baris kode, jawab secara tertulis:

1. **Masalah**: masalah NYATA apa yang dipecahkan? Bukan fitur — masalah.
   (TokenEconomizer: "agent dibangun untuk sukses tugas, bukan untuk biaya" —
   satu kalimat masalah yang tajam mengarahkan seluruh desain.)
2. **Kekurangan/kendala**: apa batasan kerasnya? Apa yang TIDAK boleh rusak?
3. **Tujuan terukur**: angka/metrik apa yang membuktikan masalah teratasi?
4. **Manfaat**: siapa yang diuntungkan dan bagaimana, secara konkret?
5. **Pelajaran dari masalah**: pola kegagalan apa dari masalah ini yang harus
   dicegah oleh desain?
6. **Prinsip desain**: 2-4 prinsip yang tidak bisa dilanggar (contoh
   TokenEconomizer: bertindak lewat apa yang sudah dibaca agent; fail open;
   tanpa panggilan model; biaya diamortisasi).
7. **Kill criteria**: kondisi terukur untuk berhenti + alternatif.

## Selama membangun:

- Setiap mekanisme bisa dimatikan sendiri (kill switch) dan mengumumkan aksinya.
- Setiap klaim membawa bukti: perintah + exit code + ledger.
- Kegagalan diperbolehkan; kegagalan TERSAMBUNYI tidak. Fail open pada jalur
  non-kritis, fail closed pada jalur keamanan/data.
- Yang dipelajari tetap lokal; tidak ada data keluar.

## Sesudah membangun:

- Tulis: apa yang terbukti, apa yang tidak, apa yang mengejutkan.
- Jika target tidak tercapai: laporkan angka apa adanya + analisis kenapa +
  rencana berikutnya. Jangan pernah melunakkan angka.

## Framework wajib per jenis kerja (aturan permanen operator):

- **Riset/mendalami repo** → WAJIB memuat skill `reverse-engineer-anything` (REA-any)
  dan mengikuti metodologinya SAAT bekerja. Tidak ada riset "polos".
- **Build/coding** → WAJIB mengikuti alur `superpowers` (plan → TDD → verify →
  review; verification-before-completion) SAAT menulis kode. Tidak ada build tanpa gate.
- **Planning** → WAJIB menjalankan prosedur pm-skills (PRD/pre-mortem/prioritization)
  SAAT menyusun rencana. Tidak ada rencana tanpa struktur pm.
- **Semua** → pola pikir pakar di atas (7 pertanyaan) wajib terjawab tertulis.

Framework DIPAKAI di dalam eksekusi tugas, bukan disebut di spesifikasi/brief.
Bukti pemakaian harus terlihat di hasil kerja (artefak/alur), bukan di kata-kata.
Melanggar ini = pekerjaan tidak valid, diulang.

## Peran dalam setiap wave:

- **Architect** (1 agent): menulis rencana wave dengan 7 pertanyaan di atas
  terjawab SEBELUM builder jalan; menolak rencana yang tidak menjawab.
- **Builders**: membangun sesuai rencana, TDD, bukti nyata.
- **Auditor** (1 agent): setelah build, menyerang hasilnya — membuktikan atau
  membantah klaim dengan probe sendiri.
