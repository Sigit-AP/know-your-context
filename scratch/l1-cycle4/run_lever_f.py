"""Lever F: exact label-in-query boost.

Measured fact (35 cells): of the 30 queries that do NOT name the gold file,
**26 (86.7%) name a symbol that lives in the gold file** -- e.g. django-11049
names ``DurationField`` (class at hit #6 in the gold file), pylint-5859 names
``--notes``, requests-2674 names ``exceptions``.

Yet the gold file falls to rank 12 there, because the shipped aggregation
SUMS node scores per file and a big test file with many weak ``duration``
hits outranks the one file holding the exactly-named symbol.

Lever F keeps the index and the aggregation untouched, and reorders only the
candidates the query already produced: nodes whose label appears verbatim in
the query text are promoted. No IDF change, no candidate removal.
"""

from __future__ import annotations

import argparse
import json
import shutil
import re
import sys
import time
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
OUT = ROOT / "results" / "lever-f"
CAP = 0  # 0 = promote every exact label match; N = promote at most the first N
EXCLUDED = {"sympy__sympy-24066"}

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")


def run_cell(qid: str, row: dict, gold: str) -> dict:
    src = WORK / qid
    cell_root = ROOT / "f-work" / qid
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

    original = KnowledgeService._ordered_candidates
    named = {m.casefold() for m in IDENT.findall(request.purpose)}
    # Only identifiers that are unlikely to be generic English: require the
    # exact case form as written in the query (CamelCase or snake_case or a
    # dash-option). Lowercasing every word promoted common verbs like "duration"
    # and broke astropy-14365 / sympy-12481.
    exact_named = set(IDENT.findall(request.purpose))

    def boosted(snapshot_, root_node_id, candidate_ids, request_):
        order = original(snapshot_, root_node_id, candidate_ids, request_)
        promoted, rest = [], []
        for node_id in order:
            node = snapshot_.nodes.get(node_id, {})
            label = str(node.get("label") or "").strip()
            specific = (
                any(ch.isupper() for ch in label[1:]) or "_" in label or label not in named
            )
            keep = bool(label) and label in exact_named and specific
            if keep and (CAP == 0 or len(promoted) < CAP):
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
    parser.add_argument("--cap", type=int, default=0)
    args = parser.parse_args()
    global CAP
    CAP = args.cap
    rows = {row["qid"]: row for row in swebench.load_rows()}
    out = ROOT / "results" / ("lever-f" if args.cap == 0 else f"lever-f-cap{args.cap}")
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
