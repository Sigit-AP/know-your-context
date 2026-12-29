"""The run-scoped intern cache must be correct across batches and deterministic.

The old ``_intern_batch`` rebuilt its maps from the whole ``nodes``/``paths``
table for **every** file batch, which is O(files × table) and was measured as the
dominant cost on a 3,404-file tree.  Caching the maps is only an improvement if
it changes nothing else:

* a value interned in batch 1 must be reused (same pk) in batch 2,
* genuinely new values must be inserted in **sorted** order, so pk assignment
  does not depend on ``PYTHONHASHSEED`` (artifact byte-stability depends on it),
* a fresh cache per run must never serve pks from a previous inventory,
* the returned maps must reflect every value the caller asked for.
"""

from __future__ import annotations

import sqlite3

import pytest

from know_your_context.ingest.pipeline import _intern_batch, _InternCache


@pytest.fixture()
def conn(tmp_path):
    path = tmp_path / "store.sqlite3"
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    c.executescript(
        """
        CREATE TABLE nodes (node_pk INTEGER PRIMARY KEY AUTOINCREMENT, node_id TEXT UNIQUE NOT NULL);
        CREATE TABLE kinds (kind_id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT UNIQUE NOT NULL);
        CREATE TABLE paths (path_id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT UNIQUE NOT NULL);
        """
    )
    c.execute("BEGIN")
    yield c
    c.rollback()
    c.close()


def call(cache, conn, *, nodes=(), kinds=(), paths=()):
    return _intern_batch(
        conn, node_ids=set(nodes), kinds=set(kinds), paths=set(paths), cached=cache
    )


class TestReuseAcrossBatches:
    def test_second_batch_reuses_the_first_pk(self, conn):
        cache = _InternCache()
        n1, _, _ = call(cache, conn, nodes=["a"], kinds=["function"], paths=["a.py"])
        n2, _, _ = call(cache, conn, nodes=["a"], kinds=["function"], paths=["a.py"])
        assert n2["a"] == n1["a"]

    def test_new_values_are_added_without_disturbing_old_ones(self, conn):
        cache = _InternCache()
        first, _, _ = call(cache, conn, nodes=["a"], kinds=["function"], paths=["a.py"])
        second, _, _ = call(cache, conn, nodes=["a", "b"], kinds=["function"], paths=["a.py", "b.py"])
        assert second["a"] == first["a"]
        assert second["b"] != first["a"]
        assert len({first["a"], second["b"]}) == 2

    def test_counts_match_sqlite_after_two_batches(self, conn):
        cache = _InternCache()
        call(cache, conn, nodes=["a", "b"], kinds=["function", "class"], paths=["a.py"])
        call(cache, conn, nodes=["b", "c"], kinds=["function", "method"], paths=["b.py"])
        assert conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM kinds").fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM paths").fetchone()[0] == 2


class TestDeterminism:
    def test_insert_order_is_sorted_not_set_order(self, conn):
        cache = _InternCache()
        # A set's iteration order follows PYTHONHASHSEED; the cache must sort.
        call(cache, conn, nodes={"zeta", "alpha", "mu"}, kinds={"k"}, paths={"p.py"})
        rows = [r[0] for r in conn.execute("SELECT node_id FROM nodes ORDER BY node_pk")]
        assert rows == ["alpha", "mu", "zeta"]

    def test_two_caches_over_equal_input_assign_the_same_pks(self, tmp_path):
        def build(sub: str) -> dict[str, int]:
            c = sqlite3.connect(tmp_path / f"{sub}.sqlite3")
            c.row_factory = sqlite3.Row
            c.executescript(
                "CREATE TABLE nodes (node_pk INTEGER PRIMARY KEY AUTOINCREMENT, node_id TEXT UNIQUE NOT NULL);"
                "CREATE TABLE kinds (kind_id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT UNIQUE NOT NULL);"
                "CREATE TABLE paths (path_id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT UNIQUE NOT NULL);"
            )
            cache = _InternCache()
            out, _, _ = call(cache, c, nodes={"b", "a", "c"}, kinds={"x"}, paths={"f.py"})
            c.close()
            return out

        assert build("one") == build("two")


class TestFreshCachePerRun:
    def test_a_new_cache_rereads_the_table(self, conn):
        old = _InternCache()
        first, _, _ = call(old, conn, nodes=["a"], kinds=["function"], paths=["a.py"])
        # A different writer adds a row; a stale cache would not have it.
        conn.execute("INSERT INTO nodes (node_id) VALUES ('external')")
        fresh = _InternCache()
        after, _, _ = call(fresh, conn, nodes=["a", "external"], kinds=["function"], paths=["a.py"])
        assert after["a"] == first["a"], "existing pk must be re-read, not reassigned"
        assert "external" in after

    def test_a_reused_cache_would_have_been_stale(self, conn):
        stale = _InternCache()
        call(stale, conn, nodes=["a"], kinds=["function"], paths=["a.py"])
        conn.execute("INSERT INTO nodes (node_id) VALUES ('external')")
        # Documented hazard: this is why ``_run`` builds a new cache per inventory.
        _, _, _ = call(stale, conn, nodes=["a"], kinds=["function"], paths=["a.py"])
        assert "external" not in stale.nodes