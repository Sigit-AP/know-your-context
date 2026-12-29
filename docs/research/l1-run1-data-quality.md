# L1 run1 data-quality audit

**Audit date:** 2026-11-25
**Auditor:** independent verification subagent (no harness re-run, raw evidence only)
**Run dir:** `.cache/competitive-acquisition/benchmarks/L1/run1/`
**Verdict:** **VALID_WITH_LIMITATIONS** — keep as historical baseline; do not discard.

---

## Evidence summary

| Check | Expected | Observed | Source | Status |
|---|---|---|---|---|
| Cells (product × rep) | 9 (3 × 3) | 9 | `ledger-{codegraph,graphify,kyc}.jsonl` = 3 rows each, 9 total | OK |
| Ingest exit codes | all 0 | all 0, `timed_out=false`, `sigkill=false` | ledger `ingest.exit` for all 9 rows | OK |
| Per-query exit codes | all 0 | 90/90 = 0, no timeouts, no sigkills | ledger `query.per_query[*].exit` | OK |
| Queries per cell | 10 (6 W1 + 4 W2) | 10 per row; `query.queries=10`, `len(per_query)=10` | ledger | OK |
| Query errors | 0 | `query.error_count=0` for all 9 rows | ledger | OK |
| Fan-out report | 300 files, 0 mismatches | `checked_files=300`, `mismatches=0`, per-product rows=100 | `L1/fan-out-report.json` | OK |
| Corpus digest match | fan-out `tree_digest` == manifest `corpus_sha256` == ledger `corpus_sha256` | all equal `225a9f7a…19dc0` | fan-out report, `run-manifest.json`, all 9 ledger rows | OK |
| Workload digest | matches query manifest | `workload_id=2d61b086…4b3a6e` consistent across manifest + 9 ledger rows | ledger | OK |
| Harness digest | pinned | `harness_sha256=d78d6705…` consistent across manifest + 9 ledger rows | ledger | OK |
| Pre-run contamination | clean | `contamination.clean=true`, `contaminants=[]`, snapshot sha256 recorded | `run-manifest.json` | OK |
| Rep timing | serial, no overlap | rep1 12:19:21–12:19:35 (kyc) → 12:19:35–12:19:57 (graphify) → 12:19:57–12:20:19 (codegraph); pattern repeats per rep | ledger `started_utc`/`ended_utc` | OK |

## KYC 45/101 ingest — limitation, not invalidation

KYC `ingest.stdout` (all 3 reps identical):
```
stats: scanned=101, proposed=45, failed=56, skipped=0
status=proposal, resolution_status=ok, guards_hit=[]
```

Reconciliation against `admitted/L1/manifest.json` (100 declared files + `manifest.json` itself = 101 scanned):

- **45 proposed** = 41 `.md` + 4 `.py` — exactly the file types KYC's extractor supports.
- **56 failed** = `UNSUPPORTED_MEDIA_TYPE` on `.yml`(22), `.json`(14), extensionless(6), `.gitignore`(3), `.gitattributes`(3), `.dockerignore`(2), `.toml`(2), `.mdc`(1), `CODEOWNERS`(1), `TEAM_MEMBERS`(1), `manifest.json`(1). Total = 56. Exact match.

This is a **declared media-type filter**, not a runtime error: exit=0, no sigkill, no timeout, `resolution_status=ok`. The PARSIAL verdict already discloses this as limitation (f): *"artifact and latency numbers are measured against what each product actually indexed."*

**Why it limits but does not invalidate:**
1. The 10 query targets (per `query-manifest-L1.json` + `query-resolvability.json`) are all in `.py` files that KYC **did** ingest. Query coverage is unaffected.
2. Cross-product comparison on `ingest_*` metrics is apples-to-oranges by construction — codegraph indexed 26 files, graphify skipped 18, KYC proposed 45 — but this is **symmetric**: each product is measured against its own supported subset, and the verdict table reports per-product medians without claiming equal coverage.
3. KYC's wins (ingest_wall_s, ingest_peak_rss_mb, query_all_p50_ms, solo_w1_p50_ms, query_peak_agg_rss_mb vs codegraph) are *despite* indexing more files (45) than codegraph (26) — the comparison is conservative for KYC, not inflated.
4. KYC's losses (ingest_artifact_mb, w2_hit_rate) are not attributable to the 56 rejections: artifact size reflects the 45 proposed files; the W2 miss is on `adversarial_ccr_tests.py`, a `.py` file KYC demonstrably ingested (it appears in `query-resolvability.json` with KYC `resolved=true` for W1 targets in the same directory).

## Known query-quality issue (independent of ingest coverage)

`L1-W2-2` ("adversarial cache test error detection", target `headroom/benchmarks/adversarial_ccr_tests.py`) returns `agent_cost_benchmark.py#L292` (an import node) across all 3 KYC reps. This is a real retrieval miss on an ingested `.py` file — already disclosed in the PARSIAL verdict's Reconciliation note. Drives KYC `w2_hit_rate=0.75` vs opponents' 1.0. This is **signal**, not noise: it is exactly the kind of per-metric differentiation the benchmark exists to capture.

## Host / scope limitations (already disclosed, not data-quality issues)

- L2/L3/L4 host-inadmissible (RAM 3.8 GiB < 4 GiB floor; 2 cores < 4) — out of scope for run1.
- Corpus is documentation-heavy (4 `.py`, 0 `.ts`) — W1 targets drawn from only those 4 files.
- `query_peak_agg_rss_mb` degenerate at concurrency 1.
- codegraph ran on node v24.16.0 behind a shim (host node v26.12.1 unsupported).

## Classification

**VALID_WITH_LIMITATIONS.**

All hard integrity checks pass: 9/9 cells exit 0, 90/90 queries exit 0, ledger row counts correct, fan-out 300/0-mismatch, corpus digest matches across manifest/fan-out/all 9 ledger rows, harness and workload digests pinned, pre-run process snapshot clean, reps serial.

The KYC 45/101 ingest is a **declared, symmetric, media-type limitation** that does not affect query coverage and is already disclosed in the verdict's limitations section. It narrows the scope of `ingest_*` cross-product claims but does not invalidate them.

**Recommendation:** keep run1 as the historical L1 baseline. Future runs on the same corpus should expect the same 45/101 KYC profile unless KYC adds extractors for YAML/JSON/config files; any change in that profile is itself a signal worth tracking.
