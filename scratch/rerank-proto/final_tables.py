"""Final tables for docs/institutional/rerank-prototype.md, markdown-ready."""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_pairwise as P  # noqa: E402
import eval_rerank as E  # noqa: E402

from bench.institutional import metrics as M  # noqa: E402
from bench.institutional import stats as S  # noqa: E402


def main():
    rows, qmeta = E.load()
    qids = sorted(qmeta)
    identity = {q: {d: -i for i, d in enumerate(qmeta[q]["kyc_top10"])} for q in qids}
    base = E.score(identity, qmeta)

    print("| fold | train rows | test rows | repos | positives | rerank mrr@10 | kyc mrr@10 | delta |")
    print("|---|---|---|---|---|---|---|---|")
    oof, per_fold, _, _ = E.cv(rows, E.SETS["store_only"], qmeta)
    res = E.score(oof, qmeta)
    for f in per_fold:
        fq = f["qids"]
        print(f"| {f['fold']} | {f['train']} | {f['test']} | {f['repos']} | {f['pos']} | "
              f"{E.mean([res[q]['mrr@10'] for q in fq]):.4f} | {E.mean([base[q]['mrr@10'] for q in fq]):.4f} | "
              f"{E.mean([res[q]['mrr@10'] for q in fq]) - E.mean([base[q]['mrr@10'] for q in fq]):+.4f} |")

    print("\npooled, store_only pointwise")
    for m in ("mrr@10", "ndcg@10"):
        v = [res[q][m] for q in qids]
        bv = [base[q][m] for q in qids]
        iv = E.ci(v)
        dv = E.ci([v[i] - bv[i] for i in range(len(qids))])
        w = S.paired_wilcoxon(v, bv)
        print(f"{m}: {iv.point:.4f} [{iv.low:.4f},{iv.high:.4f}] delta {dv.point:+.4f} "
              f"[{dv.low:+.4f},{dv.high:+.4f}] p={w.p_value:.3g}")
    r1 = [M.recall_at_k(res[q]["ranked"], qmeta[q]["gold"], 1) for q in qids]
    iv1 = E.ci(r1)
    print(f"recall@1 {iv1.point:.4f} [{iv1.low:.4f},{iv1.high:.4f}]")

    print("\nhead-to-head, store_only pointwise")
    tests = []
    for opp in ("codegraph", "graphify"):
        for metric, fn in (("mrr@10", M.mrr_at_k), ("ndcg@10", M.ndcg_at_k)):
            a = [res[q][metric] for q in qids]
            b = [fn(qmeta[q][f"{opp}_top10"], qmeta[q]["gold"], 10) for q in qids]
            tests.append((opp, metric, E.mean(a), E.mean(b), S.effect_size_cliffs_delta(a, b),
                          S.paired_wilcoxon(a, b).p_value))
    holm = S.holm_bonferroni([t[5] for t in tests])
    print("| opponent | metric | kyc+rerank | opponent | delta | Cliff's d | p | p (Holm) |")
    print("|---|---|---|---|---|---|---|---|")
    for (opp, metric, a, b, cliff, p), adj in zip(tests, holm.adjusted, strict=True):
        print(f"| `{opp}` | {metric} | {a:.4f} | {b:.4f} | {a - b:+.4f} | {cliff:+.4f} | {p:.3g} | {adj:.3g} |")

    print("\npairwise model, store_only")
    oofp = P.cv_pairwise(rows, E.SETS["store_only"], qmeta)
    resp = E.score(oofp, qmeta)
    for m in ("mrr@10", "ndcg@10"):
        v = [resp[q][m] for q in qids]
        bv = [base[q][m] for q in qids]
        iv, dv = E.ci(v), E.ci([v[i] - bv[i] for i in range(len(qids))])
        print(f"{m}: {iv.point:.4f} [{iv.low:.4f},{iv.high:.4f}] delta {dv.point:+.4f} "
              f"[{dv.low:+.4f},{dv.high:+.4f}]")
    a = [resp[q]["mrr@10"] for q in qids]
    b = [M.mrr_at_k(qmeta[q]["codegraph_top10"], qmeta[q]["gold"], 10) for q in qids]
    print(f"vs codegraph mrr: delta {E.mean(a) - E.mean(b):+.4f} cliff {S.effect_size_cliffs_delta(a, b):+.4f} "
          f"p={S.paired_wilcoxon(a, b).p_value:.3g}")

    empty = sum(1 for q in qids if not qmeta[q]["kyc_top10"])
    print(f"\nqueries with an empty kyc list: {empty}")


if __name__ == "__main__":
    main()