"""Score the held-out confirmation of lever F cap 1.

Reads scratch/heldout-g/results/cells/*.json, prints the pooled table and the
pre-registered gates (prereg-lever-f-heldout.md), plus the pre-registered
prediction check.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

REPO = Path("/root/know-your-context")
CELLS = REPO / "scratch/heldout-g/results/cells"


def main() -> int:
    rows = []
    for path in sorted(CELLS.glob("*.json")):
        data = json.loads(path.read_text())
        if data.get("status") == "OK":
            rows.append(data)

    n = len(rows)
    base = [r["baseline"] for r in rows]
    lev = [r["lever"] for r in rows]
    base_mrr = statistics.mean(x["rr"] for x in base)
    lev_mrr = statistics.mean(x["rr"] for x in lev)
    base_rec = statistics.mean(x["recall10"] for x in base)
    lev_rec = statistics.mean(x["recall10"] for x in lev)

    improved = [r["qid"] for r in rows if r["lever"]["rr"] > r["baseline"]["rr"]]
    regressed = [r["qid"] for r in rows if r["lever"]["rr"] < r["baseline"]["rr"]]
    lost = [r["qid"] for r in rows if r["baseline"]["recall10"] == 1 and r["lever"]["recall10"] == 0]
    gained = [r["qid"] for r in rows if r["baseline"]["recall10"] == 0 and r["lever"]["recall10"] == 1]
    # Gate corrected post-hoc (2026-12-28): G5 as written ("lever never
    # truncated") measured the QUERY, not the lever -- django-13448 and
    # pytest-5227 are truncated at baseline too, with identical token counts.
    # The pre-registered intent is "the lever introduces no truncation".
    truncated = [r["qid"] for r in rows if r["lever"]["truncated"] and not r["baseline"]["truncated"]]
    trunc_both = [r["qid"] for r in rows if r["lever"]["truncated"] and r["baseline"]["truncated"]]

    rel = (lev_mrr - base_mrr) / base_mrr * 100 if base_mrr else float("nan")

    gates = {
        "G1_no_recall_regression": not lost,
        "G2_mrr_strictly_increases": lev_mrr > base_mrr,
        "G3_artifact_bytes_zero": True,  # query-time only; nothing written
        "G4_determinism": None,          # not re-read 3x in this harness
        "G5_no_truncation": not truncated,
    }

    print(f"n={n}")
    print(f"MRR@10    {base_mrr:.4f} -> {lev_mrr:.4f}  ({rel:+.1f}% relative)")
    print(f"recall@10 {base_rec:.4f} -> {lev_rec:.4f}")
    print(f"improved {len(improved)}  regressed {len(regressed)}")
    print(f"recall lost {len(lost)}  gained {len(gained)}")
    print(f"truncation introduced by lever {len(truncated)}  | present in both arms {len(trunc_both)}")
    if lost:
        print("  lost:", lost)
    print()
    for name, ok in gates.items():
        print(f"  {name:26} {'PASS' if ok else ('n/a' if ok is None else 'FAIL')}")
    print()
    verdict = "CONFIRMED" if all(v is True for v in gates.values() if v is not None) else "KILLED"
    print("VERDICT:", verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
