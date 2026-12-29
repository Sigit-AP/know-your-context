"""Frozen equal-level quality contract tests.

Fixtures are deliberately tiny query inputs, not product/competitor data.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bench.competitive.quality.contract import (
    BELUM_TERUKUR,
    NA,
    QueryManifestError,
    evaluate_queries,
    load_manifest,
    score_results,
)

FIXTURE = Path(__file__).parent.parent.parent / "bench" / "competitive" / "quality" / "fixtures" / "tiny_manifest.json"


def test_manifest_is_frozen_and_covers_required_query_shapes():
    manifest = load_manifest(FIXTURE)
    assert manifest["schema"] == "competitive-quality-query-manifest.v1"
    assert manifest["level"] == "L1"
    assert {q["intent"] for q in manifest["queries"]} == {
        "exact_symbol",
        "negative",
        "ambiguous",
        "non_ascii",
        "cross_file",
    }
    assert [q["id"] for q in manifest["queries"]] == sorted(q["id"] for q in manifest["queries"])
    assert all(
        q["expected"]["label"] in {"relevant", "not_relevant", "ambiguous", "not_applicable"}
        for q in manifest["queries"]
    )


def test_manifest_rejects_missing_or_ambiguous_contract_fields(tmp_path):
    data = json.loads(FIXTURE.read_text())
    del data["queries"][0]["expected"]["answer_ids"]
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data))
    with pytest.raises(QueryManifestError, match="answer_ids"):
        load_manifest(path)


def test_precision_recall_f1_are_micro_and_deterministic():
    manifest = load_manifest(FIXTURE)
    results = {
        "q-ambiguous": ["sym:a"],
        "q-cross-file": ["file:b.py::target"],
        "q-exact": ["file:a.py::target", "file:wrong.py::target"],
        "q-negative": [],
        "q-nonascii": ["file:unicode.py::café"],
    }
    evaluated = evaluate_queries(manifest, results)
    score = score_results(evaluated)
    assert score == {
        "tp": 4,
        "fp": 1,
        "fn": 1,
        "tn": 1,
        "precision": pytest.approx(4 / 5),
        "recall": pytest.approx(4 / 5),
        "f1": pytest.approx(4 / 5),
        "scored_queries": 5,
        "status": "MEASURED",
    }
    assert score_results(list(reversed(evaluated))) == score


def test_negative_control_is_false_positive_when_any_result_is_returned():
    manifest = load_manifest(FIXTURE)
    evaluated = evaluate_queries(manifest, {q["id"]: ["unexpected"] for q in manifest["queries"]})
    negative = next(item for item in evaluated if item["query_id"] == "q-negative")
    assert negative["tp"] == 0 and negative["fp"] == 1 and negative["fn"] == 0


def test_ambiguous_and_non_ascii_are_scored_by_explicit_ids():
    manifest = load_manifest(FIXTURE)
    evaluated = evaluate_queries(
        manifest,
        {
            "q-ambiguous": ["sym:a"],  # incomplete candidate set
            "q-nonascii": ["file:unicode.py::cafe"],  # ASCII lookalike is wrong
        },
    )
    assert next(x for x in evaluated if x["query_id"] == "q-ambiguous")["fn"] == 1
    assert next(x for x in evaluated if x["query_id"] == "q-nonascii")["fp"] == 1


def test_na_and_belum_terukur_never_enter_metrics():
    manifest = load_manifest(FIXTURE)
    assert score_results(evaluate_queries(manifest, {}, status=BELUM_TERUKUR))["status"] == BELUM_TERUKUR
    assert score_results(evaluate_queries(manifest, {}, status=NA))["status"] == NA
    assert (
        score_results(evaluate_queries(manifest, {"q-negative": []}, query_ids={"q-negative"}))["status"] == "MEASURED"
    )


def test_equal_level_and_separate_ledgers_are_part_of_manifest_contract():
    manifest = load_manifest(FIXTURE)
    assert manifest["comparison"]["mode"] == "equal-level"
    assert manifest["comparison"]["competitors"] == ["graphify", "codegraph"]
    assert manifest["comparison"]["ledger_paths"] == {
        "graphify": "results/graphify.jsonl",
        "codegraph": "results/codegraph.jsonl",
    }
