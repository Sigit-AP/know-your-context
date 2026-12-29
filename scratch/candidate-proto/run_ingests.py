"""Run ingest_one.py over the 12-instance funnel set, two at a time.

One instance per repository, chosen as a *failing* instance from run 1
(gold absent from KYC's top-10) wherever the repository has one, so the funnel
explains the 57.1 % miss rather than a success.
"""

from __future__ import annotations

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path("/root/know-your-context")
PY = str(REPO / ".venv" / "bin" / "python")
SCRIPT = str(REPO / "scratch" / "candidate-proto" / "ingest_one.py")

QIDS = [
    "psf__requests-2674",           # 83
    "pydata__xarray-4248",          # 146
    "mwaskom__seaborn-2848",        # 146
    "pytest-dev__pytest-7168",      # 207
    "sphinx-doc__sphinx-8273",      # 514
    "scikit-learn__scikit-learn-14092",  # 724
    "matplotlib__matplotlib-23964",  # 894
    "astropy__astropy-14995",       # 899
    "pylint-dev__pylint-5859",      # 1095
    "sympy__sympy-11897",           # 1106
    "django__django-11910",         # 2574
]


def one(qid: str) -> str:
    proc = subprocess.run([PY, SCRIPT, qid], capture_output=True, text=True, timeout=7200)
    tail = (proc.stdout.strip().splitlines() or [""])[-1]
    if proc.returncode != 0:
        tail = f"FAILED rc={proc.returncode} {qid}: {(proc.stderr or proc.stdout).strip()[-400:]}"
    return f"{qid}: {tail[:200]}"


if __name__ == "__main__":
    qids = sys.argv[1:] or QIDS
    with ThreadPoolExecutor(max_workers=2) as pool:
        for line in pool.map(one, qids):
            print(line, flush=True)