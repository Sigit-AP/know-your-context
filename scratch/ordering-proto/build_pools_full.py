"""Build the full 500-query pool set, tolerating per-query UNSUPPORTED (Amendment 1)."""

from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from bench.institutional import runner  # noqa: E402
from bench.institutional.runner import Doc  # noqa: E402

DATASET = REPO_ROOT / ".cache" / "institutional" / "normalized" / "repobench-v1.1-python"
OUT = REPO_ROOT / "scratch" / "ordering-proto" / "full"
POOLS = OUT / "pools"


def one(args: tuple[str, dict, dict[str, dict]]) -> dict:
    qid, row, cands = args
    docs = tuple(Doc(doc_id, cands[doc_id]["path"], cands[doc_id]["code"]) for doc_id in row["candidates"])
    workdir = POOLS / qid
    workdir.mkdir(parents=True, exist_ok=True)
    corpus = runner.materialise(docs, workdir / "corpus")
    try:
        handle = runner.KycAdapter().index(corpus, workdir)
    except runner.Unsupported as exc:
        return {"qid": qid, "status": "UNSUPPORTED", "detail": str(exc)[:200]}
    return {
        "qid": qid,
        "status": "OK",
        "store": str(Path(handle.extra["store"])),
        "gold": row["gold_ids"],
        "query": row["query"],
        "docs": len(docs),
        "file_map": handle.file_map,
    }


def main() -> None:
    rows = [json.loads(line) for line in (DATASET / "test.jsonl").open()]
    ids = runner.sample_ids(rows, 500, 20261129)
    by_qid = {row["qid"]: row for row in rows}
    needed = {doc for qid in ids for doc in by_qid[qid]["candidates"]}
    cands: dict[str, dict] = {}
    with (DATASET / "candidates.jsonl").open() as handle:
        for line in handle:
            row = json.loads(line)
            if row["doc_id"] in needed:
                cands[row["doc_id"]] = row
    POOLS.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=8) as pool:
        out = list(pool.map(one, [(qid, by_qid[qid], cands) for qid in ids]))
    (OUT / "pools.json").write_text(json.dumps(out, indent=1))
    bad = [entry for entry in out if entry["status"] != "OK"]
    print(f"built {len(out) - len(bad)} pools, {len(bad)} unsupported")
    for entry in bad:
        print(" ", entry["qid"], entry["detail"][:120])


if __name__ == "__main__":
    main()