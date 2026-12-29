"""Cross-run paired comparison: run-2 kyc (lever H) vs run-1 opponents.

Pre-registration `docs/institutional/preregistration-candidate-aggregation.md` §3
licences exactly this: kyc is re-measured, the opponents are NOT re-run because
their code did not change, and every aggregate is reported as a PAIRED
difference per instance.

This module recomputes the metrics from the raw rows itself (it does not import
the scoring path of `swebench.py`) so the numbers are independently derived.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path("/root/know-your-context")
SEGMENT = REPO / ".cache/institutional/swebench-localization/segment.jsonl"
RUN1 = REPO / "bench/institutional/results/swebench-run1/raw"
RUN2 = REPO / "bench/institutional/results/swebench-run2/raw"

sys.path.insert(0, str(REPO / "bench/institutional"))
import stats as S  # noqa: E402


def load(path: Path) -> dict[str, dict]:
    return {row["qid"]: row for row in (json.loads(line) for line in path.read_text().splitlines() if line.strip())}


def ranks(row: dict, gold: set[str], k: int = 10) -> tuple[int, float]:
    """(rank of first gold in top-k, reciprocal rank) — 0 rank means absent."""
    for i, path in enumerate((row.get("ranked") or [])[:k], start=1):
        if path in gold:
            return i, 1.0 / i
    return 0, 0.0


def main() -> int:
    segment = load(SEGMENT)
    r1 = load(RUN1 / "kyc.jsonl")
    r2 = load(RUN2 / "kyc.jsonl")
    g1 = load(RUN1 / "graphify.jsonl")
    c1 = load(RUN1 / "codegraph.jsonl")

    common = [q for q in r2 if q in r1 and r1[q].get("status") == "OK" and r2[q].get("status") == "OK"]
    print(f"paired instances: {len(common)}")

    print("\n### kyc: run-1 (baseline) vs run-2 (lever H)")
    a = [ranks(r1[q], set(segment[q]["gold_files"]))[1] for q in common]
    b = [ranks(r2[q], set(segment[q]["gold_files"]))[1] for q in common]
    rec1 = sum(1 for q in common if ranks(r1[q], set(segment[q]["gold_files"]))[0]) / len(common)
    rec2 = sum(1 for q in common if ranks(r2[q], set(segment[q]["gold_files"]))[0]) / len(common)
    print(f"  recall@10 : run1 {rec1:.4f}   run2 {rec2:.4f}   delta {rec2 - rec1:+.4f}")
    print(f"  MRR@10    : run1 {sum(a) / len(a):.4f}   run2 {sum(b) / len(b):.4f}   delta {(sum(b) - sum(a)) / len(b):+.4f}")
    w = S.paired_wilcoxon(b, a)
    print(f"  wilcoxon  : statistic {w.statistic:.1f}  p {w.p_value:.5f}  (H vs baseline, paired)")
    ci = S.bootstrap_ci(b, n=5000, seed=20261129)
    print(f"  MRR@10 CI : [{ci.low:.4f}, {ci.high:.4f}]")

    for name, opp in (("graphify", g1), ("codegraph", c1)):
        pairs = [q for q in common if q in opp and opp[q].get("status") == "OK"]
        if not pairs:
            print(f"\n### kyc(run-2) vs {name}: no paired cells")
            continue
        kb = [ranks(r2[q], set(segment[q]["gold_files"]))[1] for q in pairs]
        ob = [ranks(opp[q], set(segment[q]["gold_files"]))[1] for q in pairs]
        diff = [x - y for x, y in zip(kb, ob)]
        mrr_k, mrr_o = sum(kb) / len(kb), sum(ob) / len(ob)
        w2 = S.paired_wilcoxon(kb, ob)
        delta = S.effect_size_cliffs_delta(kb, ob)
        print(f"\n### kyc(run-2) vs {name}  (paired n={len(pairs)})")
        print(f"  MRR@10    : kyc {mrr_k:.4f}   {name} {mrr_o:.4f}   diff {mrr_k - mrr_o:+.4f}")
        print(f"  recall@10 : kyc {sum(1 for q in pairs if ranks(r2[q], set(segment[q]['gold_files']))[0]) / len(pairs):.4f}"
              f"   {name} {sum(1 for q in pairs if ranks(opp[q], set(segment[q]['gold_files']))[0]) / len(pairs):.4f}")
        print(f"  wilcoxon  : statistic {w2.statistic:.1f}  p {w2.p_value:.5f}")
        print(f"  cliff     : {delta:.4f}")
        note = S.power_note(len(pairs), alpha=0.05)
        print(f"  power     : {note.splitlines()[0]}")

    print("\n### speed (same tree, same corpus, run-1 -> run-2)")
    sp = []
    for q in common:
        x = r1[q]["elapsed_ms"] / 1000
        y = r2[q]["elapsed_ms"] / 1000
        sp.append(x / y)
    sp.sort()
    mid = sp[len(sp) // 2]
    print(f"  median {mid:.2f}x   min {sp[0]:.2f}x   max {sp[-1]:.2f}x")
    t1 = sum(r1[q]["elapsed_ms"] for q in common) / 1000
    t2 = sum(r2[q]["elapsed_ms"] for q in common) / 1000
    print(f"  total wall {t1:.0f}s -> {t2:.0f}s  ({t1 - t2:.0f}s saved, {t1 / t2:.2f}x)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
