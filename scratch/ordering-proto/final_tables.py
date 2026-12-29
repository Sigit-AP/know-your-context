"""Final tables on the published paired denominator (484 queries)."""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from bench.institutional import stats  # noqa: E402
from bench.institutional.metrics import mrr_at_k, ndcg_at_k, recall_at_k  # noqa: E402

OUT = REPO_ROOT / "scratch" / "ordering-proto" / "full"
RAWDIR = REPO_ROOT / "bench" / "institutional" / "results" / "repobench-run1"
SEED = 20261129

METRICS = {
    "mrr@10": lambda r, g: mrr_at_k(r, g, 10),
    "ndcg@10": lambda r, g: ndcg_at_k(r, g, 10),
    "recall@10": lambda r, g: recall_at_k(r, g, 10),
}


def main() -> None:
    summary = json.loads((RAWDIR / "summary.json").read_text())
    paired = sorted(summary["per_query"]["kyc"])
    gold = {
        row["qid"]: tuple(row["gold_ids"])
        for row in map(json.loads, open(REPO_ROOT / ".cache/institutional/normalized/repobench-v1.1-python/test.jsonl"))
    }
    before = {r["qid"]: r["ranked"] for r in json.loads((OUT / "measure-before.json").read_text())}
    after = {r["qid"]: r["ranked"] for r in json.loads((OUT / "measure-after.json").read_text())}
    terms = {r["qid"]: r["ranked"] for r in json.loads((OUT / "measure-terms.json").read_text())}
    common = [q for q in paired if q in before and q in after and q in terms]

    print(f"### paired denominator: {len(common)}\n")
    print("| metric | published | before (rebuilt) | after (fallback fix) | delta | 95% CI | Cliff | p |")
    print("|---|---|---|---|---|---|---|---|")
    for name, fn in METRICS.items():
        pub = [fn(json.loads(line)["ranked"], gold[q]) for q, line in _raw_pairs(RAWDIR, "kyc", common)]
        b = [fn(before[q], gold[q]) for q in common]
        a = [fn(after[q], gold[q]) for q in common]
        delta = [y - x for x, y in zip(b, a)]
        ci = stats.bootstrap_ci(delta, n=10_000, alpha=0.05, seed=SEED)
        test = stats.paired_wilcoxon(a, b)
        print(
            f"| {name} | {statistics.mean(pub):.4f} | {statistics.mean(b):.4f} | {statistics.mean(a):.4f} | "
            f"{statistics.mean(delta):+.4f} | [{ci.low:+.4f}, {ci.high:+.4f}] | "
            f"{stats.effect_size_cliffs_delta(a, b):+.4f} | {test.p_value:.3g} |"
        )

    print("\n### head-to-head vs opponents (after-scores), Holm within opponent\n")
    print("| opponent | metric | after | opponent | delta | Cliff | p | p (Holm) | reject |")
    print("|---|---|---|---|---|---|---|---|---|")
    for opp in ("codegraph", "graphify"):
        rows = {
            r["qid"]: r["ranked"]
            for r in map(json.loads, open(RAWDIR / "raw" / f"{opp}.jsonl"))
            if r["status"] == "OK"
        }
        common2 = [q for q in common if q in rows]
        family = []
        for name, fn in METRICS.items():
            ours = [fn(after[q], gold[q]) for q in common2]
            theirs = [fn(rows[q], gold[q]) for q in common2]
            test = stats.paired_wilcoxon(ours, theirs)
            family.append(
                {
                    "metric": name,
                    "ours": statistics.mean(ours),
                    "theirs": statistics.mean(theirs),
                    "cliff": stats.effect_size_cliffs_delta(ours, theirs),
                    "p": test.p_value,
                }
            )
        holm = stats.holm_bonferroni([entry["p"] for entry in family], alpha=0.05)
        for entry, adjusted, rejected in zip(family, holm.adjusted, holm.rejected, strict=True):
            print(
                f"| `{opp}` | {entry['metric']} | {entry['ours']:.4f} | {entry['theirs']:.4f} | "
                f"{entry['ours'] - entry['theirs']:+.4f} | {entry['cliff']:+.4f} | {entry['p']:.4g} | "
                f"{adjusted:.4g} | {'yes' if rejected else 'no'} |"
            )
        print(f"| | *n* | {len(common2)} | | | | | | |")
        print(f"| | *power* | {stats.power_note(len(common2), alpha=0.05)} | | | | | | |")

    print("\n### line-term prototype (NOT shipped) — same denominator\n")
    print("| metric | before | line-terms | delta | Cliff | p |")
    print("|---|---|---|---|---|---|")
    for name, fn in METRICS.items():
        b = [fn(before[q], gold[q]) for q in common]
        t = [fn(terms[q], gold[q]) for q in common]
        test = stats.paired_wilcoxon(t, b)
        print(
            f"| {name} | {statistics.mean(b):.4f} | {statistics.mean(t):.4f} | "
            f"{statistics.mean(t) - statistics.mean(b):+.4f} | "
            f"{stats.effect_size_cliffs_delta(t, b):+.4f} | {test.p_value:.3g} |"
        )

    print("\n### mean normalised gold position (rank/(n+1), 1-based)\n")
    for label, data in (("published kyc", None), ("before", before), ("after", after), ("line-terms", terms)):
        if data is None:
            data = {r["qid"]: r["ranked"] for r in map(json.loads, open(RAWDIR / "raw/kyc.jsonl")) if r["status"] == "OK"}
        positions = []
        for q, ranked in data.items():
            if q not in paired or not ranked:
                continue
            hits = [i for i, d in enumerate(ranked) if d in set(gold[q])]
            if hits:
                positions.append((min(hits) + 1) / (len(ranked) + 1))
        print(f"- {label}: {statistics.mean(positions):.4f} (n={len(positions)})")


def _raw_pairs(rawd: Path, product: str, qids: list[str]) -> list[tuple[str, str]]:
    wanted = set(qids)
    return [
        (r["qid"], line)
        for line in (rawd / "raw" / f"{product}.jsonl").open()
        for r in (json.loads(line),)
        if r["qid"] in wanted and r["status"] == "OK"
    ]


if __name__ == "__main__":
    main()