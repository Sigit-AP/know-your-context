"""How much of the candidate list is ranked by the index, and how much falls to the id tie-break?"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from know_your_context.retrieval import LexicalIndex  # noqa: E402
from know_your_context.service import query_terms  # noqa: E402

OUT = REPO_ROOT / "scratch" / "ordering-proto"
DATASET = REPO_ROOT / ".cache" / "institutional" / "normalized" / "repobench-v1.1-python"


def main() -> None:
    report = json.loads((OUT / "step_a.json").read_text())
    queries = {json.loads(line)["qid"]: json.loads(line)["query"] for line in (DATASET / "test.jsonl").open()}
    totals: Counter = Counter()
    for entry in report:
        graph_path = next((OUT / "stores" / entry["qid"] / "know-your-context-projection").rglob("graph.json"))
        graph = json.loads(graph_path.read_text())
        nodes = graph["nodes"]
        index = LexicalIndex.from_graph_nodes(nodes)
        terms = query_terms(queries[entry["qid"]][:512])
        ranked = index.rank(terms)
        hit_ids = {hit.node_id for hit in ranked}
        # candidate nodes = every leaf node (symbol), i.e. everything the pool created
        leaves = [n for n in nodes if n.get("kind") != "branch" and not str(n.get("id", "")).startswith("module:")]
        unranked = [n for n in leaves if n["id"] not in hit_ids]
        kinds = Counter(next((str(t) for t in n.get("context_tags") or [] if t not in ("python","ingest-apply")), "?") for n in leaves)
        print(
            f"{entry['qid']} nodes={len(nodes)} leaves={len(leaves)} ranked={len(leaves) - len(unranked)} "
            f"unranked={len(unranked)} hits_returned={len(ranked)} kinds={dict(kinds)}"
        )
        totals["leaves"] += len(leaves)
        totals["unranked"] += len(unranked)
        totals["nodes"] += len(nodes)
    print("\nTOTAL", dict(totals), "unranked share", round(totals["unranked"] / totals["leaves"], 3))


if __name__ == "__main__":
    main()