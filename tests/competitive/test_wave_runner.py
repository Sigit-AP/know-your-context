from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from bench.competitive.adapters import CodeGraphAdapter, GraphifyAdapter, KYCAdapter
from bench.competitive.loop.wave_runner import (
    AdmissionError,
    ProductUnavailableError,
    WaveRunner,
)


def adapters():
    return {
        "kyc": KYCAdapter(sys.executable),
        "graphify": GraphifyAdapter(sys.executable),
        "codegraph": CodeGraphAdapter(sys.executable),
    }


def admitted():
    return {"admitted": True, "corpus_sha256": "a" * 64, "manifest_sha256": "b" * 64}


def current_admission_artifact() -> dict:
    path = Path(__file__).parents[2] / "bench" / "competitive" / "corpus" / "source-selection.json"
    return json.loads(path.read_text(encoding="utf-8"))


def temporary_fully_admitted_fixture(tmp_path: Path) -> dict:
    corpus = tmp_path / "fixture" / "files"
    corpus.mkdir(parents=True)
    payload = b"temporary unit-test corpus\n"
    file_path = corpus / "fixture.txt"
    file_path.write_bytes(payload)
    corpus_sha256 = hashlib.sha256(payload).hexdigest()
    manifest = tmp_path / "fixture" / "manifest.json"
    manifest.write_text("temporary fixture; never benchmark data\n", encoding="utf-8")
    return {
        "admitted": True,
        "corpus_sha256": corpus_sha256,
        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
    }


def test_refuses_current_incomplete_l4_admission_artifact(tmp_path):
    artifact = current_admission_artifact()
    assert artifact["levels"]["L4"]["status"] == "selected_not_materialized"
    assert artifact["admission"]["status"] == "admission_pending"
    runner = WaveRunner(tmp_path, adapters(), artifact["admission"])
    with pytest.raises(AdmissionError):
        runner.run_level("L4")


def test_accepts_only_temporary_fully_admitted_fixture(tmp_path):
    fixture = temporary_fully_admitted_fixture(tmp_path)
    runner = WaveRunner(tmp_path / "run", adapters(), fixture)
    result = runner.run_level("L4")
    assert result.level == "L4"
    assert result.status == "AWAITING_REVIEW"
    assert all(row["level"] == "L4" for row in result.rows)
    # This fixture is scoped to the test and is never a benchmark corpus.
    assert not (Path(__file__).parents[2] / "corpus" / "L4").exists()


def test_refuses_without_admitted_corpus(tmp_path):
    runner = WaveRunner(tmp_path, adapters(), {"admitted": False})
    with pytest.raises(AdmissionError):
        runner.run_level("L1")


def test_refuses_when_any_product_is_unavailable(tmp_path):
    products = adapters()
    products["graphify"] = GraphifyAdapter("definitely-not-installed")
    runner = WaveRunner(tmp_path, products, admitted())
    with pytest.raises(ProductUnavailableError, match="graphify"):
        runner.run_level("L1")


def test_runs_same_level_and_keeps_product_ledgers_separate(tmp_path):
    runner = WaveRunner(tmp_path, adapters(), admitted())
    result = runner.run_level("L1")
    assert result.level == "L1"
    assert set(result.ledgers) == {"kyc", "graphify", "codegraph"}
    assert len({str(path) for path in result.ledgers.values()}) == 3
    assert all(path.exists() for path in result.ledgers.values())
    assert {row["corpus_sha256"] for row in result.rows} == {"a" * 64}


def test_review_queues_findings_and_retest_can_advance(tmp_path):
    runner = WaveRunner(tmp_path, adapters(), admitted())
    result = runner.run_level("L1")
    runner.review(result, findings=[{"product": "graphify", "claim": "slow"}])
    assert runner.findings == [{"product": "graphify", "claim": "slow"}]
    assert runner.retest(result) == "advance"


def test_stop_rolls_back_without_claiming_result(tmp_path):
    runner = WaveRunner(tmp_path, adapters(), admitted())
    result = runner.run_level("L1")
    runner.stop(result, "audit failed")
    assert result.status == "ROLLED_BACK"
    assert result.reason == "audit failed"
