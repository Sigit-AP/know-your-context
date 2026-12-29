"""Lever E: length-normalised file aggregation.

Hypothesis (measured, not assumed): the shipped aggregation SUMS node scores
per file, so a file with 649 symbol nodes can outrank a 345-node file that the
query actually names. Evidence: on django-11049 the top-10 is 10 test files
(gold = django/db/models/fields/__init__.py, 345 nodes); the two largest files
in the store are 649 and 603 nodes.

Change: rank files by the *density* of evidence (sum / sqrt(node count of the
file)) instead of the raw sum. Still query-time only; the index is untouched,
the candidate set is untouched, recall cannot fall by removal.

Measure against the shipped aggregation on the same snapshot.
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import sys
import time
from decimal import Decimal
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

from bench.institutional import swebench  # noqa: E402

ROOT = REPO / "scratch" / "l1-cycle4"
WORK = ROOT / "work"
OUT = ROOT / "results" / "lever-e"
EXCLUDED = {"sympy__sympy-24066"}
EXPONENT = Decimal("0.5")
MODE = "density"  # density | max


def _density_order(snapshot, ranked_hits, candidate_ids, nodes):
    """Same grouping as _aggregate_candidates, but sum / size**0.5 per file."""
    totals: dict[str, Decimal] = {}
    best: dict[str, tuple[tuple[int, Decimal, int], str]] = {}
    sizes: dict[str, int] = {}
    zero = Decimal(0)
    for position, hit in enumerate(ranked_hits):
        node_id = str(hit.node_id)
        if node_id not in candidate_ids:
            continue
        node = nodes.get(node_id, {})
        path, _ = KnowledgeService._code_location(node)
        key = path or f"\x00{node_id}"
        score = Decimal(hit.score)
        totals[key] = totals.get(key, zero) + score
        sizes[key] = sizes.get(key, 0) + 1
        preference = (0 if node.get("kind") == "branch" else 1, score, -position)
        prior = best.get(key)
        if prior is None or preference > prior[0]:
            best[key] = (preference, node_id)
    if MODE == "max":
        scored = {key: best[key][0][1] for key in totals}
    else:
        scored = {
            key: totals[key] / (Decimal(sizes[key]) ** EXPONENT) if sizes[key] else zero
            for key in totals
        }
    ordered = sorted(scored, key=lambda k: (-scored[k], -best[k][0][2], k))
    return ordered


def run_cell(qid: str, row: dict, gold: str) -> dict:
    src = WORK / qid
    cell_root = ROOT / "e-work" / qid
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
        return {"latency_ms": ms, "tokens": response.estimated_tokens,
                "truncated": bool(response.truncated), "gold_rank": rank,
                "recall10": float(rank is not None and rank <= 10),
                "rr": 1.0 / rank if rank is not None and rank <= 10 else 0.0,
                "files": files[:12]}

    baseline = query_once()

    # Patch only the ordering step: reuse the shipped grouping but re-sort keys
    # by density. We intercept _aggregate_candidates and re-implement the sort.
    original = KnowledgeService._aggregate_candidates

    def density_aggregate(ranked_hits, candidate_ids, nodes, unranked):
        ordered_keys = _density_order(snapshot, ranked_hits, candidate_ids, nodes)
        best = {}
        for position, hit in enumerate(ranked_hits):
            node_id = str(hit.node_id)
            if node_id not in candidate_ids:
                continue
            node = nodes.get(node_id, {})
            path, _ = KnowledgeService._code_location(node)
            key = path or f"\x00{node_id}"
            score = Decimal(hit.score)
            preference = (0 if node.get("kind") == "branch" else 1, score, -position)
            prior = best.get(key)
            if prior is None or preference > prior[0]:
                best[key] = (preference, node_id)
        emitted = [best[k][1] for k in ordered_keys if k in best]
        emitted_set = set(emitted)
        represented = set(ordered_keys)
        tail = [nid for nid in unranked if nid not in emitted_set
                and (KnowledgeService._code_location(nodes.get(nid, {}))[0] or f"\x00{nid}") not in represented]
        return emitted + tail

    KnowledgeService._aggregate_candidates = staticmethod(density_aggregate)
    try:
        lever = query_once()
    finally:
        KnowledgeService._aggregate_candidates = staticmethod(original)

    store.close()
    shutil.rmtree(cell_root, ignore_errors=True)
    return {"qid": qid, "status": "OK", "gold": gold, "baseline": baseline, "lever": lever}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qid", action="append")
    parser.add_argument("--mode", default="density", choices=["density", "max"])
    args = parser.parse_args()
    global MODE
    MODE = args.mode
    rows = {row["qid"]: row for row in swebench.load_rows()}
    out = ROOT / "results" / ("lever-e" if args.mode == "density" else "lever-e-max")
    out.mkdir(parents=True, exist_ok=True)
    qids = args.qid or [q for q in rows if q not in EXCLUDED]
    for qid in qids:
        row = rows.get(qid)
        if row is None:
            continue
        target = out / f"{qid}.json"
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
