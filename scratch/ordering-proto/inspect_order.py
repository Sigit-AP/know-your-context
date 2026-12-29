"""Inspect the live ordering of the 12 Step-A pools: node kinds, ranks, gold position."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT = REPO_ROOT / "scratch" / "ordering-proto"
KYC = REPO_ROOT / ".venv" / "bin" / "know-your-context"


def query(store: Path, text: str) -> dict:
    proc = subprocess.run(
        [str(KYC), "--store", str(store), "query", json.dumps({"purpose": text[:512], "token_budget": 8192, "max_nodes": 128})],
        capture_output=True,
        text=True,
        cwd=str(store.parent),
        env={"NO_COLOR": "1", "PATH": "/usr/bin:/bin"},
    )
    if proc.returncode != 0:
        raise SystemExit(f"query failed: {proc.stdout[:300]} {proc.stderr[:300]}")
    return json.loads(proc.stdout)


def node_info(store: Path, ids: list[str]) -> dict:
    con = sqlite3.connect(f"file:{store}?mode=ro", uri=True)
    try:
        q = (
            "SELECT n.node_id, k.kind, p.path, s.name FROM nodes n "
            "LEFT JOIN symbols s ON s.node_pk = n.node_pk "
            "LEFT JOIN kinds k ON k.kind_id = s.kind_id "
            "LEFT JOIN paths p ON p.path_id = s.path_id "
            f"WHERE n.node_id IN ({','.join('?' for _ in ids)})"
        )
        return {row[0]: {"kind": row[1], "path": row[2], "name": row[3]} for row in con.execute(q, ids)}
    finally:
        con.close()


def main() -> None:
    report = json.loads((OUT / "step_a.json").read_text())
    dataset = REPO_ROOT / ".cache" / "institutional" / "normalized" / "repobench-v1.1-python" / "test.jsonl"
    queries = {json.loads(line)["qid"]: json.loads(line)["query"] for line in dataset.open()}
    gold = {json.loads(line)["qid"]: json.loads(line)["gold_ids"] for line in dataset.open()}
    for entry in report:
        store = OUT / "stores" / entry["qid"] / "kyc.sqlite3"
        resp = query(store, queries[entry["qid"]])
        ids = [item["node_id"] for item in resp["results"]]
        info = node_info(store, ids)
        gold_paths = {g.split("::")[1] for g in gold[entry["qid"]]}
        order = []
        seen = set()
        gold_rank = None
        for node_id in ids:
            meta = info.get(node_id, {})
            path = meta.get("path")
            if not path and node_id.startswith("file:"):
                path = node_id[len("file:") :]
            order.append((node_id.split(":")[0], meta.get("kind"), path, meta.get("name")))
            if path and path not in seen:
                seen.add(path)
                if path in gold_paths and gold_rank is None:
                    gold_rank = len(seen)
        print(f"\n{entry['qid']} docs={entry['docs']} results={len(ids)} files={len(seen)} gold_rank={gold_rank}")
        for row in order[:14]:
            print("   ", row)


if __name__ == "__main__":
    main()