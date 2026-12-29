"""Regression pin for the Finish #2 next-step vote.

`tools/professional_vote.py` reproduced 92.35 / SELECTED A deterministically,
but the number lived only in stdout: nothing on disk could disagree with it, so
a silent drift in the decision input, the voter weights, or the engine's
arithmetic would have gone unnoticed. This test makes the result a contract.

Every assertion is against `decision-next-step.expected.json`, which is the
pinned record. Deliberately compares all scores at 2dp, not just the winner: a
change that keeps A on top but moves C from 71.05 to 71.04 is still drift.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RECORDS = ROOT / "docs" / "frameworks" / "records"
DECISION = RECORDS / "decision-next-step.json"
EXPECTED = RECORDS / "decision-next-step.expected.json"
TOOL = ROOT / "tools" / "professional_vote.py"

sys.path.insert(0, str(ROOT))

from tools.professional_vote import evaluate, load  # noqa: E402

PINNED_SCORE = 92.35
PINNED_SELECTION = "A: close L1 canonically (all opponents, incl codegraph)"


@pytest.fixture(scope="module")
def expected() -> dict:
    return json.loads(EXPECTED.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def report() -> dict:
    return evaluate(load(DECISION))


def test_pinned_score_is_92_35(report: dict) -> None:
    """The headline figure, asserted literally so the pin is readable."""
    top = report["results"][0]
    assert top["score"] == PINNED_SCORE, f"top score drifted: {top['score']} != {PINNED_SCORE}"


def test_pinned_selection_is_a(report: dict) -> None:
    assert report["selection"] == PINNED_SELECTION


def test_every_score_and_veto_matches_the_pinned_record(report: dict, expected: dict) -> None:
    """Not just the winner: each option's score at 2dp and its veto list."""
    actual = [
        {"option": row["option"], "score": row["score"], "qualified": row["qualified"], "vetoes": row["vetoes"]}
        for row in report["results"]
    ]
    assert actual == expected["expected_results"]
    assert report["bar"] == expected["bar"]
    assert report["tie_at_top"] == []


def test_cli_reproduces_the_pinned_selection() -> None:
    """The published command prints 92.35 and exits 0."""
    result = subprocess.run(
        [sys.executable, str(TOOL), str(DECISION)],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=ROOT,
    )
    assert result.returncode == 0, result.stderr
    assert f"{PINNED_SCORE:.2f}" in result.stdout
    assert f"SELECTED: {PINNED_SELECTION}" in result.stdout


def test_pin_is_not_vacuous() -> None:
    """A perturbed voter score must move the result, or the test proves nothing.

    Guards against the pin silently becoming a tautology: if the engine ignored
    the scores, `test_pinned_score_is_92_35` would still pass while measuring
    nothing. Dropping one voter's top criterion by 10 points must lower A.
    """
    data = load(DECISION)
    option_a = next(o for o in data["options"] if o["id"] == PINNED_SELECTION)
    option_a["scores"]["bench"]["evidence_integrity"]["score"] -= 10
    perturbed = evaluate(data)
    assert perturbed["results"][0]["score"] < PINNED_SCORE
