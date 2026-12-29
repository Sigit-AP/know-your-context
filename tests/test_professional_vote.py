"""Tests for tools/professional_vote.py.

Each test pins one rule that exists because of a specific failure mode:
unsupported scores must not count, quorum must be enforced, a veto must beat a
high mean, and no option below the bar may ever be selected.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "professional_vote.py"

sys.path.insert(0, str(ROOT))

from tools.professional_vote import evaluate  # noqa: E402


def _decision(**overrides):
    data = {
        "decision": "test",
        "bar": 90.0,
        "criteria": {
            "quality": {"weight": 0.6},
            "speed": {"weight": 0.4},
        },
        "voters": [
            {"id": "v1", "role": "r1", "confidence": 1.0,
             "weights": {"quality": 0.6, "speed": 0.4}},
            {"id": "v2", "role": "r2", "confidence": 1.0,
             "weights": {"quality": 0.6, "speed": 0.4}},
        ],
        "options": [
            {
                "id": "good",
                "scores": {
                    "v1": {"quality": {"score": 95, "basis": "measured"}, "speed": {"score": 92, "basis": "measured"}},
                    "v2": {"quality": {"score": 94, "basis": "measured"}, "speed": {"score": 93, "basis": "measured"}},
                },
            },
            {
                "id": "weak",
                "scores": {
                    "v1": {"quality": {"score": 60, "basis": "measured"}, "speed": {"score": 88, "basis": "measured"}},
                    "v2": {"quality": {"score": 62, "basis": "measured"}, "speed": {"score": 86, "basis": "measured"}},
                },
            },
        ],
    }
    data.update(overrides)
    return data


def test_selects_option_above_bar():
    report = evaluate(_decision())
    assert report["selection"] == "good"


def test_nothing_below_bar_is_ever_selected():
    report = evaluate(_decision(bar=99.0))
    assert report["selection"] is None


def test_unsupported_score_is_dropped_not_averaged():
    data = _decision()
    data["options"][0]["scores"]["v1"]["quality"] = {"score": 95}
    report = evaluate(data)
    row = next(r for r in report["results"] if r["option"] == "good")
    assert "v1" in row["abstained"]


def test_quorum_failure_disqualifies():
    data = _decision()
    data["options"][0]["scores"]["v1"] = {}
    data["options"][0]["scores"]["v2"] = {}
    report = evaluate(data)
    row = next(r for r in report["results"] if r["option"] == "good")
    assert row["qualified"] is False


def test_veto_beats_a_high_mean():
    data = _decision()
    # Both voters score 94-95 here, well above the bar, but the veto floor is
    # set higher than either: the option must still be disqualified.
    data["criteria"]["quality"] = {"weight": 0.6, "veto": True, "veto_below": 96}
    report = evaluate(data)
    row = next(r for r in report["results"] if r["option"] == "good")
    assert row["score"] >= 90
    assert row["vetoes"]
    assert row["qualified"] is False


def test_weights_must_sum_to_one():
    data = _decision()
    data["criteria"]["quality"]["weight"] = 0.5
    try:
        evaluate(data)
    except Exception as error:
        assert "weights must sum" in str(error)
    else:
        raise AssertionError("unbalanced weights were accepted")


def test_cli_exit_codes(tmp_path):
    ok = tmp_path / "ok.json"
    ok.write_text(json.dumps(_decision()), encoding="utf-8")
    below = tmp_path / "below.json"
    below.write_text(json.dumps(_decision(bar=99.0)), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")

    def run(path):
        return subprocess.run(
            [sys.executable, str(TOOL), str(path), "--json"],
            capture_output=True, text=True, timeout=60,
        ).returncode

    assert run(ok) == 0
    assert run(below) == 1
    assert run(bad) == 2