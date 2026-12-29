"""Fidelity gate: variant A must reproduce run 1's recorded ranked list.

Run 1 stored the adapter's `ranked[:k]` (k = 10). Variant A is the shipped
`_ordered_candidates`, instrumented only, so its first ten collapsed files must
equal that list byte for byte. If any instance fails, the harness is not the
instrument and every other number in this cycle is void.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path("/root/know-your-context")
RAW = REPO / "bench" / "institutional" / "results" / "swebench-run1" / "raw" / "kyc.jsonl"
RESULTS = REPO / "scratch" / "candidate-proto" / "results"


def main() -> int:
    recorded = {json.loads(line)["qid"]: json.loads(line)["ranked"] for line in RAW.read_text().splitlines()}
    ok = bad = missing = 0
    for path in sorted(RESULTS.glob("*.json")):
        data = json.loads(path.read_text())
        qid = data["base"]["qid"]
        variant = data["variants"].get("A_baseline") or {}
        if "ranked_files" not in variant:
            print(f"SKIP {qid}: no baseline ranking")
            missing += 1
            continue
        mine = variant["ranked_files"][:10]
        theirs = recorded.get(qid, [])
        if mine == theirs:
            ok += 1
            print(f"OK   {qid}: 10/10 identical")
        else:
            bad += 1
            print(f"FAIL {qid}\n  run1={theirs}\n  mine={mine}")
    print(f"\nfidelity: {ok} identical, {bad} divergent, {missing} missing")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())