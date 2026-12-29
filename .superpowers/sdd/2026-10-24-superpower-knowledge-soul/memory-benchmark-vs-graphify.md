# Memory Benchmark: Know Your Soul vs Graphify (SUB-83)

Tanggal run: 2026-10-27 · Repo HEAD: `452b0bb6dc8f2c0539da96c7ed301f2d930be244` · Produk: know-your-soul 0.1.0 · Semua angka dari run nyata (exit code 0), tanpa LLM di mana pun.

## Tabel utama

| Metrik | Graphify (publikasi) | KITA (run nyata) | Verdict |
|---|---|---|---|
| LOCOMO recall@10 (n=300) | **0.497** (graph-expand); BM25 0.362; supermemory 0.149; mem0 0.048 | **0.5433** federated (produk apa adanya); 0.5900 global-diagnostic; anchor BM25 kami 0.5100 | **DI ATAS Graphify** (+4,6 poin), dengan caveat metodologi di bawah |
| LOCOMO recall@10 (full evaluable, n=1982) | — (mereka hanya n=300) | **0.5419** federated; 0.5969 global-diagnostic; anchor BM25 0.5121 | di atas angka headline Graphify |
| LOCOMO QA accuracy | 45.3% | **TIDAK APPLICABLE** | butuh LLM reader+judge — di luar boundary no-AI; tidak kami karang |
| LongMemEval-S | 76% QA / 0.844 recall@10 | **TIDAK APPLICABLE** | QA butuh LLM; recall@10-nya prinsipnya bisa diukur tapi di-scope-out operator |
| ERPNext cross-tool key-fact coverage | 82.0% vs grep 70.8% (n=6) | Tidak replikabel (lihat bawah); konstruk-ekuivalen pada korpus kami: **0.4312** (24 kasus) | tidak comparable langsung |
| Graph build LLM credits | $0 | **$0** (setara — import kami murni log_event deterministik) | setara |

## Metodologi PERSIS (rekonstruksi terdokumentasi)

Harness Graphify (`memory/runner.py`, `crosstool/run.py`) **tidak dipublikasikan** — diverifikasi 2026-10-27: tidak ada di clone lokal `/root/src/graphify` (branch v8, HEAD 10130e7) maupun di tree GitHub Graphify-Labs/graphify; hanya `BENCHMARKS.md` yang mendeskripsikannya. Maka kriteria berikut adalah rekonstruksi eksplisit:

- **Dataset**: `locomo10.json` dari `snap-research/locomo` (raw.githubusercontent.com), diunduh 2026-10-27 ke `/tmp/locomo/locomo10.json`, **pinned sha256 `79fa87e90f04081343b8c8debecb80a9a6842b76a7aa537dc9fdf651ea698ff4`** (diverifikasi ulang setiap run; mismatch → exit 1).
- **Unit retrieval**: satu kandidat = satu dialog turn (`dia_id`), granularitas yang sama dengan field `evidence` LOCOMO. 5882 turn, 10 percakapan.
- **Query**: teks `question` verbatim (maks 148 char < batas kontrak 512 — tidak ada truncasi).
- **Hit@10**: ≥1 dari top-10 node ter-retrieve memetakan ke `dia_id` di daftar `evidence` pertanyaan (any-hit; varian all-evidence juga dilaporkan: federated 0.4490).
- **Sampel n=300**: Graphify `--n 300` tidak mempublikasikan pemilihan 300-nya. Kami laporkan dua-duanya: sampel deterministik `random.Random(83).sample(300)` dari 1982 QA yang punya evidence, DAN full set (n=1982). Keduanya konsisten (0.5433 vs 0.5419).
- **Sistem yang diukur**:
  - `kys_federated` — **produk apa adanya**: setiap turn ditulis lewat `KnowledgeService.log_event`, dipublish lewat `GraphProjector.rebuild`, dirank dengan `LexicalIndex.from_graph_nodes(...).rank(query_terms(question))` — index yang sama persis dengan yang dipakai `KnowledgeService.query` (service.py:743). Sanity check: **12/12 top-10 identik** antara `service.query` penuh (routing direct → traversal → budget) dan ranking index (ledger `sanity_query_vs_index`).
  - `kys_global_diagnostic` — gabungan node terpublish dalam satu index. **Bukan topologi yang didukung produk** (lihat temuan F-bench-1); hanya untuk mengisolasi kualitas index dari cap artefak. Accelerator postings diverifikasi ekuivalen exact dengan `LexicalIndex.rank` (25/25 pertanyaan, ledger).
  - `bm25_anchor` — Okapi BM25 stdlib (k1=1.5, b=0.75) di atas teks turn yang sama, kriteria hit sama. Jangkar komparabilitas.

## Temuan produk nyata (hasil benchmark, bukan opini)

1. **F-bench-1 — Skala**: `ARTIFACT_MAX_BYTES = 64 KiB` (projection.py:122) + write-side publish-capacity guard menolak write ke-43 (estimate 63555B > guard 62259B). Satu store produk menampung ±40 turn LOCOMO. Maka pengukuran memakai **184 shard store independen** (32 turn/shard, graph.json maks 26.874B) — topologi scale-out yang memang didukung — dengan merge ranking per-shard memakai ordering produk `(-score, -field_rank, node_id)`. Caveat: IDF dihitung per-shard (artefak federasi; global-diagnostic mengukur tanpa artefak ini: +5,5 poin).
2. **F-bench-2 — Quarantine false-positive**: secret-scan fail-closed saat publish meng-karantina **95 dari 5882 turn (1,6%)** teks percakapan biasa (contoh: turn berisi ucapan biasa "Hey Jon, congrats on the fair!..." dari Gina). 94/1982 QA (4,7%) punya ≥1 evidence turn ter-karantina → miss paksa. Ini perilaku keamanan produk yang bekerja sesuai desain, tapi punya biaya recall nyata pada korpus percakapan. Tercatat per-node di `/tmp/kys-locomo/build_manifest.json`.
3. **F-bench-3 — Label cap 256 char**: `ENRICHED_SUMMARY_MAX_LENGTH = 256`; 339/5882 turn (5,8%) terpotong di read model. Produk apa adanya; tidak diubah.
4. **Per-kategori (federated, full n=1982)**: cat1 multi-hop 0.5177 · cat2 single-hop 0.5732 · cat3 temporal **0.3152** (terlemah — wajar untuk retrieval leksikal murni) · cat4 open-domain 0.5684 · cat5 adversarial 0.5314.

## Caveat komparabilitas (jujur)

- Kriteria hit persis Graphify tidak dipublikasi. Bukti ketidakpastian: anchor BM25 kami pada kriteria kami = **0.5121**, sedangkan BM25 publikasi mereka = 0.362 pada harness mereka. Selisih ini menunjukkan sample/chunking/kriteria mereka berbeda dari rekonstruksi kami, jadi "di atas/di bawah" terhadap 0.497 membawa ketidakpastian metodologi. Perbandingan paling bersih adalah **intra-run pada kriteria identik**: KYS federated 0.5419 vs BM25 0.5121 (+3,0 poin) dan KYS global 0.5969 (+8,5 poin) — index produk mengalahkan BM25 pada data dan kriteria yang sama.
- Kami **tidak** menjalankan mem0/supermemory — angka mereka adalah klaim Graphify, dikutip apa adanya.

## ERPNext cross-tool: kenapa tidak direplikasi

Tiga alasan: (1) harness `crosstool/run.py` + 6 pertanyaan ter-grade + gold key-facts tidak dipublikasikan; (2) harness men-drive coding agent Claude Opus 14-turn — LLM-bound, di luar boundary no-AI kami; (3) butuh checkout ERPNext ~1M LOC. Sebagai gantinya, konstruk **ekuivalen-bukan-identik**: key-fact coverage (rubric terms) atas respons query produk pada korpus frozen kami sendiri (bench/cases.json, 24 kasus, query via jalur produk `bench/run.py`): **mean coverage 0.4312** (exit 0, ledger `keyfact-latest.json`; routing ranked 24/24; 5 kasus coverage 0.0 — debt kualitas retrieval NL yang sudah diketahui board sejak wave 1).

## Reproduksi

```bash
cd /root/know-your-soul
.venv/bin/python bench/memory/run.py download   # exit 0 — pin sha256 terverifikasi
.venv/bin/python bench/memory/run.py build      # exit 0 — 184 shard, 5882 turn, ~110s
.venv/bin/python bench/memory/run.py run        # exit 0 — 1982 QA, ~474s, sanity 12/12
.venv/bin/python bench/memory/run.py keyfact    # exit 0 — 24 kasus
```

## Bukti (exit codes & artefak)

| Langkah | Exit | Artefak |
|---|---|---|
| download (pin sha256) | 0 | `/tmp/locomo/locomo10.json` |
| build (product path) | 0 | `/tmp/kys-locomo/` (184 store + manifest) |
| run LOCOMO | 0 | `bench/memory/results/locomo-2026-10-27T175435Z.json` + `locomo-latest.json` |
| keyfact ekuivalen | 0 | `bench/memory/results/keyfact-2026-10-27T174859Z.json` + `keyfact-latest.json` |

Harness: `bench/memory/run.py` (baru, tidak mengubah `src/`; `git status`: hanya `bench/memory/` untracked; tidak ada commit).
