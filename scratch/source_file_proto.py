"""Prototype: does indexing the existing ``source_file`` field recover gold files?

The finding under test: every projection node carries ``source_file`` (29,756 of
29,756 on astropy-12907), the string is the file path, and
``LexicalIndex.from_graph_nodes`` never reads it. So a query that names a file
cannot match it — the only indexed path-like token is the node id, which is a
hash for symbols.

This measures, on whatever work stores exist, the gold rank under:
  baseline     — the shipped LexicalIndex fields
  plus_paths   — the same index with ``source_file`` tokens added to the
                 ``summary`` field (an existing field slot; no new bit, no
                 schema change, no artifact byte)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.retrieval import (  # noqa: E402
    LexicalIndex,
    tokenize,
    query_terms,
)
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402
from bench.institutional import swebench  # noqa: E402

WORK = REPO / "scratch" / "l1-cycle4" / "work"


def patched_index(nodes, *, with_paths: bool) -> LexicalIndex:
    """LexicalIndex over projection nodes, optionally with source_file terms."""

    def entries():
        for node in nodes:
            node_id = str(node.get("id"))
            label = str(node.get("label") or node_id)
            tags = [str(t) for t in node.get("context_tags", []) if isinstance(t, str)]
            summary_terms = set(tokenize(label))
            if with_paths:
                summary_terms.update(tokenize(str(node.get("source_file") or "")))
            fields = {
                "node_id": frozenset(tokenize(node_id.replace("_", " "))),
                "aliases": frozenset(),
                "summary": frozenset(summary_terms),
                "context_tags": frozenset(t for tag in tags for t in tokenize(tag)),
            }
            yield node_id, fields

    return LexicalIndex(entries())


def rank_of(hits, gold: str, nodes) -> int | None:
    """First rank whose node's ``source_file`` (or id) equals *gold*."""
    for i, hit in enumerate(hits[:10], 1):
        node = nodes.get(hit.node_id) or {}
        if str(node.get("source_file") or "") == gold or gold in (hit.node_id or ""):
            return i
    return None


def main() -> int:
    rows = {r["qid"]: r for r in swebench.load_rows()}
    out = []
    for work in sorted(WORK.iterdir()):
        store_path = work / "kyc.sqlite3"
        if not store_path.exists():
            continue
        qid = work.name
        row = rows.get(qid)
        if row is None:
            continue
        store = EventStore(str(store_path))
        svc = KnowledgeService(store, GraphProjector(store, output_root=work / "projection"))
        snap = svc._snapshot(store.knowledge_high_watermark())
        terms = query_terms(row["query"][:512])
        gold_file = row["gold_files"][0]

        base_idx = snap.index
        base_hits = base_idx.rank(terms)
        base = rank_of(base_hits, gold_file, snap.nodes)

        path_idx = patched_index(snap.nodes.values(), with_paths=True)
        path_hits = path_idx.rank(terms)
        withp = rank_of(path_hits, gold_file, snap.nodes)

        out.append({"qid": qid, "gold": gold_file, "base_rank": base, "path_rank": withp})
        print(f"{qid:40} base={base}  with_paths={withp}", flush=True)

    Path("/root/.hermes/cache/scratch/source-file-proto.json").write_text(json.dumps(out, indent=1))
    good = sum(1 for r in out if r["path_rank"] and (not r["base_rank"] or r["path_rank"] < r["base_rank"]))
    print(f"\ninstances={len(out)} improved={good}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
