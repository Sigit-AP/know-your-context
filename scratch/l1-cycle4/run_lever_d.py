"""Lever D: query-time path boost, no index change (IDF stays untouched).

Why: lever C proved that folding source_file into the index raises MRR
(0.2133 -> 0.3281) but *dilutes global IDF* and dropped recall on 4 instances
whose query names no file (pylint-7228, pytest-5692, sphinx-8595, sphinx-8801).

Lever D keeps the shipped index exactly as it is, and instead reorders only
the candidates the query already produced: a node whose file *basename* shares
a token with the query is promoted. Nothing is added to the index, so no IDF
changes; no baseline candidate is dropped, so recall cannot fall by removal.

Run: .venv/bin/python scratch/l1-cycle4/run_lever_d.py [--qid QID ...]
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import sys
import time
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.retrieval import query_terms, tokenize  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

from bench.institutional import swebench  # noqa: E402

ROOT = REPO / "scratch" / "l1-cycle4"
WORK = ROOT / "work"
OUT = ROOT / "results" / "lever-d"
EXCLUDED = {"sympy__sympy-24066"}

MIN_TOKEN_LEN = 4


def _basename(node: dict) -> str:
    sf = node.get("source_file")
    if not sf:
        return ""
    return str(sf).rsplit("/", 1)[-1]


def run_cell(qid: str, row: dict, gold: str) -> dict:
    src = WORK / qid
    if not (src / "kyc.sqlite3").exists():
        return {"qid": qid, "status": "MISSING_STORE"}
    cell_root = ROOT / "d-work" / qid
    if cell_root.exists():
        shutil.rmtree(cell_root)
    cell_root.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / "kyc.sqlite3", cell_root / "kyc.sqlite3")
    shutil.copytree(src / "projection", cell_root / "projection", dirs_exist_ok=True)

    store = EventStore(cell_root / "kyc.sqlite3")
    service = KnowledgeService(store, GraphProjector(store, output_root=cell_root / "projection"))
    snapshot = service._snapshot(store.knowledge_high_watermark())

    node_file = {nid: str(n["source_file"]) for nid, n in snapshot.nodes.items() if n.get("source_file")}
    request = QueryRequest(purpose=row["query"][:512], token_budget=8192, max_nodes=128)

    def query_once() -> dict:
        started = time.monotonic()
        response = service.query(request)
        ms = (time.monotonic() - started) * 1000.0
        files: list[str] = []
        for item in response.results:
            path = node_file.get(item.node_id)
            if path and path not in files:
                files.append(path)
        rank = files.index(gold) + 1 if gold in files else None
        return {
            "latency_ms": ms,
            "tokens": response.estimated_tokens,
            "truncated": bool(response.truncated),
            "gold_rank": rank,
            "recall10": float(rank is not None and rank <= 10),
            "rr": 1.0 / rank if rank is not None and rank <= 10 else 0.0,
            "top10": files[:10],
        }

    baseline = query_once()

    # Query-time boost: promote nodes whose basename shares a query token.
    # The index is NOT touched; only the candidate order returned by
    # _ordered_candidates is adjusted.
    original = KnowledgeService._ordered_candidates

    def boosted(snapshot_, root_node_id, candidate_ids, request_):
        order = original(snapshot_, root_node_id, candidate_ids, request_)
        terms = {t for t in query_terms(request_.purpose) if len(t) >= MIN_TOKEN_LEN}
        if not terms:
            return order
        promoted, rest = [], []
        for node_id in order:
            base = _basename(snapshot_.nodes.get(node_id, {}))
            if base and (set(tokenize(base)) & terms):
                promoted.append(node_id)
            else:
                rest.append(node_id)
        return promoted + rest

    KnowledgeService._ordered_candidates = staticmethod(boosted)
    try:
        lever = query_once()
    finally:
        KnowledgeService._ordered_candidates = staticmethod(original)

    store.close()
    shutil.rmtree(cell_root, ignore_errors=True)
    return {"qid": qid, "status": "OK", "gold": gold, "baseline": baseline, "lever": lever}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qid", action="append")
    args = parser.parse_args()

    rows = {row["qid"]: row for row in swebench.load_rows()}
    OUT.mkdir(parents=True, exist_ok=True)
    qids = args.qid or [q for q in rows if q not in EXCLUDED]
    for qid in qids:
        row = rows.get(qid)
        if row is None:
            continue
        target = OUT / f"{qid}.json"
        if target.exists() and not args.qid:
            continue
        try:
            result = run_cell(qid, row, row["gold_files"][0])
        except Exception as error:  # noqa: BLE001
            result = {"qid": qid, "status": "ERROR", "detail": f"{type(error).__name__}: {error}"}
        target.write_text(json.dumps(result, indent=1))
        if result["status"] == "OK":
            print(f"{qid:40} base={result['baseline']['gold_rank']} lever={result['lever']['gold_rank']}", flush=True)
        else:
            print(f"{qid:40} {result['status']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
