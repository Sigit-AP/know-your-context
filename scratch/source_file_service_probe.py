"""Faithful probe: does indexing ``source_file`` change the SERVICE's final top-10?

The earlier probe ranked the index directly. The service's file ranking comes from
``_ordered_candidates`` (seeded by ``index.rank``) plus ``_aggregate_candidates``,
so the honest test is a full service query with the index monkey-patched.

Both variants run against the SAME store and snapshot; only the index differs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from know_your_context.retrieval import LexicalIndex, tokenize  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402
from know_your_context.contracts import QueryRequest  # noqa: E402
from bench.institutional import swebench  # noqa: E402

WORK = REPO / "scratch" / "l1-cycle4" / "work"
_ORIGINAL = LexicalIndex.from_graph_nodes.__func__


def _with_source_file(cls, nodes):
    """Same index, plus source_file tokens folded into the summary field."""

    def entries():
        for node in nodes:
            node_id = str(node.get("id"))
            label = str(node.get("label") or node_id)
            tags = [str(t) for t in node.get("context_tags", []) if isinstance(t, str)]
            terms = set(tokenize(label)) | set(tokenize(str(node.get("source_file") or "")))
            fields = {
                "node_id": frozenset(tokenize(node_id.replace("_", " "))),
                "aliases": frozenset(),
                "summary": frozenset(terms),
                "context_tags": frozenset(t for tag in tags for t in tokenize(tag)),
            }
            yield node_id, fields

    return cls(entries())


def run_one(qid: str, row: dict, *, with_paths: bool) -> dict:
    work = WORK / qid
    store = EventStore(str(work / "kyc.sqlite3"))
    svc = KnowledgeService(store, GraphProjector(store, output_root=work / "projection"))
    request = QueryRequest(purpose=row["query"][:512], token_budget=8192, max_nodes=128)

    if with_paths:
        LexicalIndex.from_graph_nodes = classmethod(_with_source_file)
    try:
        resp = svc.query(request) if hasattr(svc, "query") else svc.ask(request)
    finally:
        LexicalIndex.from_graph_nodes = classmethod(_ORIGINAL)

    results = resp.results if hasattr(resp, "results") else resp.get("results", [])
    paths = []
    for r in results:
        p = getattr(r, "path", None) or (r.get("path") if isinstance(r, dict) else None) or ""
        if not p:
            p = getattr(r, "source_file", None) or (r.get("source_file") if isinstance(r, dict) else "") or ""
        paths.append(p)
    return {"qid": qid, "n": len(paths), "paths": paths[:10]}


def main() -> int:
    rows = {r["qid"]: r for r in swebench.load_rows()}
    out = []
    for work in sorted(WORK.iterdir()):
        if not (work / "kyc.sqlite3").exists():
            continue
        qid = work.name
        row = rows.get(qid)
        if row is None:
            continue
        gold = row["gold_files"][0]
        base = run_one(qid, row, with_paths=False)
        withp = run_one(qid, row, with_paths=True)

        def rank_of(paths):
            for i, p in enumerate(paths, 1):
                if p == gold:
                    return i
            return None

        out.append({"qid": qid, "gold": gold, "base": rank_of(base["paths"]),
                    "with_paths": rank_of(withp["paths"])})
        print(f"{qid:38} base={out[-1]['base']}  with_paths={out[-1]['with_paths']}", flush=True)

    Path("/root/.hermes/cache/scratch/source-file-service-probe.json").write_text(
        json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
