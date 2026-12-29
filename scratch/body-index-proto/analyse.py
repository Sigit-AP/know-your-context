"""Derived numbers for docs/institutional/body-index-tradeoff.md.

Reads results/results.json (retrieval) and results/artifacts.json (bytes) and
prints: per-query win/loss counts, the exact artifact-cell thresholds, and the
L2 text-volume projection. Nothing here re-runs retrieval.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from bench.institutional import stats  # noqa: E402
from bench.institutional.metrics import mrr_at_k, ndcg_at_k, recall_at_k  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
L2_CORPUS = Path(
    "/root/know-your-context/.cache/competitive-acquisition/benchmarks/L2/admitted/L2"
)
TEXT_EXT = {
    ".py", ".pyi", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".rs", ".go",
    ".c", ".h", ".cc", ".cpp", ".hpp", ".java", ".kt", ".dart", ".scala", ".rb",
    ".php", ".cs", ".swift", ".md", ".rst", ".txt", ".toml", ".yaml", ".yml",
    ".json", ".cfg", ".ini", ".sh", ".sql",
}

BASELINE = 729_088
GRAPHIFY = 773_363
CODEGRAPH = 905_445
MIB = 1048576


def cell(kyc_bytes: int, opponent: int) -> tuple[str, float]:
    a, b = kyc_bytes / MIB, opponent / MIB
    larger, smaller = max(a, b), min(a, b)
    tol_mib = min(max(0.02 * larger, 0.0), 0.02, 0.5 * smaller)
    verdict = "SETARA" if abs(a - b) <= tol_mib else ("MENANG" if a < b else "KALAH")
    return verdict, tol_mib * MIB


def thresholds(opponent: int) -> dict:
    """KYC byte values at which the graphify cell stops being MENANG / becomes KALAH."""
    setara_from = None
    kalah_from = None
    for value in range(BASELINE - 40_000, opponent * 2, 1):
        verdict, _ = cell(value, opponent)
        if verdict == "SETARA" and setara_from is None:
            setara_from = value
        if verdict == "KALAH":
            kalah_from = value
            break
    return {"setara_from": setara_from, "kalah_from": kalah_from,
            "headroom_menang": (setara_from or 0) - BASELINE,
            "headroom_kalah": (kalah_from or 0) - BASELINE}


def main() -> None:
    results = json.loads((OUT / "results.json").read_text())
    artifacts = json.loads((OUT / "artifacts.json").read_text())
    per_query = results["per_query"]

    def mrr(ranked: list[str], gold: list[str]) -> float:
        for index, doc in enumerate(ranked[:10], 1):
            if doc in gold:
                return 1.0 / index
        return 0.0

    wins = {"docstring": [0, 0, 0], "body": [0, 0, 0],
            "sim_docstring": [0, 0, 0], "sim_body": [0, 0, 0]}
    for row in per_query:
        current = mrr(row["current"], row["gold"])
        base = mrr(row["sim_base"], row["gold"])
        for name, reference in (("docstring", current), ("body", current),
                                ("sim_docstring", base), ("sim_body", base)):
            value = mrr(row[name], row["gold"])
            bucket = 0 if value > reference else (1 if value == reference else 2)
            wins[name][bucket] += 1

    l2_text = 0
    l2_files = 0
    for root, _, files in os.walk(L2_CORPUS):
        for name in files:
            if Path(name).suffix.lower() in TEXT_EXT:
                l2_files += 1
                l2_text += (Path(root) / name).stat().st_size

    ratios = {}
    for variant in artifacts["l1"]["variants"]:
        ratios[variant["variant"]] = variant["index_per_text_byte"]
    rb = {v["variant"]: v["index_per_text_byte"] for v in artifacts["repobench"]["variants"]}

    excluded = set(results["sample"]["excluded"])
    qids = sorted(row["qid"] for row in per_query if row["qid"] not in excluded)
    cis = {}
    for name in ("current", "docstring", "body", "sim_base", "sim_docstring", "sim_body", "sim_body_w5"):
        series = {
            "mrr@10": [mrr_at_k(row[name], row["gold"], 10) for row in per_query if row["qid"] in qids],
            "ndcg@10": [ndcg_at_k(row[name], row["gold"], 10) for row in per_query if row["qid"] in qids],
            "recall@10": [recall_at_k(row[name], row["gold"], 10) for row in per_query if row["qid"] in qids],
        }
        cis[name] = {
            metric: [round(stats.bootstrap_ci(values, n=10_000, seed=20261129).low, 4),
                     round(stats.bootstrap_ci(values, n=10_000, seed=20261129).high, 4)]
            for metric, values in series.items()
        }

    out = {
        "ci95": cis,
        "win_loss_vs_current": {
            name: {"better": v[0], "equal": v[1], "worse": v[2]} for name, v in wins.items()
        },
        "thresholds_vs_graphify": thresholds(GRAPHIFY),
        "l1_cells": {
            name: {"vs_graphify": cell(value["store_bytes"], GRAPHIFY)[0],
                   "tol_graphify": round(cell(value["store_bytes"], GRAPHIFY)[1]),
                   "vs_codegraph": cell(value["store_bytes"], CODEGRAPH)[0]}
            for name, value in {v["variant"]: v for v in artifacts["l1"]["variants"]}.items()
        } | {"current": {"vs_graphify": cell(BASELINE, GRAPHIFY)[0],
                         "tol_graphify": round(cell(BASELINE, GRAPHIFY)[1]),
                         "vs_codegraph": cell(BASELINE, CODEGRAPH)[0]}},
        "l2_projection": {
            "text_files": l2_files,
            "text_bytes": l2_text,
            "baseline_bytes": round(9.26 * MIB),
            "delta_at_symbol_body_ratio": round(ratios["l1_symbol_body"] * l2_text),
            "delta_at_code_body_ratio": round(rb["repobench_body"] * l2_text),
            "delta_at_file_body_ratio": round(ratios["l1_file_body"] * l2_text),
        },
        "ratios": {"l1": ratios, "repobench": rb},
    }
    (OUT / "analysis.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()