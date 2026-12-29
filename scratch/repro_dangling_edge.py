"""Minimal reproducer for the RepoBench dangling-edge ProjectionValidationError.

Loads the two failing qids from the pinned normalized dataset, materialises the
candidate pool exactly as the institutional runner does, then runs the same CLI
sequence the kyc adapter runs (ingest-directory -> apply-ingest --no-rebuild ->
query) and prints every exit code, stdout and stderr.

Usage: .venv/bin/python scratch/repro_dangling_edge.py <qid> [workdir]
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "bench" / "institutional"))
from runner import Doc, materialise  # noqa: E402

KYC_BIN = REPO / ".venv" / "bin" / "know-your-context"
DATA = REPO / ".cache" / "institutional" / "normalized" / "repobench-v1.1-python"


def load_row(qid: str) -> dict:
    for line in (DATA / "test.jsonl").open(encoding="utf-8"):
        row = json.loads(line)
        if row["qid"] == qid:
            return row
    raise SystemExit(f"qid {qid} not in the pinned sample")


def load_docs(row: dict) -> tuple[Doc, ...]:
    wanted = set(row["candidates"])
    docs = []
    for line in (DATA / "candidates.jsonl").open(encoding="utf-8"):
        cand = json.loads(line)
        if cand["doc_id"] in wanted:
            docs.append(Doc(doc_id=cand["doc_id"], rel_path=cand["path"], code=cand["code"]))
    missing = wanted - {doc.doc_id for doc in docs}
    if missing:
        raise SystemExit(f"{len(missing)} candidate(s) missing code in candidates.jsonl")
    return tuple(docs)


def run(argv: list[str], cwd: Path) -> tuple[int, str, str]:
    proc = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def main() -> int:
    qid = sys.argv[1]
    work = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO / "scratch" / f"repro-{qid}"
    work.mkdir(parents=True, exist_ok=True)
    row = load_row(qid)
    corpus = materialise(load_docs(row), work / "corpus")
    print(f"qid={qid} files={len(corpus.docs)} digest={corpus.digest[:16]} root={corpus.root}")

    store = work / "kyc.sqlite3"
    projection = work / "projection"
    rc, out, err = run(
        [str(KYC_BIN), "--store", str(store), "--output-root", str(projection),
         "ingest-directory", corpus.root.name],
        corpus.root.parent,
    )
    print(f"ingest-directory rc={rc}")
    print((out or err).strip()[:800])
    if rc != 0:
        return rc
    rc, out, err = run(
        [str(KYC_BIN), "--store", str(store), "apply-ingest", "--no-rebuild"],
        corpus.root.parent,
    )
    print(f"apply-ingest rc={rc}")
    print((out or err).strip()[:800])
    if rc != 0:
        return rc
    payload = json.dumps({"purpose": row["query"][:512], "token_budget": 8192, "max_nodes": 128})
    rc, out, err = run([str(KYC_BIN), "--store", str(store), "query", payload], corpus.root.parent)
    print(f"query rc={rc}")
    print((out or err).strip()[:2000])
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
