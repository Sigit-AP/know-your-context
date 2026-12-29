"""Build the four declared K-1 small-tree stores, serially and reproducibly."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from bench.institutional import runner, swebench  # noqa: E402

QIDS = (
    "mwaskom__seaborn-2848",
    "mwaskom__seaborn-3010",
    "pydata__xarray-4248",
    "pydata__xarray-5131",
)
ROOT = REPO / "scratch" / "l1-candidates"
WORK = ROOT / "work"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_one(qid: str) -> dict[str, object]:
    row = next(row for row in swebench.load_rows() if row["qid"] == qid)
    workdir = WORK / qid
    store = workdir / "kyc.sqlite3"
    if store.exists():
        raise SystemExit(f"refusing to overwrite existing store: {store}")
    workdir.mkdir(parents=True)
    docs, skipped = swebench.tree_docs(Path(row["repo_path"]))
    gold = row["gold_files"][0]
    if gold not in {doc.doc_id for doc in docs}:
        raise SystemExit(f"gold absent from pool: {qid}: {gold}")
    corpus = runner.materialise(docs, workdir / "corpus")
    runner.drain_run_log()
    started = time.monotonic()
    handle = swebench.TreeKycAdapter().index(corpus, workdir)
    elapsed_ms = round((time.monotonic() - started) * 1000, 3)
    commands = runner.drain_run_log()
    if any(entry["exit"] != 0 for entry in commands):
        raise SystemExit(f"non-zero ingest command for {qid}: {commands}")
    return {
        "qid": qid,
        "gold": gold,
        "query_sha256": hashlib.sha256(row["query"].encode()).hexdigest(),
        "query_prefix_sha256": hashlib.sha256(row["query"][:512].encode()).hexdigest(),
        "tree_path": row["repo_path"],
        "base_commit": row["base_commit"],
        "tree_digest": swebench.tree_digest(docs),
        "pool_digest": corpus.digest,
        "accepted_files": handle.accepted,
        "total_files": handle.total,
        "skipped_non_utf8": skipped,
        "ingest_elapsed_ms": elapsed_ms,
        "ingest_commands": commands,
        "ingest_detail": handle.note,
        "store_bytes": store.stat().st_size,
        "store_sha256": sha256(store),
    }


def main() -> None:
    selected = set(sys.argv[1:] or QIDS)
    unknown = selected - set(QIDS)
    if unknown:
        raise SystemExit(f"qids outside declared subset: {sorted(unknown)}")
    (ROOT / "results").mkdir(parents=True, exist_ok=True)
    log = ROOT / "results" / "ingest.jsonl"
    for qid in QIDS:
        if qid not in selected:
            continue
        record = build_one(qid)
        with log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
        print(json.dumps(record, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
