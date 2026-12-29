"""Live reproduction: does the current product still return the run-1 ranking?

Re-ingests and re-queries 40 of the 500 sampled pools through the real adapter
(``bench.institutional.runner.KycAdapter``) and compares each ranked list with
the record the published run wrote. Full-sample MRR is recomputed from those raw
records in ``proto.py``; this file answers a different question — that the raw
records are what the product produces *now*, not an artefact of an older build.

    .venv/bin/python -W ignore scratch/body-index-proto/live_repro.py [n]
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from bench.institutional import runner  # noqa: E402
from bench.institutional.runner import Doc, KycAdapter  # noqa: E402

SEGMENT = REPO_ROOT / ".cache" / "institutional" / "normalized" / "repobench-v1.1-python"
RUN = REPO_ROOT / "bench" / "institutional" / "results" / "repobench-run1"
WORK = Path(__file__).resolve().parent / "results" / "live"
HERE = Path(__file__).resolve().parent / "results"


def main() -> None:
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    sample = json.loads((HERE / "results.json").read_text())["sample"]["excluded"]
    excluded = set(sample)
    per_query = {row["qid"]: row for row in json.loads((HERE / "results.json").read_text())["per_query"]}
    qids = sorted(q for q in per_query if q not in excluded)[:limit]

    rows = {json.loads(line)["qid"]: json.loads(line) for line in (SEGMENT / "test.jsonl").open()}
    needed = {doc for qid in qids for doc in rows[qid]["candidates"]}
    candidates: dict[str, dict] = {}
    with (SEGMENT / "candidates.jsonl").open() as handle:
        for line in handle:
            row = json.loads(line)
            if row["doc_id"] in needed:
                candidates[row["doc_id"]] = row

    raw = {}
    for line in (RUN / "raw" / "kyc.jsonl").open():
        record = json.loads(line)
        raw[record["qid"]] = record["ranked"][:10]

    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    adapter = KycAdapter()
    identical = 0
    overlap = 0
    mismatches = []
    for qid in qids:
        row = rows[qid]
        docs = tuple(
            Doc(doc, candidates[doc]["path"], candidates[doc]["code"]) for doc in row["candidates"]
        )
        workdir = WORK / qid
        workdir.mkdir(parents=True, exist_ok=True)
        handle = adapter.index(runner.materialise(docs, workdir / "pool"), workdir)
        live = adapter.query(handle, row["query"][: runner.QUERY_PREFIX_CHARS], 10)
        if live == raw[qid]:
            identical += 1
        elif set(live) == set(raw[qid]):
            overlap += 1
        else:
            mismatches.append({"qid": qid, "raw": raw[qid][:3], "live": live[:3]})
        shutil.rmtree(workdir, ignore_errors=True)
    shutil.rmtree(WORK, ignore_errors=True)
    out = {"queries": len(qids), "identical": identical, "same_set": overlap,
           "different": len(mismatches), "mismatch_sample": mismatches[:5]}
    (HERE / "live-repro.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()