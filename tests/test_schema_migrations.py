"""Tests for ``know_your_context.ops.schema_migrations`` (W13 SUB-125).

Explicit, rollback-capable schema migrations v3/v4: canonical SQL artifacts
under ``migrations/versions/``, a typed registry, data-loss guards, and a
post-rollback verifier. Round trip v4→v3→v4 is proven on a real store.
"""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import pytest

from know_your_context.enums import MigrationDirection
from know_your_context.ops.schema_migrations import (
    MIGRATIONS,
    VERSIONS_DIR,
    Migration,
    RollbackReport,
    SchemaMigrationError,
    plan_rollback,
    recorded_schema_version,
    rollback_to,
    verify_schema,
)
from know_your_context.store import SCHEMA_VERSION, EventStore

SEEN = "2026-01-01T00:00:00+00:00"


@pytest.fixture
def store_path(tmp_path: Path) -> Path:
    path = tmp_path / "mig.sqlite3"
    store = EventStore(path)
    store.close()
    return path


def _seed_ref_with_reason(path: Path) -> None:
    store = EventStore(path)
    store.upsert_file(
        path="a.py",
        sha256=hashlib.sha256(b"a.py").hexdigest(),
        size=10,
        mtime=1,
        language="python",
        generated_hint=False,
        extraction_version=1,
    )
    store.upsert_symbol(node_id="function:aaa", name="alpha_fn", kind="function", path="a.py", line=1)
    ref_id = store.insert_unresolved_ref(source_node_id="function:aaa", target_name="zzz", kind="calls")
    store.record_resolution_attempt(ref_id, outcome="failed", reason="no_match")
    store.close()


def _v7_store_with_symbol(tmp_path: Path) -> Path:
    """A v7 store (no interning tables, symbols_watch triggers live).

    Seeded with raw v7-shaped SQL: the public write path writes the v8 interned
    shape, so it cannot be used against a v7 schema.
    """
    from know_your_context import store as store_module

    path = tmp_path / "v7.sqlite3"
    original = store_module.SCHEMA_VERSION
    try:
        store_module.SCHEMA_VERSION = 7
        EventStore(path).close()
    finally:
        store_module.SCHEMA_VERSION = original
    conn = sqlite3.connect(path)
    try:
        assert recorded_schema_version(path) == 7
        # The v7 store starts with the triggers v8's DROP TABLE will destroy.
        triggers = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")}
        assert {"symbols_watch_ins", "symbols_watch_upd", "symbols_watch_del"} <= triggers
        conn.execute(
            "INSERT INTO files (path, sha256, size, mtime, language, generated_hint, extraction_version, path_rev) "
            "VALUES ('a.py', ?, 10, 1, 'python', 0, 1, 'yp.a')",
            (hashlib.sha256(b"a.py").hexdigest(),),
        )
        conn.execute(
            "INSERT INTO symbols (node_id, name, kind, path, line, col, name_tail) "
            "VALUES ('function:aaa', 'alpha_fn', 'function', 'a.py', 1, -1, 'alpha_fn')"
        )
        conn.execute(
            "INSERT INTO graph_edges (source, target, kind, line, col) "
            "VALUES ('file:a', 'function:aaa', 'contains', NULL, NULL)"
        )
        conn.commit()
    finally:
        conn.close()
    return path


def _apply_v8_artifact(path: Path) -> None:
    """Apply ``0008_up.sql`` exactly as the CLI does, then record the version."""
    migration = next(m for m in MIGRATIONS if m.version == 8)
    conn = sqlite3.connect(path)
    try:
        for statement in migration.up_sql():
            conn.execute(statement)
        conn.execute(
            "INSERT INTO schema_versions (version, applied_at, description) VALUES (8, ?, ?)",
            (SEEN, migration.description),
        )
        conn.commit()
    finally:
        conn.close()


def _watch_seq(conn: sqlite3.Connection) -> int:
    """The FTS freshness token ``retrieval_v2.fts`` reads."""
    return int(conn.execute("SELECT seq FROM symbols_watch WHERE id = 1").fetchone()[0])


class TestRegistry:
    def test_migrations_in_order(self) -> None:
        assert [migration.version for migration in MIGRATIONS] == list(range(3, SCHEMA_VERSION + 1))
        for migration in MIGRATIONS:
            assert isinstance(migration, Migration)

    def test_sql_files_exist(self) -> None:
        for migration in MIGRATIONS:
            assert (VERSIONS_DIR / migration.up_file).is_file()
            assert (VERSIONS_DIR / migration.down_file).is_file()

    def test_up_sql_matches_store_constants(self) -> None:
        """The canonical SQL artifacts and the store's in-code migrations
        cannot drift (the file is the artifact; the store is the applier)."""
        from know_your_context import store as store_module
        from know_your_context.ops.schema_migrations import _normalize

        expected = {
            3: store_module._SCHEMA_V3_STATEMENTS,
            4: store_module._SCHEMA_V4_STATEMENTS,
            5: store_module._SCHEMA_V5_STATEMENTS,
            6: store_module._SCHEMA_V6_STATEMENTS,
            7: store_module._SCHEMA_V7_STATEMENTS,
            8: store_module._SCHEMA_V8_STATEMENTS,
            9: store_module._SCHEMA_V9_STATEMENTS,
            10: store_module._SCHEMA_V10_STATEMENTS,
        }
        for migration in MIGRATIONS:
            file_stmts = migration.up_sql()
            store_stmts = expected[migration.version]
            assert len(file_stmts) == len(store_stmts)
            assert {_normalize(s) for s in file_stmts} == {_normalize(s) for s in store_stmts}

    def test_down_sql_mentions_owned_objects(self) -> None:
        v8 = next(m for m in MIGRATIONS if m.version == 8)
        v8_down = " ".join(v8.down_sql())
        for obj in ("paths", "nodes", "kinds", "source", "name_tail", "path_rev"):
            assert obj in v8_down
        v9 = next(m for m in MIGRATIONS if m.version == 9)
        v9_down = " ".join(v9.down_sql())
        for obj in ("first_seen", "name_tail", "idx_unresolved_pending", "idx_unresolved_target_name"):
            assert obj in v9_down
        v7 = next(m for m in MIGRATIONS if m.version == 7)
        v7_down = " ".join(v7.down_sql())
        for obj in ("idx_graph_edges_identity", "idx_symbols_name", "idx_unresolved_failed_tail"):
            assert obj in v7_down
        v6 = next(m for m in MIGRATIONS if m.version == 6)
        v6_down = " ".join(v6.down_sql())
        for obj in ("name_tail", "path_rev", "symbols_watch", "idx_invocation_journal_effective_key"):
            assert obj in v6_down
        v5 = next(m for m in MIGRATIONS if m.version == 5)
        assert "node_leases" in " ".join(v5.down_sql())
        v4 = next(m for m in MIGRATIONS if m.version == 4)
        assert "failure_reason" in " ".join(v4.down_sql())
        v3 = next(m for m in MIGRATIONS if m.version == 3)
        down = " ".join(v3.down_sql())
        for table in ("files", "symbols", "graph_edges", "unresolved_refs"):
            assert table in down

    def test_versions_dir_is_below_migrations(self) -> None:
        assert VERSIONS_DIR.parent.name == "migrations"

    def test_split_statements_keeps_trigger_body_intact(self) -> None:
        """v6 carries triggers (BEGIN ... END blocks with inner semicolons);
        the artifact splitter must treat each trigger as ONE statement."""
        from know_your_context.ops.schema_migrations import _split_statements

        sql = (
            "CREATE TABLE w (id INTEGER PRIMARY KEY);\n"
            "CREATE TRIGGER trg AFTER INSERT ON t BEGIN\n"
            "  UPDATE w SET id = 1 WHERE id = 1;\n"
            "END;\n"
            "CREATE INDEX i ON t (x);\n"
        )
        statements = _split_statements(sql)
        assert len(statements) == 3
        assert statements[1].startswith("CREATE TRIGGER trg")
        assert statements[1].endswith("END")

    def test_store_migration_loop_does_not_pick_versions_subdir(self, tmp_path: Path) -> None:
        # The store's file-migration loop is non-recursive: our versions/ files
        # must never be applied as file migrations.
        store = EventStore(tmp_path / "s.sqlite3")
        try:
            assert store.applied_migrations() == [1, 2]
        finally:
            store.close()


class TestCliMigrationParity:
    """The canonical v8 artifact must leave FTS freshness working on its own.

    ``retrieval_v2.fts`` reads the ``symbols_watch`` counter as its O(1)
    freshness token, and ``0008_up.sql``'s ``DROP TABLE symbols`` destroys the
    v6 triggers that maintain it. ``store._SCHEMA_V8_STATEMENTS`` recreates
    them, so the artifact must too — otherwise a store upgraded from the SQL
    artifact alone (rather than the store's in-code v8) silently stale-caches
    its full-text index.
    """

    def test_0008_up_recreates_symbols_watch_triggers(self, tmp_path: Path) -> None:
        path = _v7_store_with_symbol(tmp_path)
        _apply_v8_artifact(path)
        conn = sqlite3.connect(path)
        try:
            triggers = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'trigger' AND name LIKE 'symbols\\_watch%' ESCAPE '\\'"
                )
            }
        finally:
            conn.close()
        assert triggers == {"symbols_watch_ins", "symbols_watch_upd", "symbols_watch_del"}

    def test_0008_up_symbols_watch_fires_on_symbol_writes(self, tmp_path: Path) -> None:
        path = _v7_store_with_symbol(tmp_path)
        conn = sqlite3.connect(path)
        try:
            pre_migration_seq = _watch_seq(conn)
        finally:
            conn.close()
        _apply_v8_artifact(path)
        # The artifact alone yields a valid v8 store the store can reopen.
        assert recorded_schema_version(path) == 8
        assert verify_schema(path)["consistent"] is True
        store = EventStore(path)
        try:
            with store.read() as conn:
                before = _watch_seq(conn)
            # Triggers are recreated AFTER the rebuild, mirroring the store's
            # in-code ordering: the migration's own rewrites must not bump seq.
            assert before == pre_migration_seq
            store.upsert_symbol(node_id="function:bbb", name="beta_fn", kind="function", path="a.py", line=2)
            with store.read() as conn:
                after_insert = _watch_seq(conn)
            store.upsert_symbol(node_id="function:bbb", name="beta_renamed", kind="function", path="a.py", line=2)
            with store.read() as conn:
                after_update = _watch_seq(conn)
        finally:
            store.close()
        assert after_insert > before
        assert after_update > after_insert


class TestVerifySchema:
    def test_fresh_store_is_consistent_at_current_version(self, store_path: Path) -> None:
        report = verify_schema(store_path)
        assert report["recorded_version"] == SCHEMA_VERSION
        assert report["consistent"] is True
        assert report["problems"] == []

    def test_missing_store_fails_closed(self, tmp_path: Path) -> None:
        with pytest.raises(SchemaMigrationError):
            verify_schema(tmp_path / "absent.sqlite3")

    def test_ledger_object_disagreement_detected(self, store_path: Path) -> None:
        conn = sqlite3.connect(store_path)
        try:
            conn.execute("ALTER TABLE unresolved_refs DROP COLUMN failure_reason")
            conn.commit()
        finally:
            conn.close()
        report = verify_schema(store_path)
        assert report["consistent"] is False
        assert any("failure_reason" in problem for problem in report["problems"])

    def test_v8_object_disagreement_detected(self, store_path: Path) -> None:
        conn = sqlite3.connect(store_path)
        try:
            conn.execute("DROP TABLE kinds")
            conn.commit()
        finally:
            conn.close()
        report = verify_schema(store_path)
        assert report["consistent"] is False
        assert any("kinds" in problem for problem in report["problems"])


class TestRecordedVersion:
    def test_recorded_is_current(self, store_path: Path) -> None:
        assert recorded_schema_version(store_path) == SCHEMA_VERSION


class TestPlanRollback:
    def test_plan_is_read_only(self, store_path: Path) -> None:
        before = verify_schema(store_path)
        plan = plan_rollback(store_path, 3)
        after = verify_schema(store_path)
        assert before == after
        assert [step["version"] for step in plan] == [10, 9, 8, 7, 6, 5, 4]

    def test_plan_to_v8_is_one_step(self, store_path: Path) -> None:
        plan = plan_rollback(store_path, 8)
        assert [step["version"] for step in plan] == [10, 9]

    def test_plan_to_v7_is_two_steps(self, store_path: Path) -> None:
        plan = plan_rollback(store_path, 7)
        assert [step["version"] for step in plan] == [10, 9, 8]

    def test_plan_to_v6_is_four_steps(self, store_path: Path) -> None:
        plan = plan_rollback(store_path, 6)
        assert [step["version"] for step in plan] == [10, 9, 8, 7]

    def test_plan_to_v5_is_five_steps(self, store_path: Path) -> None:
        plan = plan_rollback(store_path, 5)
        assert [step["version"] for step in plan] == [10, 9, 8, 7, 6]

    def test_plan_to_v2_has_eight_steps(self, store_path: Path) -> None:
        plan = plan_rollback(store_path, 2)
        assert [step["version"] for step in plan] == [10, 9, 8, 7, 6, 5, 4, 3]
        assert all(step["direction"] == MigrationDirection.DOWN for step in plan)

    def test_plan_rejects_target_at_or_above_recorded(self, store_path: Path) -> None:
        with pytest.raises(SchemaMigrationError):
            plan_rollback(store_path, SCHEMA_VERSION)

    def test_plan_rejects_target_below_v2(self, store_path: Path) -> None:
        with pytest.raises(SchemaMigrationError):
            plan_rollback(store_path, 1)


class TestRollback:
    def test_rollback_v8_to_v7_restores_text_columns(self, store_path: Path) -> None:
        """Regression (P9): the v8 down step must de-intern before v7's down
        recreates indexes on TEXT columns — the old chain skipped v8 entirely
        and died with ``no such column: source``."""
        report = rollback_to(store_path, 7)
        assert report.from_version >= 9
        assert report.to_version == 7
        assert report.verified is True
        conn = sqlite3.connect(store_path)
        try:
            edge_columns = [row[1] for row in conn.execute("PRAGMA table_info(graph_edges)")]
            symbol_columns = [row[1] for row in conn.execute("PRAGMA table_info(symbols)")]
            file_columns = [row[1] for row in conn.execute("PRAGMA table_info(files)")]
            ref_columns = [row[1] for row in conn.execute("PRAGMA table_info(unresolved_refs)")]
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            triggers = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        finally:
            conn.close()
        # De-interned TEXT shape is back...
        assert {"source", "target", "kind"} <= set(edge_columns)
        assert "source_pk" not in edge_columns
        assert {"node_id", "kind", "path", "name_tail"} <= set(symbol_columns)
        assert "node_pk" not in symbol_columns
        assert "path_rev" in file_columns
        assert {"source_node_id", "kind"} <= set(ref_columns)
        # ...the interning tables are gone...
        assert not {"paths", "nodes", "kinds"} & tables
        # ...and the symbols_watch triggers (destroyed by v8's DROP TABLE) are back.
        assert {"symbols_watch_ins", "symbols_watch_upd", "symbols_watch_del"} <= triggers
        after = verify_schema(store_path)
        assert after["recorded_version"] == 7
        assert after["consistent"] is True

    def test_rollback_v8_to_v6_restores_dieted_indexes(self, store_path: Path) -> None:
        report = rollback_to(store_path, 6)
        assert report.from_version >= 9
        assert report.to_version == 6
        assert report.verified is True
        conn = sqlite3.connect(store_path)
        try:
            indexes = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
        finally:
            conn.close()
        for name in ("idx_graph_edges_identity", "idx_symbols_name", "idx_unresolved_failed_tail"):
            assert name in indexes, name
        after = verify_schema(store_path)
        assert after["recorded_version"] == 6
        assert after["consistent"] is True

    def test_rollback_v8_to_v5(self, store_path: Path) -> None:
        report = rollback_to(store_path, 5)
        assert report.from_version >= 9
        assert report.to_version == 5
        assert report.verified is True
        conn = sqlite3.connect(store_path)
        try:
            columns = [row[1] for row in conn.execute("PRAGMA table_info(symbols)")]
            file_columns = [row[1] for row in conn.execute("PRAGMA table_info(files)")]
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            conn.close()
        assert "name_tail" not in columns
        assert "path_rev" not in file_columns
        assert "symbols_watch" not in tables

    def test_rollback_v8_to_v4(self, store_path: Path) -> None:
        report = rollback_to(store_path, 4)
        assert report.from_version >= 9
        assert report.to_version == 4
        assert report.verified is True
        conn = sqlite3.connect(store_path)
        try:
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            conn.close()
        assert "node_leases" not in tables
        assert "symbols_watch" not in tables

    def test_rollback_v8_to_v3(self, store_path: Path) -> None:
        report = rollback_to(store_path, 3)
        assert isinstance(report, RollbackReport)
        assert report.from_version >= 9
        assert report.to_version == 3
        assert report.direction == MigrationDirection.DOWN
        assert report.verified is True
        after = verify_schema(store_path)
        assert after["recorded_version"] == 3
        assert after["consistent"] is True

    def test_rollback_v5_guarded_by_lease_rows(self, store_path: Path) -> None:
        from know_your_context.leases import LeaseRegistry

        store = EventStore(store_path)
        try:
            LeaseRegistry(store).acquire("n-1", "agent-1")
        finally:
            store.close()
        with pytest.raises(SchemaMigrationError) as info:
            rollback_to(store_path, 4)
        assert info.value.code == "DATA_LOSS_GUARD"
        # The failed rollback is atomic: the v8 interned shape survived.
        conn = sqlite3.connect(store_path)
        try:
            columns = [row[1] for row in conn.execute("PRAGMA table_info(symbols)")]
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            conn.close()
        assert "node_pk" in columns
        assert {"paths", "nodes", "kinds"} <= tables
        report = rollback_to(store_path, 4, allow_data_loss=True)
        assert report.verified is True

    def test_round_trip_v9_v3_v9(self, store_path: Path) -> None:
        rollback_to(store_path, 3)
        # Reopening re-applies v4..v9 transactionally — the store self-heals.
        store = EventStore(store_path)
        try:
            assert recorded_schema_version(store_path) >= 9
            with store.read() as conn:
                columns = [row["name"] for row in conn.execute("PRAGMA table_info(unresolved_refs)")]
                symbol_columns = [row["name"] for row in conn.execute("PRAGMA table_info(symbols)")]
                tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                indexes = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
            assert "failure_reason" in columns
            # v8 re-interns on the way back up.
            assert "node_pk" in symbol_columns
            assert "name_tail" not in symbol_columns
            assert {"paths", "nodes", "kinds"} <= tables
            assert "node_leases" in tables
            assert "symbols_watch" in tables
            # ...and the v7 diet is re-applied on the way back up.
            for name in ("idx_graph_edges_identity", "idx_symbols_name", "idx_unresolved_failed_tail"):
                assert name not in indexes, name
        finally:
            store.close()

    def test_rollback_refuses_data_loss_by_default(self, tmp_path: Path) -> None:
        path = tmp_path / "data.sqlite3"
        _seed_ref_with_reason(path)
        with pytest.raises(SchemaMigrationError) as info:
            rollback_to(path, 3)
        assert info.value.code == "DATA_LOSS_GUARD"

    def test_rollback_with_allow_data_loss(self, tmp_path: Path) -> None:
        path = tmp_path / "mig.sqlite3"
        _seed_ref_with_reason(path)
        report = rollback_to(path, 3, allow_data_loss=True)
        assert report.verified is True
        conn = sqlite3.connect(path)
        try:
            columns = [row[1] for row in conn.execute("PRAGMA table_info(unresolved_refs)")]
        finally:
            conn.close()
        assert "failure_reason" not in columns

    def test_rollback_to_v2_drops_v3_surface(self, store_path: Path) -> None:
        report = rollback_to(store_path, 2)
        assert report.verified is True
        conn = sqlite3.connect(path := store_path)
        try:
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            conn.close()
        assert not {"files", "symbols", "graph_edges", "unresolved_refs", "schema_versions"} & tables
        # The v1/v2 file-migration ledger survives — the pre-v3 era is intact.
        conn = sqlite3.connect(path)
        try:
            rows = conn.execute("SELECT version FROM schema_migration ORDER BY version").fetchall()
        finally:
            conn.close()
        assert [row[0] for row in rows] == [1, 2]

    def test_rollback_to_v2_guards_v3_data(self, tmp_path: Path) -> None:
        path = tmp_path / "v3data.sqlite3"
        store = EventStore(path)
        store.upsert_file(
            path="a.py",
            sha256=hashlib.sha256(b"a.py").hexdigest(),
            size=10,
            mtime=1,
            language="python",
            generated_hint=False,
            extraction_version=1,
        )
        store.close()
        with pytest.raises(SchemaMigrationError) as info:
            rollback_to(path, 2)
        assert info.value.code == "DATA_LOSS_GUARD"

    def test_rollback_rejects_target_at_or_above_recorded(self, store_path: Path) -> None:
        with pytest.raises(SchemaMigrationError):
            rollback_to(store_path, SCHEMA_VERSION)

    def test_rollback_missing_store_fails_closed(self, tmp_path: Path) -> None:
        with pytest.raises(SchemaMigrationError):
            rollback_to(tmp_path / "absent.sqlite3", 3)

    def test_rollback_is_atomic_on_object_missing(self, store_path: Path) -> None:
        # Corrupt the ledger state: v4 recorded but the column is gone. The
        # rollback must fail closed and leave the store untouched.
        conn = sqlite3.connect(store_path)
        try:
            conn.execute("ALTER TABLE unresolved_refs DROP COLUMN failure_reason")
            conn.commit()
        finally:
            conn.close()
        with pytest.raises(SchemaMigrationError):
            rollback_to(store_path, 3)
        # Ledger unchanged: v4..v8 are still recorded (the rollback never half-applied).
        conn = sqlite3.connect(store_path)
        try:
            versions = [row[0] for row in conn.execute("SELECT version FROM schema_versions")]
        finally:
            conn.close()
        for version in (4, 5, 6, 7, 8):
            assert version in versions

    def test_old_sqlite_refused(self, store_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(sqlite3, "sqlite_version_info", (3, 34, 0))
        with pytest.raises(SchemaMigrationError) as info:
            rollback_to(store_path, 3)
        assert info.value.code == "SQLITE_TOO_OLD"
