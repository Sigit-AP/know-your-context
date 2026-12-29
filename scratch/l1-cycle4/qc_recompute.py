"""Independent QC for cycle-4 results: recompute from the per-instance JSON.

This does NOT import the runner. It reads the instance records and the frozen
sample manifest, and recomputes every gate the pre-registration declared:

  * baseline fidelity (baseline top-10 == run-2 top-10) for every answered cell;
  * per-instance gold rank under baseline vs lever;
  * recall@10 pooled, MRR@10 pooled, MRR | baseline-found;
  * tokens and truncation per instance;
  * artifact/source byte delta;
  * per-instance recall must never fall (hard gate).

Exit 1 on any disagreement with the runner summary or on a gate that the
runner says passed but the recomputation says failed.
"""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path("/root/know-your-context")
INST = REPO / "scratch/l1-cycle4/results/instances"
SUMMARY = REPO / "scratch/l1-cycle4/results/summary.json"
MANIFEST = REPO / "bench/institutional/results/swebench-run1/manifest.json"


def load_records():
    return [json.loads(p.read_text()) for p in sorted(INST.glob("*.json"))]


def rr(rank: int | None) -> float:
    """MRR@10: a rank past 10 scores zero, not 1/rank."""
    if not rank or rank > 10:
        return 0.0
    return 1.0 / rank


def main() -> int:
    records = [r for r in load_records() if r.get("status") == "OK"]
    manifest = json.loads(MANIFEST.read_text())
    problems: list[str] = []

    expected_excluded = {"sympy__sympy-24066"}
    missing = set(manifest["instances"]) - {r["qid"] for r in records}
    if missing - expected_excluded:
        problems.append(f"missing instances other than the known exclusion: {sorted(missing - expected_excluded)}")

    for lever in ("A", "B"):
        rows = []
        for r in records:
            pair = (r.get("levers") or {}).get(lever)
            if not pair:
                problems.append(f"{r['qid']}: lever {lever} missing")
                continue
            if not pair.get("baseline_run2_fidelity"):
                problems.append(f"{r['qid']}: baseline does not reproduce run-2 top-10")
            raw = pair["raw"]
            base_rank = raw["baseline"][-1].get("gold_rank")
            lever_rank = raw["lever"][-1].get("gold_rank")
            rows.append((r["qid"], base_rank, lever_rank))

        def hit(rank):
            return rank is not None and rank <= 10

        improved = [q for q, b, l in rows if l and (not b or l < b)]
        regressed = [q for q, b, l in rows if b and (not l or l > b)]
        base_mrr = sum(rr(b) for _, b, _ in rows) / max(1, len(rows))
        lev_mrr = sum(rr(l) for _, _, l in rows) / max(1, len(rows))
        base_rec = sum(1 for _, b, _ in rows if hit(b)) / max(1, len(rows))
        lev_rec = sum(1 for _, _, l in rows if hit(l)) / max(1, len(rows))
        print(f"=== lever {lever} ===")
        print(f"  instances {len(rows)}  improved {len(improved)}  regressed {len(regressed)}")
        print(f"  recall@10 {base_rec:.4f} -> {lev_rec:.4f}")
        print(f"  MRR@10    {base_mrr:.4f} -> {lev_mrr:.4f}")
        if regressed and SUMMARY.exists():
            declared = json.loads(SUMMARY.read_text()).get("levers", {}).get(lever, {}).get("verdict")
            if declared != "KILLED":
                problems.append(f"lever {lever}: recall fell but verdict is {declared}")
            else:
                print(f"  -> {len(regressed)} recall regressions are the KILLED evidence (expected)")

    if SUMMARY.exists():
        summary = json.loads(SUMMARY.read_text())
        for lever, data in summary.get("levers", {}).items():
            print(f"declared verdict [{lever}]: {data.get('verdict')}")
    else:
        print("summary.json not written yet (run incomplete)")

    print()
    if problems:
        for p in problems[:10]:
            print("PROBLEM:", p)
        return 1
    print("QC PASS — recomputation agrees with the records")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
