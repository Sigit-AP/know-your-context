"""Which defect: candidate generation or file-level ranking?

Read-only diagnostic over the index the product already built. For each
instance it computes, from `snapshot.index.rank(query_terms)` alone:

  * how many nodes/files the traversal window actually reaches (the depth-2 BFS
    from the routed root), so the "128-node window" can be judged against it;
  * the primary-root gate's blocking count (how many hits it would exclude);
  * four file orderings of the same lexical hits, so the ceiling of a
    candidate-generation fix and the ceiling of a ranking fix are separated:
      shipped   : first occurrence in node order  (the product's own collapse)
      max_score : file's best node score
      sum_score : file's summed node score
      oracle    : is the file in the hit set at all
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from know_your_context import service as service_mod  # noqa: E402
from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

SEGMENT = REPO / ".cache" / "institutional" / "swebench-localization" / "segment.jsonl"
WORKROOT = REPO / "scratch" / "candidate-proto" / "work"
OUT = REPO / "scratch" / "candidate-proto" / "rank-ceiling.jsonl"
K = 10


def row_of(qid: str) -> dict:
    for line in SEGMENT.read_text().splitlines():
        row = json.loads(line)
        if row["qid"] == qid:
            return row
    raise SystemExit(qid)


def main(qid: str) -> None:
    row = row_of(qid)
    gold = row["gold_files"][0]
    work = WORKROOT / qid
    store = EventStore(work / "kyc.sqlite3")
    svc = KnowledgeService(store, GraphProjector(store, output_root=work / "projection"))
    snapshot = svc._snapshot(store.knowledge_high_watermark())

    with sqlite3.connect(f"file:{work / 'kyc.sqlite3'}?mode=ro", uri=True) as conn:
        node_file: dict[str, str] = dict(
            conn.execute(
                "SELECT n.node_id, p.path FROM nodes n "
                "JOIN symbols s ON s.node_pk = n.node_pk JOIN paths p ON p.path_id = s.path_id"
            )
        )
        all_files = {p for (p,) in conn.execute("SELECT DISTINCT p.path FROM paths p")}
    # File-branch nodes carry no symbol row; they carry `code://path#L` provenance
    # instead, and the adapter's basename fallback resolves them. Counting a
    # window file only through the symbol join reports a false zero.
    for nid, node in snapshot.nodes.items():
        if nid in node_file:
            continue
        for item in node.get("provenance") or ():
            if isinstance(item, str) and item.startswith("code://"):
                node_file[nid] = item[len("code://") :].partition("#L")[0]
                break
    label = {nid: node.get("label") for nid, node in snapshot.nodes.items()}

    request = QueryRequest(purpose=row["query"][:512], token_budget=8192, max_nodes=128)
    outcome = snapshot.router.route(domain=None, purpose=request.purpose, context_tags=())
    root = outcome.root_node_id
    report = snapshot.traversal.traverse(
        root, depth=2, mode="bfs", relation_allowlist=None, max_nodes=128, max_edges=256
    )
    primaries = [nid for nid, node in snapshot.nodes.items() if node.get("kind") == "primary"]

    terms = service_mod.query_terms(request.purpose)
    hits = snapshot.index.rank(terms)
    gate = {h.node_id: snapshot.router.primary_root_of(h.node_id) for h in hits}
    blocked = [h for h in hits if gate[h.node_id] != root]

    order = {h.node_id: i for i, h in enumerate(hits)}
    by_file_first: dict[str, int] = {}
    by_file_max: dict[str, float] = {}
    by_file_sum: dict[str, float] = {}
    for hit in hits:
        rel = node_file.get(hit.node_id)
        if rel is None:
            continue
        by_file_first.setdefault(rel, order[hit.node_id])
        by_file_max[rel] = max(by_file_max.get(rel, 0.0), float(hit.score))
        by_file_sum[rel] = by_file_sum.get(rel, 0.0) + float(hit.score)

    def rank_of(order_map: dict[str, Any], key) -> int | None:
        files = sorted(order_map, key=key)
        return files.index(gold) + 1 if gold in files else None

    # does a deeper/wider window reach file nodes at all?
    deep = snapshot.traversal.traverse(
        root, depth=6, mode="bfs", relation_allowlist=None, max_nodes=1024, max_edges=4096
    )
    deep_files = {node_file[n] for n in deep.nodes if n in node_file}
    gold_best = min((i for i, h in enumerate(hits) if node_file.get(h.node_id) == gold), default=None)

    record = {
        "qid": qid,
        "window_deep_nodes": len(deep.nodes),
        "window_deep_files": len(deep_files),
        "window_deep_guards": sorted(deep.guards_hit),
        "gold_best_hit_node_rank": (gold_best + 1) if gold_best is not None else None,
        "seed_cap": 128,
        "corpus_id": row["corpus_id"],
        "gold": gold,
        "files_total": len(all_files),
        "nodes_total": len(snapshot.nodes),
        "primaries": len(primaries),
        "root_is_primary": snapshot.nodes.get(root, {}).get("kind") == "primary",
        "window_nodes_depth2": len(report.nodes),
        "window_files": len({node_file[n] for n in report.nodes if n in node_file}),
        "window_guards": sorted(report.guards_hit),
        "lexical_hits_nodes": len(hits),
        "lexical_hit_files": len(by_file_first),
        "gate_blocked_hits": len(blocked),
        "gate_distinct_roots": len(set(gate.values())),
        "gold_nodes": sum(1 for nid in node_file if node_file[nid] == gold),
        "gold_hit_nodes": sum(1 for h in hits if node_file.get(h.node_id) == gold),
        "gold": gold,
        "file_rank_first_occurrence": rank_of(by_file_first, by_file_first.get),  # type: ignore[arg-type]
        "file_rank_max_score": rank_of(by_file_max, lambda f: (-by_file_max[f], f)),
        "file_rank_sum_score": rank_of(by_file_sum, lambda f: (-by_file_sum[f], f)),
    }
    with OUT.open("a") as fh:
        fh.write(json.dumps(record) + "\n")
    print(json.dumps(record), flush=True)
    store.close()


if __name__ == "__main__":
    main(sys.argv[1])