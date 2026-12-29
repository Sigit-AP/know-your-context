# L1 P9 Fix Review — v8 downgrade blocker: independent verification and minimal-fix assessment

**Date:** 2026-11-25
**Reviewer scope:** read-only review of the P9 blocker from `docs/research/l1-run7-report.md` §3.2/§6/§7. No code changes, no benchmark re-run. Evidence: fresh pytest runs of the affected test files plus static inspection of `src/know_your_context/ops/schema_migrations.py`, `src/know_your_context/store.py`, and `src/know_your_context/migrations/versions/`.
**Tree under review:** uncommitted v8 working tree on HEAD `4064f32` (`SCHEMA_VERSION = 8`; HEAD = 6).

## 1. Verdict

The run7 report's P9 diagnosis is **correct but undercounted**. The red surface is **31 tests, not 16**: the 16 migration/rollback tests the report names, plus **15 more in `tests/test_store_v3.py` (9) and `tests/test_store_v6.py` (6)** that pin the pre-v8 object surface and were not counted in the report's P9 cell. Fixing the downgrade path alone is **not sufficient** for the §4 declaration; three fix parts plus a full-gates re-run remain.

## 2. Which tests fail and why (evidence: fresh run, this tree)

### Cluster A — downgrade path broken (root cause: v8 missing from the explicit migration registry) — 13 tests in `tests/test_schema_migrations.py`

Fresh run: `16 failed, 62 passed` across the two migration files; every rollback failure is:

```
sqlite3.OperationalError: no such column: source
→ SchemaMigrationError: ROLLBACK_FAILED: rollback to vN failed and was rolled back: no such column: source
```

Mechanism, verified in code:

1. `store.py:82` sets `SCHEMA_VERSION = 8`; a fresh store records v8 and rebuilds `graph_edges`/`symbols`/`unresolved_refs` with interned columns (`_SCHEMA_V8_STATEMENTS`, `store.py:486`): `graph_edges.source`/`target` (TEXT node_id) become `source_pk`/`target_pk` INTEGER FKs into a new `nodes` table; `symbols.path`→`path_id`, `symbols.kind`→`kind_id`; `unresolved_refs.source_node_id`→`source_node_pk`; `symbols.name_tail`/`files.path_rev` dropped; 5 more indexes dieted (`idx_symbols_kind`, `idx_symbols_lower_name`, `idx_files_language`, `idx_files_mtime`, `idx_files_generated`).
2. `ops/schema_migrations.py` `MIGRATIONS` stops at **v7** — there is no `Migration(version=8)`, no `0008_up.sql`/`0008_down.sql` artifacts (`ls migrations/versions/` shows only 0003–0007).
3. `_steps_for(recorded=8, target)` builds `range(8, target, -1)` then silently filters `if v in _MIGRATION_BY_VERSION` — the v8 step is **dropped without error**, so the first executed down step is v7's.
4. `0007_down.sql:8` runs `CREATE UNIQUE INDEX idx_graph_edges_identity ON graph_edges (source, target, kind, …)` — on a v8 store `graph_edges` has no `source` column → `no such column: source`.

Failing tests (all `TestRollback` + related): `test_rollback_v7_to_v6_restores_dieted_indexes`, `test_rollback_v7_to_v5`, `test_rollback_v7_to_v4`, `test_rollback_v7_to_v3`, `test_rollback_v5_guarded_by_lease_rows`, `test_round_trip_v7_v3_v7`, `test_rollback_refuses_data_loss_by_default` (expects `DATA_LOSS_GUARD`, gets `ROLLBACK_FAILED` — the crash happens before the guard), `test_rollback_with_allow_data_loss`, `test_rollback_to_v2_drops_v3_surface`, `test_rollback_to_v2_guards_v3_data`. Plus version pins in the same file: `test_fresh_store_is_consistent_v7` (records 8 now), `test_recorded_is_seven` (8 now), `test_v6_object_disagreement_detected` (fixture drops `symbols.name_tail`/`idx_symbols_name_tail`, which v8 already removed → setup itself errors).

### Cluster B — stale version-ladder pins (mechanical) — 3 tests in `tests/test_ops_migrate.py`

- `test_inspect_v2_store_is_upgradeable_to_in_code_versions`: expects pending `(3,4,5,6,7)`, actual `(3,4,5,6,7,8)`.
- `test_migrate_store_applies_pending`: expects `after_version == 7` / `applied == (3..7)`, actual `8` / `(3..8)`.
- `test_export_bundle_records_full_version_ladder`: expects `(1..7)`, actual `(1..8)`.

### Cluster C — pre-v8 object-surface pins (NOT in the run7 report's count) — 15 tests in `tests/test_store_v3.py` (9) + `tests/test_store_v6.py` (6)

Fresh run of the five tree-modified focused files: `15 failed, 150 passed`. Failures:

- `test_store_v3.py::test_v3_expected_indexes_exist` — asserts `idx_symbols_lower_name` present; v8 deliberately dieted it.
- `test_store_v3.py::test_case_insensitive_lookup_uses_the_expression_index` — EXPLAIN pins the dropped expression index (sees `SCAN symbols`).
- `test_store_v3.py` migration/idempotency/transactional pins (`test_v3_migration_records_schema_versions`, `test_v3_migration_is_idempotent_across_reopens`, `test_migration_is_transactional_and_rolls_back_on_failure`, `test_v4_migration_is_idempotent_across_reopens`, `test_v3_store_migrates_to_v4_without_losing_a_row`, `test_v4_fails_closed_when_the_record_exists_without_the_column`, `test_adjacency_order_is_deterministic_and_kind_filtered`) — version-ladder/schema-content assertions written for the v6/v7-era store.
- `test_store_v6.py::TestFreshStoreV6::test_fresh_store_records_v6_and_objects` — expects recorded 6 (actual 8).
- `test_store_v6.py::TestUpgradeV5ToV6::test_upgrade_backfills_name_tail`, `TestFailClosed::test_v6_record_without_column_fails_closed` — v8 removes `name_tail`.
- `test_store_v6.py::TestSymbolsWatch` (3 tests) — the `symbols_watch` triggers maintain `name_tail`; on the v8 schema the helper insert dies with `table symbols has no column named node_id` and the DROP of `idx_symbols_name_tail` fails `no such index`.

These files are already partially modified in the tree (`git diff --stat`: v3 +14, v5 +2, v6 +6) — a sibling started adapting them to v8 but 15 assertions remain red.

## 3. Minimal fix (three parts)

**Part 1 — register the v8 inverse (the actual downgrade fix):**
1. Author `migrations/versions/0008_up.sql` byte-parity with `store._SCHEMA_V8_STATEMENTS` (parity pinned by extending `test_up_sql_matches_store_constants`' expected map with `8: store_module._SCHEMA_V8_STATEMENTS`).
2. Author `0008_down.sql` reproducing the **exact v7 surface**: rebuild TEXT-keyed `symbols`/`graph_edges`/`unresolved_refs` by joining `nodes`/`paths`/`kinds` back; recompute and restore `symbols.name_tail` + `files.path_rev` (with their indexes); restore the 5 dieted indexes (`idx_symbols_kind`, `idx_symbols_lower_name`, `idx_files_language`, `idx_files_mtime`, `idx_files_generated`); restore the `symbols_watch` triggers/table (v8 must have dropped or neutered them — Cluster C shows the v6 triggers are incompatible with the interned schema); then drop `nodes`/`paths`/`kinds`. `data_guard_sql=None` — the inverse is lossless (everything derivable via joins/recompute).
3. In `ops/schema_migrations.py`: add `Migration(version=8, …)`, extend `SUPPORTED_DOWN_TARGETS` with `7`, and extend `verify_schema` with v8 checks mirroring `store._check_v8_objects` (interning tables present iff ledger ≥ 8). Hardening note (optional, not minimal): `_steps_for`'s silent `if v in _MIGRATION_BY_VERSION` filter is what turned "v8 not registered" into a confusing mid-rollback SQL crash — a fail-closed `SchemaMigrationError("UNREGISTERED_VERSION", …)` when `recorded` is absent from the registry would have failed at plan time.

**Part 2 — mechanical pin updates:** the 3 ladder assertions in `test_ops_migrate.py` (Cluster B) and the version/registry/plan-step pins in `test_schema_migrations.py` (registry `[3,4,5,6,7,8]`, plan lists gain a leading 8, `from_version == 8`, `test_v6_object_disagreement_detected` re-fixtured against a v8 object).

**Part 3 — resolve Cluster C (v3/v6 surface pins vs the v8 contract):** each of the 15 tests needs a deliberate decision — update the assertion to the v8 object surface where v8 intentionally retires an object (`idx_symbols_lower_name`, `name_tail`, `symbols_watch`), or cap the fixture with the file's existing `monkeypatch.setattr(store_module, "SCHEMA_VERSION", …)` pattern where the test is specifically about a historical migration step. This is a contract decision, not a mechanical pin bump: if `symbols_watch`/`name_tail` are retired by design in v8, the tests asserting them must be rewritten to assert the v8 replacement, not deleted.

## 4. Is fixing the downgrade sufficient for the §4 declaration?

**No.** Per gate §4(d) + precondition 6, the declaration requires **all repo gates green**, and today 31 tests are red, not 16. Required sequence before §4 can be re-assessed:

1. **Parts 1–3 above land** (downgrade inverse + pin updates + Cluster C contract decision).
2. **Full repo gates re-run fresh** (run7 Required Action #2): the full pytest suite (~10 min, background), ruff, pyright, `uv lock --check`, license_guard, bench check, bandit. The run7 evidence only covered 58 contract pins + 228 focused tests — only a full-suite green proves nothing else pins the v7 surface (static grep found no other version-ladder pins outside the two migration test files, but grep is not the gate). Watch POT2: `schema_migrations.py` is growing (+29 lines in-tree already, more with the v8 verify/down registration) — run `python tools/power_of_ten.py` before commit.
3. **§4 re-assessment at the next gate review** (Required Action #3): measured criteria (T1, T3, P1–P8, N1–N4) already pass, so a green-gates tree makes the declaration assessable. Two residual disclosures: `F-run7-graphify-ingest_artifact_mb` stays open (0.785 vs 0.738 MB, +6.4%, disclosed SETARA-behind — does not block §4(b) per the run7 report's own reading) and N3's compatibility answer upgrades from "forward only, downgrade broken" to bidirectional once Part 1 lands — worth re-recording in the next report.

## 5. Evidence index

| Claim | Evidence |
|---|---|
| 16 migration tests fail with `no such column: source` | fresh run `.venv/bin/pytest tests/test_schema_migrations.py tests/test_ops_migrate.py -q` → `16 failed, 62 passed` |
| Root cause: v8 absent from registry | `ops/schema_migrations.py` `MIGRATIONS` ends at v7; `migrations/versions/` holds only 0003–0007; `_steps_for` silently skips unregistered versions |
| v8 removes `graph_edges.source` | `store.py` `_SCHEMA_V8_STATEMENTS` (`source_pk`/`target_pk` INTEGER FK into `nodes`); `0007_down.sql:8` references `graph_edges (source, …)` |
| 15 additional red tests outside the report's count | fresh run of `test_store_v3.py test_store_v5.py test_store_v6.py test_codeintel_sql_graph.py test_query_code_index_fallback.py` → `15 failed, 150 passed` |
| HEAD is green/v6 | `git show HEAD:src/know_your_context/store.py` → `SCHEMA_VERSION = 6`; run7 report §3.2 (HEAD-worktree verification, 76/76 pass) |
| No other version-ladder pins in the suite | `grep -rn "applied_migrations == \|after_version == \|pending_versions == " tests/` — only the two migration test files |
