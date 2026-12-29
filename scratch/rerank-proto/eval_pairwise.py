"""Step 5 — a second model class, because a pointwise classifier is not the only
reasonable reranker.

Pairwise logistic (RankNet-style): every (relevant, non-relevant) pair inside a
query is one training example, the feature vector is the difference, and the
model learns to score the relevant one higher. Same grouped 5-fold CV, same
metrics, same tests. Reported whichever way it comes out.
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


def pairs(rows, feats):
    """(pos - neg) differences for every relevant/non-relevant pair in a query."""
    by_q: dict[str, list[dict]] = {}
    for r in rows:
        by_q.setdefault(r["qid"], []).append(r)
    X = []
    for group in by_q.values():
        pos = [r for r in group if r["label"] == 1]
        neg = [r for r in group if r["label"] == 0]
        for p in pos:
            for n in neg:
                X.append([float(p[f]) - float(n[f]) for f in feats])
    return np.array(X, dtype=np.float64)


def fit_pairwise(X, l2=1.0, iters=100):
    """Logistic fit on differences with target 1 (pos should outrank neg)."""
    n, d = X.shape
    w = np.zeros(d)
    y = np.ones(n)
    for _ in range(iters):
        z = X @ w
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -35, 35)))
        grad = X.T @ (p - y) + l2 * w
        Wt = np.clip(p * (1 - p), 1e-8, None)
        H = (X * Wt[:, None]).T @ X + l2 * np.eye(d) + 1e-8 * np.eye(d)
        step = np.linalg.solve(H, grad)
        w -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def cv_pairwise(rows, feats, qmeta, seed=E.SEED, l2=1.0):
    fold_of, _ = E.grouped_folds(rows, E.FOLDS, seed)
    oof = {q: {} for q in qmeta}
    for f in range(E.FOLDS):
        train = [r for r in rows if fold_of[r["repo"]] != f]
        test = [r for r in rows if fold_of[r["repo"]] == f]
        Xtr = pairs(train, feats)
        mean_ = Xtr.mean(axis=0)
        std_ = Xtr.std(axis=0)
        std_[std_ == 0] = 1.0
        w = fit_pairwise((Xtr - mean_) / std_, l2=l2)
        for r in test:
            x = (np.array([float(r[f]) for f in feats]) - mean_) / std_
            oof[r["qid"]][r["doc"]] = float(x @ w)
    return oof


def main():
    rows, qmeta = E.load()
    qids = sorted(qmeta)
    identity = {q: {d: -i for i, d in enumerate(qmeta[q]["kyc_top10"])} for q in qids}
    base = E.score(identity, qmeta)
    print("pairwise logistic, grouped 5-fold, out-of-fold")
    print("set                  mrr@10   ndcg@10  recall@1  delta-mrr [95% CI]")
    store = {}
    for name in ("store_only", "query_only", "all_no_rank_prior", "all"):
        oof = cv_pairwise(rows, E.SETS[name], qmeta)
        res = E.score(oof, qmeta)
        store[name] = res
        m = E.ci([res[q]["mrr@10"] for q in qids])
        d = E.ci([res[q]["mrr@10"] - base[q]["mrr@10"] for q in qids])
        print(f"{name:<20} {m.point:.4f}   {E.mean([res[q]['ndcg@10'] for q in qids]):.4f}   "
              f"{E.mean([M.recall_at_k(res[q]['ranked'], qmeta[q]['gold'], 1) for q in qids]):.4f}   "
              f"{d.point:+.4f} [{d.low:+.4f}, {d.high:+.4f}]")

    print("\nseed sensitivity (pairwise, store_only / all)")
    for name in ("store_only", "all"):
        vals = []
        for seed in (20261129, 7, 13, 101, 2024):
            oof = cv_pairwise(rows, E.SETS[name], qmeta, seed=seed)
            vals.append(E.mean([E.score(oof, qmeta)[q]["mrr@10"] for q in qids]))
        print(f"  {name:<12} " + "  ".join(f"{v:.4f}" for v in vals))

    print("\nhead-to-head, pairwise store_only (Holm over 4 cells)")
    res = store["store_only"]
    tests = []
    for opp in ("codegraph", "graphify"):
        for metric, fn in (("mrr@10", M.mrr_at_k), ("ndcg@10", M.ndcg_at_k)):
            a = [res[q][metric] for q in qids]
            b = [fn(qmeta[q][f"{opp}_top10"], qmeta[q]["gold"], 10) for q in qids]
            tests.append((opp, metric, E.mean(a), E.mean(b), S.effect_size_cliffs_delta(a, b),
                          S.paired_wilcoxon(a, b).p_value))
    holm = S.holm_bonferroni([t[5] for t in tests])
    for (opp, metric, a, b, cliff, p), adj in zip(tests, holm.adjusted, strict=True):
        print(f"  {opp:<10} {metric:<8} {a:.4f} vs {b:.4f}  delta={a - b:+.4f}  cliff={cliff:+.4f}  p={p:.3g}  holm={adj:.3g}")
    print("  " + S.power_note(len(qids)))

    (HERE / "data/pairwise.json").write_text(json.dumps(
        {n: {q: {"mrr@10": r[q]["mrr@10"], "ndcg@10": r[q]["ndcg@10"], "ranked": r[q]["ranked"]} for q in qids}
         for n, r in store.items()}))


if __name__ == "__main__":
    main()