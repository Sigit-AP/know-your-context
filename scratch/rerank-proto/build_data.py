"""Step 1 — extract per-query top-10 candidates + gold; reproduce baseline.

Reads only published artifacts:
  bench/institutional/results/repobench-run1/raw/{kyc}.jsonl   (product rankings)
  .cache/institutional/normalized/repobench-v1.1-python/test.jsonl (gold, query text)
  .cache/institutional/normalized/repobench-v1.1-python/candidates.jsonl (path/code)

Writes scratch/rerank-proto/data/queries.json (list of per-query records) and
pool/<qid>/<path>.py corpora identical to bench/institutional/runner.materialise.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from bench.institutional import metrics as M  # noqa: E402
from bench.institutional.runner import Doc, corpus_file_map, materialise  # noqa: E402

RES = ROOT / "bench/institutional/results/repobench-run1"
DATA = ROOT / ".cache/institutional/normalized/repobench-v1.1-python"
OUT = Path(__file__).resolve().parent
PRODUCTS = ("kyc", "graphify", "codegraph")


def main() -> None:
    raw = {
        p: {json.loads(line)["qid"]: json.loads(line) for line in (RES / "raw" / f"{p}.jsonl").open()}
        for p in PRODUCTS
    }
    rows = {json.loads(line)["qid"]: json.loads(line) for line in (DATA / "test.jsonl").open()}
    cands: dict[str, dict] = {}
    for line in (DATA / "candidates.jsonl").open():
        rec = json.loads(line)
        cands[rec["doc_id"]] = rec

    shared = [q for q in raw["kyc"] if all(raw[p][q]["status"] == "OK" for p in PRODUCTS)]
    print(f"paired n = {len(shared)}")

    fn = {
        "mrr@10": lambda r, g: M.mrr_at_k(r, g, 10),
        "ndcg@10": lambda r, g: M.ndcg_at_k(r, g, 10),
        "recall@1": lambda r, g: M.recall_at_k(r, g, 1),
        "recall@5": lambda r, g: M.recall_at_k(r, g, 5),
        "recall@10": lambda r, g: M.recall_at_k(r, g, 10),
        "map@10": lambda r, g: M.map_at_k(r, g, 10),
    }
    print("metric      " + "  ".join(f"{p:>10}" for p in PRODUCTS))
    for name, f in fn.items():
        vals = [sum(f(raw[p][q]["ranked"], rows[q]["gold_ids"]) for q in shared) / len(shared) for p in PRODUCTS]
        print(f"{name:<11} " + "  ".join(f"{v:10.4f}" for v in vals))

    pool_root = OUT / "pool"
    records = []
    for qid in shared:
        row = rows[qid]
        docs = tuple(
            Doc(doc_id=d, rel_path=cands[d]["path"], code=cands[d]["code"]) for d in row["candidates"]
        )
        fmap = corpus_file_map(type("C", (), {"docs": docs})())
        corpus = materialise(docs, pool_root / qid)
        records.append(
            {
                "qid": qid,
                "repo": qid and next(iter(docs)).doc_id.split("::")[0],
                "query": row["query"],
                "gold": row["gold_ids"],
                "pool_size": len(docs),
                "kyc_top10": raw["kyc"][qid]["ranked"][:10],
                "codegraph_top10": raw["codegraph"][qid]["ranked"][:10],
                "graphify_top10": raw["graphify"][qid]["ranked"][:10],
                "file_map": fmap,
                "corpus_digest": corpus.digest,
            }
        )
    (OUT / "data").mkdir(exist_ok=True)
    (OUT / "data/queries.json").write_text(json.dumps(records, indent=1))
    repos = {r["repo"] for r in records}
    print(f"wrote {len(records)} records, {len(repos)} repos, corpus under {pool_root}")


if __name__ == "__main__":
    main()
