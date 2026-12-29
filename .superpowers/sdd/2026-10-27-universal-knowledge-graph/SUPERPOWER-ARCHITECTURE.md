# Superpower Server — arsitektur melampaui daemon codegraph

Tujuan: server multi-agent untuk graph knowledge yang **terbukti** jauh di atas
daemon codegraph — arsitektur, algoritma inti, dan detail yang diperhitungkan.
Semua klaim harus berujung test/benchmark nyata.

## Baseline codegraph (yang harus dilampaui)

1 daemon/proyek, proxy stdio, Unix socket, 1 writer lock, query pool kecil
(default 2 direct), watchdog PPID/liveness, idle timeout, WAL SQLite.
Kelemahan terukurnya: tanpa admission control, tanpa fairness antar-agent,
tanpa konsistensi baca pasca-tulis, query pool tidak dipisah per kelas beban,
tanpa observabilitas beban, tanpa drain yang beradab.

## Prinsip desain (urutan prioritas)

1. **Keselamatan data di atas segalanya** — tidak ada beban yang boleh
   mengkorupsi store; lebih baik menolak (typed, retryable) daripada lambat.
2. **Baca tidak pernah menunggu tulis** — WAL snapshot isolation; writer
   tunggal; read pool terpisah.
3. **Tulis tidak pernah hilang** — antrian berbatas + persisten, group commit,
   idempotency dedup.
4. **Satu agent buruk tidak meracuni 49 lainnya** — fairness terukur.
5. **Setiap perilaku di bawah beban punya angka** — benchmark wajib, bukan
   klaim.

## Arsitektur

```
agent 1..50 ──proxy stdio──▶ Unix socket ──▶ Superpower Daemon
                                              │
   admission: token bucket/agent + global cap ┤
                                              ▼
                          scheduler (3 jalur, WFQ per-agent)
                 ┌───────────────┬────────────────┬───────────────┐
                 ▼               ▼                ▼               ▼
            jalur INTERAKTIF  jalur TULIS      jalur BERAT      jalur SYS
            query/get/path    log_event/apply  ingest/analytics metrics/health
            read pool N=8     writer tunggal   worker 1, cap    selalu <5ms
            (snapshot WAL)    + group commit   w/ preemption
```

### Komponen dan algoritma inti

1. **Admission control ganda**
   - Token bucket per-agent (rate + burst, dari config) → agent yang melebihi
     kuota mendapat `SERVER_BUSY {retry_after_ms}` typed, BUKAN antri tanpa
     batas.
   - Global cap: total in-flight ≤ 50 agent × kuota; overload global → tolak
     dengan prioritas (sys > interaktif > tulis > berat).

2. **Scheduler: Weighted Fair Queuing (Deficit Round-Robin)**
   - 3 jalur kelas beban; di dalam jalur, DRR per-agent dengan quantum tetap
     → fairness terbukti: agent A mengirim 10× lipat, agent B tetap dapat
     jatahnya dalam batas waktu terukur (diuji).
   - Deadline propagation: setiap request membawa deadline; yang kedaluwarsa
     sebelum dieksekusi → `DEADLINE_EXCEEDED` (tidak membuang kerja percuma).

3. **Jalur tulis: single writer + group commit**
   - Mutasi diserialkan ke satu writer (kebenaran), tapi digabung: writer
     mengumpulkan burst (maks 8 tulisan ATAU 2 ms, mana dulu) dalam SATU
     transaksi SQLite → throughput tulis naik berkali lipat di bawah badai,
     urutan audit tetap total, chain tetap valid.
   - Idempotency-key dedup di gerbang: retry agent aman, tulis ganda mustahil.
   - Write-ahead ke journal sebelum commit; crash di tengah → recover dari
     journal, bukan dari harapan.

4. **Jalur baca: snapshot + watermark**
   - Setiap commit menghasilkan watermark monoton. Read pool mengambil
     snapshot WAL terbaru; agent dapat meminta `min_watermark` untuk
     read-your-writes (penting untuk agent yang menulis lalu membaca).
   - Cache hasil query berkunci (verb, args, watermark) — invalidate otomatis
     saat watermark naik; TTL pendek sebagai pengaman kedua.

5. **Jalur berat: preemption + budget**
   - ingest/analytics berjalan di worker terpisah dengan titik preemption
     (cek cancel tiap batch) dan cap waktu/memori; tidak pernah menyentuh
     jalur interaktif.

6. **Session lease**
   - Setiap agent: session + heartbeat (default 30 s). Session mati → slot
     dibebaskan, request in-flight miliknya di-cancel, setengah-tulisannya
     di-rollback oleh writer (transaksi). Tidak ada slot bocor.

7. **Supervisi & drain**
   - Watchdog heartbeat event-loop (macet → restart terkontrol, bukan SIGKILL
     buta seperti codegraph #850).
   - `daemon stop`: berhenti menerima request baru → selesaikan in-flight
     dengan deadline → checkpoint WAL → exit 0. `daemon stop --force`:
     deadline 0, rollback in-flight, exit 2.
   - Lockfile atomik + protocol version handshake: proxy tua vs daemon baru →
     pesan upgrade yang jelas, bukan error aneh.

8. **Observabilitas (memberi makan web view)**
   - Metrik live per-agent: request count, latency histogram (p50/p95/p99),
     queue depth per jalur, watermark, error mix — endpoint `/api/serve/*`
     untuk webview; tanpa PII, tanpa isi payload.
   - Audit chain memuat actor per request (sudah ada) + session id.

9. **Detail yang diperhitungkan (attention to detail)**
   - Setiap error membawa `retryable` + `retry_after_ms` + `code` stabil.
   - Backoff guidance eksponensial dengan jitter deterministik (seeded).
   - Batas ukuran request/response eksplisit; partial result selalu bertanda
     `truncated: true`.
   - Kill-switch env untuk setiap optimasi (group commit, cache, jalur berat).
   - Determinisme test: clock + RNG + sleep injektable; badai 50-agent
     direproduksi deterministik di CI.

## Bukti wajib (gate penerimaan)

| Klaim | Bukti |
|---|---|
| 50 agent campuran semua op, tanpa lag | benchmark: p95 per jalur di bawah target tertulis, nol timeout internal |
| Overload aman | antrian penuh → SERVER_BUSY typed, nol crash, chain verify valid setelahnya |
| Fairness | agent spam 10× → agent lain kehilangan <20% throughput |
| Group commit | throughput tulis burst ≥3× vs tanpa group commit, audit total-order |
| Read-your-writes | tulis→baca min_watermark selalu melihat tulisannya |
| Crash safety | kill -9 di tengah burst → restart → nol kehilangan commit, journal replay terbukti |
| Session leak | heartbeat mati → slot bebas, terukur |
| Drain | stop beradab: nol request terputus tanpa respons |

## Perbandingan target vs codegraph daemon

| Dimensi | codegraph | kita |
|---|---|---|
| Admission control | tidak ada | token bucket/agent + global cap |
| Fairness | tidak ada | WFQ/DRR per-agent, teruji |
| Write scaling | writer lock | writer tunggal + group commit |
| Konsistensi baca | implisit | watermark + read-your-writes |
| Beban berat | — | jalur terpisah + preemption |
| Session mgmt | refcount + idle | lease + heartbeat + auto-release |
| Drain | idle timeout | graceful drain + force |
| Observabilitas | status dasar | histogram per-agent per jalur |
| Recovery crash | heal WAL | journal replay + chain verify |
