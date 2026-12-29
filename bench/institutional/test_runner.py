"""Contracts the retrieval runner must keep, without executing a product.

Everything here is pure: corpus materialisation, the pre-registration gate, the
sample draw, and the decision rule. Running a real product is the driver's job
and needs its binaries; these tests must pass on any machine.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from bench.institutional.runner import (
    _DECLARATION,
    Doc,
    QueryRun,
    enforce_preregistration,
    id_list_digest,
    materialise,
    sample_ids,
    score_runs,
    verdict,
)

DOCS = (
    Doc("r::b.py::B::2", "pkg/b.py", "def b():\n    return 2\n"),
    Doc("r::a.py::A::1", "pkg/a.py", "def a():\n    return 1\n"),
)


def test_materialise_is_order_independent(tmp_path: Path) -> None:
    forward = materialise(DOCS, tmp_path / "one")
    backward = materialise(tuple(reversed(DOCS)), tmp_path / "two")
    assert forward.digest == backward.digest
    assert sorted(path.name for path in (tmp_path / "one" / "pkg").iterdir()) == ["a.py", "b.py"]


def test_materialise_disambiguates_duplicate_paths(tmp_path: Path) -> None:
    docs = (
        Doc("r::x.py::X::1", "x.py", "def x():\n    return 1\n"),
        Doc("r::x.py::Y::2", "x.py", "def y():\n    return 2\n"),
    )
    corpus = materialise(docs, tmp_path / "c")
    names = sorted(path.name for path in (tmp_path / "c").iterdir())
    assert names == ["x.py", "x__1.py"], "two docs at one path must never overwrite each other"
    # The digest covers every doc, so a lost file would change it.
    assert len(corpus.docs) == 2


def test_preregistration_gate_refuses_a_resize(tmp_path: Path) -> None:
    path = tmp_path / "prereg.md"
    path.write_text("# p\n\nsample_size: 500\nseed: 20261129\nalpha: 0.05\n")
    assert _DECLARATION.findall(path.read_text())[0] == ("sample_size", "500")
    assert enforce_preregistration(path, sample_size=500, seed=20261129)["sample_size"] == "500"
    with pytest.raises(SystemExit):
        enforce_preregistration(path, sample_size=400, seed=20261129)
    with pytest.raises(SystemExit):
        enforce_preregistration(path, sample_size=500, seed=7)
    with pytest.raises(SystemExit):
        enforce_preregistration(tmp_path / "missing.md", sample_size=500, seed=20261129)


def test_sample_is_fixed_seed_and_order_independent() -> None:
    rows = [{"qid": f"q{i:03d}"} for i in range(50)]
    first = sample_ids(rows, 10, 20261129)
    assert first == sample_ids(list(reversed(rows)), 10, 20261129)
    assert len(set(first)) == 10
    assert first == sorted(first)
    assert id_list_digest(first) == id_list_digest(sorted(first))


def test_unsupported_product_is_dropped_not_zeroed() -> None:
    runs = [
        QueryRun("q1", "kyc", "OK", ["g1"], 3, 3, 10),
        QueryRun("q2", "kyc", "OK", ["g2"], 3, 3, 10),
        QueryRun("q1", "graphify", "UNSUPPORTED", [], 0, 3, 0, "no code files found"),
        QueryRun("q2", "graphify", "UNSUPPORTED", [], 0, 3, 0, "no code files found"),
    ]
    table = score_runs(runs, {"q1": ("g1",), "q2": ("g2",)}, ["kyc"], bootstrap_seed=1, alpha=0.05, resamples=200)
    assert table["coverage"]["kyc"]["answered"] == 2
    assert "graphify" not in table["coverage"], "an excluded product must not appear as a scored cell"
    assert table["metrics"]["mrr@10"]["kyc"]["point"] == pytest.approx(1.0)


def test_pairing_uses_only_queries_every_product_answered() -> None:
    runs = [
        QueryRun("q1", "kyc", "OK", ["g1"], 1, 1, 1),
        QueryRun("q2", "kyc", "OK", ["g2"], 1, 1, 1),
        QueryRun("q1", "graphify", "OK", ["g1"], 1, 1, 1),
        QueryRun("q2", "graphify", "OK", [], 1, 1, 1),
    ]
    table = score_runs(
        runs,
        {"q1": ("g1",), "q2": ("g2",)},
        ["kyc", "graphify"],
        bootstrap_seed=1,
        alpha=0.05,
        resamples=200,
    )
    assert table["paired_n"] == 2
    assert table["metrics"]["mrr@10"]["graphify"]["point"] == pytest.approx(0.5)


def test_decision_rule_never_calls_a_small_difference_a_win() -> None:
    table = {
        "products": ["kyc", "graphify"],
        "metrics": {"mrr@10": {"kyc": {"point": 0.40}, "graphify": {"point": 0.39}}},
        "comparisons": [
            {
                "opponent": "graphify",
                "metric": "mrr@10",
                "reference_mean": 0.40,
                "opponent_mean": 0.39,
                "delta": 0.05,
                "p_value": 0.001,
                "p_holm": 0.006,
                "rejected": True,
            }
        ],
        "power": {"graphify": "ADEQUATE — 500 paired samples support claims about |d| >= 0.13"},
    }
    assert verdict(table)["claims"]["graphify"]["claim"] == "NO CLAIM"

    table["comparisons"][0]["delta"] = 0.40
    assert verdict(table)["claims"]["graphify"]["claim"] == "WIN"

    table["power"]["graphify"] = "UNDERPOWERED — only large effects are detectable"
    assert verdict(table)["claims"]["graphify"]["claim"] == "NO CLAIM"


def test_manifest_numbers_are_reproducible_from_raw(tmp_path: Path) -> None:
    """A table row must be recomputable from the raw record and the gold set."""
    from bench.institutional.metrics import mrr_at_k

    record = QueryRun("q1", "kyc", "OK", ["x", "gold"], 2, 2, 5).to_json()
    (tmp_path / "kyc.jsonl").write_text(json.dumps(record) + "\n")
    reread = json.loads((tmp_path / "kyc.jsonl").read_text())
    assert mrr_at_k(reread["ranked"], ("gold",), 10) == pytest.approx(0.5)