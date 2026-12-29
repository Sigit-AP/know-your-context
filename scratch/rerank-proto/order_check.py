"""Is KYC's intra-list order informative at all? Normalised gold position."""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_rerank as E  # noqa: E402

from bench.institutional import metrics as M  # noqa: E402


def main():
    rows, qmeta = E.load()
    qids = sorted(qmeta)
    frac = []
    for q in qids:
        ranked = qmeta[q]["kyc_top10"]
        n = len(ranked)
        if not n:
            continue
        r = next((i + 1 for i, d in enumerate(ranked) if d in set(qmeta[q]["gold"])), None)
        if r:
            frac.append(r / (n + 1))
    print(f"hits {len(frac)}  mean normalised gold position {E.mean(frac):.3f}")
    print("  0.5 = order carries no information; >0.5 = the list is ordered worse than random")
    long_ = [q for q in qids if len(qmeta[q]["kyc_top10"]) >= 4]
    print(f"queries with >=4 candidates: {len(long_)}")
    for n in sorted({len(qmeta[q]['kyc_top10']) for q in qids})[:6]:
        sub = [q for q in qids if len(qmeta[q]["kyc_top10"]) == n]
        rs = [next((i + 1 for i, d in enumerate(qmeta[q]["kyc_top10"]) if d in set(qmeta[q]["gold"])), None) for q in sub]
        hits = [r for r in rs if r]
        print(f"  list length {n}: {len(sub)} queries, {len(hits)} hits, mean rank {E.mean(hits) if hits else 0:.2f}")

    print("\nper-product mean normalised gold position (same queries, own list lengths)")
    for p in ("kyc", "codegraph", "graphify"):
        fr = []
        for q in qids:
            ranked = qmeta[q][f"{p}_top10"]
            n = len(ranked)
            if not n:
                continue
            r = next((i + 1 for i, d in enumerate(ranked) if d in set(qmeta[q]["gold"])), None)
            if r:
                fr.append(r / (n + 1))
        print(f"  {p:<10} {E.mean(fr):.3f}  over {len(fr)} hits")


if __name__ == "__main__":
    main()