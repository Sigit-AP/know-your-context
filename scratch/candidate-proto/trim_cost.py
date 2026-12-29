"""Where does the prototype's latency go? Trim loop vs candidate work.

Runs variant G twice on one instance: once at the shipped 8,192-token cap (the
service trims results one at a time, re-estimating the whole payload each
iteration) and once with the service cap raised so nothing is trimmed. If the
second is an order of magnitude faster, the cost is the trim loop, not the
candidate generation.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO / "scratch" / "candidate-proto"))

import probe  # noqa: E402  (installs the instrumented _ordered_candidates)
from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402


def run(qid: str, budget: int) -> None:
    row = probe.segment_row(qid)
    work = probe.WORKROOT / qid
    store = EventStore(work / "kyc.sqlite3")
    svc = KnowledgeService(store, GraphProjector(store, output_root=work / "projection"), max_token_budget=max(budget, 8192))
    probe.STATE["mapper"] = probe.Mapper(work / "kyc.sqlite3", {d: d for d in _docs(row)})
    probe.STATE["gold"] = row["gold_files"][0]
    probe.variant(gate=False, seed_cap=False, file_dedupe=True, file_cap=4096, file_agg=True)
    request = QueryRequest(purpose=row["query"][:512], token_budget=budget, max_nodes=128)
    svc.query(request)  # warm
    probe.variant(gate=False, seed_cap=False, file_dedupe=True, file_cap=4096, file_agg=True)
    started = time.monotonic()
    resp = svc.query(request)
    elapsed = (time.monotonic() - started) * 1000
    print(
        json.dumps(
            {
                "qid": qid,
                "budget": budget,
                "ms": round(elapsed, 1),
                "results": len(resp.results),
                "tokens": resp.estimated_tokens,
                "truncated": resp.truncated,
            }
        ),
        flush=True,
    )
    store.close()


def _docs(row: dict):
    import swebench

    docs, _ = swebench.tree_docs(Path(row["repo_path"]))
    return [doc.doc_id for doc in docs]


if __name__ == "__main__":
    qid = sys.argv[1]
    run(qid, 8192)
    run(qid, 65536)