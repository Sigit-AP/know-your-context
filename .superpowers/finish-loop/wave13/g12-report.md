# G12 scoring report — wave13

**Run dir:** `.superpowers/finish-loop/wave13/g12-run/`
**Scorer:** `bench/competitive/runners/l1_baseline.py report` (exit 0)
**Source rows:** 6 verified G11 rows from `wave12/g11/` (3 kyc, 3 graphify)

## Verdict table (L1, PARSIAL)

| metric | kyc median [min–max] | graphify median [min–max] | vs graphify | vs codegraph |
|---|---|---|---|---|
| ingest_artifact_mb | 1.633 [1.633–1.633] | 0.6849 [0.6849–0.6849] | SETARA | BELUM TERUKUR |
| ingest_peak_rss_mb | 80.16 [80.04–80.18] | 69.38 [69.36–69.58] | KALAH | BELUM TERUKUR |
| ingest_wall_s | 3.099 [2.964–3.528] | 7.113 [6.487–7.316] | MENANG | BELUM TERUKUR |
| query_all_p50_ms | — | — | BELUM TERUKUR | BELUM TERUKUR |
| query_error_rate | 0.1 [0.1–0.1] | 0.2 [0.2–0.2] | MENANG | BELUM TERUKUR |
| query_peak_agg_rss_mb | 38.88 [38.85–38.96] | 45.92 [45.88–45.97] | SETARA | BELUM TERUKUR |
| query_sigkill | 0 [0–0] | 0 [0–0] | SETARA | BELUM TERUKUR |
| solo_w1_p50_ms | — | — | BELUM TERUKUR | BELUM TERUKUR |
| w1_hit_rate | 0.8333 [0.8333–0.8333] | 0.6667 [0.6667–0.6667] | MENANG | BELUM TERUKUR |
| w2_hit_rate | 0 [0–0] | 0 [0–0] | SETARA | BELUM TERUKUR |

## Mechanical verification

Recomputed medians from raw ledger rows for all 10 metrics × 2 products (kyc, graphify).
**All 20 recomputed medians match scorer output exactly** (0 mismatches).

Verification method: independent Python recomputation of `median()` over the same
`metric_value()` extraction logic, compared against `parsial-verdict-L1.json`.

## Data defects recorded (not fixed)

- **Repetition field:** every row's `repetition` field is `1` (should be 1/2/3).
  The `run_id` suffix (`-r1`/`-r2`/`-r3`) correctly distinguishes reps, so ledger keys
  are unique and scoring is unaffected (median over rows per product).
- **codegraph:** no rows (host-blocked, Node 26 vs required 20–24). Empty ledger
  → scorer produces BELUM TERUKUR for all codegraph cells. This is the honest outcome.

## Improvement-ledger findings

- **vs graphify:** 2 findings emitted to `improvement-ledger-graphify.jsonl`
  - `F-g11w12-graphify-ingest_peak_rss_mb` — KALAH (kyc 80.16 MB vs graphify 69.38 MB)
  - `F-g11w12-graphify-ingest_artifact_mb` — SETARA but kyc nominally behind (kyc 1.633 MB vs graphify 0.685 MB)
- **vs codegraph:** 0 findings (all cells BELUM TERUKUR; no `improvement-ledger-codegraph.jsonl` emitted)

## Scorer run evidence

- exit code: 0
- stderr: empty
- stdout: see `g12-run/stdout.txt` (full verdict JSON printed by scorer)

## Files written under wave13/

```
PARSIAL-verdict-L1.md  (1998 bytes)
improvement-ledger-graphify.jsonl  (8005 bytes)
ledger-codegraph.jsonl  (0 bytes)
ledger-graphify.jsonl  (25821 bytes)
ledger-kyc.jsonl  (25267 bytes)
parsial-verdict-L1.json  (11030 bytes)
run-manifest.json  (903 bytes)
stderr.txt  (0 bytes)
stdout.txt  (5519 bytes)
```
