# PM — define "done" before the work starts

The PM framework exists to stop a specific failure: **activity that cannot be
judged**. If nobody can say what a finished task looks like, then any output is
defensible and no output is verifiable.

## The four fields

Every task states these before the first edit. A task missing one is not ready.

**Objective** — one sentence, outcome-shaped. Not "improve the store" but
"reduce L1 artifact bytes below 773,363 B without changing read behaviour".

**Scope** — the exact files allowed to change, and an explicit statement of what
is out of scope. Scope is a contract, not a preference: a diff that touches
files outside the declared set is a scope violation even when the change is good,
because it makes the change unauditable.

**Definition of Done** — each item names the command that proves it. "Tests
pass" is not a DoD item. `.venv/bin/pytest -q tests/test_store_v9.py` is.

**Risks** — what could regress and which test would catch it. If no test would
catch it, that is the risk, and it gets named.

## Verification of the goal, not the effort

A completed task reports the numbers the DoD asked for, with exit codes. If a
DoD item could not be met, the report says which one and why. Partial completion
reported honestly is worth more than full completion claimed.

## Blocker policy — fail closed

When the state is unknown or a precondition is unmet, stop and say so. The
prohibited move is the plausible story: inventing a number, inferring a result
from a report instead of a raw row, or redefining the goal so the work "passes".

## Anti-patterns seen in this repository's own history

- A DoD written as "benchmark looks good" — unmeasurable, produced three
  disputed verdicts.
- Scope declared as "the store" — a fix landed in eleven files, three of them
  unreviewed.
- A gate "passed" because the check ran zero times (empty sample set). Absence
  of failure is not evidence of success; the sample size is part of the DoD.

## Metrics that matter here

On-time to DoD, DoD items with a real command (target 100%), findings reopened
after being marked fixed, and the ratio of claimed wins to wins a verifier could
reproduce from raw rows.
