"""Professional voting engine for decisions that must clear a quality bar.

The point of this tool is to make a decision auditable. A decision is described
as a set of options, each scored 0-100 against shared criteria by named
professional voters who hold different weights per criterion. The engine then
applies a selectable rule set and refuses to select anything that does not clear
the bar.

Design rules, each from a real failure in this repository's history:

1. A voter that scores an option must state a basis (one line of evidence). An
   unsupported score is dropped, not averaged in — see LEDGER.md L-010 (numbers
   copied from prose are rumours).
2. Weighted means are never computed over voters who abstained. Abstention is
   recorded, and quorum is checked — see L-005 (a gate that ran on zero samples
   did not pass).
3. A veto is absolute: a criterion marked as veto can disqualify an option no
   matter how high the mean is. This is how "do not lower the threshold to make
   a run pass" is enforced mechanically rather than by good intentions.
4. The engine selects at most one option and only at or above the bar. It never
   ranks "least bad" as a winner — an option below the bar yields NO_SELECTION.

Usage:
    python tools/professional_vote.py decision.json [--json]
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

BAR = 90.0
QUORUM = 0.75
TOLERANCE = 0.35  # margin below the top score still counts as a tie
EXIT_OK = 0
EXIT_BELOW_BAR = 1
EXIT_MALFORMED = 2


class Malformed(Exception):
    """The decision file cannot be evaluated."""


@dataclass
class OptionResult:
    option_id: str
    score: float
    per_voter: dict[str, float]
    vetoes: list[str] = field(default_factory=list)
    abstained: list[str] = field(default_factory=list)
    qualified: bool = False


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise Malformed(f"cannot read {path}: {error}") from error
    except json.JSONDecodeError as error:
        raise Malformed(f"{path} is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise Malformed("decision must be a JSON object")
    return data


def _validate(data: dict) -> None:
    for key in ("decision", "bar", "criteria", "voters", "options"):
        if key not in data:
            raise Malformed(f"missing required field {key!r}")
    criteria = data["criteria"]
    if not isinstance(criteria, dict) or not criteria:
        raise Malformed("criteria must be a non-empty object")
    weight_sum = sum(float(c["weight"]) for c in criteria.values())
    if abs(weight_sum - 1.0) > 1e-6:
        raise Malformed(f"criterion weights must sum to 1.0, got {weight_sum}")
    if not isinstance(data["voters"], list) or not data["voters"]:
        raise Malformed("voters must be a non-empty list")
    if not isinstance(data["options"], list) or not data["options"]:
        raise Malformed("options must be a non-empty list")
    for voter in data["voters"]:
        for key in ("id", "role", "weights"):
            if key not in voter:
                raise Malformed(f"voter missing {key!r}: {voter}")
        if abs(sum(float(w) for w in voter["weights"].values()) - 1.0) > 1e-6:
            raise Malformed(f"voter {voter['id']} weights must sum to 1.0")


def score_option(option: dict, criteria: dict, voters: list[dict], bar: float) -> OptionResult:
    option_id = option.get("id") or "<unnamed>"
    scores: dict[str, dict[str, float]] = option.get("scores", {})
    vetoes: list[str] = []
    abstained: list[str] = []
    per_voter: dict[str, float] = {}

    for voter in voters:
        vid = voter["id"]
        voter_scores = scores.get(vid)
        if not isinstance(voter_scores, dict) or not voter_scores:
            abstained.append(vid)
            continue
        total = 0.0
        counted = 0.0
        for criterion, weight in voter["weights"].items():
            entry = voter_scores.get(criterion)
            if not isinstance(entry, dict):
                abstained.append(vid)
                break
            value = entry.get("score")
            basis = entry.get("basis")
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                abstained.append(vid)
                break
            if not isinstance(basis, str) or not basis.strip():
                # Rule 1: an unsupported score is dropped, not averaged.
                abstained.append(vid)
                break
            if criteria[criterion].get("veto") and float(value) < float(criteria[criterion]["veto_below"]):
                vetoes.append(f"{vid}:{criterion}={value}")
            total += float(value) * float(weight)
            counted += float(weight)
        else:
            per_voter[vid] = round(total / counted, 2) if counted else 0.0

    quorum_needed = max(1, int(round(len(voters) * QUORUM)))
    active = list(per_voter.values())
    if len(active) < quorum_needed:
        return OptionResult(option_id, 0.0, per_voter, vetoes, sorted(set(abstained)), False)

    # Voter-level mean, weighted by each voter's overall confidence weight.
    weights = {v["id"]: float(v.get("confidence", 1.0)) for v in voters}
    denom = sum(weights[vid] for vid in per_voter)
    score = sum(per_voter[vid] * weights[vid] for vid in per_voter) / denom
    qualified = score >= bar and not vetoes
    return OptionResult(option_id, round(score, 2), per_voter, vetoes, sorted(set(abstained)), qualified)


def evaluate(data: dict) -> dict:
    _validate(data)
    bar = float(data["bar"])
    criteria = data["criteria"]
    voters = data["voters"]
    results = [score_option(o, criteria, voters, bar) for o in data["options"]]
    qualified = [r for r in results if r.qualified]
    qualified.sort(key=lambda r: r.score, reverse=True)

    selection: str | None = None
    tie: list[str] = []
    if qualified:
        top = qualified[0]
        tie = [r.option_id for r in qualified if top.score - r.score <= TOLERANCE]
        selection = top.option_id if len(tie) == 1 else None

    return {
        "decision": data["decision"],
        "bar": bar,
        "results": [
            {
                "option": r.option_id,
                "score": r.score,
                "qualified": r.qualified,
                "vetoes": r.vetoes,
                "abstained": r.abstained,
                "per_voter": r.per_voter,
            }
            for r in sorted(results, key=lambda r: r.score, reverse=True)
        ],
        "selection": selection,
        "tie_at_top": tie if len(tie) > 1 else [],
    }


def render(report: dict) -> str:
    lines = [f"DECISION: {report['decision']}  (bar {report['bar']})", ""]
    header = f"{'option':38} {'score':>7} {'qualified':>10}  voters"
    lines.append(header)
    lines.append("-" * len(header))
    for row in report["results"]:
        flag = "YES" if row["qualified"] else "no"
        lines.append(
            f"{row['option'][:38]:38} {row['score']:>7.2f} {flag:>10}  {len(row['per_voter'])}"
        )
        if row["vetoes"]:
            lines.append(f"    VETO: {', '.join(row['vetoes'])}")
        if row["abstained"]:
            lines.append(f"    abstained/dropped: {', '.join(row['abstained'])}")
    lines.append("")
    if report["selection"]:
        lines.append(f"SELECTED: {report['selection']}")
    elif report["tie_at_top"]:
        lines.append(f"NO SELECTION — tie at top: {', '.join(report['tie_at_top'])}")
    else:
        lines.append("NO SELECTION — no option cleared the bar without a veto")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score options by professional voters.")
    parser.add_argument("decision", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        data = load(args.decision)
        report = evaluate(data)
    except Malformed as error:
        print(json.dumps({"malformed": str(error)}) if args.json else f"MALFORMED: {error}")
        return EXIT_MALFORMED

    print(json.dumps(report, indent=2) if args.json else render(report))
    return EXIT_OK if report["selection"] else EXIT_BELOW_BAR


if __name__ == "__main__":
    raise SystemExit(main())