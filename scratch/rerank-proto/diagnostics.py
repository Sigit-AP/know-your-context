"""Step 4 — robustness of the out-of-fold result, and the head-to-head claim.

Adds, on top of ``eval_rerank.py``:
  * the opponent comparison for each declared feature set (Holm over the family);
  * fold-seed sensitivity — a gain that only exists at one seed is fold luck;
  * L2 sensitivity;
  * the full-data coefficient vector, so the reader can see what the model used;
  * a one-feature reference ranker (no fitting at all).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_rerank as E  # noqa: E402

from bench.institutional import metrics as M  # noqa: E402
from bench.institutional import stats as S  # noqa: E402

SEEDS = [20261129, 7, 13, 101, 2024]


def main():
    rows, qmeta = E.load()
    qids = sorted(qmeta)
    base = {q: M.mrr_at_k(qmeta[q]["kyc_top10"], qmeta[q]["gold"], 10) for q in qids}

    print("== out-of-fold MRR@10 by fold seed (feature set x seed)")
    print("set                  " + "  ".join(f"{s:>10}" for s in SEEDS))
    for name in ("store_only", "query_only", "all_no_rank_prior", "all"):
        vals = []
        for seed in SEEDS:
            oof, _, _, _ = E.cv(rows, E.SETS[name], qmeta, seed=seed)
            res = E.score(oof, qmeta)
            vals.append(E.mean([res[q]["mrr@10"] for q in qids]))
        print(f"{name:<20} " + "  ".join(f"{v:10.4f}" for v in vals))

    print("\n== L2 sensitivity at the declared seed (MRR@10)")
    print("set                  " + "  ".join(f"L2={l:<7.1f}" for l in (0.1, 1.0, 10.0)))
    for name in ("store_only", "query_only", "all"):
        vals = []
        for l2 in (0.1, 1.0, 10.0):
            oof, _, _, _ = E.cv(rows, E.SETS[name], qmeta, seed=E.SEED, l2=l2)
            vals.append(E.mean([E.score(oof, qmeta)[q]["mrr@10"] for q in qids]))
        print(f"{name:<20} " + "  ".join(f"{v:10.4f}" for v in vals))

    print("\n== head-to-head, per feature set (Holm over 4 cells per set)")
    for name in ("store_only", "query_only", "all_no_rank_prior", "all"):
        oof, _, _, _ = E.cv(rows, E.SETS[name], qmeta, seed=E.SEED)
        res = E.score(oof, qmeta)
        tests = []
        for opp in ("codegraph", "graphify"):
            for metric, fn, key in (("mrr@10", M.mrr_at_k, "mrr@10"), ("ndcg@10", M.ndcg_at_k, "ndcg@10")):
                a = [res[q][metric] for q in qids]
                b = [fn(qmeta[q][f"{opp}_top10"], qmeta[q]["gold"], 10) for q in qids]
                tests.append({"opp": opp, "m": metric, "a": E.mean(a), "b": E.mean(b),
                              "d": S.effect_size_cliffs_delta(a, b),
                              "p": S.paired_wilcoxon(a, b).p_value})
        holm = S.holm_bonferroni([t["p"] for t in tests])
        print(f"-- {name}")
        for t, adj in zip(tests, holm.adjusted, strict=True):
            print(f"   {t['opp']:<10} {t['m']:<8} {t['a']:.4f} vs {t['b']:.4f}  "
                  f"delta={t['a'] - t['b']:+.4f}  cliff={t['d']:+.4f}  p={t['p']:.3g}  holm={adj:.3g}")

    print("\n== full-data coefficients (standardised features), feature set `all`")
    X, y = E.design(rows, E.FEATURES)
    Xs, mean_, std_ = E.standardise(X)
    w = E.fit_logistic(Xs, y)
    order = np.argsort(-np.abs(w[1:]))
    for i in order:
        print(f"   {E.FEATURES[i]:<22} {w[i + 1]:+.4f}   (std {std_[i]:.4f})")

    print("\n== one-feature reference rankers (no fitting, MRR@10)")
    for feat in ("body_use", "name_exact_in_query", "kind_bonus", "degree_norm", "in_pool"):
        per = {}
        for q in qids:
            cands = [{"doc": d, "rank": i + 1} for i, d in enumerate(qmeta[q]["kyc_top10"])]
            sc = {r["doc"]: float(r[feat]) for r in rows if r["qid"] == q}
            ranked = [c["doc"] for c in sorted(cands, key=lambda c: (-sc.get(c["doc"], 0.0), c["rank"]))]
            per[q] = M.mrr_at_k(ranked, qmeta[q]["gold"], 10)
        print(f"   {feat:<22} {E.mean([per[q] for q in qids]):.4f}")

    print("\n== how much of the 0.48 gap the best declared set closes")
    oof, _, _, _ = E.cv(rows, E.SETS["store_only"], qmeta, seed=E.SEED)
    res = E.score(oof, qmeta)
    b = E.mean([base[q] for q in qids])
    r = E.mean([res[q]["mrr@10"] for q in qids])
    ceiling = E.mean([M.recall_at_k(qmeta[q]["kyc_top10"], qmeta[q]["gold"], 10) for q in qids])
    print(f"   baseline {b:.4f}  reranked {r:.4f}  ceiling {ceiling:.4f}")
    print(f"   closed {r - b:+.4f} of {ceiling - b:.4f} headroom = "
          f"{100 * (r - b) / (ceiling - b):.1f}%")
    json.dump({"baseline": b, "reranked": r, "ceiling": ceiling},
              open(HERE / "data/gap.json", "w"), indent=1)


if __name__ == "__main__":
    main()