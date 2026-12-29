"""W-C post-fix verification: fresh rep dir, staged L1 input, ingest, then all
10 run3 queries in order with tree VmHWM sampling (harness-equivalent).

Usage: .venv/bin/python scratch/w-c/verify_fix.py <rep_dir>
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

EXE = "/root/know-your-context/.venv/bin/know-your-context"
L1 = "/root/know-your-context/.cache/competitive-acquisition/admitted/L1"

W1 = ["run_test", "AdversarialResult", "CostAnalysis", "benchmark_rag_scaling",
      "generate_scenarios", "format_terminal_report"]
W2 = [("L1-W2-1", "agent cost benchmark report"),
      ("L1-W2-2", "adversarial cache test error detection"),
      ("L1-W2-3", "latency benchmark percentile report"),
      ("L1-W2-4", "concurrent store evict feedback")]


def hwm_kb(pid: int) -> int:
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmHWM"):
                return int(line.split()[1])
    except Exception:
        pass
    return 0


def tree_kb(root: int) -> int:
    total = hwm_kb(root)
    try:
        for c in Path(f"/proc/{root}/task/{root}/children").read_text().split():
            total += tree_kb(int(c))
    except Exception:
        pass
    return total


def run(argv: list[str], cwd: Path) -> tuple[int, float]:
    peak = 0
    t0 = time.perf_counter()
    proc = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while proc.poll() is None:
        peak = max(peak, tree_kb(proc.pid))
        time.sleep(0.02)
    peak = max(peak, tree_kb(proc.pid))
    return peak, (time.perf_counter() - t0) * 1000


def main() -> None:
    rep = Path(sys.argv[1])
    if rep.exists():
        shutil.rmtree(rep)
    (rep / "input").mkdir(parents=True)
    for child in Path(L1).iterdir():
        if child.is_dir():
            shutil.copytree(child, rep / "input" / child.name)
        else:
            shutil.copy2(child, rep / "input" / child.name)
    store = rep / "kyc.sqlite3"

    out: dict[str, object] = {}
    peak, wall = run([EXE, "--store", str(store), "ingest-directory", "input", "--max-files", "1024"], rep)
    out["ingest"] = {"peak_mb": round(peak / 1024, 2), "wall_ms": round(wall, 1)}

    for t in W1:
        argv = [EXE, "--store", str(store), "codeintel", "callers-of", t, "--depth", "1"]
        peak, wall = run(argv, rep)
        out[f"W1:{t}"] = {"peak_mb": round(peak / 1024, 2), "wall_ms": round(wall, 1)}
    for qid, q in W2:
        payload = json.dumps({"purpose": q, "token_budget": 1024})
        argv = [EXE, "--store", str(store), "query", payload]
        peak, wall = run(argv, rep)
        out[qid] = {"query": q, "peak_mb": round(peak / 1024, 2), "wall_ms": round(wall, 1)}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
