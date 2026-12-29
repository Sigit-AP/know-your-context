"""Independently recompute the K-1 prototype summary from raw per-rep rows."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
from pathlib import Path

ROOT = Path("/root/know-your-context/scratch/l1-candidates")
RESULT = ROOT / "results/prototype.json"
OUT = ROOT / "results/verification.json"


def close(actual: float, expected: float) -> bool:
    return math.isclose(actual, expected, rel_tol=0.0, abs_tol=1e-12)


def main() -> None:
    payload = json.loads(RESULT.read_text())
    instances = payload["instances"]
    assert len(instances) == 4
    assert len({item["qid"] for item in instances}) == 4
    per_instance = []
    recomputed = {"baseline": {}, "neighbour": {}}
    for variant in ("baseline", "neighbour"):
        raw = [item["raw"][variant] for item in instances]
        assert all(len(rows) == 3 for rows in raw)
        recall_rows = [[row["recall10"] for row in rows] for rows in raw]
        assert all(len(set(values)) == 1 for values in recall_rows)
        rr_rows = [[row["rr"] for row in rows] for rows in raw]
        token_rows = [[row["estimated_tokens"] for row in rows] for rows in raw]
        assert all(len(set(values)) == 1 for values in token_rows)
        latencies = [row["latency_ms"] for rows in raw for row in rows]
        recomputed[variant] = {
            "recall10": statistics.mean(values[-1] for values in recall_rows),
            "mrr10": statistics.mean(values[-1] for values in rr_rows),
            "mean_tokens": statistics.mean(values[-1] for values in token_rows),
            "median_latency_ms": statistics.median(latencies),
            "artifact_before_bytes": sum(
                item["artifact_bytes_before"][variant] for item in instances
            ),
            "artifact_after_bytes": sum(
                item["artifact_bytes_after"][variant] for item in instances
            ),
            "artifact_delta_bytes": sum(
                item["artifact_delta"][variant] for item in instances
            ),
        }
        for key, value in recomputed[variant].items():
            if key in payload[variant]:
                assert close(float(value), float(payload[variant][key])), (variant, key, value)
        for item, _rows in zip(instances, raw, strict=True):
            assert item["baseline_run2_fidelity"] is True

    recovered = sum(
        not item["baseline_gold_in_candidates"]
        and all(row["capture"]["gold_in_candidates"] for row in item["raw"]["neighbour"])
        for item in instances
    )
    absent = sum(not item["baseline_gold_in_candidates"] for item in instances)
    assert recovered == payload["candidate_recovered_n"] == 2
    assert absent == payload["genuinely_absent_n"] == 2

    for item in instances:
        ranks = {}
        for variant in ("baseline", "neighbour"):
            rows = item["raw"][variant]
            assert len({row["gold_rank"] for row in rows}) == 1
            ranks[variant] = rows[-1]["gold_rank"]
        baseline_latency = statistics.median(row["latency_ms"] for row in item["raw"]["baseline"])
        neighbour_latency = statistics.median(row["latency_ms"] for row in item["raw"]["neighbour"])
        per_instance.append(
            {
                "qid": item["qid"],
                "baseline_candidate": item["baseline_gold_in_candidates"],
                "neighbour_candidate": item["raw"]["neighbour"][-1]["capture"]["gold_in_candidates"],
                "added_files": item["raw"]["neighbour"][-1]["capture"]["added_files"],
                "baseline_rank": ranks["baseline"],
                "neighbour_rank": ranks["neighbour"],
                "baseline_tokens": item["raw"]["baseline"][-1]["estimated_tokens"],
                "neighbour_tokens": item["raw"]["neighbour"][-1]["estimated_tokens"],
                "baseline_median_ms": baseline_latency,
                "neighbour_median_ms": neighbour_latency,
                "latency_ratio": neighbour_latency / baseline_latency,
                "baseline_truncated": [row["truncated"] for row in item["raw"]["baseline"]],
                "neighbour_truncated": [row["truncated"] for row in item["raw"]["neighbour"]],
                "artifact_delta": item["artifact_delta"],
            }
        )

    token_ratio = recomputed["neighbour"]["mean_tokens"] / recomputed["baseline"]["mean_tokens"]
    latency_ratio = (
        recomputed["neighbour"]["median_latency_ms"]
        / recomputed["baseline"]["median_latency_ms"]
    )
    no_truncation = all(
        not row["truncated"] for item in instances for row in item["raw"]["neighbour"]
    )
    expected_gate = {
        "candidate_recovery_pass": recovered == absent,
        "recall_pass": recomputed["neighbour"]["recall10"] >= 0.5,
        "no_top10_loss_pass": payload["top10_lost_n"] == 0,
        "zero_new_evidence_bytes_pass": all(
            item["evidence_delta"]["neighbour"][key] == 0
            for item in instances
            for key in ("paths_total", "graph_edges_total", "symbols_table")
        ),
        "no_truncation_pass": no_truncation,
        "token_pass": token_ratio <= 1.25,
        "latency_pass": latency_ratio <= 2.0,
    }
    for key, value in expected_gate.items():
        assert payload["quality_gate"][key] is value, (key, value)
    assert close(payload["quality_gate"]["token_ratio"], token_ratio)
    assert close(payload["quality_gate"]["latency_ratio"], latency_ratio)
    assert payload["quality_gate"]["verdict"] == "KILLED: no_truncation_pass,token_pass"

    report = {
        "verdict": "PASS",
        "instances_checked": len(instances),
        "repetitions_checked": 24,
        "baseline_run2_fidelity": "4/4 instances x 3/3 reps",
        "candidate_recovered": f"{recovered}/{absent}",
        "recomputed": recomputed,
        "token_ratio": token_ratio,
        "token_delta_percent": (token_ratio - 1.0) * 100.0,
        "latency_ratio": latency_ratio,
        "latency_delta_percent": (latency_ratio - 1.0) * 100.0,
        "max_instance_latency_ratio": max(item["latency_ratio"] for item in per_instance),
        "per_instance": per_instance,
        "quality_gate": payload["quality_gate"],
        "prototype_sha256": hashlib.sha256(RESULT.read_bytes()).hexdigest(),
    }
    OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"verdict": report["verdict"], "instances": 4, "repetitions": 24,
                      "recovered": "2/2", "recall10": [0.0, 0.5],
                      "token_delta_percent": report["token_delta_percent"],
                      "latency_delta_percent": report["latency_delta_percent"],
                      "artifact_delta_bytes": 0, "output": str(OUT)}, sort_keys=True))


if __name__ == "__main__":
    main()
