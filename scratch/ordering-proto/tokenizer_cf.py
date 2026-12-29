"""Counterfactual: does restoring line breaks as token separators fix the ordering?

Ranks each pool three ways and reports the gold FILE rank under the adapter's
own node->file collapse (first occurrence, module nodes keyed by basename):

  current     -- today's query_terms (sanitize_text deletes \\n, gluing tokens)
  separator   -- the same tokenizer, control characters become separators
  separator+kind -- separator, and a file's rank is its best *symbol* node
                    (branch/module nodes no longer set the file position)
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from know_your_context.retrieval import (  # noqa: E402
    STOPWORDS,
    LexicalIndex,
    normalize_term,
    tokenize,
)

OUT = REPO_ROOT / "scratch" / "ordering-proto"
DATASET = REPO_ROOT / ".cache" / "institutional" / "normalized" / "repobench-v1.1-python"
_TOKEN_RE = re.compile(r"[\w]+", re.UNICODE)


def terms_with_separators(text: str, cap: int = 512) -> list[str]:
    """Query terms where control characters (line breaks) separate words."""
    cleaned = "".join(
        " " if unicodedata.category(char) in {"Cc", "Cf"} else char for char in text[:cap]
    ).casefold()
    out: list[str] = []
    for token in _TOKEN_RE.findall(cleaned):
        if token in STOPWORDS:
            continue
        norm = normalize_term(token)
        if norm and norm not in STOPWORDS:
            out.append(norm)
    return list(dict.fromkeys(out))


def gold_file_rank(graph: dict, ranked_ids: list[str], gold_paths: set[str], mode: str) -> tuple[int | None, int]:
    """Position of the first file in gold under the adapter's collapse."""
    by_id = {n["id"]: n for n in graph["nodes"]}
    order: list[str] = []
    seen: set[str] = set()
    for node_id in ranked_ids:
        node = by_id.get(node_id, {})
        prov = node.get("provenance") or []
        path = None
        for item in prov:
            if isinstance(item, str) and item.startswith("code://"):
                path = item[len("code://") :].split("#")[0]
                break
        is_branch = str(node.get("kind")) == "branch"
        if mode == "separator+kind" and is_branch:
            continue
        if path is None:
            continue
        if path not in seen:
            seen.add(path)
            order.append(path)
    rank = next((i + 1 for i, p in enumerate(order) if p in gold_paths), None)
    if mode == "separator+kind":
        # branch nodes were skipped above; append their files after symbol files
        for node_id in ranked_ids:
            node = by_id.get(node_id, {})
            if str(node.get("kind")) != "branch":
                continue
            prov = node.get("provenance") or []
            for item in prov:
                if isinstance(item, str) and item.startswith("code://"):
                    path = item[len("code://") :].split("#")[0]
                    if path not in seen:
                        seen.add(path)
                        order.append(path)
    return rank, len(order)


def main() -> None:
    report = json.loads((OUT / "step_a.json").read_text())
    rows = {json.loads(line)["qid"]: json.loads(line) for line in (DATASET / "test.jsonl").open()}
    totals = {"current": [], "separator": [], "separator+kind": []}
    for entry in report:
        qid = entry["qid"]
        query = rows[qid]["query"]
        gold_paths = {g.split("::")[1] for g in rows[qid]["gold_ids"]}
        graph = json.loads(next((OUT / "stores" / qid / "know-your-context-projection").rglob("graph.json")).read_text())
        index = LexicalIndex.from_graph_nodes(graph["nodes"])
        print(f"\n{qid}  gold={sorted(gold_paths)}")
        for mode, terms in (
            ("current", __import__("know_your_context.service", fromlist=["query_terms"]).query_terms(query[:512])),
            ("separator", terms_with_separators(query)),
        ):
            hits = [hit.node_id for hit in index.rank(terms)]
            rank, nfiles = gold_file_rank(graph, hits, gold_paths, mode)
            totals[mode].append(1.0 / rank if rank else 0.0)
            print(f"   {mode:14s} hits={len(hits):3d} gold_file_rank={rank} of {nfiles}")
        hits = [hit.node_id for hit in index.rank(terms_with_separators(query))]
        rank, nfiles = gold_file_rank(graph, hits, gold_paths, "separator+kind")
        totals["separator+kind"].append(1.0 / rank if rank else 0.0)
        print(f"   separator+kind  hits={len(hits):3d} gold_file_rank={rank} of {nfiles}")

    print("\n=== MRR@10 over the 12 pools (hit-list only, unranked nodes ignored) ===")
    for mode, values in totals.items():
        print(f"{mode:16s} MRR10={sum(values) / len(values):.4f}  hits={sum(1 for v in values if v):12d}/12")


if __name__ == "__main__":
    main()