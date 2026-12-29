"""Measure per-query peak RSS for all 6 W1 + 4 W2 queries, run3 order."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

EXE = "/root/know-your-context/.venv/bin/know-your-context"
STORE = "/root/know-your-context/scratch/w-c/probe.sqlite3"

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


def run(argv: list[str]) -> tuple[int, float]:
    peak = 0
    t0 = time.perf_counter()
    proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    while proc.poll() is None:
        peak = max(peak, tree_kb(proc.pid))
        time.sleep(0.02)
    peak = max(peak, tree_kb(proc.pid))
    return peak, (time.perf_counter() - t0) * 1000


def main() -> None:
    out = {}
    for t in W1:
        argv = [EXE, "--store", STORE, "codeintel", "callers-of", t, "--depth", "1"]
        peaks = [run(argv) for _ in range(2)]
        out[f"W1:{t}"] = {"peak_mb": round(max(p for p, _ in peaks) / 1024, 2),
                          "wall_ms": round(min(w for _, w in peaks), 1)}
    for qid, q in W2:
        payload = json.dumps({"purpose": q, "token_budget": 1024})
        argv = [EXE, "--store", STORE, "query", payload]
        peaks = [run(argv) for _ in range(2)]
        out[qid] = {"query": q, "peak_mb": round(max(p for p, _ in peaks) / 1024, 2),
                    "wall_ms": round(min(w for _, w in peaks), 1)}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
