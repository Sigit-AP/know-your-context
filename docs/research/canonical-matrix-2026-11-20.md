# Canonical matrix — single serial window (2026-11-20T05:46:27Z UTC)

**SUPERSEDED / CORRECTED (2026-11-28).** Two things must be said before the table:

1. **The raw output is not retained.** `raw stdout per cell:
   /root/.hermes/cache/scratch/stress3/canonical-20261120T054627Z/` does not exist on this
   host, nor does `harness_final.py`. Every absolute number below is therefore
   **UNSOURCED — historical, not reproducible**. Only the internal arithmetic can be
   re-checked, and it is checked below.
2. **The verdict totals were wrong and are corrected.** Recounting the twelve rows under the
   file's own rule (5 % tie band) gives L1 5/5/0, L2 6/4/0, L3 **7/2/1**, L4 **8/1/1** =
   **26 MENANG / 12 SETARA / 2 KALAH** over 40 cells — not 27/11/2. The L4 `w2_hit` cell
   (50/50 vs codegraph 50/50) is a tie, not a win.

This file is **not** the current L1–L4 matrix: `final-head-to-head.md` covers a different
window and disagrees on the absolute values (e.g. L3 kyc ingest 178.1 s here vs 119.8 s
there). Neither file names a corpus digest. For L1 specifically, the current position is
`docs/research/l1-run11-report.md` on the admitted corpus (`225a9f7a…`).

HEAD `939d186`; host 2 vCPU / 3,9 GB RAM; harness `scratch/stress3/harness_final.py`;
raw stdout per cell: `/root/.hermes/cache/scratch/stress3/canonical-20261120T054627Z/`
(**absent**).

| Level | Product | ingest s | ingest RSS MB | artifact MB | q p50 ms | solo w1 ms | err | w1 hit | w2 hit | storm RSS MB | sigkill |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| L1 | kyc | 6.4 | 75.0 | 2.1 | 1247 | 970 | 0 | 6/6 | 4/4 | 75.3 | 0 |
| L1 | codegraph | 11.8 | 315.7 | 2.7 | 2030 | 2210 | 0 | 6/6 | 4/4 | 177.4 | 0 |
| L1 | graphify | 15.9 | 170.4 | 2.0 | 1966 | 1435 | 0 | 6/6 | 4/4 | 75.5 | 0 |
| L2 | kyc | 30.2 | 113.4 | 18.8 | 10174 | 1324 | 0 | 40/40 | 20/20 | 512.4 | 0 |
| L2 | codegraph | 42.8 | 346.4 | 25.4 | 13571 | 2562 | 0 | 40/40 | 20/20 | 1845.4 | 0 |
| L2 | graphify | 211.9 | 358.6 | 20.2 | 22843 | 2911 | 0 | 40/40 | 20/20 | 1024.3 | 0 |
| L3 | kyc | 178.1 | 286.9 | 95.9 | 42898 | 1571 | 0 | 50/50 | 50/50 | 2432.4 | 0 |
| L3 | codegraph | 138.4 | 637.8 | 121.4 | 116875 | 3356 | 50 | 0/50 | 50/50 | 5950.5 | 50 |
| L3 | graphify | 2051.8 | 1199.5 | 103.2 | 122672 | 5814 | 100 | 0/50 | 0/50 | 2335.2 | 100 |
| L4 | kyc | 406.1 | 717.0 | 312.6 | 39576 | 794 | 0 | 50/50 | 50/50 | 2563.2 | 0 |
| L4 | codegraph | 745.7 | 1621.7 | 448.9 | 107584 | 1175 | 5 | 45/50 | 50/50 | 5567.0 | 5 |
| L4 | graphify | 2328.5 | 1943.3 | 364.7 | 124366 | 14698 | 100 | 0/50 | 0/50 | 2298.5 | 100 |

## Mechanical verdicts (5% tie band, computed from the table above)

- **L1**: 5 MENANG / 5 SETARA / 0 KALAH
- **L2**: 6 MENANG / 4 SETARA / 0 KALAH
- **L3**: 7 MENANG / 2 SETARA / 1 KALAH
- **L4**: 8 MENANG / 1 SETARA / 1 KALAH
  (`w2_hit` 50/50 vs codegraph 50/50 is a tie — SETARA, not a win; `storm_rss_mb` is the
  KALAH at +11.5 % vs graphify)

**Total: 26 MENANG / 12 SETARA / 2 KALAH** (40 metric cells). The earlier
`27 MENANG / 11 SETARA / 2 KALAH` is withdrawn: 27 is impossible when L4's own ten rows
contain one tie.

## Remaining losses (measured, not inferred)

- L3 `ingest_wall_s`: kyc 178,1 s vs codegraph 138,4 s (+28,7 %).
- L4 `storm_rss_mb`: kyc 2563,2 MB vs graphify 2298,5 MB (+11,5 %).

## Not measured here (must stay open)

- server/daemon mode comparison across products;
- isolated non-ASCII corpus stress after the SQL-backend fix;
- retrieval relevance (hit/no-hit is not relevance);
- 5 GB / 10 GB dataset claims;
- TokenEconomizer and andrej-karpathy-skills snapshots (absent on this host).

---

## Corrections applied (2026-11-28)

| # | original text | corrected to | evidence |
|---|---|---|---|
| 1 | L4 "9 MENANG / 0 SETARA / 1 KALAH" | 8 / 1 / 1 (`w2_hit` ties codegraph 50/50) | the ten L4 rows in the table above |
| 2 | "Total: 27 MENANG / 11 SETARA / 2 KALAH" | 26 / 12 / 2 (L1 5/5/0, L2 6/4/0, L3 7/2/1, L4 8/1/1) | recount of the 40 cells |
| 3 | header implied the matrix is canonical/current | marked SUPERSEDED; L1 authority is `l1-run11-report.md` | run11 on admitted corpus |
| 4 | raw stdout path presented as evidence | marked absent; absolutes labelled UNSOURCED/historical | `stat` on the path |
