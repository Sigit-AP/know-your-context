"""Resolver tail tier after v8 dropped the materialized ``name_tail`` index (TASK2 WS-B R1, SUB-160).

The v6 fast path (``name_tail = ?``) is gone: v8 derives the tail at query time
from ``name`` and the answer is provably identical to the legacy
``name = ? OR name LIKE '%.tail' OR name LIKE '%::tail'`` scan, for any tail.
Tails containing '.' or '::' take the same LIKE path as before. Also covers
the ``files`` suffix probe for ``_module_file`` (v8 dropped ``files.path_rev``;
the reversed path is computed at query time).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from _retrieval_v2_helpers import add_file, add_symbol
from know_your_context.resolve.resolver import ReferenceResolver, _escape_like
from know_your_context.store import EventStore, SymbolRow

# The v8 tail query (``EventStore.symbols_with_tail``): interned joins, tail
# derived from ``name`` at query time, no materialized tail column.
TAIL_SQL = (
    "SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col "
    "FROM symbols s "
    "JOIN nodes n ON s.node_pk = n.node_pk "
    "JOIN kinds k ON s.kind_id = k.kind_id "
    "JOIN paths p ON s.path_id = p.path_id "
    "WHERE s.name LIKE '%.' || ? OR s.name LIKE '%::' || ? OR s.name = ? "
    "ORDER BY p.path, s.line, s.col, n.node_id"
)
MODULE_SQL = "SELECT * FROM files WHERE path LIKE ? ESCAPE '\\' ORDER BY path"


@pytest.fixture
def store(tmp_path: Path) -> Iterator[EventStore]:
    instance = EventStore(tmp_path / "soul.sqlite3")
    try:
        yield instance
    finally:
        instance.close()


def _legacy_tail_candidates(store: EventStore, tail: str) -> list[SymbolRow]:
    """The pre-v6 implementation, kept here as the reference oracle."""
    found: dict[str, SymbolRow] = {symbol.node_id: symbol for symbol in store.symbols_named(tail)}
    like = _escape_like(tail)
    with store.read() as conn:
        rows = conn.execute(
            "SELECT n.node_id, s.name, k.kind, p.path, s.line, s.col "
            "FROM symbols s "
            "JOIN nodes n ON s.node_pk = n.node_pk "
            "JOIN kinds k ON s.kind_id = k.kind_id "
            "JOIN paths p ON s.path_id = p.path_id "
            "WHERE s.name LIKE ? ESCAPE '\\' OR s.name LIKE ? ESCAPE '\\' "
            "ORDER BY p.path, s.line, s.col, n.node_id",
            (f"%.{like}", f"%::{like}"),
        ).fetchall()
    for row in rows:
        symbol = SymbolRow(
            node_id=str(row["node_id"]),
            name=str(row["name"]),
            kind=str(row["kind"]),
            path=str(row["path"]),
            line=int(row["line"]),
            col=int(row["col"]),
        )
        found.setdefault(symbol.node_id, symbol)
    return sorted(found.values(), key=lambda symbol: (symbol.path, symbol.line, symbol.col, symbol.node_id))


def _explain(store: EventStore, sql: str, params: tuple[str, ...]) -> str:
    with store.read() as conn:
        rows = conn.execute("EXPLAIN QUERY PLAN " + sql, params).fetchall()
    return " | ".join(str(row[-1]) for row in rows)


class TestTailIndexPath:
    def test_index_path_matches_legacy_oracle(self, store: EventStore) -> None:
        add_symbol(store, "pkg.mod.func", "function", "a.py", 1)
        add_symbol(store, "other.func", "function", "b.py", 2)
        add_symbol(store, "func", "function", "c.py", 3)
        add_symbol(store, "pkg::func", "function", "d.py", 4)
        add_symbol(store, "unrelated", "function", "e.py", 5)
        resolver = ReferenceResolver()
        assert resolver._tail_candidates(store, "func") == _legacy_tail_candidates(store, "func")
        assert [symbol.name for symbol in resolver._tail_candidates(store, "func")] == [
            "pkg.mod.func",
            "other.func",
            "func",
            "pkg::func",
        ]

    def test_miss_is_empty(self, store: EventStore) -> None:
        add_symbol(store, "alpha", "function", "a.py", 1)
        resolver = ReferenceResolver()
        assert resolver._tail_candidates(store, "zzz_missing") == []

    def test_tail_query_is_one_symbols_scan(self, store: EventStore) -> None:
        """The v8 tail query touches ``symbols`` once and joins by primary key.

        v8 dropped ``idx_symbols_name_tail`` (the tail is computed from ``name``
        at query time), so the access path is a single ``SCAN symbols`` plus
        PK lookups into ``nodes``/``kinds``/``paths`` — never a per-candidate
        probe or a cartesian join. The oracle test above pins the answers.
        """
        add_symbol(store, "alpha", "function", "a.py", 1)
        detail = _explain(store, TAIL_SQL, ("alpha", "alpha", "alpha"))
        assert detail.count("SCAN") == 1
        assert "SCAN s" in detail
        assert detail.count("SEARCH") == 3  # nodes / kinds / paths, all by PK
        assert "INTEGER PRIMARY KEY" in detail

    def test_exotic_tail_with_double_colon_uses_legacy_path(self, store: EventStore) -> None:
        """A separator-bearing tail is matched by the LIKE scan (v8 has no
        materialized tail to split); the answer stays byte-identical."""
        nid = add_symbol(store, "x.a::b", "function", "a.py", 1)
        resolver = ReferenceResolver()
        candidates = resolver._tail_candidates(store, "a::b")
        assert [symbol.node_id for symbol in candidates] == [nid]
        assert candidates == _legacy_tail_candidates(store, "a::b")

    def test_exotic_tail_with_dot_uses_legacy_path(self, store: EventStore) -> None:
        nid = add_symbol(store, "x.README.md", "variable", "a.py", 1)
        resolver = ReferenceResolver()
        candidates = resolver._tail_candidates(store, "README.md")
        assert [symbol.node_id for symbol in candidates] == [nid]
        assert candidates == _legacy_tail_candidates(store, "README.md")


class TestModuleFileSuffixIndex:
    def test_suffix_match_unchanged(self, store: EventStore) -> None:
        add_file(store, "pkg/mod.py")
        add_file(store, "other/deep/pkg/mod.py")
        add_file(store, "unrelated.py")
        resolver = ReferenceResolver()
        status, payload = resolver._module_file(store, "pkg/mod.py")
        assert status == "hit"
        assert getattr(payload, "path", None) == "pkg/mod.py"
        status, payload = resolver._module_file(store, "mod.py")
        assert status == "ambiguous"
        assert payload == 2
        assert resolver._module_file(store, "absent.py") == ("miss", None)

    def test_suffix_query_is_one_files_scan(self, store: EventStore) -> None:
        """v8 computes the reversed path at query time (``path_rev`` is gone):
        the suffix probe is a single indexed scan of ``files``, ordered by the
        ``path`` primary key, with no temp b-tree.
        """
        add_file(store, "pkg/mod.py")
        detail = _explain(store, MODULE_SQL, ("%/mod.py",))
        assert detail.count("SCAN files") == 1
        assert "TEMP B-TREE" not in detail

    def test_upsert_file_is_suffix_matchable(self, store: EventStore) -> None:
        """Registered files stay reachable by suffix after ``path_rev`` was
        dropped in v8 — the reversal moved to query time, not away."""
        add_file(store, "pkg/mod.py")
        resolver = ReferenceResolver()
        status, payload = resolver._module_file(store, "mod.py")
        assert status == "hit"
        assert getattr(payload, "path", None) == "pkg/mod.py"

    def test_suffix_match_with_glob_metacharacters(self, store: EventStore) -> None:
        """LIKE wildcards in a module name are literal (backslash-escaped)."""
        add_file(store, "pkg/we*rd.py")
        add_file(store, "pkg/weXrd.py")
        resolver = ReferenceResolver()
        status, payload = resolver._module_file(store, "we*rd.py")
        assert status == "hit"
        assert getattr(payload, "path", None) == "pkg/we*rd.py"
