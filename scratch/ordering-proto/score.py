"""Score before/after on the same pools: CIs, paired Wilcoxon, Cliff's delta, Holm.

Reads measure-before.json / measure-after.json (same qids) plus the published
opponent raw records, and prints the tables quoted in
docs/institutional/ordering-fix.md.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from bench.institutional import stats  # noqa: E402
from bench.institutional.metrics import mrr_at_k, ndcg_at_k, recall_at_k  # noqa: E402

OUT = REPO_ROOT / "scratch" / "ordering-proto" / "full"
DATASET = REPO_ROOT / ".cache" / "institutional" / "normalized" / "repobench-v1.1-python"
RAWDIR = REPO_ROOT / "bench" / "institutional" / "results" / "repobench-run1" / "raw"
SEED = 20261129
ALPHA = 0.05

METRICS = {
    "mrr@10": lambda ranked, gold: mrr_at_k(ranked, gold, 10),
    "ndcg@10": lambda ranked, gold: ndcg_at_k(ranked, gold, 10),
    "recall@10": lambda ranked, gold: recall_at_k(ranked, gold, 10),
    "recall@1": lambda ranked, gold: recall_at_k(ranked, gold, 1),
}


def load_gold() -> dict[str, tuple[str, ...]]:
    return {
        row["qid"]: tuple(row["gold_ids"])
        for row in (json.loads(line) for line in (DATASET / "test.jsonl").open())
    }


def load(path: Path) -> dict[str, list[str]]:
    return {row["qid"]: row["ranked"] for row in json.loads(path.read_text())}


def ci(values: list[float]) -> tuple[float, float, float]:
    interval = stats.bootstrap_ci(values, n=10_000, alpha=ALPHA, seed=SEED)
    return interval.point, interval.low, interval.high


def main() -> None:
    gold = load_gold()
    before = load(OUT / "measure-before.json")
    after = load(OUT / "measure-after.json")
    shared = sorted(set(before) & set(after))
    print(f"paired pools: {len(shared)} (before {len(before)}, after {len(after)})")

    for name, fn in METRICS.items():
        b = [fn(before[q], gold[q]) for q in shared]
        a = [fn(after[q], gold[q]) for q in shared]
        pb, lb, hb = ci(b)
        pa, la, ha = ci(a)
        deltas = [y - x for x, y in zip(a, b)]
        pd, ld, hd = ci(deltas)
        test = stats.paired_wilcoxon(a, b)
        d = stats.effect_size_cliffs_delta(a, b)
        print(
            f"{name:10s} before {pb:.4f} [{lb:.4f},{hb:.4f}]  after {pa:.4f} [{la:.4f},{ha:.4f}]  "
            f"delta {pd:+.4f} [{ld:+.4f},{hd:+.4f}]  cliff {d:+.4f}  p {test.p_value:.4g}  n {test.n}"
        )

    # head-to-head against the published opponents, on the published paired set
    print("\n--- vs opponents (after-scores, published opponent raw rows) ---")
    opponents = {
        name: {row["qid"]: row["ranked"] for row in (json.loads(line) for line in (RAWDIR / f"{name}.jsonl").open()) if row["status"] == "OK"}
        for name in ("codegraph", "graphify")
    }
    baseline = {
        row["qid"]: row["ranked"]
        for row in (json.loads(line) for line in (RAWDIR / "kyc.jsonl").open())
        if row["status"] == "OK"
    }
    for opponent, rows in opponents.items():
        common = sorted(set(after) & set(rows) & set(baseline))
        print(f"\n[{opponent}] paired on {len(common)}")
        family = []
        for name, fn in METRICS.items():
            ours = [fn(after[q], gold[q]) for q in common]
            theirs = [fn(rows[q], gold[q]) for q in common]
            base = [fn(baseline[q], gold[q]) for q in common]
            test = stats.paired_wilcoxon(ours, theirs)
            family.append(
                {
                    "metric": name,
                    "ours": sum(ours) / len(ours),
                    "theirs": sum(theirs) / len(theirs),
                    "base": sum(base) / len(base),
                    "cliff": stats.effect_size_cliffs_delta(ours, theirs),
                    "p": test.p_value,
                    "n": test.n,
                }
            )
        holm = stats.holm_bonferroni([entry["p"] for entry in family], alpha=ALPHA)
        for entry, adjusted, rejected in zip(family, holm.adjusted, holm.rejected, strict=True):
            print(
                f"  {entry['metric']:10s} ours {entry['ours']:.4f} base {entry['base']:.4f} "
                f"opp {entry['theirs']:.4f}  cliff {entry['cliff']:+.4f}  p {entry['p']:.4g}  "
                f"p_holm {adjusted:.4g}  reject {rejected}  n {entry['n']}"
            )
        print(f"  power: {stats.power_note(len(common), alpha=ALPHA)}")


if __name__ == "__main__":
    main()