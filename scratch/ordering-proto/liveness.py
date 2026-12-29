"""Is the new ordering live? Compare returned file lists against the pre-change raw run."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
KYC = REPO_ROOT / ".venv" / "bin" / "know-your-context"
OUT = REPO_ROOT / "scratch" / "ordering-proto"


def main() -> None:
    pools = json.loads((OUT / "pools.json").read_text())
    raw = {json.loads(line)["qid"]: json.loads(line) for line in (REPO_ROOT / "bench/institutional/results/repobench-run1/raw/kyc.jsonl").open()}
    changed = same = 0
    examples = []
    for pool in pools:
        store = Path(pool["store"])
        proc = subprocess.run(
            [
                str(KYC),
                "--store",
                str(store),
                "query",
                json.dumps({"purpose": pool["query"][:512], "token_budget": 8192, "max_nodes": 128}),
            ],
            capture_output=True,
            text=True,
            cwd=str(store.parent),
        )
        if proc.returncode != 0:
            print("query failed", pool["qid"], proc.stderr[:200])
            continue
        ids = [item["node_id"] for item in json.loads(proc.stdout)["results"]]
        # the adapter's collapse, reproduced: node -> path, first occurrence wins
        fm = pool["file_map"]
        by_base: dict[str, str | None] = {}
        for rel in fm:
            base = Path(rel).name
            by_base[base] = rel if base not in by_base else None
        import sqlite3

        with sqlite3.connect(f"file:{store}?mode=ro", uri=True) as conn:
            q = (
                "SELECT n.node_id, p.path FROM nodes n JOIN symbols s ON s.node_pk = n.node_pk "
                "JOIN paths p ON p.path_id = s.path_id "
                f"WHERE n.node_id IN ({','.join('?' for _ in ids)})"
            )
            node_path = {row[0]: row[1] for row in conn.execute(q, ids)}
        summaries = [item.get("summary", "") for item in json.loads(proc.stdout)["results"]]
        ranked, seen = [], set()
        for node_id, summary in zip(ids, summaries):
            rel = node_path.get(node_id) or by_base.get(summary.strip())
            doc = fm.get(rel) if rel else None
            if doc and doc not in seen:
                seen.add(doc)
                ranked.append(doc)
        was = raw.get(pool["qid"], {}).get("ranked", [])
        if ranked[:10] == was[:10]:
            same += 1
        else:
            changed += 1
            if len(examples) < 5:
                examples.append((pool["qid"], was[:5], ranked[:5]))
    print(f"pools={len(pools)} identical top-10={same} changed={changed}")
    for qid, was, now in examples:
        print(f"  {qid}\n    was {was}\n    now {now}")


if __name__ == "__main__":
    main()