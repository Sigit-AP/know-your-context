"""Step 3 — honest out-of-fold evaluation of the zero-byte reranker.

* 5-fold cross-validation **grouped by repository** (no repo is in both a
  training and a held-out fold).
* The model is a plain L2-penalised logistic regression fitted from scratch on
  the training folds; the held-out fold only ever sees predictions.
* Every reported metric is computed on out-of-fold predictions only. In-sample
  numbers are printed once, labelled, so the optimism is visible.
* Intervals: percentile bootstrap over the 484 paired query values, seed fixed.
* Tests: paired Wilcoxon signed-rank + Cliff's delta + Holm, reusing
  ``bench/institutional/stats.py`` unchanged.

Feature sets are declared up front; the ablation table reports all of them, not
just the best one.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from bench.institutional import metrics as M  # noqa: E402
from bench.institutional import stats as S  # noqa: E402

FEATURES = [
    "name_exact_in_query",
    "name_token_cov",
    "name_len",
    "body_use",
    "body_call",
    "body_attr",
    "import_pos",
    "seg_token_cov",
    "stem_in_query",
    "module_imported",
    "path_depth",
    "syms_in_file",
    "kind_bonus",
    "is_class",
    "is_function",
    "is_method",
    "is_constant",
    "degree_norm",
    "indeg_norm",
    "rank_inv",
    "in_pool",
]
STORE_ONLY = [f for f in FEATURES if f not in {"body_use", "body_call", "body_attr", "import_pos", "rank_inv", "in_pool"}]
NO_PRIOR = [f for f in FEATURES if f != "rank_inv"]
QUERY_ONLY = ["body_use", "body_call", "body_attr", "import_pos", "name_exact_in_query", "name_token_cov", "name_len", "seg_token_cov", "stem_in_query", "module_imported"]
SETS = {
    "rank_prior_only": ["rank_inv"],
    "store_only": STORE_ONLY,
    "query_only": QUERY_ONLY,
    "all_no_rank_prior": NO_PRIOR,
    "all": FEATURES,
}
ALPHA = 0.05
SEED = 20261129
FOLDS = 5
L2 = 1.0


def load():
    rows = json.loads((HERE / "data/features.json").read_text())
    qrecs = json.loads((HERE / "data/queries.json").read_text())
    return rows, {q["qid"]: q for q in qrecs}


def design(rows, feats):
    X = np.array([[float(r[f]) for f in feats] for r in rows], dtype=np.float64)
    y = np.array([r["label"] for r in rows], dtype=np.float64)
    return X, y


def standardise(X, mean=None, std=None):
    if mean is None:
        mean = X.mean(axis=0)
        std = X.std(axis=0)
        std[std == 0] = 1.0
    return (X - mean) / std, mean, std


def fit_logistic(X, y, l2=None, iters=100):
    l2 = L2 if l2 is None else l2
    """Newton-Raphson (IRLS) logistic regression, L2 penalty, intercept unpenalised."""
    n, d = X.shape
    Xb = np.hstack([np.ones((n, 1)), X])
    w = np.zeros(d + 1)
    pen = np.full(d + 1, l2)
    pen[0] = 0.0
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-np.clip(Xb @ w, -35, 35)))
        grad = Xb.T @ (p - y) + pen * w
        W = np.clip(p * (1 - p), 1e-8, None)
        H = (Xb * W[:, None]).T @ Xb + np.diag(pen) + 1e-8 * np.eye(d + 1)
        step = np.linalg.solve(H, grad)
        w -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def predict(X, w):
    Xb = np.hstack([np.ones((X.shape[0], 1)), X])
    return 1.0 / (1.0 + np.exp(-np.clip(Xb @ w, -35, 35)))


def grouped_folds(rows, k=FOLDS, seed=SEED):
    """Assign whole repositories to folds, greedily balancing candidate counts."""
    repos = sorted({r["repo"] for r in rows})
    rng = np.random.default_rng(seed)
    order = list(rng.permutation(repos))
    size = {r: sum(1 for x in rows if x["repo"] == r) for r in repos}
    load_ = [0] * k
    fold_of = {}
    for repo in sorted(order, key=lambda r: -size[r]):
        j = min(range(k), key=lambda i: load_[i])
        fold_of[repo] = j
        load_[j] += size[repo]
    return fold_of, load_


def rerank(cands, scores):
    """Order by model score, ties kept in the product's original order."""
    return [c["doc"] for c in sorted(cands, key=lambda c: (-scores.get(c["doc"], 0.0), c["rank"]))]


def cv(rows, feats, qmeta, k=FOLDS, seed=SEED, l2=None):
    fold_of, loads = grouped_folds(rows, k, seed)
    qids = sorted(qmeta)
    oof = {q: {} for q in qids}
    per_fold = []
    for f in range(k):
        train = [r for r in rows if fold_of[r["repo"]] != f]
        test = [r for r in rows if fold_of[r["repo"]] == f]
        Xtr, ytr = design(train, feats)
        Xtr, mean, std = standardise(Xtr)
        w = fit_logistic(Xtr, ytr, l2)
        Xte, _ = design(test, feats)
        Xte, _, _ = standardise(Xte, mean, std)
        for r, p in zip(test, predict(Xte, w), strict=True):
            oof[r["qid"]][r["doc"]] = float(p)
        per_fold.append({"fold": f, "train": len(train), "test": len(test),
                         "repos": len({r["repo"] for r in test}),
                         "pos": int(sum(r["label"] for r in test)),
                         "qids": sorted({r["qid"] for r in test}), "w": w.tolist()})
    return oof, per_fold, fold_of, loads


def score(oof, qmeta):
    out = {}
    for qid, meta in qmeta.items():
        cands = [{"doc": d, "rank": i + 1} for i, d in enumerate(meta["kyc_top10"])]
        ranked = rerank(cands, oof[qid])
        out[qid] = {
            "ranked": ranked,
            "mrr@10": M.mrr_at_k(ranked, meta["gold"], 10),
            "ndcg@10": M.ndcg_at_k(ranked, meta["gold"], 10),
            "recall@10": M.recall_at_k(ranked, meta["gold"], 10),
        }
    return out


def mean(vals):
    return math.fsum(vals) / len(vals)


def ci(vals, seed=SEED):
    return S.bootstrap_ci(vals, n=10000, alpha=ALPHA, seed=seed)


def main():
    rows, qmeta = load()
    qids = sorted(qmeta)
    identity = {q: {d: -i for i, d in enumerate(qmeta[q]["kyc_top10"])} for q in qids}
    base = score(identity, qmeta)
    # ^ identity scoring = original order, proves the harness reproduces the baseline
    print(f"n queries {len(qids)}   candidate rows {len(rows)}   folds {FOLDS}   L2 {L2}")
    print("harness identity check (original order): "
          f"mrr@10 {mean([base[q]['mrr@10'] for q in qids]):.4f} "
          f"ndcg@10 {mean([base[q]['ndcg@10'] for q in qids]):.4f} "
          f"recall@10 {mean([base[q]['recall@10'] for q in qids]):.4f}")

    results = {}
    print("\nfeature set            mrr@10 [95% CI]           ndcg@10   recall@10  delta-vs-kyc")
    for name, feats in SETS.items():
        oof, per_fold, fold_of, loads = cv(rows, feats, qmeta)
        res = score(oof, qmeta)
        results[name] = {"res": res, "per_fold": per_fold, "oof": oof, "feats": feats,
                         "folds": fold_of, "loads": loads}
        m = ci([res[q]["mrr@10"] for q in qids])
        d = ci([res[q]["mrr@10"] - base[q]["mrr@10"] for q in qids])
        print(f"{name:<22} {m.point:.4f} [{m.low:.4f}, {m.high:.4f}]   "
              f"{mean([res[q]['ndcg@10'] for q in qids]):.4f}    "
              f"{mean([res[q]['recall@10'] for q in qids]):.4f}     "
              f"{d.point:+.4f} [{d.low:+.4f}, {d.high:+.4f}]")

    best = results["all"]
    res, per_fold = best["res"], best["per_fold"]
    print("\nper fold — feature set `all`")
    print("fold  train  test  repos  positives  mrr@10   base     delta")
    for f in per_fold:
        fq = f["qids"]
        fm = mean([res[q]["mrr@10"] for q in fq])
        fb = mean([base[q]["mrr@10"] for q in fq])
        print(f"{f['fold']:>4}  {f['train']:>5}  {f['test']:>4}  {f['repos']:>5}  {f['pos']:>9}  "
              f"{fm:.4f}  {fb:.4f}  {fm - fb:+.4f}")

    print("\nin-sample vs out-of-fold (feature set `all`)")
    Xtr, ytr = design(rows, FEATURES)
    Xs, mean_, std_ = standardise(Xtr)
    w_full = fit_logistic(Xs, ytr)
    insample = {q: {} for q in qids}
    for r, p in zip(rows, predict(Xs, w_full), strict=True):
        insample[r["qid"]][r["doc"]] = float(p)
    ins = score(insample, qmeta)
    print(f"  in-sample  mrr@10 {mean([ins[q]['mrr@10'] for q in qids]):.4f}   "
          f"oof mrr@10 {mean([res[q]['mrr@10'] for q in qids]):.4f}")

    print("\nvs opponents, out-of-fold `all` (per-query MRR@10 / nDCG@10)")
    tests = []
    for name in ("codegraph", "graphify"):
        for metric, key in (("mrr@10", "@10"), ("ndcg@10", "@10")):
            a = [res[q][metric] for q in qids]
            b = [(M.mrr_at_k if metric == "mrr@10" else M.ndcg_at_k)(qmeta[q][f"{name}_top10"], qmeta[q]["gold"], 10) for q in qids]
            tests.append({"opp": name, "metric": metric, "a": mean(a), "b": mean(b),
                          "delta": mean(a) - mean(b),
                          "cliff": S.effect_size_cliffs_delta(a, b),
                          "p": S.paired_wilcoxon(a, b).p_value})
    holm = S.holm_bonferroni([t["p"] for t in tests], alpha=ALPHA)
    print("opponent    metric     kyc+rerank  opponent   delta      cliff    p        holm     reject")
    for t, adj, rej in zip(tests, holm.adjusted, holm.rejected, strict=True):
        print(f"{t['opp']:<10}  {t['metric']:<9}  {t['a']:.4f}    {t['b']:.4f}   "
              f"{t['delta']:+.4f}  {t['cliff']:+.4f}  {t['p']:.3g}  {adj:.3g}  {rej}")
    print("  " + S.power_note(len(qids)))
    print(f"  ceiling (perfect rerank inside the retrieved set) = recall@10 = "
          f"{mean([base[q]['recall@10'] for q in qids]):.4f}")

    out = {
        "n": len(qids),
        "folds": per_fold,
        "fold_of_repo": best["folds"],
        "sets": {k: v["feats"] for k, v in results.items()},
        "oof": {k: {q: {d: p for d, p in v["oof"][q].items()} for q in qids} for k, v in results.items()},
        "per_query": {k: {q: {"mrr@10": v["res"][q]["mrr@10"], "ndcg@10": v["res"][q]["ndcg@10"],
                              "recall@10": v["res"][q]["recall@10"], "ranked": v["res"][q]["ranked"]}
                          for q in qids} for k, v in results.items()},
        "weights_all": w_full.tolist(),
        "weights_oof": {f["fold"]: f["w"] for f in per_fold},
    }
    (HERE / "data/oof.json").write_text(json.dumps(out))
    print("\nwrote data/oof.json")


if __name__ == "__main__":
    main()