# Canonical matrix — single serial window (2026-11-20T05:46:27Z UTC)

HEAD `939d186`; host 2 vCPU / 3,9 GB RAM; harness `scratch/stress3/harness_final.py`;
raw stdout per cell: `/root/.hermes/cache/scratch/stress3/canonical-20261120T054627Z/`.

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
- **L4**: 9 MENANG / 0 SETARA / 1 KALAH

**Total: 27 MENANG / 11 SETARA / 2 KALAH** (40 metric cells).

## Remaining losses (measured, not inferred)

- L3 `ingest_wall_s`: kyc 178,1 s vs codegraph 138,4 s (+28,7 %).
- L4 `storm_rss_mb`: kyc 2563,2 MB vs graphify 2298,5 MB (+11,5 %).

## Not measured here (must stay open)

- server/daemon mode comparison across products;
- isolated non-ASCII corpus stress after the SQL-backend fix;
- retrieval relevance (hit/no-hit is not relevance);
- 5 GB / 10 GB dataset claims;
- TokenEconomizer and andrej-karpathy-skills snapshots (absent on this host).
