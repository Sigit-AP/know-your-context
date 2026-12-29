# Frameworks — how this repository works

Four frameworks, read directly from this directory. They are not optional
reading and not a menu: each one answers a different question, and a task that
skips one has a specific, predictable failure mode.

| File | Answers | Skip it and you get |
|---|---|---|
| `pm.md` | *What does "done" mean, before we start?* | Work that cannot be judged — effort mistaken for progress |
| `superpowers.md` | *How do we know it works?* | Claims from memory, regressions found by users |
| `mattpocock.md` | *How should the change be shaped?* | Diffs that fight the codebase, tests that pin structure |
| `karpathy.md` | *What is the smallest honest change?* | Speculative abstraction, scope creep, silent assumptions |

`LEDGER.md` is the fifth file and the one that makes the rest compound: every
wave appends what actually happened, the failure it produced, and the rule that
came out of it. Rules in the four files above are only  accepted when they trace
back to a ledger entry or a measured result.

## Reading order for a task

1. `pm.md` — write the objective, scope, DoD *before* touching code.
2. `karpathy.md` — decide the smallest change that satisfies the DoD.
3. `mattpocock.md` — shape it to the surrounding code.
4. `superpowers.md` — reproduce, fix, verify, review; quote output.
5. `LEDGER.md` — check whether a past wave already paid for this lesson.

## Why they are files, not skills

A skill is loaded on demand by an agent that must first decide it is relevant.
These are always relevant: they are consulted at the start of every task
regardless of domain. Keeping them in the repository means they version with the
code, appear in review diffs, and can be enforced by a machine check
(`tools/framework_gate.py`) instead of relying on good intentions.

## Enforcement

`tools/framework_gate.py` validates a task record against the rules that can be
mechanised: a DoD with commands, evidence for each DoD item, a declared scope
that matches the touched files, no deleted or skipped tests, and a recorded
failure→rule entry when something went wrong. It does not judge quality — it
refuses to certify the mechanical preconditions of quality.

`docs/frameworks/records/` mixes three artifact kinds, so a bare sweep would exit
1 and a fresh operator could not tell a designed failure from a regression.
`docs/frameworks/records/expected.json` declares the expected verdict — exit code
and, where it matters, the violation rule — for every file in that directory,
with a one-line reason. The gate checks the directory against it:

```bash
.venv/bin/python tools/framework_gate.py --sweep   # exit 0 only if actual == expected
```

Two verdicts there are failures **by design** and must stay failures:
`decision-next-step.json` is the input to `tools/professional_vote.py`, not a task
record, and `T-0003-negative-case.json` is a deliberate negative fixture. If
either starts passing, the rule it exercises has stopped being enforced and the
sweep fails. A new file in `records/` must be declared in the manifest before it
counts.

Anything the gate cannot check is listed at the bottom of `LEDGER.md` under
"What is still unmeasured", so the blind spots stay visible instead of
becoming confidence.