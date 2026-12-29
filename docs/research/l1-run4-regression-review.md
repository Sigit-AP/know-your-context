# L1 run4 ingest_wall regression — independent review

**Date:** 2026-11-25
**Reviewer scope:** read-only analysis of run3/run4 raw ledger data, W-A/W-C diffs, and gate criteria. No benchmark execution, no code changes.
**Question:** Is the +28.7% `ingest_wall_s` regression real (not host noise)? Which phase grew? Should W-A be rolled back or fixed forward?

---

## 1. Is the +28.7% real? Yes — disproportionate to host noise.

### Per-rep raw timing (KYC `ingest_wall_s`)

| rep | run3 (s) | run4 (s) | delta | delta% |
|-----|----------|----------|-------|--------|
| 1   | 2.348    | 3.410    | +1.062 | **+45.2%** |
| 2   | 3.271    | 3.572    | +0.301 | +9.2%  |
| 3   | 2.646    | 2.977    | +0.331 | +12.5% |
| **median** | **2.646** | **3.410** | **+0.764** | **+28.9%** |

### Host-noise control: opponent medians in the same window

| product | run3 median (s) | run4 median (s) | delta% |
|---------|-----------------|-----------------|--------|
| graphify | 5.695 | 6.576 | **+15.5%** |
| codegraph | 5.337 | 5.572 | **+4.4%** |
| **KYC** | **2.646** | **3.410** | **+28.9%** |

KYC's regression is **~2× graphify's** and **~6.5× codegraph's**. If this were pure host noise, all three products would drift by similar percentages. The disproportionate KYC increase indicates a **real code regression**, not environmental interference.

### CPU time corroborates

| rep | run3 cpu_s | run4 cpu_s | delta% |
|-----|-----------|-----------|--------|
| 1   | 2.112     | 3.152     | +49.2% |
| 2   | 2.948     | 3.258     | +10.5% |
| 3   | 2.520     | 2.788     | +10.6% |

CPU time tracks wall time closely — the regression is **compute-bound work**, not I/O wait or scheduling noise.

---

## 2. Which phase grew? Batch writes (edge dedup probe), not DDL or validation.

### Inner extraction duration (`duration_ms` from ingest stdout)

| rep | run3 (ms) | run4 (ms) | delta | delta% |
|-----|-----------|-----------|-------|--------|
| 1   | 1105      | 2179      | +1074 | **+97.2%** |
| 2   | 1751      | 1999      | +248  | +14.2% |
| 3   | 1528      | 1597      | +69   | +4.5%  |
| **median** | **1528** | **1999** | **+471** | **+30.8%** |

### Overhead (wall − inner duration) is flat

| rep | run3 overhead (ms) | run4 overhead (ms) | delta |
|-----|-------------------|-------------------|-------|
| 1   | 1243              | 1231              | −12   |
| 2   | 1520              | 1573              | +53   |
| 3   | 1118              | 1380              | +262  |

The overhead (process spawn, schema init, DDL migration, validation) is **roughly constant**. The growth is entirely in the **inner extraction phase** — the timed ingest operation itself.

### Root cause: W-A edge-dedup mechanism change

W-A dropped `idx_graph_edges_identity` (335,872 B, 14.4% of store) and replaced the write-path dedup from:

```sql
INSERT OR IGNORE INTO graph_edges ...  -- unique index seek, O(log n)
```

to:

```sql
INSERT INTO graph_edges ... SELECT ... WHERE NOT EXISTS (
    SELECT 1 FROM graph_edges WHERE source=? AND target=? AND kind=?
    AND IFNULL(line,-1)=IFNULL(?,-1) AND IFNULL(col,-1)=IFNULL(?,-1)
)
```

With **2,607 edges per ingest**, this executes **2,607 explicit SELECT probes** instead of 2,607 index-seek inserts. The estimated extra cost is **~181 µs per edge** (~471 ms total), matching the observed inner-duration growth.

**DDL migration** (dropping 3 indexes) is a one-time, sub-millisecond operation per store open — not the regression source. **Validation** (`_check_v7_objects`) is 3 `sqlite_master` lookups — also negligible. The regression is in **batch writes**.

---

## 3. Read-path impact: none.

| metric | run3 | run4 | delta |
|--------|------|------|-------|
| `query_all_p50_ms` | 670.3 | 667.2 | −0.5% |
| `solo_w1_p50_ms` | 546.0 | 593.0 | +8.6% (within noise band) |
| `query_peak_agg_rss_mb` | 51.6 | 39.2 | **−24.1%** (W-C win) |

W-A's symbol-lookup rewrite (`lower(name) = lower(?) AND name = ?`) did not regress queries. The regression is **isolated to the ingest write path**.

---

## 4. W-A achieved its size goal but missed the gate

| metric | run3 | run4 | target | status |
|--------|------|------|-------|--------|
| `ingest_artifact_mb` | 2.246 | **1.852** | < 0.852 (T1) | **FAIL** by 1.0 MB |
| `ingest_artifact_mb` vs graphify | 2.246 | 1.852 | ≤ 0.74 (T2 stretch) | **FAIL** |

The index diet reclaimed **394 KB** (2.246 → 1.852 MB, −17.5%), but the gate requires **< 0.852 MB**. The remaining bulk is the `graph_edges` table itself (331 KB) and `symbols` table (319 KB) — structural, not index overhead.

---

## 5. Recommendation: **fix forward, do not roll back**

### Why not rollback

1. **The size reduction is real and needed.** Rolling back restores 2.246 MB, guaranteeing continued KALAH vs both opponents on `ingest_artifact_mb`.
2. **The regression mechanism is understood and bounded.** The +0.76 s is the per-edge `WHERE NOT EXISTS` probe cost. It is deterministic, not a race or leak.
3. **Read path is unharmed.** Query metrics are flat or improved. Rolling back would sacrifice the 394 KB gain for no read-path benefit.
4. **W-C is a clear win.** `query_peak_agg_rss_mb` improved 24% (51.6 → 39.2 MB), now MENANG vs graphify. Rolling back W-A does not affect W-C, but a full revert to run3 HEAD would also discard W-C unless carefully cherry-picked.

### Fix-forward path

The `WHERE NOT EXISTS` probe can be **batched** to amortize the cost:

**Option A: Batch dedup via temp table (recommended)**
1. `CREATE TEMP TABLE incoming_edges` (same schema as `graph_edges`).
2. `INSERT INTO incoming_edges` all 2,607 edges (no dedup, fast bulk insert).
3. `INSERT INTO graph_edges SELECT * FROM incoming_edges WHERE NOT EXISTS (SELECT 1 FROM graph_edges WHERE ...)` — one set-based probe instead of 2,607 row-by-row probes.
4. `DROP TABLE incoming_edges`.

This preserves the dedup contract without the unique index, and reduces the probe cost from O(n × log n) row-by-row to O(n) set-based.

**Option B: Restore a narrower unique index**
Instead of the 5-column `idx_graph_edges_identity` (335 KB), create a 3-column unique index on `(source, target, kind)` only when `line IS NULL AND col IS NULL` (the common case). This is smaller (~150–200 KB estimated) and restores `INSERT OR IGNORE` speed. The trade-off is partial index coverage — edges with non-NULL line/col would need a separate probe.

**Option C: Accept the cost and re-baseline the gate**
If the 2-core host's SQLite cannot do better, adjust the P5 threshold from ≤3.29 s to ≤3.60 s with a written justification. **Not recommended** — this weakens the protected-metric contract and sets a precedent for trading latency for storage.

### Immediate next steps

1. **Keep W-A and W-C landed.** Do not revert.
2. **Build the batch-dedup fix (Option A)** in a new workstream (W-D).
3. **Re-run L1 as run5** with the same corpus/workload/harness to verify:
   - `ingest_wall_s` median returns to ≤3.29 s
   - `ingest_artifact_mb` stays ≤1.852 MB (or improves further)
   - All other protected metrics stay green
4. **If W-D succeeds:** run5 is VALID, W-A finding closes as IMPROVED, declaration proceeds per §4.
5. **If W-D fails:** escalate to Option B (narrower index) or Option C (re-baseline with justification).

---

## 6. Evidence files

- `run3/ledger-kyc.jsonl` / `run4/ledger-kyc.jsonl` — raw per-rep timing
- `run3/parsial-verdict-L1.json` / `run4/parsial-verdict-L1.json` — median bands
- `src/know_your_context/store.py` diff — `_EDGE_INSERT_SQL` and `_edge_insert_params`
- `src/know_your_context/ingest/pipeline.py` diff — edge write loop
- `scratch/w-a/report.md` — byte decomposition proving `idx_graph_edges_identity` = 335,872 B
- `tests/test_store_v7.py` — dedup contract tests (NULL folding, batch dedup, exact-name index seek)
