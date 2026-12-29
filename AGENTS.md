# AGENTS.md — Operating contract for every agent in this repository

This file is the **in-repo, always-on** contract. It is not a skill to be
loaded on demand: any agent (parent, sub-agent, CI bot) that touches this repo
must obey it. Read it before any non-trivial change.

Four frameworks are embedded here, each with a job. They are complementary,
not alternatives; a single task usually runs all four.

---

## 1. Karpathy — discipline of the diff

Source: `multica-ai/andrej-karpathy-skills` (MIT), vendored at
`/root/.hermes/skills/karpathy-guidelines/`.

**Think before coding.** State assumptions. If a requirement has two readings,
name both instead of silently picking one. If something is unclear, stop and
name the confusion.

**Simplicity first.** Minimum code that solves the problem. No speculative
features, no single-use abstractions, no configurability nobody asked for. If
you wrote 200 lines and it could be 50, rewrite it.

**Surgical changes.** Touch only what the task requires. Do not reformat
adjacent code, do not refactor working code, do not delete pre-existing dead
code. Every changed line must trace to the request.

**Goal-driven execution.** Convert every task into a verifiable goal before
editing: "fix the bug" → "write the failing test, then make it pass".

---

## 2. Superpowers — the loop that produces evidence

Order is fixed and non-negotiable:

1. **Reproduce.** Write or run the check that fails *now*. Record the exact
   command and the exact error.
2. **Diagnose root cause.** Name the file and line. "It fails somewhere" is not
   a diagnosis.
3. **Fix minimally.** One cause, one diff.
4. **Verify.** Re-run the failing check plus the neighbouring suite. Quote
   counts (`N passed`) and exit codes.
5. **Review.** Ask what the change could break outside the tests you ran.

Never report completion from memory. Completion is a fresh command output.

---

## 3. Matt Pocock — craft of the change

- Smallest correct diff; match the surrounding style even if you would write it
  differently.
- Prefer deep modules with narrow interfaces over wide shallow ones.
- Names describe behaviour, not implementation.
- Tests pin behaviour and contracts, not internal structure. When a schema change
  invalidates a test's *object-surface* assertion, update the assertion to the
  new surface **and keep the behavioural intent** — never delete the test.
- No `# type: ignore` to silence a real type error; fix the shape.

---

## 4. PM — definition of done before work starts

Every task states, up front:

- **Objective** — one sentence.
- **Scope** — exact files/modules; explicitly list what is out of scope.
- **Definition of Done** — verifiable checks, each with the command that proves it.
- **Risks** — what could regress, and which test would catch it.
- **Blocker policy** — fail closed; report the blocker, never a plausible story.

A task without a Definition of Done is not ready to execute.

---

## Repository-specific invariants

These override convenience. A change that violates them is wrong even if tests pass.

1. **Benchmark honesty.** No benchmark number may enter a report without raw
   output, a manifest, and digests. Runs are classified `VALID` / `INVALID`;
   `INVALID` means no claim, ever.
2. **Schema parity.** Anything the in-code migration (`store.py`) does, the SQL
   migration (`migrations/versions/`) must also do. Parity gaps silently break
   deployed stores.
3. **No silent data loss.** A migration that drops a column must prove the data
   is either preserved elsewhere or provably derivable.
4. **Fail closed.** Unknown state → refuse to proceed and say why.
5. **Per-opponent reporting.** Competitive results are reported per opponent
   (codegraph, graphify). Never a merged average.
6. **No commit without explicit instruction.**
7. **Frameworks apply to sub-agents too.** Any delegation brief must carry the
   relevant parts of this file so the child does not guess.

---

## How to run the gates

```bash
.venv/bin/pytest -q tests/            # full suite
.venv/bin/ruff check src tests        # lint
.venv/bin/pyright src                 # types
```

Focused sweeps are acceptable during iteration, but the claim of "done" for a
wave requires the full suite result, quoted with counts.
