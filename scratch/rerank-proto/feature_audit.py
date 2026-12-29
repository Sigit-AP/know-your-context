"""Feature audit: which columns actually vary, and how each alone ranks."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_rerank as E  # noqa: E402

from bench.institutional import metrics as M  # noqa: E402


def main():
    rows, qmeta = E.load()
    qids = sorted(qmeta)
    print(f"{'feature':<22} {'mean':>8} {'sd':>8} {'pos-mean':>9} {'neg-mean':>9}  source")
    src = {
        "name_exact_in_query": "symbols.name vs query",
        "name_token_cov": "symbols.name tokens",
        "name_len": "symbols.name",
        "body_use": "query text (masked file)",
        "body_call": "query text",
        "body_attr": "query text",
        "import_pos": "query import order",
        "seg_token_cov": "paths.path tokens",
        "stem_in_query": "paths.path basename",
        "module_imported": "paths.path vs import lines",
        "path_depth": "paths.path",
        "syms_in_file": "symbols GROUP BY path",
        "kind_bonus": "kinds.kind",
        "is_class": "kinds.kind",
        "is_function": "kinds.kind",
        "is_method": "kinds.kind",
        "is_constant": "kinds.kind",
        "degree_norm": "graph_edges degree",
        "indeg_norm": "graph_edges in-degree",
        "rank_inv": "product's own ranking",
        "in_pool": "symbols join",
    }
    for f in E.FEATURES:
        vals = [r[f] for r in rows]
        pos = [r[f] for r in rows if r["label"] == 1]
        neg = [r[f] for r in rows if r["label"] == 0]
        print(f"{f:<22} {E.mean(vals):8.3f} {(max(vals) - min(vals)):8.3f} "
              f"{E.mean(pos):9.3f} {E.mean(neg):9.3f}  {src[f]}")

    print("\nsingle-feature ranker MRR@10 (higher/lower direction chosen per feature, no fitting)")
    for f in E.FEATURES:
        for sign, tag in ((1, "desc"), (-1, "asc")):
            per = []
            for q in qids:
                cands = [{"doc": d, "rank": i + 1} for i, d in enumerate(qmeta[q]["kyc_top10"])]
                sc = {r["doc"]: sign * float(r[f]) for r in rows if r["qid"] == q}
                ranked = [c["doc"] for c in sorted(cands, key=lambda c: (-sc.get(c["doc"], 0.0), c["rank"]))]
                per.append(M.mrr_at_k(ranked, qmeta[q]["gold"], 10))
            print(f"  {f:<22} {tag:<5} {E.mean(per):.4f}")


if __name__ == "__main__":
    main()