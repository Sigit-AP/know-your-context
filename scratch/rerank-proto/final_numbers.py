"""Numbers the write-up still needs: single-feature CI, weight bytes, coverage."""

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


def main():
    rows, qmeta = E.load()
    qids = sorted(qmeta)
    identity = {q: {d: -i for i, d in enumerate(qmeta[q]["kyc_top10"])} for q in qids}
    base = E.score(identity, qmeta)

    print("== post-hoc single-feature rule `body_use` (needs no fit at all)")
    per, per_r1 = {}, {}
    for q in qids:
        cands = [{"doc": d, "rank": i + 1} for i, d in enumerate(qmeta[q]["kyc_top10"])]
        sc = {r["doc"]: float(r["body_use"]) for r in rows if r["qid"] == q}
        ranked = [c["doc"] for c in sorted(cands, key=lambda c: (-sc.get(c["doc"], 0.0), c["rank"]))]
        per[q] = M.mrr_at_k(ranked, qmeta[q]["gold"], 10)
        per_r1[q] = M.recall_at_k(ranked, qmeta[q]["gold"], 1)
    iv = E.ci([per[q] for q in qids])
    d = E.ci([per[q] - base[q]["mrr@10"] for q in qids])
    w = S.paired_wilcoxon([per[q] for q in qids], [base[q]["mrr@10"] for q in qids])
    print(f"  mrr@10 {iv.point:.4f} [{iv.low:.4f}, {iv.high:.4f}] delta {d.point:+.4f} "
          f"[{d.low:+.4f}, {d.high:+.4f}] p={w.p_value:.3g}")
    for opp in ("codegraph", "graphify"):
        b = [M.mrr_at_k(qmeta[q][f"{opp}_top10"], qmeta[q]["gold"], 10) for q in qids]
        a = [per[q] for q in qids]
        print(f"  vs {opp}: delta {E.mean(a) - E.mean(b):+.4f} cliff "
              f"{S.effect_size_cliffs_delta(a, b):+.4f} p={S.paired_wilcoxon(a, b).p_value:.3g}")
    print(f"  recall@1 {E.mean([per_r1[q] for q in qids]):.4f}")

    print("\n== artifact cost of the fitted model")
    X, y = E.design(rows, E.FEATURES)
    Xs, mean_, std_ = E.standardise(X)
    wfull = E.fit_logistic(Xs, y)
    blob = json.dumps({"features": E.FEATURES, "w": [round(v, 6) for v in wfull],
                       "mean": [round(float(v), 6) for v in mean_],
                       "std": [round(float(v), 6) for v in std_]}, separators=(",", ":"))
    print(f"  {len(E.FEATURES)} features -> {len(blob)} bytes of JSON if persisted")
    print(f"  zlib-compressed {len(__import__('zlib').compress(blob.encode()))} bytes")

    print("\n== coverage of the rerank evaluation")
    n_empty = sum(1 for q in qids if not qmeta[q]["kyc_top10"])
    n_singleton = sum(1 for q in qids if len(qmeta[q]["kyc_top10"]) == 1)
    print(f"  queries {len(qids)}  empty kyc list {n_empty}  single-candidate {n_singleton}")
    print(f"  candidates per query mean {E.mean([len(qmeta[q]['kyc_top10']) for q in qids]):.2f}")
    print(f"  gold in top-10 for {sum(1 for q in qids if base[q]['recall@10']) } queries")

    print("\n== per-fold delta spread (variance is the real story)")
    oof, per_fold, _, _ = E.cv(rows, E.SETS["store_only"], qmeta)
    res = E.score(oof, qmeta)
    ds = [E.mean([res[q]["mrr@10"] for q in f["qids"]]) - E.mean([base[q]["mrr@10"] for q in f["qids"]])
          for f in per_fold]
    print("  " + "  ".join(f"{d:+.4f}" for d in ds) + f"   range {max(ds) - min(ds):.4f}")
    print(f"  fold sd of the delta: {np.std(ds, ddof=1):.4f}")


if __name__ == "__main__":
    main()