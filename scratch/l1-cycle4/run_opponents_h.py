"""Run graphify + codegraph on the 24 instances of the lever G sample."""
from __future__ import annotations
import json, sys
from pathlib import Path
REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))
from bench.institutional import swebench

OUT = REPO / "scratch/heldout-h/results/opponents"
OUT.mkdir(parents=True, exist_ok=True)
sample = json.loads((REPO / "scratch/heldout-h/results/sample.json").read_text())["qids"]
rows = {r["qid"]: r for r in swebench.load_rows()}
workroot = REPO / ".cache/institutional/runs/heldout-h"
workroot.mkdir(parents=True, exist_ok=True)
for qid in sample:
    target = OUT / f"{qid}.json"
    if target.exists():
        continue
    row = rows[qid]
    payload = {"qid": qid, "tree_path": row["repo_path"], "query": row["query"],
               "gold": row["gold_files"][0], "products": ["graphify", "codegraph"],
               "workroot": str(workroot)}
    result = swebench.run_instance(payload)
    target.write_text(json.dumps(result, indent=1))
    recs = {r["product"]: r for r in result["records"]}
    print(qid, {p: (r["ranked"].index(row["gold_files"][0]) + 1 if r["ranked"] and row["gold_files"][0] in r["ranked"] else None) for p, r in recs.items()}, flush=True)
