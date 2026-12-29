"""Run a chosen subset of variants on one instance (A / G / H by default).

The full probe runs A–H; on trees above ~500 files the F/E variants spend
minutes in the response trim loop, which is measured separately in
`trim_cost.py`. This runner keeps the before/after pair and the aggregation
isolation, and nothing else.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO / "scratch" / "candidate-proto"))

import probe  # noqa: E402

WANTED = {"A_baseline", "G_filescore", "H_agg_cap128"}


def main(qid: str) -> None:
    probe.VARIANTS = {k: v for k, v in probe.VARIANTS.items() if k in WANTED}
    probe.OUT = Path(str(probe.OUT) + "-subset")
    probe.main(qid)


if __name__ == "__main__":
    main(sys.argv[1])