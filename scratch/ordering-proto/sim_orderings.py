"""Offline counterfactuals over the 60 built pools.

Replicates `_ordered_candidates` (index rank, then the id tie-break) and the
adapter's node->file collapse, on four orderings:

  A current        index terms as shipped; rank then node_id
  B separator      control characters separate tokens; rank then node_id
  C separator+branch  B, but a file with symbol nodes is positioned by its best
                      symbol node (branch/module nodes cannot set the position)
  D separator+prior   B, with the unranked tail ordered by (kind prior, id)

Reports MRR@10, mean normalised gold position (rank/(n+1)) and recall@10 over
the pools, plus how often gold lands first.
"""

from __future__ import annotations

import json
import re
import statistics
import sys
import unicodedata
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from know_your_context.retrieval import STOPWORDS, LexicalIndex, normalize_term  # noqa: E402
from know_your_context.service import query_terms  # noqa: E402

OUT = REPO_ROOT / "scratch" / "ordering-proto"
_TOKEN_RE = re.compile(r"[\w]+", re.UNICODE)
# Definition kinds first (a symbol is what the query asks about); bookkeeping
# kinds (`import`) and structural nodes last.
_KIND_PRIOR = {"class": 0, "function": 0, "method": 1, "constant": 1, "variable": 1, "import": 2}


def terms_separator(text: str, cap: int = 512) -> list[str]:
    cleaned = "".join(" " if unicodedata.category(c) in {"Cc", "Cf"} else c for c in text[:cap]).casefold()
    out: list[str] = []
    for token in _TOKEN_RE.findall(cleaned):
        if token in STOPWORDS:
            continue
        norm = normalize_term(token)
        if norm and norm not in STOPWORDS:
            out.append(norm)
    return list(dict.fromkeys(out))


def node_meta(graph: dict) -> dict[str, dict]:
    out = {}
    for node in graph["nodes"]:
        prov = node.get("provenance") or []
        path = None
        for item in prov:
            if isinstance(item, str) and item.startswith("code://"):
                path = item[len("code://") :].split("#")[0]
                break
        tags = [str(t) for t in node.get("context_tags") or []]
        kind = next((t for t in tags if t in _KIND_PRIOR), "?")
        out[node["id"]] = {
            "path": path,
            "branch": str(node.get("kind")) == "branch",
            "kind": kind,
            "label": node.get("label"),
        }
    return out


def order_ids(ranked_ids: list[str], meta: dict, prior: bool) -> list[str]:
    rank = {node_id: i for i, node_id in enumerate(ranked_ids)}
    rest = [node_id for node_id in meta if node_id not in rank]
    if prior:
        rest.sort(key=lambda n: (_KIND_PRIOR.get(meta[n]["kind"], 3), n))
    else:
        rest.sort()
    return ranked_ids + rest


def collapse(ids: list[str], meta: dict, branch_cannot_position: bool) -> list[str]:
    symbol_files: list[str] = []
    branch_files: list[str] = []
    seen_sym: set[str] = set()
    seen_any: set[str] = set()
    for node_id in ids:
        info = meta.get(node_id) or {}
        path = info.get("path")
        if path is None:
            continue
        if info["branch"]:
            if path not in seen_any:
                seen_any.add(path)
                branch_files.append(path)
        else:
            if path not in seen_sym:
                seen_sym.add(path)
                symbol_files.append(path)
    if not branch_cannot_position:
        order, seen = [], set()
        for node_id in ids:
            path = (meta.get(node_id) or {}).get("path")
            if path and path not in seen:
                seen.add(path)
                order.append(path)
        return order
    return symbol_files + [p for p in branch_files if p not in seen_sym]


def score(ranks: list[int | None], nfiles: list[int]) -> dict:
    mrr = statistics.mean(1.0 / r if r and r <= 10 else 0.0 for r in ranks)
    pos = [r / (n + 1) for r, n in zip(ranks, nfiles) if r]
    return {
        "mrr10": round(mrr, 4),
        "mean_norm_gold_pos": round(statistics.mean(pos), 4) if pos else None,
        "recall10": round(sum(1 for r in ranks if r and r <= 10) / len(ranks), 4),
        "top1": sum(1 for r in ranks if r == 1),
        "gold_ranked": sum(1 for r in ranks if r),
        "n": len(ranks),
    }


def main() -> None:
    pools = json.loads((OUT / "pools.json").read_text())
    variants = {k: ([], []) for k in ("A current", "B separator", "C separator+branch", "D separator+prior")}
    for pool in pools:
        graph = json.loads(next(Path(pool["store"]).parent.joinpath("know-your-context-projection").rglob("graph.json")).read_text())
        meta = node_meta(graph)
        gold_paths = {g.split("::")[1] for g in pool["gold"]}
        index = LexicalIndex.from_graph_nodes(graph["nodes"])
        for name, terms, prior, branch in (
            ("A current", query_terms(pool["query"][:512]), False, False),
            ("B separator", terms_separator(pool["query"]), False, False),
            ("C separator+branch", terms_separator(pool["query"]), False, True),
            ("D separator+prior", terms_separator(pool["query"]), True, False),
        ):
            hits = [hit.node_id for hit in index.rank(terms)]
            ordered = order_ids(hits, meta, prior)
            files = collapse(ordered, meta, branch)
            rank = next((i + 1 for i, p in enumerate(files) if p in gold_paths), None)
            variants[name][0].append(rank)
            variants[name][1].append(len(files))
    print(f"pools={len(pools)}")
    for name, (ranks, nfiles) in variants.items():
        print(f"{name:20s} {json.dumps(score(ranks, nfiles))}")


if __name__ == "__main__":
    main()