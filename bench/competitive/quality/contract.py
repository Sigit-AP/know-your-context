"""Deterministic, no-model quality scoring for equal-level query runs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

NA = "N/A"
BELUM_TERUKUR = "BELUM TERUKUR"
_LABELS = {"relevant", "not_relevant", "ambiguous", "not_applicable"}
_STATUSES = {"MEASURED", NA, BELUM_TERUKUR}


class QueryManifestError(ValueError):
    """Manifest is not a valid frozen quality contract."""


def load_manifest(path: str | Path) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != "competitive-quality-query-manifest.v1":
        raise QueryManifestError("schema must be competitive-quality-query-manifest.v1")
    if data.get("comparison", {}).get("mode") != "equal-level":
        raise QueryManifestError("comparison mode must be equal-level")
    queries = data.get("queries")
    if not isinstance(queries, list) or not queries:
        raise QueryManifestError("queries must be a non-empty list")
    ids: set[str] = set()
    for query in queries:
        if not isinstance(query, dict) or not query.get("id") or query["id"] in ids:
            raise QueryManifestError("query IDs must be unique")
        ids.add(query["id"])
        if query.get("intent") not in {
            "exact_symbol",
            "caller",
            "callee",
            "text",
            "negative",
            "ambiguous",
            "non_ascii",
            "cross_file",
        }:
            raise QueryManifestError(f"unsupported intent for {query.get('id')}")
        expected = query.get("expected")
        if not isinstance(expected, dict) or expected.get("label") not in _LABELS:
            raise QueryManifestError(f"expected label missing for {query.get('id')}")
        if expected["label"] in {"relevant", "ambiguous"} and not isinstance(expected.get("answer_ids"), list):
            raise QueryManifestError(f"answer_ids required for {query.get('id')}")
        if expected["label"] == "not_applicable" and not expected.get("reason"):
            raise QueryManifestError(f"not_applicable reason required for {query.get('id')}")
    if ids != {q["id"] for q in queries}:
        raise QueryManifestError("query IDs must be unique")
    return data


def evaluate_queries(
    manifest: dict[str, Any],
    results: dict[str, list[str]],
    *,
    status: str = "MEASURED",
    query_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    if status not in _STATUSES:
        raise ValueError(f"invalid status: {status}")
    selected = query_ids or {q["id"] for q in manifest["queries"]}
    output: list[dict[str, Any]] = []
    for query in sorted(manifest["queries"], key=lambda item: item["id"]):
        qid = query["id"]
        if qid not in selected:
            continue
        expected = query["expected"]
        label = expected["label"]
        actual = list(dict.fromkeys(results.get(qid, [])))
        if status != "MEASURED" or label == "not_applicable":
            tp = fp = fn = tn = 0
        elif label in {"relevant", "ambiguous"}:
            expected_ids = set(expected["answer_ids"])
            actual_ids = set(actual)
            tp, fp, fn, tn = (
                len(expected_ids & actual_ids),
                len(actual_ids - expected_ids),
                len(expected_ids - actual_ids),
                0,
            )
        else:
            tp, fp, fn, tn = 0, len(actual), 0, int(not actual)
        output.append(
            {
                "query_id": qid,
                "label": label,
                "results": actual,
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "tn": tn,
                "status": status,
            }
        )
    return output


def score_results(evaluated: list[dict[str, Any]]) -> dict[str, Any]:
    statuses = {item["status"] for item in evaluated}
    if len(statuses) == 1 and next(iter(statuses)) in {NA, BELUM_TERUKUR}:
        return {
            "tp": 0,
            "fp": 0,
            "fn": 0,
            "tn": 0,
            "precision": None,
            "recall": None,
            "f1": None,
            "scored_queries": 0,
            "status": next(iter(statuses)),
        }
    tp = sum(item["tp"] for item in evaluated)
    fp = sum(item["fp"] for item in evaluated)
    fn = sum(item["fn"] for item in evaluated)
    tn = sum(item["tn"] for item in evaluated)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "scored_queries": len(evaluated),
        "status": "MEASURED",
    }
