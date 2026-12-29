"""Step 6 — the two numbers a verdict needs: per-seed delta vs the fixed
baseline, and what the reranker does at rank 1 (where MRR actually comes from).
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_pairwise as P  # noqa: E402
import eval_rerank as E  # noqa: E402

from bench.institutional import metrics as M  # noqa: E402

SEEDS = (20261129, 7, 13, 101, 2024)


def main():
    rows, qmeta = E.load()
    qids = sorted(qmeta)
    base = E.mean([M.mrr_at_k(qmeta[q]["kyc_top10"], qmeta[q]["gold"], 10) for q in qids])
    print(f"baseline mrr@10 {base:.4f}\n")
    print("set                 model      " + "  ".join(f"{s:>8}" for s in SEEDS) + "   spread")
    for name in ("store_only", "query_only", "all_no_rank_prior", "all"):
        for label, fn in (("pointwise", lambda s, n=name: E.cv(rows, E.SETS[n], qmeta, seed=s)[0]),
                          ("pairwise", lambda s, n=name: P.cv_pairwise(rows, E.SETS[n], qmeta, seed=s))):
            deltas = []
            for s in SEEDS:
                res = E.score(fn(s), qmeta)
                deltas.append(E.mean([res[q]["mrr@10"] for q in qids]) - base)
            print(f"{name:<19} {label:<10} " + "  ".join(f"{d:+.4f}" for d in deltas)
                  + f"   {max(deltas) - min(deltas):.4f}")

    print("\nrank-1 behaviour, pointwise store_only @ declared seed")
    res = E.score(E.cv(rows, E.SETS["store_only"], qmeta)[0], qmeta)
    for label, rr in (("kyc", lambda q: qmeta[q]["kyc_top10"]),
                      ("reranked", lambda q: res[q]["ranked"]),
                      ("codegraph", lambda q: qmeta[q]["codegraph_top10"])):
        r1 = E.mean([M.recall_at_k(rr(q), qmeta[q]["gold"], 1) for q in qids])
        r10 = E.mean([M.recall_at_k(rr(q), qmeta[q]["gold"], 10) for q in qids])
        print(f"  {label:<10} recall@1 {r1:.4f}   recall@10 {r10:.4f}")

    print("\ngold rank distribution inside kyc's own list")
    hist: dict[str, int] = {}
    for q in qids:
        ranked = qmeta[q]["kyc_top10"]
        r = next((i + 1 for i, d in enumerate(ranked) if d in set(qmeta[q]["gold"])), None)
        key = str(r) if r else "miss"
        hist[key] = hist.get(key, 0) + 1
    for k in sorted(hist, key=lambda x: (x == "miss", int(x) if x != "miss" else 0)):
        print(f"  rank {k:>4}: {hist[k]:>3} queries")


if __name__ == "__main__":
    main()