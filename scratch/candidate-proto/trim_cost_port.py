"""Trim-loop cost: shipped linear drop-one-per-iteration vs the ported search.

Same store, same request, same candidate list. Measures:

  A  the shipped loop: drop one result per iteration, rebuild the whole
     canonical payload each time (implemented here as the reference, using the
     product's own builder so only the *search strategy* differs);
  B  the ported ``_fit_results_to_budget``: one build when the payload fits,
     binary search + bounded upward check when it does not.

Reports wall-clock milliseconds and the number of full payload builds, because
the build count is the mechanism and the clock is only its shadow.

Usage: .venv/bin/python scratch/candidate-proto/trim_cost_port.py <qid> <budget> [<budget> ...]
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO / "bench" / "institutional"))
sys.path.insert(0, str(REPO / "scratch" / "candidate-proto"))

from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

PRODUCT_ORDER = KnowledgeService._ordered_candidates  # captured before probe patches it
import probe  # noqa: E402

WORKROOT = REPO / "scratch" / "candidate-proto" / "work"


def linear_fit(service, ranked, base, node_versions, provenance, watermark, at, budget):
    """The shipped loop, verbatim in strategy: one build per dropped result."""
    builds = 0
    results = list(ranked)
    truncated = False
    while True:
        builds += 1
        response = service._build_query_response(
            results,
            len(results),
            base=base,
            node_versions=node_versions,
            provenance=provenance,
            required_watermark=watermark,
            at=at,
            truncated=truncated,
        )
        if response.estimated_tokens <= budget:
            return response, builds
        if not results:
            return None, builds
        results = results[:-1]
        truncated = True


def main() -> None:
    qid = sys.argv[1]
    budgets = [int(value) for value in sys.argv[2:]] or [8192]
    row = probe.segment_row(qid)
    work = WORKROOT / qid
    store = EventStore(work / "kyc.sqlite3")
    service = KnowledgeService(
        store, GraphProjector(store, output_root=work / "projection"), max_token_budget=65536
    )
    snapshot = service._snapshot(store.knowledge_high_watermark())
    request = QueryRequest(purpose=row["query"][:512], token_budget=max(budgets), max_nodes=128)
    outcome = snapshot.router.route(
        domain=None, purpose=request.purpose, context_tags=request.context_tags
    )
    root = outcome.root_node_id
    assert root is not None
    report = snapshot.traversal.traverse(
        root,
        depth=request.depth,
        mode=request.mode.value,
        relation_allowlist=None,
        max_nodes=request.max_nodes,
        max_edges=request.max_edges,
    )
    consulted = {node_id for node_id in report.nodes if node_id in snapshot.nodes}
    ordered = PRODUCT_ORDER(snapshot, root, consulted, request)
    ranked = [service._result_node(snapshot.nodes[node_id]) for node_id in ordered]
    versions = {str(snapshot.nodes[node_id]["id"]): int(snapshot.nodes[node_id].get("version", 1)) for node_id in ordered}
    base = {
        "audit_event_id": "trim-cost-probe",
        "projection_version": snapshot.projection_version,
        "required_knowledge_watermark": snapshot.watermark,
        "source_knowledge_high_watermark": snapshot.watermark,
        "stale": False,
        "routing": outcome.status,
    }
    at = __import__("datetime").datetime.now(__import__("datetime").UTC)
    provenance: tuple[str, ...] = ()

    for budget in budgets:
        started = time.monotonic()
        linear, linear_builds = linear_fit(
            service, ranked, dict(base), versions, provenance, snapshot.watermark, at, budget
        )
        linear_ms = (time.monotonic() - started) * 1000

        started = time.monotonic()
        try:
            searched = service._fit_results_to_budget(
                ranked,
                base=dict(base),
                node_versions=versions,
                provenance=provenance,
                required_watermark=snapshot.watermark,
                at=at,
                token_budget=budget,
            )
            searched_kept = len(searched.results)
            searched_tokens = searched.estimated_tokens
        except Exception as error:  # noqa: BLE001
            searched_kept, searched_tokens = None, f"{type(error).__name__}"
            searched = None
        search_ms = (time.monotonic() - started) * 1000

        print(
            json.dumps(
                {
                    "qid": qid,
                    "budget": budget,
                    "candidates": len(ranked),
                    "linear": {
                        "ms": round(linear_ms, 1),
                        "builds": linear_builds,
                        "kept": None if linear is None else len(linear.results),
                        "tokens": None if linear is None else linear.estimated_tokens,
                    },
                    "search": {
                        "ms": round(search_ms, 1),
                        "builds": service.trim_builds,
                        "kept": searched_kept,
                        "tokens": searched_tokens,
                    },
                    "same_answer": (
                        linear is not None
                        and searched is not None
                        and len(linear.results) == len(searched.results)
                    ),
                }
            ),
            flush=True,
        )
    store.close()


if __name__ == "__main__":
    main()