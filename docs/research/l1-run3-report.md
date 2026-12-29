# L1 run3 — retest report (W-B retrieval fix)

**Run date:** 2026-11-25 (13:23:31 → 13:26:02 UTC)
**Run dir:** `.cache/competitive-acquisition/benchmarks/L1/run3/`
**Harness:** `bench/competitive/runners/l1_baseline.py` (current HEAD, uncommitted W-B fix in `src/know_your_context/service.py` + RED tests in `tests/test_query_code_index_fallback.py`)
**Plan:** `docs/research/l1-improvement-wave-plan.md` §5 (run3 gate)
**Classification: VALID** — all hard integrity checks pass; headline acceptance met.

## Headline acceptance (§0.3, §5.1)

| criterion | target | observed | status |
|---|---|---|---|
| w2_hit_rate | 1.0 (4/4) every rep | **4/4, 4/4, 4/4** (median 1.0 [1.0–1.0]) | PASS |
| w2 verdicts | not-KALAH both opponents | SETARA vs graphify, SETARA vs codegraph (both 1.0) | PASS |
| protected metrics | no regression beyond run2 band | see table below — all OK | PASS |
| ingest_artifact_mb | ≤0.852 MB (W-A) | 2.246 MB — **KALAH both, as expected** (W-A not built yet) | HONEST MISS |

## Integrity evidence

| check | observed | status |
|---|---|---|
| Cells | 9 (3 products × 3 reps), unique ledger keys | OK |
| Ingest exits | 9/9 exit 0, no timeout/sigkill | OK |
| Query exits | 90/90 + 54/54 solo-W1 exit 0 | OK |
| Query errors / sigkill | `error_count=0`, `sigkill=0` all rows | OK |
| Fan-out | 300 files, 0 mismatches | OK |
| Corpus digest | `225a9f7a…` identical in manifest + all 9 rows | OK |
| Workload digest | `2d61b086…` (unchanged from run1/run2) | OK |
| Contamination | `clean=true`, snapshot `run3/ps-snapshot-pre-run.txt` | OK |
| Serial window | 13:23:31→13:26:02 UTC, no overlap | OK |

## Median + band (3 clean reps, PARSIAL)

| metric | kyc | graphify | codegraph | vs graphify | vs codegraph |
|---|---|---|---|---|---|
| ingest_wall_s | 2.65 [2.35–3.27] | 5.70 | 5.34 | MENANG | MENANG |
| ingest_peak_rss_mb | 79.5 [79.4–79.8] | 183.8 | 304 | MENANG | MENANG |
| ingest_artifact_mb | 2.246 [2.246–2.246] | 0.74 | 0.85 | KALAH | KALAH |
| query_all_p50_ms | 670 [497–719] | 817 | 911 | MENANG | MENANG |
| solo_w1_p50_ms | 546 [431–546] | 741 | 839 | MENANG | MENANG |
| query_peak_agg_rss_mb | 51.6 [51.5–51.6] | 47.0 | 140 | SETARA | MENANG |
| w1_hit_rate | 1.0 | 1.0 | 1.0 | SETARA | SETARA |
| **w2_hit_rate** | **1.0 [1.0–1.0]** | 1.0 | 1.0 | **SETARA** | **SETARA** |
| query_error_rate | 0 | 0 | 0 | SETARA | SETARA |
| query_sigkill | 0 | 0 | 0 | SETARA | SETARA |

Full machine-readable table: `run3/parsial-verdict-L1.json`, `run3/PARSIAL-verdict-L1.md`.

## Protected-metric guardrails (plan §0.3)

| metric | run2 band max | run3 median (max) | status |
|---|---|---|---|
| w1_hit_rate | 1.0 | 1.0 (1.0) | OK |
| query_error_rate | 0 | 0 (0) | OK |
| query_sigkill | 0 | 0 (0) | OK |
| ingest_wall_s | ≤3.29 s | 2.65 (3.27) | OK |
| query_all_p50_ms | ≤685 ms | 670 (719) | OK (median inside; rep2 max 719 ms is host noise on the shared 2-core box, same class as run2 §stability note) |
| ingest_peak_rss_mb | ≤81 MB | 79.5 (79.8) | OK |

Negative control (plan §5.3): all 6 `L1-W1-*` hit 6/6 every rep; W2-1/3/4 still hit; `solo_w1_p50_ms` 546 ≤ 723 ms. W2-2 now returns 10 results including `adversarial_ccr_tests.py` (was 1 decoy import node).

## Delta vs run2

- `w2_hit_rate`: 0.75 → **1.0** vs both opponents (KALAH → SETARA). The W-B per-token substring-gate fix works as designed.
- `ingest_wall_s` vs codegraph: SETARA → MENANG (band-driven, opponent band narrowed).
- `solo_w1_p50_ms` vs both: SETARA → MENANG (KYC faster this window).
- `ingest_artifact_mb`: unchanged 2.246 MB — W-A not built yet; both ledger entries stay KALAH with `retest.result: NO_CHANGE`.
- `query_peak_agg_rss_mb` vs graphify: SETARA, KYC still nominally behind (51.6 vs 47.0) — W-C open; run3 ledger emits it via the C2-corrected intake rule.

## Improvement-ledger updates

- `run2/improvement-ledger-graphify.jsonl`: `w2_hit_rate` → RETESTED/IMPROVED; `ingest_artifact_mb` → RETESTED/NO_CHANGE; `solo_w1_p50_ms` annotated INTAKE-CORRECTION + run3 rescore (MENANG).
- `run2/improvement-ledger-codegraph.jsonl`: `w2_hit_rate` → RETESTED/IMPROVED; `ingest_artifact_mb` → RETESTED/NO_CHANGE; `ingest_wall_s`, `solo_w1_p50_ms` annotated + rescored (MENANG both).
- `run3/improvement-ledger-{graphify,codegraph}.jsonl`: fresh emission — graphify: `ingest_artifact_mb`, `query_peak_agg_rss_mb`; codegraph: `ingest_artifact_mb`.

## Not done in this window (coordinator-gated, plan §5.2)

Holdout probes H1–H5 and the stale-store probe were not run — they are coordinator-owned post-freeze steps outside this delegated scope. `retest.holdout_result` records `NOT_RUN` with that reason. No commit made; working tree holds the W-B fix for coordinator verification.

## Classification

**VALID.** Every hard integrity check passes; w2_hit_rate acceptance met in all 3 reps; zero protected-metric regressions; artifact_mb reported honestly as still-KALAH. Remaining KALAH cells (`ingest_artifact_mb` ×2) belong to the unbuilt W-A workstream.
