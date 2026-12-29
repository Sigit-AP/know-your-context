#!/usr/bin/env python
"""W-A: verify W1 (codeintel) + W2 (knowledge query) correctness on the dieted
L1 store vs the pre-diet baseline store (scratch/w-a/l1.sqlite3, schema v6).

Runs a fixed battery of real read queries against both stores and diffs the
results byte-for-byte. Any difference is a correctness regression.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from know_your_context.store import EventStore  # noqa: E402

BEFORE = REPO / "scratch" / "w-a" / "l1.sqlite3"
AFTER = REPO / "scratch" / "w-a" / "l1_dieted.sqlite3"


def battery(store: EventStore) -> dict[str, object]:
    out: dict[str, object] = {}
    with store.read() as conn:
        out["counts"] = dict(
            conn.execute(
                "SELECT (SELECT COUNT(*) FROM files), (SELECT COUNT(*) FROM symbols), "
                "(SELECT COUNT(*) FROM graph_edges), (SELECT COUNT(*) FROM unresolved_refs)"
            ).fetchone()
        )
        # W1-style: exact + insensitive symbol lookup, adjacency, edge kinds
        out["exact_hit"] = [
            (r["node_id"], r["name"], r["path"]) for r in conn.execute(
                "SELECT * FROM symbols WHERE lower(name) = lower(?) AND name = ? ORDER BY path, line, col, node_id",
                ("README", "README"),
            ).fetchall()
        ][:10]
        out["insensitive_count"] = conn.execute(
            "SELECT COUNT(*) FROM symbols WHERE lower(name) = lower(?)", ("readme",)
        ).fetchone()[0]
        out["edge_kinds"] = conn.execute("SELECT kind, COUNT(*) FROM graph_edges GROUP BY kind ORDER BY kind").fetchall()
        out["adjacency_sample"] = [
            (r["target"], r["kind"]) for r in conn.execute(
                "SELECT target, kind FROM graph_edges WHERE source = (SELECT source FROM graph_edges LIMIT 1) ORDER BY target, kind"
            ).fetchall()
        ]
        # W2-style: failed refs by tail (the dieted partial index path)
        out["failed_tails"] = conn.execute(
            "SELECT name_tail, COUNT(*) FROM unresolved_refs WHERE status = 'failed' GROUP BY name_tail ORDER BY name_tail LIMIT 10"
        ).fetchall()
        out["failed_one_tail"] = [
            r["ref_id"] for r in conn.execute(
                "SELECT * FROM unresolved_refs WHERE status = 'failed' AND name_tail = ? ORDER BY ref_id",
                (out["failed_tails"][0][0] if out["failed_tails"] else "",),
            ).fetchall()
        ]
        # Edge-count aggregate (the codeintel memo query)
        out["edge_count"] = conn.execute(
            "SELECT COUNT(*) FROM (SELECT DISTINCT e.source, e.target, e.kind, IFNULL(e.line, 0)"
            " FROM graph_edges e JOIN symbols s ON s.node_id = e.source JOIN symbols t ON t.node_id = e.target"
            " WHERE e.source <> '' AND e.target <> '' AND e.kind <> '' AND e.source <> e.target)"
        ).fetchone()[0]
    # Store-API level: symbols_named exact/insensitive, failed_unresolved_refs
    rows = store.symbols_named("README")
    out["api_exact"] = [(r.node_id, r.name) for r in rows]
    out["api_insensitive"] = len(store.symbols_named("readme", case_insensitive=True))
    out["api_failed_tail"] = [r.ref_id for r in store.failed_unresolved_refs(name_tail=out["failed_tails"][0][0] if out["failed_tails"] else "")]
    out["api_failed_all_count"] = len(store.failed_unresolved_refs())
    return out


def main() -> None:
    before_store = EventStore(BEFORE)
    after_store = EventStore(AFTER)
    try:
        b = battery(before_store)
        a = battery(after_store)
    finally:
        before_store.close()
        after_store.close()
    # The BEFORE store predates v7 and carries applied_at timestamps etc. —
    # compare only the query-result keys.
    keys = sorted(b.keys())
    mismatches = [k for k in keys if b[k] != a[k]]
    report = {"keys_compared": keys, "mismatches": mismatches, "verdict": "IDENTICAL" if not mismatches else "DIVERGED"}
    print(json.dumps(report, indent=1, default=str))
    if mismatches:
        for k in mismatches:
            print(f"--- {k} BEFORE: {b[k]!r}", file=sys.stderr)
            print(f"--- {k} AFTER:  {a[k]!r}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
