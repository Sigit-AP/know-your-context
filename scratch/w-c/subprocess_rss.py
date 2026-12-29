"""Measure the real CLI subprocess peak RSS the way the harness does.

Spawns the exact run3 argv as a subprocess, polls /proc/<pid> VmHWM of the
process tree every 20 ms, reports the peak tree sum. No tracemalloc here —
this is the ground-truth RSS number comparable to the ledger's 51.6 MB.
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

EXE = "/root/know-your-context/.venv/bin/know-your-context"
STORE = "/root/know-your-context/scratch/w-c/probe.sqlite3"


def status_kb(pid: int, key: str = "VmHWM") -> int:
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith(key):
                return int(line.split()[1])
    except Exception:
        pass
    return 0


def tree_kb(root: int) -> int:
    total = status_kb(root)
    try:
        for child in Path(f"/proc/{root}/task/{root}/children").read_text().split():
            total += tree_kb(int(child))
    except Exception:
        pass
    return total


def measure(argv: list[str]) -> dict:
    peak = 0
    proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while proc.poll() is None:
        peak = max(peak, tree_kb(proc.pid))
        time.sleep(0.02)
    peak = max(peak, tree_kb(proc.pid))
    return {"peak_tree_hwm_kb": peak, "exit": proc.returncode}


def main() -> None:
    results = {}
    for name, argv in {
        "w1": [EXE, "--store", STORE, "codeintel", "callers-of", "run_test", "--depth", "1"],
        "w2": [EXE, "--store", STORE, "query",
               json.dumps({"purpose": "agent cost benchmark report", "token_budget": 1024})],
        "version": [EXE, "--version"],
    }.items():
        runs = [measure(argv)["peak_tree_hwm_kb"] for _ in range(3)]
        results[name] = {"runs_kb": runs, "median_kb": sorted(runs)[1],
                         "median_mb": round(sorted(runs)[1] / 1024, 2)}
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
