"""Paired comparison on the 24 lever-G cells: KYC baseline, KYC+G, graphify, codegraph.

Reported per opponent separately (never combined), per the standing rule.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from bench.institutional import swebench  # noqa: E402
from bench.institutional.stats import effect_size_cliffs_delta, paired_wilcoxon  # noqa: E402

CELLS = REPO / "scratch/heldout-h/results/cells"
OPP = REPO / "scratch/heldout-h/results/opponents"


def rr(rank):
    return 0.0 if not rank or rank > 10 else 1.0 / rank


def main() -> int:
    gold = {r["qid"]: r["gold_files"][0] for r in swebench.load_rows()}
    cells = {}
    for path in CELLS.glob("*.json"):
        data = json.loads(path.read_text())
        if data.get("status") == "OK":
            cells[data["qid"]] = data

    opp = {}
    for path in OPP.glob("*.json"):
        data = json.loads(path.read_text())
        for rec in data["records"]:
            opp.setdefault(data["qid"], {})[rec["product"]] = rec["ranked"]

    qids = sorted(q for q in cells if q in opp)
    out = {"n": len(qids)}
    print(f"n = {len(qids)} paired cells\n")

    kyc_base = [rr(cells[q]["baseline"]["gold_rank"]) for q in qids]
    kyc_g = [rr(cells[q]["lever"]["gold_rank"]) for q in qids]

    for product in ("graphify", "codegraph"):
        ranks = []
        for q in qids:
            ranked = opp[q].get(product) or []
            ranks.append(ranked.index(gold[q]) + 1 if gold[q] in ranked else None)
        rr_opp = [rr(r) for r in ranks]

        d_base = effect_size_cliffs_delta(kyc_base, rr_opp)
        d_g = effect_size_cliffs_delta(kyc_g, rr_opp)
        p_base = paired_wilcoxon(kyc_base, rr_opp).p_value
        p_g = paired_wilcoxon(kyc_g, rr_opp).p_value

        print(f"=== kyc vs {product} ===")
        print(f"  MRR@10   kyc_base {statistics.mean(kyc_base):.4f}  kyc+G {statistics.mean(kyc_g):.4f}  {product} {statistics.mean(rr_opp):.4f}")
        print(f"  recall@10 kyc_base {sum(1 for x in kyc_base if x)/len(qids):.4f}  kyc+G {sum(1 for x in kyc_g if x)/len(qids):.4f}  {product} {sum(1 for x in rr_opp if x)/len(qids):.4f}")
        print(f"  cliff(base,{product}) {d_base:+.4f}  p {p_base:.4g}")
        print(f"  cliff(+G ,{product}) {d_g:+.4f}  p {p_g:.4g}")
        print()
        out[product] = {
            "kyc_base_mrr": statistics.mean(kyc_base), "kyc_g_mrr": statistics.mean(kyc_g),
            "opp_mrr": statistics.mean(rr_opp),
            "cliff_base": d_base, "p_base": p_base,
            "cliff_g": d_g, "p_g": p_g,
            "recall_base": sum(1 for x in kyc_base if x) / len(qids),
            "recall_g": sum(1 for x in kyc_g if x) / len(qids),
            "recall_opp": sum(1 for x in rr_opp if x) / len(qids),
        }

    (REPO / "scratch/heldout-h/results/comparison.json").write_text(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
