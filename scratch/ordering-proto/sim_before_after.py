"""Before/after of the fallback replacement, holding term extraction fixed.

`ranking` stays exactly as the product does it today (query_terms over the raw
purpose, which strips newlines). Only the unranked tail's order changes:

  id      node_id (today)
  new     imported-name evidence, imported-module evidence, kind, node_id
"""

from __future__ import annotations

import json
import re
import statistics
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from know_your_context.retrieval import LexicalIndex, query_terms  # noqa: E402

OUT = REPO_ROOT / "scratch" / "ordering-proto"
_KIND = {"class": 0, "function": 0, "method": 1, "constant": 2, "variable": 2, "import": 3}


def evidence(purpose: str) -> tuple[set[str], set[str]]:
    names: set[str] = set()
    modules: set[str] = set()
    for line in purpose.splitlines():
        match = re.match(r"^\s*from\s+([\w.]+)\s+import\s+(.+)$", line)
        if match:
            modules.add(match.group(1).replace(".", "/") + ".py")
            for piece in re.split(r"[,\s()]+", match.group(2)):
                piece = piece.strip().strip("()")
                if piece and piece != "*" and not piece.startswith("#"):
                    names.add(piece.split(" as ")[0].strip())
            continue
        match = re.match(r"^\s*import\s+([\w.]+)", line)
        if match:
            target = match.group(1)
            modules.add(target.replace(".", "/") + ".py")
            names.add(target.split(".")[-1])
    return names, modules


def run(pools: list[dict], tail: str) -> None:
    ranks = []
    for pool in pools:
        graph = json.loads(
            next(Path(pool["store"]).parent.joinpath("know-your-context-projection").rglob("graph.json")).read_text()
        )
        meta = {}
        for node in graph["nodes"]:
            path = None
            for item in node.get("provenance") or []:
                if isinstance(item, str) and item.startswith("code://"):
                    path = item[7:].split("#")[0]
                    break
            tags = [str(t) for t in node.get("context_tags") or []]
            meta[node["id"]] = {
                "path": path or "",
                "kind": next((t for t in tags if t in _KIND), "?"),
                "label": str(node.get("label") or ""),
            }
        purpose = pool["query"][:512]
        hits = [h.node_id for h in LexicalIndex.from_graph_nodes(graph["nodes"]).rank(query_terms(purpose))]
        names, modules = evidence(purpose)
        ranked = set(hits)
        rest = [n for n in meta if n not in ranked]
        if tail == "id":
            rest.sort()
        else:
            rest.sort(
                key=lambda n: (
                    -(meta[n]["label"] in names),
                    -(meta[n]["path"] in modules),
                    _KIND.get(meta[n]["kind"], 4),
                    n,
                )
            )
        order, seen = [], set()
        for node_id in hits + rest:
            path = meta[node_id]["path"]
            if path and path not in seen:
                seen.add(path)
                order.append(path)
        gold = {g.split("::")[1] for g in pool["gold"]}
        ranks.append(next((i + 1 for i, p in enumerate(order) if p in gold), None))
    mrr = statistics.mean(1.0 / r if r and r <= 10 else 0.0 for r in ranks)
    print(f"tail={tail:3s} mrr10={mrr:.4f} top1={sum(1 for r in ranks if r == 1)}")


def main() -> None:
    pools = json.loads((OUT / "pools.json").read_text())
    for tail in ("id", "new"):
        run(pools, tail)


if __name__ == "__main__":
    main()