"""Lever C measurement: index the existing ``source_file`` field.

Pre-registration: docs/institutional/prereg-lever-c-source-file.md (pending decision).
Reuses the 36 stores from cycle 4 (no re-ingest). Two variants on the SAME store
and snapshot; only the projection index differs.

  baseline    — shipped LexicalIndex.from_graph_nodes
  lever_c     — the same, with source_file tokens folded into the existing
                "summary" field slot (0 artifact bytes, no schema change)

Run:  .venv/bin/python scratch/l1-cycle4/run_lever_c.py [--qid QID ...]
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import statistics
import sys
import time
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.retrieval import LexicalIndex, tokenize  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

from bench.institutional import swebench  # noqa: E402

ROOT = REPO / "scratch" / "l1-cycle4"
WORK = ROOT / "work"
OUT = ROOT / "results" / "lever-c"
EXCLUDED = {"sympy__sympy-24066"}

_ORIGINAL = LexicalIndex.from_graph_nodes.__func__


VARIANT = "full"  # "full" = whole path; "basename" = file name only


def _index_with_source_file(cls, nodes):
    """Same index, plus source_file tokens folded into the summary field slot."""

    def _entries():
        for node in nodes:
            node_id = str(node.get("id"))
            label = str(node.get("label") or node_id)
            tags = [str(t) for t in node.get("context_tags", []) if isinstance(t, str)]
            terms = set(tokenize(label))
            source_file = node.get("source_file")
            if source_file:
                text = str(source_file)
                if VARIANT == "basename":
                    text = text.rsplit("/", 1)[-1]
                terms.update(tokenize(text))
            fields = {
                "node_id": frozenset(tokenize(node_id.replace("_", " "))),
                "aliases": frozenset(),
                "summary": frozenset(terms),
                "context_tags": frozenset(t for tag in tags for t in tokenize(tag)),
            }
            yield node_id, fields

    return cls(_entries())


def run_cell(qid: str, row: dict, gold: str) -> dict:
    src = WORK / qid
    if not (src / "kyc.sqlite3").exists():
        return {"qid": qid, "status": "MISSING_STORE"}
    cell_root = ROOT / "c-work" / qid
    if cell_root.exists():
        shutil.rmtree(cell_root)
    cell_root.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / "kyc.sqlite3", cell_root / "kyc.sqlite3")
    shutil.copytree(src / "projection", cell_root / "projection", dirs_exist_ok=True)

    store = EventStore(cell_root / "kyc.sqlite3")
    service = KnowledgeService(store, GraphProjector(store, output_root=cell_root / "projection"))
    snapshot = service._snapshot(store.knowledge_high_watermark())

    # node id -> repository-relative path, from the projection snapshot itself
    node_file = {}
    for node_id, node in snapshot.nodes.items():
        sf = node.get("source_file")
        if sf:
            node_file[node_id] = str(sf)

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

    # NOTE: the index is built lazily inside the service snapshot, so we must
    # install the patch BEFORE the snapshot indexes. Rebuild the snapshot in place.
    baseline = query_once()

    # ``_Snapshot.index`` is a lazy property, so dropping the cached index and
    # patching the classmethod is enough to rebuild it with source_file terms.
    snapshot._index = None
    original = LexicalIndex.from_graph_nodes
    LexicalIndex.from_graph_nodes = classmethod(_index_with_source_file)
    try:
        lever = query_once()
    finally:
        LexicalIndex.from_graph_nodes = original
        snapshot._index = None

    store.close()
    shutil.rmtree(cell_root, ignore_errors=True)
    return {
        "qid": qid,
        "status": "OK",
        "gold": gold,
        "baseline": baseline,
        "lever": lever,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qid", action="append")
    parser.add_argument("--variant", default="full", choices=["full", "basename"])
    args = parser.parse_args()
    global VARIANT
    VARIANT = args.variant

    rows = {row["qid"]: row for row in swebench.load_rows()}
    out = ROOT / "results" / ("lever-c" if args.variant == "full" else f"lever-{args.variant}")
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
            print(f"{qid:40} base={result['baseline']['gold_rank']} lever={result['lever']['gold_rank']}",
                  flush=True)
        else:
            print(f"{qid:40} {result['status']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
