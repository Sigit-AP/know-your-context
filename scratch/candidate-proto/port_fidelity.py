"""Port fidelity across the five recorded instances (no new metric is computed).

For each fully-probed instance, compares the product's new per-file aggregation
with the prototype's variant-H collapse on the SAME snapshot and the SAME
consulted set. Reports:

* the gold file's 1-based position under each,
* whether the two file orders are identical,
* the only structural difference found: the port resolves a node's file from its
  own ``code://`` provenance (so a ``module:`` branch node counts toward its
  file), while the prototype's mapper used the ``nodes ⋈ symbols ⋈ paths`` join
  with a basename fallback and therefore dropped those nodes.

This is a fidelity check against recorded rows, not a benchmark: no recall or
MRR is computed and no number here is a result.

Usage: .venv/bin/python scratch/candidate-proto/port_fidelity.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO / "bench" / "institutional"))
sys.path.insert(0, str(REPO / "scratch" / "candidate-proto"))

from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

PRODUCT = KnowledgeService._ordered_candidates  # captured before probe patches it

import probe  # noqa: E402
import swebench  # noqa: E402

QIDS = [
    "pallets__flask-5063",
    "psf__requests-2674",
    "mwaskom__seaborn-2848",
    "pydata__xarray-4248",
    "sphinx-doc__sphinx-8273",
]


def collapse(ids, keyfn) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for node_id in ids:
        key = keyfn(node_id)
        if key is None or key in seen:
            continue
        seen.add(key)
        ordered.append(key)
    return ordered


def one(qid: str) -> dict:
    row = probe.segment_row(qid)
    work = probe.WORKROOT / qid
    if not (work / "kyc.sqlite3").exists():
        return {"qid": qid, "skipped": "no store"}
    store = EventStore(work / "kyc.sqlite3")
    svc = KnowledgeService(store, GraphProjector(store, output_root=work / "projection"))
    snapshot = svc._snapshot(store.knowledge_high_watermark())
    docs, _ = swebench.tree_docs(Path(row["repo_path"]))
    file_map = {doc.doc_id: doc.doc_id for doc in docs}
    mapper = probe.Mapper(work / "kyc.sqlite3", file_map)
    probe.STATE["mapper"] = mapper
    probe.STATE["gold"] = row["gold_files"][0]

    request = QueryRequest(purpose=row["query"][:512], token_budget=8192, max_nodes=128)
    outcome = snapshot.router.route(
        domain=None, purpose=request.purpose, context_tags=request.context_tags
    )
    root = outcome.root_node_id
    if root is None:
        return {"qid": qid, "skipped": f"router {outcome.status}"}
    report = snapshot.traversal.traverse(
        root,
        depth=request.depth,
        mode=request.mode.value,
        relation_allowlist=None,
        max_nodes=request.max_nodes,
        max_edges=request.max_edges,
    )
    consulted = {node_id for node_id in report.nodes if node_id in snapshot.nodes}

    probe.variant(gate=True, seed_cap=True, file_dedupe=False, file_agg=True)
    proto_ids = list(probe._ordered_candidates_patched(snapshot, root, set(consulted), request))
    probe.variant(gate=True, seed_cap=True, file_dedupe=False, file_agg=True)
    product_ids = PRODUCT(snapshot, root, set(consulted), request)

    def proto_file(node_id: str) -> str | None:
        return mapper.path(node_id, snapshot.nodes.get(node_id, {}).get("label"))

    def product_file(node_id: str) -> str | None:
        path, _ = KnowledgeService._code_location(snapshot.nodes.get(node_id, {}))
        return path if path in file_map else None

    proto_files = collapse(proto_ids, proto_file)
    product_files = collapse(product_ids, product_file)
    gold = row["gold_files"][0]

    def pos(seq: list[str]) -> int | None:
        return seq.index(gold) + 1 if gold in seq else None

    out = {
        "qid": qid,
        "consulted": len(consulted),
        "proto_emitted": len(proto_ids),
        "product_emitted": len(product_ids),
        "proto_files": len(proto_files),
        "product_files": len(product_files),
        "file_order_identical": proto_files == product_files,
        "gold_proto": pos(proto_files),
        "gold_product": pos(product_files),
        "gold_product_top10": (pos(product_files) or 99) <= 10,
        "one_node_per_file": len(product_files) == len([f for f in map(product_file, product_ids) if f]),
    }
    store.close()
    return out


if __name__ == "__main__":
    rows = [one(qid) for qid in QIDS]
    for row in rows:
        print(json.dumps(row))