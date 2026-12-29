# W-A Index Diet — Build Report (schema v7)

**Date:** 2026-11-25
**Scope:** `src/know_your_context` store/schema + forced query-path rewrites + tests. No commit.

## Measured result (L1 corpus, 45 files, same ingest path as run3)

| metric | before (v6) | after (v7) | delta |
|--------|------------|------------|-------|
| store bytes | 2,355,200 B (2.246 MB) | **1,941,504 B (1.852 MB)** | **−413,696 B (−17.6%)** |
| pages | 575 | 474 | −101 |
| files / symbols / edges / refs | 45 / 2,607 / 2,750 / 1,121 | identical | 0 |
| dieted indexes present | 3 | 0 | −3 |

Reclaim vs prediction: 413,696 B actual vs 421,888 B sum-of-index-bytes (the 8 KB difference is page-packing/freelist). The diagnosis's 486–492 KB range included `idx_symbols_name_tail` (69 KB), which was **kept** — it is the v6 resolver tail-retry hot path, not one of the three named diet targets.

**Gate position:** 1.852 MB is still 2.17× the 0.852 MB hard gate — as the diagnosis forecast, the index diet alone does not close the verdict gap. Deeper levers (path/node_id interning, integer edge endpoints) remain schema-migration work.

## What shipped (schema v7 "index_diet")

1. **`idx_graph_edges_identity` dropped (335,872 B).** Dedup contract preserved: `add_graph_edge[s]` and the ingest pipeline's batch writer now use an atomic `INSERT ... SELECT ... WHERE NOT EXISTS` probe (seeks `idx_graph_edges_target_kind`, folds NULL line/col to −1 exactly as the IFNULL identity did). `INSERT OR IGNORE` could not stay — without the unique constraint it silently stops deduping. Atomicity unchanged: every write is one `BEGIN IMMEDIATE` transaction.
2. **`idx_symbols_name` dropped (65,536 B) — consolidated into `idx_symbols_lower_name`.** Exact-name lookups rewritten as `lower(name) = lower(?) AND name = ?`: the expression index seeks, the exact term filters case variants. Rewritten in `store.symbols_named`, `store.symbols_named_count`, and resolver raw SQL (`_same_name_in_paths`, `_same_name_global`, `_name_def_count`). Two other `name = ?` sites verified not to need the index (one OR'd with leading-wildcard LIKEs — always a scan; one led by `path = ?` — seeks `idx_symbols_kind`).
3. **`idx_unresolved_failed_tail` dropped (20,480 B).** `failed_unresolved_refs(name_tail=...)` is a once-per-pass retry sweep over a small table; plain scan is sufficient.

Migration machinery: `SCHEMA_VERSION` 6→7, `_SCHEMA_V7_STATEMENTS` + `_migrate_v7` + fail-closed `_check_v7_objects` (both directions), `migrations/versions/0007_up.sql`/`0007_down.sql` (rollback rebuilds the indexes), `MIGRATIONS` registry entry, `verify_schema` v7 checks, `SUPPORTED_DOWN_TARGETS` now includes 6.

## Verification

- **TDD:** `tests/test_store_v7.py` (10 tests) written RED first (failed on `SCHEMA_VERSION == 6`), GREEN after the build.
- **W1/W2 query correctness:** a fixed 12-key battery (exact/insensitive lookup, adjacency, edge kinds, edge-count aggregate, failed-tail sweeps, store-API equivalents) run against the pre-diet v6 store and the post-diet v7 store — **byte-identical results** (`scratch/w-a/verify_queries.py`, verdict `IDENTICAL`). The v6 store was also opened with the new build to prove the v6→v7 migration preserves every row.
- **Suite:** full `pytest tests/` = 17,118 passed; 6 failures analyzed — 3 were mine (`test_ops_migrate.py` version-ladder pins, fixed to v7), 3 pre-existing/environmental and reproduced on the clean tree (`test_hermes_source_tree_is_unmodified` — dirty `/root/know-your-soul` tree from another wave; `test_scaling_up_1_to_10_agents` — 2-core host cannot scale 1→10 agents, fails identically with my changes stashed; `test_real_l1_corpus_if_present` — wave-5 corpus materialization FAIL, fails on clean tree). `test_daemon_lifecycle_status_stop` was a parallel-suite contention flake, passes standalone.
- **Gates:** ruff clean, pyright clean (0 errors), compileall clean, license_guard OK, bandit no new findings. POT2 has one UNJUSTIFIED entry in `read_model_validator.py` — pre-existing from another wave's uncommitted work, outside this scope.

## Files

- Modified: `src/know_your_context/store.py`, `src/know_your_context/resolve/resolver.py`, `src/know_your_context/ingest/pipeline.py`, `src/know_your_context/ops/schema_migrations.py`
- New: `src/know_your_context/migrations/versions/0007_up.sql`, `0007_down.sql`, `tests/test_store_v7.py`
- Updated pins: `tests/test_store_v3.py`, `test_store_v5.py`, `test_store_v6.py`, `test_schema_migrations.py`, `test_codeintel_sql_graph.py`, `test_ops_migrate.py`
- Evidence: `scratch/w-a/diet_before.json`, `scratch/w-a/diet_after.json`, `scratch/w-a/measure_diet.py`, `scratch/w-a/verify_queries.py`, this report.

## Notes for the coordinator

- The old `scratch/w-a/l1.sqlite3` baseline was opened by the new build during verification and is now a **v7 store** (indexes dropped). The byte-accurate v6 baseline is reproducible any time with `git stash -- src/ tests/` + `measure_diet.py`.
- `scratch/w-a/l1_dieted.sqlite3` is the fresh v7 ingest (1,941,504 B).
- No commit made, per scope.
