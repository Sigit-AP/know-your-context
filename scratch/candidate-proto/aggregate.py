"""Aggregate the cycle-2 probe results into the tables the document quotes."""

from __future__ import annotations

import glob
import json
from pathlib import Path

REPO = Path("/root/know-your-context")
RESULTS = REPO / "scratch" / "candidate-proto" / "results"
CEILING = REPO / "scratch" / "candidate-proto" / "rank-ceiling.jsonl"
ORDER = ["A_baseline", "B_window1024", "C_gateoff", "D_global_nodes", "E_filepass", "F_allfiles", "G_filescore", "H_agg_cap128"]


def load() -> list[dict]:
    out = []
    for path in sorted(glob.glob(str(RESULTS / "*.json"))):
        out.append(json.loads(Path(path).read_text()))
    return out


def main() -> None:
    data = load()
    ceiling = {}
    if CEILING.exists():
        for line in CEILING.read_text().splitlines():
            row = json.loads(line)
            ceiling[row["qid"]] = row
    print(f"instances: {len(data)}\n")

    print("## Funnel")
    for item in data:
        b = item["base"]
        c = ceiling.get(b["qid"], {})
        a = item["variants"].get("A_baseline", {})
        print(
            f"{b['qid']:30s} files={b['files_in_pool']:4d} nodes={b['nodes_total']:5d} "
            f"win2={c.get('window_nodes_depth2')}n/{c.get('window_files')}f "
            f"deep={c.get('window_deep_nodes')}n/{c.get('window_deep_files')}f "
            f"hits={a.get('lexical_hits')}n/{c.get('lexical_hit_files')}f "
            f"goldHit={c.get('gold_hit_nodes')} goldRank={c.get('gold_best_hit_node_rank')} "
            f"win={a.get('window_nodes')} candN={a.get('cand_nodes')} candF={a.get('cand_files')} "
            f"gateBlk={a.get('gate_block')}"
        )

    print("\n## Variants (per instance)")
    for item in data:
        b = item["base"]
        print(f"\n{b['qid']}  gold={b['gold']}")
        print(f"  {'variant':15s} {'candF':>5s} {'pos':>5s} {'R@10':>4s} {'RR':>6s} {'tok':>6s} {'ms':>8s} trunc")
        for name in ORDER:
            v = item["variants"].get(name)
            if not v:
                continue
            if "error" in v:
                print(f"  {name:15s} ERROR {v['error'][:60]}")
                continue
            print(
                f"  {name:15s} {v['cand_files']:5d} {str(v['gold_position']):>5s} {v['recall10']:4.0f} "
                f"{v['rr']:6.3f} {v['estimated_tokens']:6d} {v['latency_ms']:8.1f} {v['truncated']}"
            )

    print("\n## Pooled over instances that answered every variant")
    common = [i for i in data if all(name in i["variants"] and "error" not in i["variants"][name] for name in ORDER)]
    print(f"n = {len(common)} of {len(data)}")
    for name in ORDER:
        vals = [i["variants"][name] for i in common]
        if not vals:
            continue
        r10 = sum(v["recall10"] for v in vals) / len(vals)
        mrr = sum(v["rr"] for v in vals) / len(vals)
        tok = sum(v["estimated_tokens"] for v in vals) / len(vals)
        ms = sorted(v["latency_ms"] for v in vals)
        print(
            f"  {name:15s} R@10={r10:5.3f} MRR@10={mrr:5.3f} tok={tok:7.0f} "
            f"median_ms={ms[len(ms) // 2]:8.1f} files={sum(v['cand_files'] for v in vals)}"
        )


if __name__ == "__main__":
    main()