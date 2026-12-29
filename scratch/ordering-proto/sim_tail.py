"""Which store-derived signal orders the unranked tail best?

All variants keep the lexical index rank first. The tail is ordered by:
  id          node_id (today's behaviour)
  name        does the node's label appear as an imported NAME in the query
              (`symbols.name` vs the import lines of request.purpose)
  name+path   name, then does the node's provenance path match an imported
              module path (`paths.path` vs the import lines)
  kind        definition kinds before the extractor's `import` bookkeeping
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
_IMPORT_LINE = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import\s+(.+)|import\s+([\w.]+))", re.MULTILINE)
_KIND_PRIOR = {"class": 0, "function": 0, "method": 1, "constant": 2, "variable": 2, "import": 3}


def import_names_and_modules(text: str) -> tuple[set[str], set[str]]:
    names: set[str] = set()
    modules: set[str] = set()
    for line in text.splitlines():
        match = _IMPORT_LINE.match(line)
        if not match:
            continue
        if match.group(1):
            modules.add(match.group(1))
            for piece in re.split(r"[,\s()]+", match.group(2)):
                piece = piece.strip().strip("()")
                if piece and piece != "*" and not piece.startswith("#"):
                    names.add(piece.split(" as ")[0].strip())
        else:
            modules.add(match.group(3))
    return names, modules


def meta_of(graph: dict) -> dict[str, dict]:
    out = {}
    for node in graph["nodes"]:
        path = None
        for item in node.get("provenance") or []:
            if isinstance(item, str) and item.startswith("code://"):
                path = item[len("code://") :].split("#")[0]
                break
        tags = [str(t) for t in node.get("context_tags") or []]
        kind = next((t for t in tags if t in _KIND_PRIOR), "?")
        out[node["id"]] = {
            "path": path or "",
            "kind": kind,
            "label": str(node.get("label") or ""),
            "branch": node.get("kind") == "branch",
        }
    return out


def module_of(path: str) -> str:
    return path[:-3].replace("/", ".") if path.endswith(".py") else path.replace("/", ".")


def tail_key(info: dict, names: set[str], modules: set[str], mode: str) -> tuple:
    label = info["label"]
    named = 1 if label in names else 0
    mod_hit = 1 if info["path"] and module_of(info["path"]) in modules else 0
    if mode == "id":
        return ()
    if mode == "name":
        return (-named,)
    if mode == "name+path":
        return (-named, -mod_hit)
    if mode == "kind":
        return (_KIND_PRIOR.get(info["kind"], 4), -named)
    raise SystemExit(mode)


def run(pools: list[dict], mode: str) -> None:
    ranks, nfiles = [], []
    for pool in pools:
        graph = json.loads(
            next(Path(pool["store"]).parent.joinpath("know-your-context-projection").rglob("graph.json")).read_text()
        )
        meta = meta_of(graph)
        index = LexicalIndex.from_graph_nodes(graph["nodes"])
        text = pool["query"][:512]
        terms = list(dict.fromkeys(t for line in text.splitlines() for t in query_terms(line)))
        hits = [hit.node_id for hit in index.rank(terms)]
        names, modules = import_names_and_modules(text)
        rest = sorted(
            (n for n in meta if n not in set(hits)),
            key=lambda n: (tail_key(meta[n], names, modules, mode), n),
        )
        order, seen = [], set()
        for node_id in hits + rest:
            path = meta[node_id]["path"]
            if path and path not in seen:
                seen.add(path)
                order.append(path)
        gold = {g.split("::")[1] for g in pool["gold"]}
        ranks.append(next((i + 1 for i, p in enumerate(order) if p in gold), None))
        nfiles.append(len(order))
    mrr = statistics.mean(1.0 / r if r and r <= 10 else 0.0 for r in ranks)
    pos = [r / (n + 1) for r, n in zip(ranks, nfiles) if r]
    print(
        f"tail={mode:10s} mrr10={mrr:.4f} norm_gold_pos={statistics.mean(pos):.4f} "
        f"top1={sum(1 for r in ranks if r == 1)} recall10={sum(1 for r in ranks if r and r <= 10) / len(ranks):.3f}"
    )


def main() -> None:
    pools = json.loads((OUT / "pools.json").read_text())
    for mode in ("id", "name", "name+path", "kind"):
        run(pools, mode)


if __name__ == "__main__":
    main()