"""Run probe.py over a list of qids, sequentially, one JSON file each."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path("/root/know-your-context")
PY = str(REPO / ".venv" / "bin" / "python")
SCRIPT = str(REPO / "scratch" / "candidate-proto" / "probe.py")

if __name__ == "__main__":
    for qid in sys.argv[1:]:
        proc = subprocess.run([PY, SCRIPT, qid], capture_output=True, text=True, timeout=1800)
        out = (proc.stdout or "").strip().splitlines()
        print(f"== {qid} rc={proc.returncode} lines={len(out)}", flush=True)
        for line in out:
            print(line[:300], flush=True)
        if proc.returncode != 0:
            print((proc.stderr or "")[-800:], flush=True)