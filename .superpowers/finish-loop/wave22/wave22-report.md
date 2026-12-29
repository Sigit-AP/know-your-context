# Wave 22 L1 Refresh Report (g22w22)

**Scope:** products `kyc` and `graphify`, level L1, 3 clean repetitions each = 6 cells, strictly serial.
**Cell order (predeclared):** kyc rep1 → graphify rep1 → kyc rep2 → graphify rep2 → kyc rep3 → graphify rep3.
**codegraph:** NOT attempted — host-blocked (Node 26.x present, codegraph requires Node 20–24). Blocked cell recorded; no codegraph numbers appear anywhere in this report and no graphify number is mixed with codegraph.
**Harness:** `/root/.hermes/cache/scratch/stress3/harness_final.py` sha256 `c890c361…9371` (pin verified, matches expected).
**Freeze:** HEAD `4064f32e9e79abe3ca0e9195f4373511894faf60`, dirty tree (20 modified tracked files), dirty-content digest sha256 `c5be35c24ed30ee619154e30c885d5c0f8c446e0d5490d612386a4de70fc99d5` — see `wave22/freeze.json`.
**Corpus:** wave8 fanout, tree sha enforced by harness (`2c6702d0…ba81e`); per-cell corpus rehash passed in every row.
**Contamination:** NONE. Idle preflight (no project pytest/python/node processes, no src/tests .py writes in last 15 min) re-run before EACH of the 6 cells; all 6 passed clean. No cell flagged CONTAMINATED; no abort.
**Measurement mode:** real (`STRESS3_NO_MEASURE` unset). Attempt ids `g22w22-<product>-r<N>-a1`.

## Per-cell results

| # | Product | Rep | Run ID | Exit | Ingest wall (s) | Peak RSS (MB) | Artifact (B) | Query p50 raw (ms) | Queries | Query errors | Contaminated |
|---|---------|-----|--------|------|-----------------|---------------|--------------|--------------------|---------|--------------|--------------|
| 1 | kyc | 1 | g22w22-kyc-r1 | 0 | 2.795886 | 64.957 | 757,760 | 647.574 | 10 | 1 | no |
| 2 | graphify | 1 | g22w22-graphify-r1 | 0 | 6.332252 | 69.809 | 718,185 | 826.594 | 10 | 2 | no |
| 3 | kyc | 2 | g22w22-kyc-r2 | 0 | 2.821845 | 64.406 | 765,952 | 601.864 | 10 | 1 | no |
| 4 | graphify | 2 | g22w22-graphify-r2 | 0 | 8.280394 | 69.855 | 718,185 | 992.786 | 10 | 2 | no |
| 5 | kyc | 3 | g22w22-kyc-r3 | 0 | 2.819785 | 65.453 | 757,760 | 661.932 | 10 | 1 | no |
| 6 | graphify | 3 | g22w22-graphify-r3 | 0 | 7.142645 | 69.777 | 718,185 | 1,001.372 | 10 | 2 | no |

Artifact bytes verified directly against on-disk files (`stat`): kyc.sqlite3 = 757,760 B; graphify-out/graph.json = 718,185 B (matches `ingest.artifact_mb` × 2²⁰ exactly).

Query p50 is reported RAW above but scored as **BELUM TERUKUR** per the established rule (error_count > 0 in every cell: kyc 1/10 — the known `q-l1-w1-crossfile-agentic-conversation` `no_root` error; graphify 2/10). Scorer returns null for `query_all_p50_ms`/`solo_w1_p50_ms`; verdict BELUM TERUKUR for both products.

## Per-product medians + observed bands

| Product | Metric | Median | Min | Max |
|---------|--------|--------|-----|-----|
| kyc | ingest_wall_s | **2.819785** | 2.795886 | 2.821845 |
| kyc | ingest_peak_rss_mb | **64.957** | 64.406 | 65.453 |
| kyc | artifact bytes | **757,760** | 757,760 | 765,952 |
| kyc | query p50 | BELUM TERUKUR (errors>0) | — | — |
| graphify | ingest_wall_s | **7.142645** | 6.332252 | 8.280394 |
| graphify | ingest_peak_rss_mb | **69.809** | 69.777 | 69.855 |
| graphify | artifact bytes | **718,185** | 718,185 | 718,185 |
| graphify | query p50 | BELUM TERUKUR (errors>0) | — | — |

### Mechanical median verification (python `statistics.median` over raw rows)

```
kyc      wall sorted [2.795886417996371, 2.8197853379824664, 2.8218454819871113] -> median 2.8197853379824664 == scorer 2.8197853379824664  MATCH
kyc      rss  sorted [64.40625, 64.95703125, 65.453125]                          -> median 64.95703125        == scorer 64.95703125         MATCH
kyc      art  sorted [757760, 757760, 765952]                                    -> median 757760             == scorer (0.72265625 MiB)    MATCH
graphify wall sorted [6.332252021005843, 7.142645074985921, 8.280393551976886]   -> median 7.142645074985921  == scorer 7.142645074985921   MATCH
graphify rss  sorted [69.77734375, 69.80859375, 69.85546875]                     -> median 69.80859375        == scorer 69.80859375         MATCH
graphify art  sorted [718185, 718185, 718185]                                    -> median 718185             == scorer (0.6849… MiB)       MATCH
```

All six printed medians mechanically verified against `bench/competitive/runners/l1_baseline.py::score_ledgers` run on the `g22w22`-prefixed ledger rows only (6 rows). Scored output: `wave22/g12/scored-g22w22.json`; filtered ledger: `wave22/g12/ledger-g22w22.jsonl`.

## Deltas

### vs wave12 baseline (g11w12)

| Metric | wave12 | wave22 | Delta |
|--------|--------|--------|-------|
| kyc ingest_wall_s median | 3.098721 | 2.819785 | **−0.278936 s** (faster) |
| kyc peak RSS median (MB) | 80.16 | 64.957 | **−15.20 MB** (F1 memory fix confirmed in full run) |
| graphify ingest_wall_s median | 7.113120 | 7.142645 | +0.029525 s (within noise band 0.83 s) |
| graphify peak RSS median (MB) | 69.38 | 69.809 | +0.43 MB |

### vs post-change probes

| Probe | Probe value | wave22 median | Delta |
|-------|-------------|---------------|-------|
| F1 RSS 3-rep median (f1-w20-r{1,2,3}) | 64.81 MB | 64.957 MB | +0.15 MB (consistent) |
| F2 artifact | 880,640 B | 757,760 B | −122,880 B (probe measured a different artifact arrangement; both far under gate) |

## Verdict-relevant checks

- **F1 verdict boundary:** kyc RSS median 64.957 MB ≤ 79.38 MB boundary → **PASS**. vs graphify wave12 baseline 69.38 MB: scorer verdict on fresh rows = **SETARA** (kyc 64.957 vs graphify 69.809, within tolerance).
- **F2 gate:** kyc artifact median 757,760 B ≤ 1,488,978 B → **PASS**.
- **codegraph separation:** codegraph remains host-blocked (Node 26 vs required 20–24); the blocked cell is explicitly recorded and no codegraph column appears in any comparison. Graphify numbers stand alone.
- **Query metrics:** BELUM TERUKUR both products (error_count > 0), consistent with wave12 (same kyc 1/10 `no_root` error and graphify 2/10 pattern).

## Scorer verdicts (kyc vs graphify, fresh rows)

ingest_wall_s **MENANG** (2.82s vs 7.14s) · ingest_peak_rss_mb **SETARA** · ingest_artifact_mb **SETARA** · query_all_p50_ms **BELUM TERUKUR** · solo_w1_p50_ms **BELUM TERUKUR** · query_peak_agg_rss_mb **SETARA** · w1_hit_rate **MENANG** (0.833 vs graphify lower) · w2_hit_rate **SETARA** · query_error_rate **MENANG** · query_sigkill **SETARA**.

## Artifacts

- `wave22/freeze.json` — HEAD, dirty digest, harness pin, preflight result
- `wave22/g11/{kyc,graphify}-rep{1,2,3}.{meta,stdout.jsonl,stderr}` — per-cell evidence (wave12 layout)
- `wave22/g12/scored-g22w22.json` — scorer output on filtered rows
- `wave22/g12/ledger-g22w22.jsonl` — the 6 filtered ledger rows
- `wave22/wave22-report.md` — this report
