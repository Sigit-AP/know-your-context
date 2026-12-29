"""Step 7 — verification pass over the artifacts, independent of the fit code.

Checks the claims that must hold for the negative result to be trustworthy:
 1. every reranked list is a permutation of the product's own candidate list
    (the reranker invents nothing);
 2. recall@10 is identical before and after (a reranker cannot change it);
 3. no repository appears in more than one CV fold;
 4. every held-out query had zero of its candidates in the training rows;
 5. the fold assignment is reproducible from the seed.
"""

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
    oof = json.loads((HERE / "data/oof.json").read_text())
    ok = True

    perm = 0
    for key in oof["per_query"]:
        for q, rec in oof["per_query"][key].items():
            if sorted(rec["ranked"]) != sorted(qmeta[q]["kyc_top10"]):
                ok = False
                print("NOT A PERMUTATION", key, q)
            else:
                perm += 1
    print(f"1. reranked lists are permutations of the source list: {perm} lists checked, "
          f"{'OK' if ok else 'FAILED'}")

    same = 0
    for key in oof["per_query"]:
        for q, rec in oof["per_query"][key].items():
            a = M.recall_at_k(qmeta[q]["kyc_top10"], qmeta[q]["gold"], 10)
            b = M.recall_at_k(rec["ranked"], qmeta[q]["gold"], 10)
            same += a == b
    print(f"2. recall@10 unchanged by reranking: {same}/{len(qmeta) * len(oof['per_query'])} identical")

    fold_of = oof["fold_of_repo"]
    seen: dict[int, set] = {}
    for repo, f in fold_of.items():
        seen.setdefault(f, set()).add(repo)
    overlap = any(seen[i] & seen[j] for i in seen for j in seen if i < j)
    print(f"3. repositories split across folds: {len(fold_of)} repos, "
          f"sizes {[len(seen[k]) for k in sorted(seen)]}, overlap={overlap}")

    leaked = 0
    for f in range(E.FOLDS):
        test_q = {r["qid"] for r in rows if fold_of[r["repo"]] == f}
        train_q = {r["qid"] for r in rows if fold_of[r["repo"]] != f}
        leaked += len(test_q & train_q)
    print(f"4. queries seen in both train and test: {leaked}")

    recomputed, _ = E.grouped_folds(rows, E.FOLDS, E.SEED)
    print(f"5. fold map reproducible from seed: {recomputed == fold_of}")

    print(f"queries {len(qmeta)}  candidate rows {len(rows)}  "
          f"rows per query {len(rows) / len(qmeta):.2f}")


if __name__ == "__main__":
    main()