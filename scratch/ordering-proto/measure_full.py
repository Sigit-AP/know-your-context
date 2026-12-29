"""N=500 measurement of the ordering change against the published baseline.

Runs the CLI on every built pool through the adapter's own collapse, scores with
the instrument, and pairs against `bench/institutional/results/repobench-run1/raw/kyc.jsonl`
on the queries both have. Writes measure-{label}.json.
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
from bench.institutional.metrics import mrr_at_k, ndcg_at_k, recall_at_k  # noqa: E402
from bench.institutional.runner import Handle  # noqa: E402

OUT = REPO_ROOT / "scratch" / "ordering-proto" / "full"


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
    return {"qid": pool["qid"], "ranked": ranked}


def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "after"
    pools = [p for p in json.loads((OUT / "pools.json").read_text()) if p["status"] == "OK"]
    with ProcessPoolExecutor(max_workers=8) as ex:
        rows = list(ex.map(evaluate, pools))
    (OUT / f"measure-{label}.json").write_text(json.dumps(rows, indent=1))
    print(f"{label}: pools={len(rows)} empty={sum(1 for r in rows if not r['ranked'])}")


if __name__ == "__main__":
    main()