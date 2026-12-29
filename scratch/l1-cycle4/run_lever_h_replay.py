"""Lever H: label promotion restricted to labels that are unique to one file.

Diagnosis (measured, not guessed): lever G's two remaining recall losses both came
from a label that appears in many files. On `mwaskom__seaborn-3190` the promoted
label `_plot` exists in **9 files** (seaborn/_marks/base.py, area.py, bar.py,
line.py, text.py, dot.py, _core/plot.py, tests/_core/test_plot.py ...). On
`matplotlib-26011` the label `_base` likewise exists across many files.

So the rule: promote a node only when its label appears as a label in **exactly one
file** in this snapshot. A label that names many files does not identify a file.

Replay only (no ingest): uses the 91 stores that already exist from the three
samples. Writes scratch/h-replay/results/<qid>.json
"""

from __future__ import annotations

import json
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))
sys.path.insert(0, str(REPO / "scratch" / "l1-cycle4"))

from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

from bench.institutional import swebench  # noqa: E402
import run_heldout as H  # noqa: E402

ROOT = REPO / "scratch" / "h-replay"
OUT = ROOT / "results"
STORES = [
    REPO / "scratch/l1-cycle4/work",
    REPO / "scratch/heldout/work",
    REPO / "scratch/heldout-g/work",
]


def label_file_counts(nodes) -> dict[str, int]:
    """label -> number of distinct source_file values carrying that label."""
    seen: dict[str, set[str]] = defaultdict(set)
    for node in nodes:
        label = str(node.get("label") or "").strip()
        path = str(node.get("source_file") or "")
        if label and path:
            seen[label].add(path)
    return {label: len(paths) for label, paths in seen.items()}


def main() -> int:
    rows = {r["qid"]: r for r in swebench.load_rows()}
    OUT.mkdir(parents=True, exist_ok=True)
    seen_qids: set[str] = set()
    for base in STORES:
        if not base.exists():
            continue
        for work in sorted(base.iterdir()):
            qid = work.name
            if qid in seen_qids:
                continue
            if not (work / "kyc.sqlite3").exists() or not (work / "projection").exists():
                continue
            seen_qids.add(qid)
            target = OUT / f"{qid}.json"
            if target.exists():
                continue
            row = rows.get(qid)
            if row is None:
                continue
            cell = ROOT / "work" / qid
            if cell.exists():
                shutil.rmtree(cell)
            cell.mkdir(parents=True)
            shutil.copy2(work / "kyc.sqlite3", cell / "kyc.sqlite3")
            shutil.copytree(work / "projection", cell / "projection", dirs_exist_ok=True)

            store = EventStore(str(cell / "kyc.sqlite3"))
            svc = KnowledgeService(store, GraphProjector(store, output_root=cell / "projection"))
            snap = svc._snapshot(store.knowledge_high_watermark())
            nf = {nid: str(n["source_file"]) for nid, n in snap.nodes.items() if n.get("source_file")}
            counts = label_file_counts(snap.nodes.values())
            unique_labels = {label for label, n in counts.items() if n == 1}
            req = QueryRequest(purpose=row["query"][:512], token_budget=8192, max_nodes=128)
            gold = row["gold_files"][0]

            def once() -> dict:
                t0 = time.monotonic()
                resp = svc.query(req)
                ms = (time.monotonic() - t0) * 1000.0
                files: list[str] = []
                for item in resp.results:
                    p = nf.get(item.node_id)
                    if p and p not in files:
                        files.append(p)
                rank = files.index(gold) + 1 if gold in files else None
                return {"latency_ms": ms, "tokens": resp.estimated_tokens,
                        "truncated": bool(resp.truncated), "gold_rank": rank,
                        "recall10": float(rank is not None and rank <= 10),
                        "rr": 1.0 / rank if rank is not None and rank <= 10 else 0.0,
                        "top10": files[:10]}

            baseline = once()
            named = H.identifiers(req.purpose)
            eligible = {n for n in named if H.specific(n)} & unique_labels
            original = KnowledgeService._ordered_candidates

            def boosted(snapshot_, root_node_id, candidate_ids, request_):
                order = original(snapshot_, root_node_id, candidate_ids, request_)
                prom, rest = [], []
                for nid in order:
                    node = snapshot_.nodes.get(nid, {})
                    label = str(node.get("label") or "").strip()
                    path = str(node.get("source_file") or "")
                    if path and H.is_test_path(path):
                        rest.append(nid)
                        continue
                    if label and label in eligible and not prom:
                        prom.append(nid)
                    else:
                        rest.append(nid)
                return prom + rest

            KnowledgeService._ordered_candidates = staticmethod(boosted)
            try:
                lever = once()
            finally:
                KnowledgeService._ordered_candidates = staticmethod(original)
            store.close()
            shutil.rmtree(cell, ignore_errors=True)
            rec = {"qid": qid, "source": base.name, "status": "OK", "gold": gold,
                   "baseline": baseline, "lever": lever}
            target.write_text(json.dumps(rec, indent=1))
            print(f"{qid:40} {baseline['gold_rank']} -> {lever['gold_rank']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
