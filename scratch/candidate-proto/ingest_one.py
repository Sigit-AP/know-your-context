"""Build one kyc store per instance, exactly as the institutional run does.

Reuses the run's own adapter (``bench/institutional/swebench.TreeKycAdapter``)
so the ingest/apply/receipt path is byte-identical to run 1; only the workroot
differs (scratch instead of .cache). No src change.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO / "bench" / "institutional"))

import runner  # noqa: E402
import swebench  # noqa: E402

SEGMENT = REPO / ".cache" / "institutional" / "swebench-localization" / "segment.jsonl"
WORKROOT = Path("/root/know-your-context/scratch/candidate-proto/work")
LOG = Path("/root/know-your-context/scratch/candidate-proto/ingest-log.jsonl")


def load(qid: str) -> dict:
    for line in SEGMENT.read_text().splitlines():
        row = json.loads(line)
        if row["qid"] == qid:
            return row
    raise SystemExit(f"unknown qid {qid}")


def main(qid: str) -> None:
    row = load(qid)
    tree = Path(row["repo_path"])
    workdir = WORKROOT / qid
    workdir.mkdir(parents=True, exist_ok=True)
    docs, skipped = swebench.tree_docs(tree)
    gold = row["gold_files"][0]
    if not any(doc.doc_id == gold for doc in docs):
        raise SystemExit(f"gold {gold} absent from pool")
    corpus = runner.materialise(docs, workdir / "corpus")
    started = time.monotonic()
    handle = swebench.TreeKycAdapter().index(corpus, workdir)
    elapsed = time.monotonic() - started
    record = {
        "qid": qid,
        "corpus_id": row["corpus_id"],
        "tree": str(tree),
        "files": len(docs),
        "skipped": skipped,
        "gold": gold,
        "query_chars": len(row["query"]),
        "ingest_s": round(elapsed, 1),
        "store": handle.extra["store"],
        "projection": handle.extra["projection"],
        "note": handle.note,
        "accepted": handle.accepted,
        "total": handle.total,
    }
    with LOG.open("a") as fh:
        fh.write(json.dumps(record) + "\n")
    print(json.dumps(record))


if __name__ == "__main__":
    main(sys.argv[1])