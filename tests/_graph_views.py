"""Read-only views that rebuild the logical (text-keyed) graph surface on v8.

Schema v8 interns text keys into integer FKs:

* ``graph_edges`` stores ``source_pk``/``target_pk`` into ``nodes`` and
  ``kind_id`` into ``kinds`` (no more ``source``/``target``/``kind``);
* ``symbols`` stores ``node_pk``/``kind_id``/``path_id`` (no more
  ``node_id``/``kind``/``path``);
* ``unresolved_refs`` stores ``source_node_pk``/``kind_id`` (no more
  ``source_node_id``/``kind``).

Tests assert *behaviour* in terms of the node ids and kind names a caller
sees, so they read through these helpers instead of hand-joining in every
module: the join is the new object surface, the returned rows keep the
columns the assertions were written against.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence

from know_your_context.store import UNRESOLVED_NAME_TAIL_SQL

EDGE_COLUMNS = (
    "ns.node_id AS source, "
    "nt.node_id AS target, "
    "k.kind AS kind, "
    "e.line AS line, "
    "e.col AS col, "
    "e.metadata AS metadata, "
    "e.provenance AS provenance"
)

_EDGE_FROM = (
    " FROM graph_edges e"
    " JOIN nodes ns ON e.source_pk = ns.node_pk"
    " JOIN nodes nt ON e.target_pk = nt.node_pk"
    " JOIN kinds k ON e.kind_id = k.kind_id"
)

SYMBOL_COLUMNS = (
    "n.node_id AS node_id, s.name AS name, k.kind AS kind, p.path AS path, s.line AS line, s.col AS col"
)

_SYMBOL_FROM = (
    " FROM symbols s"
    " JOIN nodes n ON s.node_pk = n.node_pk"
    " JOIN kinds k ON s.kind_id = k.kind_id"
    " JOIN paths p ON s.path_id = p.path_id"
)

#: Schema v9 derives the tail and joins the provenance marker back, exactly as
#: the store's own projection does — the read-side surface is unchanged.
REF_COLUMNS = (
    "r.ref_id AS ref_id, "
    "n.node_id AS source_node_id, "
    "r.target_name AS target_name, "
    f"{UNRESOLVED_NAME_TAIL_SQL} AS name_tail, "
    "k.kind AS kind, "
    "r.status AS status, "
    "fs.seen AS first_seen, "
    "r.attempts AS attempts, "
    "r.failure_reason AS failure_reason"
)

_REF_FROM = (
    " FROM unresolved_refs r"
    " JOIN nodes n ON r.source_node_pk = n.node_pk"
    " JOIN kinds k ON r.kind_id = k.kind_id"
    " JOIN first_seen fs ON fs.first_seen_id = r.first_seen_id"
)


def _select(
    conn: sqlite3.Connection,
    columns: str,
    from_clause: str,
    where: str | None,
    params: Sequence[object],
    order_by: str,
) -> list[sqlite3.Row]:
    sql = f"SELECT {columns}{from_clause}"
    if where:
        sql += f" WHERE {where}"
    if order_by:
        sql += f" ORDER BY {order_by}"
    return conn.execute(sql, tuple(params)).fetchall()


def edge_rows(
    conn: sqlite3.Connection,
    *,
    where: str | None = None,
    params: Sequence[object] = (),
    order_by: str = "e.edge_id",
) -> list[sqlite3.Row]:
    """Edges as ``(source, target, kind, line, col, metadata, provenance)``.

    ``where`` is appended verbatim (aliases: ``e`` for ``graph_edges``,
    ``ns``/``nt`` for the source/target ``nodes``, ``k`` for ``kinds``);
    ``order_by`` accepts the logical output names because SQLite resolves an
    ORDER BY term against the select aliases first.
    """
    return _select(conn, EDGE_COLUMNS, _EDGE_FROM, where, params, order_by)


def symbol_rows(
    conn: sqlite3.Connection,
    *,
    where: str | None = None,
    params: Sequence[object] = (),
    order_by: str = "path, line, col, node_id",
) -> list[sqlite3.Row]:
    """Symbols as ``(node_id, name, kind, path, line, col)`` (aliases: ``s``/``n``/``k``/``p``)."""
    return _select(conn, SYMBOL_COLUMNS, _SYMBOL_FROM, where, params, order_by)


def unresolved_ref_rows(
    conn: sqlite3.Connection,
    *,
    where: str | None = None,
    params: Sequence[object] = (),
    order_by: str = "r.ref_id",
) -> list[sqlite3.Row]:
    """Refs as ``(ref_id, source_node_id, target_name, name_tail, kind, status, ...)``."""
    return _select(conn, REF_COLUMNS, _REF_FROM, where, params, order_by)