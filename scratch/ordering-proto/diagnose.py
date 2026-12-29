"""What sets the gold file's position in KYC's real answer?

For each pool: the returned node order, which nodes the lexical index ranked
(and which fell to the id tie-break), and which node gave the gold file its
position.
"""

from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from know_your_context.retrieval import LexicalIndex  # noqa: E402
from know_your_context.service import query_terms  # noqa: E402

KYC = REPO_ROOT / ".venv" / "bin" / "know-your-context"
OUT = REPO_ROOT / "scratch" / "ordering-proto"


def analyse(pool: dict) -> dict:
    store = Path(pool["store"])
    proc = subprocess.run(
        [
            str(KYC),
            "--store",
            str(store),
            "query",
            json.dumps({"purpose": pool["query"][:512], "token_budget": 8192, "max_nodes": 128}),
        ],
        capture_output=True,
        text=True,
        cwd=str(store.parent),
    )
    response = json.loads(proc.stdout)
    ids = [item["node_id"] for item in response["results"]]
    graph = json.loads(next(store.parent.joinpath("know-your-context-projection").rglob("graph.json")).read_text())
    by_id = {n["id"]: n for n in graph["nodes"]}
    index = LexicalIndex.from_graph_nodes(graph["nodes"])
    terms = query_terms(pool["query"][:512])
    ranked = {hit.node_id for hit in index.rank(terms)}

    def path_of(node_id: str) -> str | None:
        node = by_id.get(node_id) or {}
        for item in node.get("provenance") or []:
            if isinstance(item, str) and item.startswith("code://"):
                return item[len("code://") :].split("#")[0]
        return None

    gold = {g.split("::")[1] for g in pool["gold"]}
    files: list[str] = []
    first_node_for: dict[str, tuple[str, bool]] = {}
    for node_id in ids:
        path = path_of(node_id)
        if path and path not in first_node_for:
            first_node_for[path] = (node_id, node_id in ranked)
            files.append(path)
    gold_pos = next((i + 1 for i, p in enumerate(files) if p in gold), None)
    culprit = None
    if gold_pos:
        gfile = next(p for p in files if p in gold)
        culprit = first_node_for[gfile]
    return {
        "qid": pool["qid"],
        "returned_nodes": len(ids),
        "files": len(files),
        "ranked_nodes": sum(1 for n in ids if n in ranked),
        "gold_pos": gold_pos,
        "gold_by_ranked": culprit[1] if culprit else None,
        "gold_node_kind": (by_id.get(culprit[0]) or {}).get("context_tags", ["?"])[0] if culprit else None,
        "gold_node": culprit[0] if culprit else None,
    }


def main() -> None:
    pools = json.loads((OUT / "pools.json").read_text())
    with ProcessPoolExecutor(max_workers=8) as ex:
        rows = list(ex.map(analyse, pools))
    (OUT / "diagnose.json").write_text(json.dumps(rows, indent=1))
    n = len(rows)
    got = [r for r in rows if r["gold_pos"]]
    print(f"n={n} gold_returned={len(got)}")
    print(f"gold position set by a RANKED node: {sum(1 for r in got if r['gold_by_ranked'])}/{len(got)}")
    print(f"gold position set by the id fallback: {sum(1 for r in got if not r['gold_by_ranked'])}/{len(got)}")
    print(f"mean ranked nodes per answer: {sum(r['ranked_nodes'] for r in rows)/n:.2f}")
    print(f"mean returned nodes per answer: {sum(r['returned_nodes'] for r in rows)/n:.2f}")
    from collections import Counter

    print("gold node kinds:", Counter(r["gold_node_kind"] for r in got).most_common(8))
    print("gold pos distribution:", Counter(r["gold_pos"] for r in got).most_common(10))


if __name__ == "__main__":
    main()