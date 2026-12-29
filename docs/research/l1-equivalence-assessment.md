# L1 Equivalence Assessment — Post-Run5, W-A Phase 2 Pending

**Date:** 2026-11-25
**Scope:** Assessment only — no code, no benchmark, no commit
**Baseline:** L1 run5 `VALID` (`.cache/competitive-acquisition/benchmarks/L1/run5/`), W-A phase 1 (index diet, schema v7) landed, W-C (publish-at-ingest) landed, W-D (batch dedup) landed
**Sibling state:** W-A phase 2 builds in progress (deeper artifact_mb reduction)

---

## 1. §4 Declaration Rule Assessment

The run4 gate (`l1-run4-gate.md` §4) defines four conditions for declaring L1 "equivalent-or-better":

| Condition | Status | Evidence |
|-----------|--------|----------|
| (a) W-B ACCEPTED | **TRUE** | `l1-wb-acceptance.md` — holdout PASS 5/5, Gate E signed |
| (b) both `ingest_artifact_mb` findings not-KALAH | **FALSE** | T1 FAIL (1.852 ≥ 0.852 MB), T2 FAIL (1.852 > 0.74 MB) |
| (c) W-C finding closed | **TRUE** | T3 PASS — query RSS 39.12 MB ≤ 47.0 MB, IMPROVED to MENANG vs graphify |
| (d) zero protected-metric regressions | **TRUE** | P1–P8 all PASS in run5 |

**Blanket "equivalent-or-better" is BLOCKED.** The honest declaration per §4 binding wording rules:

> **"L1 equivalent-or-better on 9/10 pairwise metric cells, with `ingest_artifact_mb` a recorded open KALAH finding vs both opponents."**

This is the maximum claim permitted until the artifact_mb gap closes.

---

## 2. artifact_mb Gap Analysis

### Current state (run5, median of 3 reps)

| Product | ingest_artifact_mb | vs KYC |
|---------|-------------------|--------|
| **KYC** | **1.852** | — |
| codegraph | 0.860 | KALAH (+115.4%) |
| graphify | 0.738 | KALAH (+151.0%) |

### What W-A phase 1 achieved

- Schema v7 index diet: dropped `idx_graph_edges_identity` (335,872 B), `idx_symbols_name` (65,536 B), `idx_unresolved_failed_tail` (20,480 B)
- Reclaimed **413,696 B** (2.246 → 1.852 MB, −17.5%)
- **Missed the T1 hard gate by 1.0 MB** (1.852 vs 0.852 threshold)

### What W-A phase 2 must achieve

To pass T1 (not-KALAH vs codegraph): reduce from 1.852 MB to **< 0.852 MB** — a further **54% reduction** (1.0 MB).

To pass T2 (not-KALAH vs graphify, stretch): reduce to **≤ 0.74 MB** — a further **60% reduction** (1.11 MB).

### Structural analysis of remaining 1.852 MB

Per `scratch/w-a/report.md` byte decomposition:

| Component | Bytes | % of store | Notes |
|-----------|-------|--------|-------|
| `graph_edges` table | ~331 KB | 17.9% | 2,607 edges, 7 columns |
| `symbols` table | ~319 KB | 17.2% | 2,607 symbols |
| `nodes` table | ~? | ? | 45 files → node rows |
| `unresolved_refs` | ~? | ? | 1,121 refs |
| Remaining indexes | ~? | ? | post-diet survivors |
| Page overhead/freelist | ~? | ? | SQLite page packing |

**The gap is structural, not index overhead.** The three dropped indexes were the low-hanging fruit. Further reduction requires deeper schema changes:

1. **Path/node_id interning** — replace repeated path strings with integer foreign keys into a `paths` table
2. **Integer edge endpoints** — `graph_edges.source`/`target` currently store string node_ids; interning to integers would shrink both the table and its indexes
3. **Column type optimization** — `line`/`col` as INTEGER instead of TEXT where applicable
4. **Metadata normalization** — repeated metadata strings (e.g., `"ingestion"` provenance) interned

These are **schema-migration work** (v8+), not query-path rewrites. Each requires:
- RED test on store-size ceiling
- Byte-identical query result verification (parity suite)
- Migration path with rollback
- Anti-overfit evidence (representative workload + adversarial slice)

### Is the gap closable?

**Honest assessment:** Closing 54–60% of remaining store size is **ambitious but plausible** with interning. The `graph_edges` table alone (331 KB) could shrink significantly if string node_ids (avg ~36 bytes each) become 4-byte integers — a ~90% reduction on that column. Similar gains on `symbols` and `nodes`.

However, **there is a floor**: the corpus contains 45 files, 2,607 symbols, 2,607 edges, 1,121 refs. Even with perfect interning, the intrinsic data volume may not reach 0.74 MB. The graphify/codegraph stores benefit from different data models (graphify's JSON graph, codegraph's binary format) that may be inherently more compact for this corpus shape.

**Risk:** W-A phase 2 may achieve 0.9–1.2 MB — passing T1 (codegraph) but missing T2 (graphify). Per §4, this yields the partial declaration: *"L1 equivalent-or-better on 9/10 pairwise metric cells, with `ingest_artifact_mb` vs graphify a recorded open KALAH finding."*

---

## 3. Other Metrics Requiring Attention

### query_peak_agg_rss_mb — CLOSED

| Run | KYC | Graphify | Verdict |
|-----|-----|----------|---------|
| run3 | 51.60 MB | 47.00 MB | SETARA (behind) |
| run5 | **39.12 MB** | 47.13 MB | **MENANG** |

W-C (publish-at-ingest) closed this. No further action needed.

### ingest_wall_s — RECOVERED

| Run | KYC median | Threshold | Status |
|-----|-----------|-----------|--------|
| run3 | 2.65 s | ≤ 3.29 s | PASS |
| run4 | 3.41 s | ≤ 3.29 s | **FAIL** (W-A regression) |
| run5 | **2.69 s** | ≤ 3.29 s | **PASS** (W-D batch dedup fixed it) |

W-D's set-based temp-table dedup eliminated the per-row `WHERE NOT EXISTS` probe cost. Protected metric is green.

### All other metrics — GREEN

| Metric | Run5 KYC | Verdict |
|--------|----------|---------|
| w1_hit_rate | 1.0 | SETARA (all 1.0) |
| w2_hit_rate | 1.0 | SETARA (all 1.0) |
| query_error_rate | 0 | SETARA |
| query_sigkill | 0 | SETARA |
| query_all_p50_ms | 661 ms | MENANG vs both |
| solo_w1_p50_ms | 611 ms | MENANG vs both |
| ingest_peak_rss_mb | 80.2 MB | MENANG vs both |

**No other metric needs attention.** The only open finding is `ingest_artifact_mb`.

---

## 4. L1 Improvement Loop Completeness

### Loop phase status (per `competitive-improvement-loop.md`)

| Phase | Status | Evidence |
|-------|--------|----------|
| 1. Freeze window | ✅ Complete | run5 manifest, corpus/workload/harness digests pinned |
| 2. Run equal workloads | ✅ Complete | 9 cells (3 products × 3 reps), serial, contamination-clean |
| 3. Admit evidence | ✅ Complete | All cells valid, exit 0, digests match |
| 4. Extract findings | ✅ Complete | F-run3-graphify-artifact, F-run3-codegraph-artifact, F-run3-graphify-query_rss |
| 5. Diagnose before building | ✅ Complete | W-A diagnosis (`scratch/w-a/report.md`), W-C diagnosis (`wc-query-rss-diagnosis.md`) |
| 6. Plan and build | 🔄 **W-A phase 2 in progress** | W-A phase 1 (index diet) + W-D (batch dedup) landed; W-A phase 2 (interning) sibling builds active |
| 7. Review and audit | ⏳ Pending W-A phase 2 | Gate D audit required after build lands |
| 8. Retest same level | ⏳ Pending W-A phase 2 | run6 required after W-A phase 2 lands |
| 9. Escalate deliberately | ⏳ Blocked on L1 closure | L2+ host-inadmissible regardless |
| 10. Compute gap mechanically | ✅ Complete | run5 verdicts computed from raw rows |
| 11. Close the loop | ⏳ Pending | Requires artifact_mb closure or accepted structural limitation |

### Is the loop complete enough to advance?

**For L2 planning (host-inadmissible):** **YES, conditionally.**

L2 is host-inadmissible on this 2-core/4GB host (RAM floor, CPU contention). The L1 loop does not need to be fully closed to plan L2 — the planning itself is host-independent. However, **L2 execution remains blocked** until:
1. A larger host is available, OR
2. L2 corpus admission resolves the global capacity conflict (L1–L4 unique-content pool insufficient)

**For L3 (capacity unblocked but host-inadmissible):** **YES, conditionally.**

L3 capacity is unblocked per `l1-l3-admission-decision.md` — the lower-bound candidates meet minima. But L3 is also host-inadmissible on this 2-core host. The same conditions apply: planning can proceed, execution cannot.

**Critical dependency:** The L1 artifact_mb finding should not be allowed to linger indefinitely. If W-A phase 2 fails to close the gap after a bounded iteration budget, the loop should either:
- Accept the structural limitation with a signed audit note (per §4 T4 accept path), OR
- Escalate to schema v8 with a explicit plan and kill criteria

---

## 5. Honest Summary

| Question | Answer |
|----------|--------|
| Can L1 be declared equivalent-or-better once W-A phase 2 lands? | **Only if W-A phase 2 achieves < 0.852 MB.** Current evidence suggests this is ambitious but plausible with interning. If it achieves 0.85–1.0 MB, the honest declaration is "9/10 cells, artifact_mb vs graphify open." |
| Does any other metric need attention? | **No.** query_rss closed (W-C), ingest_wall recovered (W-D), all others green. |
| Is the L1 loop complete enough to advance to L2/L3 planning? | **Yes, with caveats.** Planning is host-independent and can proceed. Execution remains blocked on host capacity. The artifact_mb finding should have a bounded iteration budget before accept-or-escalate. |

### Recommended next actions

1. **W-A phase 2 lands** → run6 retest → Gate D audit → declaration per §4
2. **If W-A phase 2 misses T1:** signed ACCEPT note for structural limitation, or escalate to v8 with explicit plan
3. **L2/L3 planning proceeds in parallel** — host-inadmissible, so no benchmark execution, only corpus admission planning and host-requirement specification
4. **Loop state:** `DISPATCH_NEXT` (W-A phase 2 completion) or `LOOP_PAUSED` if W-A phase 2 exceeds iteration budget

---

## 6. Evidence Files

- `docs/research/l1-run4-gate.md` — §4 declaration rule
- `docs/research/l1-run5-report.md` — run5 PARSIAL verdicts
- `.cache/competitive-acquisition/benchmarks/L1/run5/parsial-verdict-L1.json` — raw medians
- `scratch/w-a/report.md` — W-A phase 1 byte decomposition
- `scratch/w-a/build-report.md` — W-A phase 1 build evidence
- `docs/research/l1-run4-regression-review.md` — W-D batch dedup rationale
- `docs/research/l1-l3-admission-decision.md` — L2/L3 capacity status
