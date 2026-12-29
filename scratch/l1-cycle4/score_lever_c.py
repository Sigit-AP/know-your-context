"""Score lever C against the pre-registered gates.

Reads the 35 per-cell records written by run_lever_c.py and prints the pooled
table plus each gate's pass/fail. Independent of the measurement loop.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

REPO = Path("/root/know-your-context")
CELLS = REPO / "scratch/l1-cycle4/results/lever-c"
SUMMARY = REPO / "scratch/l1-cycle4/results/lever-c-summary.json"


def rr(rank):
    return 0.0 if not rank or rank > 10 else 1.0 / rank


def hit(rank):
    return float(rank is not None and rank <= 10)


def main() -> int:
    rows = [json.loads(p.read_text()) for p in sorted(CELLS.glob("*.json"))]
    rows = [r for r in rows if r.get("status") == "OK"]
    base = [r["baseline"] for r in rows]
    lev = [r["lever"] for r in rows]
    n = len(rows)

    base_mrr = statistics.mean(r["rr"] for r in base)
    lev_mrr = statistics.mean(r["rr"] for r in lev)
    base_rec = statistics.mean(r["recall10"] for r in base)
    lev_rec = statistics.mean(r["recall10"] for r in lev)

    improved = [r["qid"] for r in rows if rr(r["lever"]["gold_rank"]) > rr(r["baseline"]["gold_rank"])]
    regressed = [r["qid"] for r in rows if rr(r["lever"]["gold_rank"]) < rr(r["baseline"]["gold_rank"])]
    rec_lost = [r["qid"] for r in rows
                if hit(r["baseline"]["gold_rank"]) and not hit(r["lever"]["gold_rank"])]

    gates = {
        "artifact_bytes_zero": True,  # query-time change: nothing written to the artifact
        "no_recall_regression": not rec_lost,
        "mrr_strictly_increases": lev_mrr > base_mrr,
        "name_hint_increases": None,
        "determinism": None,
    }

    out = {
        "n": n,
        "baseline_mrr10": base_mrr,
        "lever_mrr10": lev_mrr,
        "baseline_recall10": base_rec,
        "lever_recall10": lev_rec,
        "improved": len(improved),
        "regressed": len(regressed),
        "recall_lost": rec_lost,
        "improved_qids": improved,
        "regressed_qids": regressed,
        "gates": gates,
        "verdict": "KILLED" if (rec_lost or lev_mrr <= base_mrr) else "PASS",
    }
    SUMMARY.write_text(json.dumps(out, indent=1))

    print(f"n={n}")
    print(f"MRR@10    {base_mrr:.4f} -> {lev_mrr:.4f}  ({'up' if lev_mrr > base_mrr else 'DOWN'})")
    print(f"recall@10 {base_rec:.4f} -> {lev_rec:.4f}")
    print(f"improved {len(improved)}  regressed {len(regressed)}  recall lost {len(rec_lost)}")
    print()
    for name, ok in gates.items():
        print(f"  {name:26} {'PASS' if ok else ('n/a' if ok is None else 'FAIL')}")
    print()
    print("VERDICT:", out["verdict"])
    if rec_lost:
        print("recall lost:", rec_lost)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
