"""Counterfactual: order the unranked tail by path-vs-query evidence.

Variants (all keep the index rank as the primary key):
  A current        rank, then node_id (alphabetical)
  P pathmatch      rank, then -(query tokens found in paths.path), node_id
  P+L              P, then symbol kind, then definition line
  E line-split      A, but the query is tokenised per line (newlines as separators)
  E+P              E plus P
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

from know_your_context.retrieval import STOPWORDS, LexicalIndex, normalize_term, tokenize  # noqa: E402
from know_your_context.service import query_terms  # noqa: E402

OUT = REPO_ROOT / "scratch" / "ordering-proto"
_TOKEN_RE = re.compile(r"[\w]+", re.UNICODE)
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


def meta_of(graph: dict) -> dict[str, dict]:
    out = {}
    for node in graph["nodes"]:
        path, line = None, 0
        for item in node.get("provenance") or []:
            if isinstance(item, str) and item.startswith("code://"):
                body = item[len("code://") :]
                path, _, tail = body.partition("#L")
                line = int(tail) if tail.isdigit() else 0
                break
        tags = [str(t) for t in node.get("context_tags") or []]
        kind = next((t for t in tags if t in _KIND_PRIOR), "?")
        out[node["id"]] = {"path": path or "", "line": line, "kind": kind, "branch": node.get("kind") == "branch"}
    return out


def path_hits(path: str, terms: set[str]) -> int:
    if not path:
        return 0
    return len(terms & {normalize_term(t) for t in tokenize(path)})


def order_ids(hits: list[str], meta: dict, terms: list[str], mode: str) -> list[str]:
    rank = {node_id: i for i, node_id in enumerate(hits)}
    rest = [n for n in meta if n not in rank]
    if mode == "A current":
        rest.sort()
    else:
        vocab = {normalize_term(t) for t in terms}
        rest.sort(
            key=lambda n: (
                -path_hits(meta[n]["path"], vocab),
                _KIND_PRIOR.get(meta[n]["kind"], 3) if "+L" in mode else 0,
                meta[n]["line"] if "+L" in mode else 0,
                n,
            )
        )
    return hits + rest


def collapse(ids: list[str], meta: dict) -> list[str]:
    order, seen = [], set()
    for node_id in ids:
        path = (meta.get(node_id) or {}).get("path")
        if path and path not in seen:
            seen.add(path)
            order.append(path)
    return order


def run(pools: list[dict], mode: str, line_split: bool) -> None:
    ranks, nfiles = [], []
    for pool in pools:
        graph = json.loads(
            next(Path(pool["store"]).parent.joinpath("know-your-context-projection").rglob("graph.json")).read_text()
        )
        meta = meta_of(graph)
        index = LexicalIndex.from_graph_nodes(graph["nodes"])
        text = pool["query"][:512]
        terms = [t for line in text.splitlines() for t in query_terms(line)] if line_split else query_terms(text)
        terms = list(dict.fromkeys(terms))
        hits = [hit.node_id for hit in index.rank(terms)]
        files = collapse(order_ids(hits, meta, terms, mode), meta)
        gold = {g.split("::")[1] for g in pool["gold"]}
        rank = next((i + 1 for i, p in enumerate(files) if p in gold), None)
        ranks.append(rank)
        nfiles.append(len(files))
    mrr = statistics.mean(1.0 / r if r and r <= 10 else 0.0 for r in ranks)
    pos = [r / (n + 1) for r, n in zip(ranks, nfiles) if r]
    print(
        f"{mode:12s} split={line_split!s:5s} mrr10={mrr:.4f} "
        f"norm_gold_pos={statistics.mean(pos):.4f} top1={sum(1 for r in ranks if r == 1)} "
        f"recall10={sum(1 for r in ranks if r and r <= 10) / len(ranks):.3f}"
    )


def main() -> None:
    pools = json.loads((OUT / "pools.json").read_text())
    for split in (False, True):
        for mode in ("A current", "pathmatch", "pathmatch+L"):
            run(pools, mode, split)


if __name__ == "__main__":
    main()