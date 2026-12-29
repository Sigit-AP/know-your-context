# Institutional benchmark head-to-head: know-your-soul vs Graphify

**Tanggal:** 2026-10-27 (UTC) · **SUB-82** · Tanpa AI, semua angka dari run nyata.

## Metodologi

Harness yang SAMA PERSIS untuk kedua subjek: `bench/institutional/run.py`
(gaya LDBC Graphalytics / GAPBS) diimpor apa adanya oleh runner Graphify
(`/tmp/graphify-bench/run_graphify.py`) — dataset, seed, referensi networkx,
matcher (exact / equivalence / epsilon), jumlah repeat (median of 3), dan batas
ukuran (max_n=512, BC exact ≤256, cycles ≤12) identik dengan run yang
menghasilkan `bench/institutional/results/institutional-latest.json`. Hanya
adapter "ours_*" yang diganti dengan ekuivalen Graphify.

- **Subjek KITA:** know-your-soul @ `452b0bb` — hasil resmi
  `bench/institutional/results/institutional-latest.json` (run: `python bench/institutional/run.py`, exit 0, **8/8 PASS**, bfs/sssp SKIP).
- **Subjek GRAPHIFY:** `/root/src/graphify` @ 0.9.91 via `PYTHONPATH` (tanpa
  editable install → nol tulisan ke repo manapun).
- **Env Graphify:** venv terpisah `/tmp/graphify-bench/venv` (Python 3.14.9,
  networkx 3.7 — sama dengan referensi harness, numpy 2.5.4,
  graspologic-native 1.3.1).

### Perintah + exit code (bukti run)

```
# KITA (hasil resmi, sudah ada):
python bench/institutional/run.py            # exit 0 — SCORE: 8/8 available kernels PASS correctness

# GRAPHIFY:
python3 -m venv /tmp/graphify-bench/venv && \
  /tmp/graphify-bench/venv/bin/pip install -q networkx numpy graspologic-native   # exit 0
PYTHONPATH=/root/src/graphify /tmp/graphify-bench/venv/bin/python \
  /tmp/graphify-bench/run_graphify.py        # exit 0 — louvain PASS 11/11 dataset
```

Output mentah Graphify: `/tmp/graphify-bench/graphify-results.json`.

## 1. Permukaan algoritmik (dari baca kode `/root/src/graphify/graphify/`)

| Kernel harness | KITA | GRAPHIFY |
|---|---|---|
| pagerank | **PASS** (implementasi sendiri, fixed-64-iter) | **NOT-AVAILABLE** — tidak ada PageRank di manapun; `callflow_html.py` hanya *membaca* atribut `pagerank` yang sudah jadi |
| wcc | **PASS** (implementasi sendiri) | **NOT-AVAILABLE** — tidak ada komputasi connected-components |
| cdlp | **PASS** (HANP-style deterministic LPA) | **NOT-AVAILABLE** — tidak ada label propagation |
| lcc | **PASS** (`analytics.algorithms.compute_clustering`) | **NOT-AVAILABLE** — tidak ada clustering coefficient |
| tc | **PASS** (triangle counting sendiri) | **NOT-AVAILABLE** — tidak ada triangle counting |
| louvain | **PASS** (Louvain local-moving deterministik sendiri) | **AVAILABLE** — `cluster.cluster()`: Leiden (graspologic_native/Rust, seed=42) → fallback networkx Louvain (seed=42, threshold=1e-4, max_level=10) |
| bc | **PASS** (Brandes eksak sendiri, directed) | **PARTIAL** — delegasi `nx.betweenness_centrality` pada graf **tak-berarah** di dalam `analyze.suggest_questions` (eksak untuk n≤1000); bukan kernel standalone |
| cycles | **PASS** (enumerasi simple-cycle sendiri, diguard) | **PARTIAL** — `find_import_cycles`: `nx.simple_cycles` pada **proyeksi file-level** (hanya relasi `imports_from`/`re_exports`, `length_bound=5`, cap `top_n`); unit analisis berbeda |
| bfs | SKIP (tidak ada entrypoint publik; `_bfs_distances` privat) | **PARTIAL** — `affected.affected_nodes`: BFS domain (reverse, filter relasi, depth≤2); bukan BFS generik |
| sssp | SKIP (read-model tanpa bobot edge) | **PARTIAL** — `serve.py`/`cli.py` `path` = `nx.shortest_path` (unweighted); tidak ada SSSP berbobot |

**Skor permukaan:** KITA 8/10 kernel institutional dengan implementasi sendiri
(semua PASS correctness vs networkx). GRAPHIFY 1/10 implementasi sendiri
(louvain, via Leiden) + 4 PARTIAL (semuanya delegasi inline ke networkx atau
algoritme domain-spesifik) + 5 NOT-AVAILABLE.

## 2. Head-to-head kernel yang bisa dibandingkan: LOUVAIN

Matcher identik: exact-cover di semua dataset + equivalence vs
`nx.community.louvain_communities(seed=0)` pada dataset bertag
`unambiguous-partition` + determinisme (2 run byte-identik). Modularitas
partisi dihitung ulang dengan networkx untuk kedua subjek.

| Dataset | n | KITA correctness | KITA ms | GRAPHIFY correctness | GRAPHIFY ms | Q (partisi graphify) | Pemenang waktu |
|---|---|---|---|---|---|---|---|
| path3 | 3 | pass | 0.078 | pass (property-only) | 0.284 | 0.0000 | KITA |
| diamond | 4 | pass | 0.152 | pass (property-only) | 0.285 | 0.0000 | KITA |
| two_triangles_bridge | 6 | pass (equiv) | 0.179 | pass (equiv) | 0.308 | 0.3571 | KITA |
| star9_bidir | 9 | pass | 0.132 | pass (property-only) | 0.389 | 0.0000 | KITA |
| directed_cycle6 | 6 | pass | 0.170 | pass (property-only) | 0.305 | 0.1667 | KITA |
| two_cycles_shared_node | 5 | pass | 0.142 | pass (property-only) | 0.280 | 0.1111 | KITA |
| disconnected3 | 6 | pass | 0.163 | pass (property-only) | 0.255 | 0.4444 | KITA |
| cliques_4x5 | 20 | pass (equiv) | 0.423 | pass (equiv) | 1.821 | 0.7500 | KITA |
| erdos_n64_m192_s11 | 64 | pass | 5.785 | pass (property-only) | 6.296 | 0.3197 | KITA |
| erdos_n256_m1024_s12 | 256 | pass | 48.669 | pass (property-only) | 19.722 | 0.3211 | **GRAPHIFY 2.5x** |
| erdos_n512_m2048_s13 | 512 | pass | 150.151 | pass (property-only) | 39.548 | 0.3198 | **GRAPHIFY 3.8x** |

Correctness: **seri** — kedua subjek PASS di 11/11 dataset (exact-cover +
deterministik + equivalence pada 2 dataset unambiguous; partisi Graphify pada
`two_triangles_bridge` = `{a,b,c}|{d,e,f}` persis seperti pin Q=5/14).

Performa: KITA lebih cepat di graf kecil (overhead konversi + FFI
graspologic_native mendominasi), GRAPHIFY lebih cepat mulai n≈256 (Leiden Rust
vs Louvain pure-Python kita) — 3.8x pada n=512.

Fallback check (informasional): tanpa graspologic, `cluster()` jatuh ke
networkx Louvain seed=42 — equivalence pada kedua dataset unambiguous tetap
`True` (0.40 ms / 1.17 ms).

## 3. Kernel PARTIAL Graphify — probe jujur

**BC (delegasi undirected).** Menjalankan persis panggilan yang Graphify
lakukan (`nx.betweenness_centrality(G_undirected)`, eksak untuk n≤1000) pada 10
dataset ≤256: cocok dengan referensi directed GAPBS **hanya** pada graf
simetris (`star9_bidir`, `cliques_4x5`); **mismatch pada 8/10 dataset**
asimetris — beda semantik by construction, bukan bug. Waktu ≈ referensi
(memang library yang sama; mis. erdos_n256: 198.6 ms vs ref 167.5 ms).
Pemenang: **KITA** (kernel BC directed eksak yang benar vs tidak ada kernel).

**Cycles (proyeksi file-level).** `find_import_cycles` pada dataset benchmark:
**0 cycle ditemukan di semua 7 dataset kecil — termasuk `directed_cycle6` dan
`two_cycles_shared_node` yang punya cycle nyata** — karena proyeksi hanya
memakai relasi `imports_from`/`re_exports` + atribut `source_file` yang tidak
ada di dataset. Inti enumerasinya pun `nx.simple_cycles` (= referensi itu
sendiri). Pemenang: **KITA**.

**BFS/SSSP.** Kedua pihak tidak punya kernel institutional: kita SKIP jujur;
Graphify punya BFS domain (`affected_nodes`) dan shortest-path unweighted
delegasi networkx (fitur produk `graphify path`, bukan kernel benchmark).
Seri — tidak ada yang bisa di-skor.

## 4. Dependensi Graphify untuk kernelnya

- `louvain` (satu-satunya kernel sendiri): **graspologic-native 1.3.1** (wheel
  Rust, ekstra `leiden` opsional di pyproject; untuk py<3.13 pakai
  `graspologic` penuh yang menarik numba/umap — dihindari Graphify dengan
  impor langsung `graspologic_native`). Tanpa itu → fallback networkx Louvain
  (tetap benar, tetap deterministik seed=42, tetap PASS equivalence — terukur
  di fallback check). `networkx>=3.4` wajib sebagai struktur graf.
- `bc`/`cycles`/`sssp` (partial): murni delegasi networkx — tidak ada dep
  tambahan, karena memang tidak ada implementasi sendiri.
- Catatan: `analyze.py` mengimpor `graphify.detect` (modul deteksi 130 KB);
  untuk probe cycles dibutuhkan, berjalan tanpa tree-sitter di venv minimal.

## 5. Kesimpulan

- **Permukaan algoritmik:** KITA jauh lebih luas — 8/10 kernel institutional
  terimplementasi & terverifikasi vs networkx; Graphify 1/10 (community
  detection) + delegasi inline. PageRank, WCC, CDLP, LCC, TC sama sekali tidak
  ada di Graphify.
- **Head-to-head satu-satunya kernel irisan (louvain):** correctness seri
  (11/11 PASS kedua pihak, matcher identik); performa Graphify menang di
  skala ≥256 node berkat Leiden-Rust (3.8x @ n=512), KITA menang di graf
  kecil.
- **Kualitas data Graphify yang PARTIAL:** BC-nya salah-semantik untuk graf
  berarah (undirected), cycle detector-nya bukan node-level — keduanya
  sah sebagai fitur produk Graphify, tapi tidak lulus definisi kernel
  GAPBS/Graphalytics.

## Artefak

- Runner + hasil mentah: `/tmp/graphify-bench/run_graphify.py`,
  `/tmp/graphify-bench/graphify-results.json` (exit 0)
- Hasil resmi kita: `bench/institutional/results/institutional-latest.{json,md}`
- Repo kita tidak diubah (git status bersih dari run ini); repo Graphify tidak
  ditulis sama sekali (PYTHONPATH, bukan editable install).
