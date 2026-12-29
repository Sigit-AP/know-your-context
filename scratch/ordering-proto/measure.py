"""Measure the real product's answer on the built pools, through the real adapter.

This runs the CLI exactly as `bench.institutional.runner.KycAdapter.query` does,
maps nodes to files with the adapter's own collapse, and scores MRR@10 / nDCG@10
/ recall@10 with the instrument. Used for before/after on the same pools.
"""

from __future__ import annotations

import json
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from bench.institutional import runner  # noqa: E402
from bench.institutional.metrics import mrr_at_k, ndcg_at_k, recall_at_k, rank_by_score  # noqa: E402
from bench.institutional.runner import Handle  # noqa: E402

OUT = REPO_ROOT / "scratch" / "ordering-proto"


def evaluate(pool: dict) -> dict:
    corpus = runner.materialise(
        tuple(runner.Doc(doc_id, rel, "") for doc_id, rel in sorted(pool["file_map"].items())),
        Path(pool["store"]).parent / "corpus_probe",
    )
    handle = Handle(
        corpus=corpus,
        workdir=Path(pool["store"]).parent,
        file_map=pool["file_map"],
        accepted=pool["docs"],
        total=pool["docs"],
        extra={"store": pool["store"]},
    )
    ranked = runner.KycAdapter().query(handle, pool["query"], 10)
    gold = tuple(pool["gold"])
    return {
        "qid": pool["qid"],
        "ranked": ranked,
        "mrr@10": mrr_at_k(ranked, gold, 10),
        "ndcg@10": ndcg_at_k(ranked, gold, 10),
        "recall@10": recall_at_k(ranked, gold, 10),
        "recall@1": recall_at_k(ranked, gold, 1),
        "n_ranked": len(ranked),
    }


def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    pools = json.loads((OUT / "pools.json").read_text())
    with ProcessPoolExecutor(max_workers=8) as ex:
        rows = list(ex.map(evaluate, pools))
    (OUT / f"measure-{label}.json").write_text(json.dumps(rows, indent=1))
    n = len(rows)
    print(
        f"{label}: n={n} mrr@10={statistics.mean(r['mrr@10'] for r in rows):.4f} "
        f"ndcg@10={statistics.mean(r['ndcg@10'] for r in rows):.4f} "
        f"recall@10={statistics.mean(r['recall@10'] for r in rows):.4f} "
        f"recall@1={statistics.mean(r['recall@1'] for r in rows):.4f} "
        f"mean_candidates={statistics.mean(r['n_ranked'] for r in rows):.2f} "
        f"empty={sum(1 for r in rows if not r['ranked'])}"
    )


if __name__ == "__main__":
    main()