"""Would a body channel close the tie? Paired tests of each variant against
codegraph, using codegraph's own raw records from the published run.

Validation row: ``current`` vs codegraph must reproduce the published
Cliff's d = -0.0123, p = 0.5629. If it does, the pipeline is the run's.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from bench.institutional import stats  # noqa: E402
from bench.institutional.metrics import mrr_at_k, ndcg_at_k, recall_at_k  # noqa: E402

RUN = REPO_ROOT / "bench" / "institutional" / "results" / "repobench-run1"
HERE = Path(__file__).resolve().parent / "results"


def main() -> None:
    results = json.loads((HERE / "results.json").read_text())
    excluded = set(results["sample"]["excluded"])
    per_query = {row["qid"]: row for row in results["per_query"]}
    gold = {qid: tuple(row["gold"]) for qid, row in per_query.items()}

    opponent = {"codegraph": {}, "graphify": {}}
    for name in opponent:
        for line in (RUN / "raw" / f"{name}.jsonl").open():
            record = json.loads(line)
            if record["status"] == "OK":
                opponent[name][record["qid"]] = record["ranked"][:10]

    qids = sorted(q for q in per_query if q not in excluded)
    variants = ["current", "docstring", "body", "sim_base", "sim_docstring", "sim_body", "sim_body_w5"]
    out: dict[str, dict] = {}
    for name in opponent:
        rows = {}
        for variant in variants:
            values = {
                "mrr@10": [],
                "ndcg@10": [],
                "recall@10": [],
            }
            for qid in qids:
                ranked = per_query[qid][variant]
                values["mrr@10"].append(mrr_at_k(ranked, gold[qid], 10))
                values["ndcg@10"].append(ndcg_at_k(ranked, gold[qid], 10))
                values["recall@10"].append(recall_at_k(ranked, gold[qid], 10))
            opp = {
                "mrr@10": [mrr_at_k(opponent[name].get(q, []), gold[q], 10) for q in qids],
                "ndcg@10": [ndcg_at_k(opponent[name].get(q, []), gold[q], 10) for q in qids],
                "recall@10": [recall_at_k(opponent[name].get(q, []), gold[q], 10) for q in qids],
            }
            rows[variant] = {
                metric: {
                    "mean": round(sum(values[metric]) / len(qids), 4),
                    "opponent_mean": round(sum(opp[metric]) / len(qids), 4),
                    "cliffs_d": round(stats.effect_size_cliffs_delta(values[metric], opp[metric]), 4),
                    "p": float(f"{stats.paired_wilcoxon(values[metric], opp[metric]).p_value:.3g}"),
                }
                for metric in values
            }
        # Holm across the three metrics, per variant, as the run does per opponent.
        for variant, metrics in rows.items():
            order = sorted(metrics, key=lambda m: metrics[m]["p"])
            adjusted = stats.holm_bonferroni([metrics[m]["p"] for m in order]).adjusted
            for metric, value in zip(order, adjusted, strict=True):
                metrics[metric]["p_holm"] = float(f"{value:.3g}")
        out[name] = rows
        print(f"\n== vs {name} (n={len(qids)}) ==")
        print(f"{'variant':<16}{'mrr@10':>8}{'opp':>7}{'d':>9}{'p_holm':>9}{'ndcg':>8}{'d':>9}{'p_holm':>9}")
        for variant, metrics in rows.items():
            m, n = metrics["mrr@10"], metrics["ndcg@10"]
            print(f"{variant:<16}{m['mean']:>8.4f}{m['opponent_mean']:>7.4f}{m['cliffs_d']:>+9.4f}"
                  f"{m['p_holm']:>9.3g}{n['mean']:>8.4f}{n['cliffs_d']:>+9.4f}{n['p_holm']:>9.3g}")
    (HERE / "opponent-tests.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()