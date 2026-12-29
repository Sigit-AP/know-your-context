# Per-level improvement loop (v3) — how a level gets closed

This document is the operating contract for closing levels L1→L6. It exists so
that no level is "built" without a plan, a measurement, and a named reason for
every change. A level is closed only when the product wins it against both
opponents **and** the win survives statistical scrutiny.

## The cycle — seven steps, run in order, per level

A cycle is not linear once; it repeats until the level closes or the level is
declared BLOCKED with a measured reason.

| # | Step | Output | Gate to pass before the next step |
|---|---|---|---|
| 1 | **Measure** | Institutional stress test at this level: per-segment metrics per product | All products attempted, or UNSUPPORTED named structurally; sample size and CI recorded |
| 2 | **Name the minus** | A written list of every cell where we lose or tie-by-luck, with its cause | Each minus has a mechanism, not a symptom ("per-edge probe, 181 µs × 2,607" not "ingest slow") |
| 3 | **Research** | What the opponents do differently, what the literature/benchmarks say, what the local evidence supports | At least one hypothesis with a measurable prediction |
| 4 | **Plan** | Scope, DoD with commands, risks, kill criteria | Reviewed against AGENTS.md; no speculative abstraction |
| 5 | **Prototype** | The smallest artifact that tests the hypothesis | It must be throwaway or promotable — never half-merged |
| 6 | **Build + review** | The change, its tests, its measured effect | RED→GREEN, ruff/pyright clean, no threshold lowered |
| 7 | **Learn** | A ledger entry: symptom → evidence → cause → rule → where applied | If the minus persists, the lesson must say why the fix failed |

Then **re-measure**. That closes the inner loop.

## Closure criteria for a level

A level is **CLOSED-WON** only when all of the following hold:

1. Every declared segment at that level has our product ahead of **both**
   opponents, or ahead of one and statistically tied with the other where the
   tie is justified by the tolerance rule.
2. `power_note` returns `ADEQUATE` for the sample used — otherwise the result is
   reported as INDETERMINATE and the level does not close.
3. No open minus in the ledger for that level.
4. The result is reproducible: pinned corpus, pinned instrument, raw rows kept.
5. An independent verification pass re-computes the numbers from raw rows and
   finds zero divergences.

A level is **CLOSED-BLOCKED** when a measured constraint stops it (hardware,
product ceiling, missing licence). BLOCKED is a legitimate outcome and must be
recorded with the exact shortfall. It is never reported as a win.

## What each level must prove

| Level | Corpus scale (contract) | What the level is really asking |
|---|---|---|
| L1 | 100 files / 5,843 LOC | Does the product work at all, correctly and cheaply? |
| L2 | 1,000 files / 58,295 LOC | Does it scale linearly, and does the query workload still answer? |
| L3 | 5,000 files / 294,082 LOC | Does it survive real repository size without a ceiling? |
| L4 | 5,137 files / 2.1M LOC | Does it survive pathological density (generated code)? |
| L5 | 10,274 files / 4.2M LOC | Does it hold at 2× L4? |
| L6 | 20,548 files / 8.5M LOC | Does it hold at the largest declared contract? |

## Where the loop currently stands

| Level | State | Blocking fact |
|---|---|---|
| L1 | measuring | engineering harness done; institutional segment run in progress. Latency cells INDETERMINATE because the host window is unstable (spread 1.1981 > 1.15) |
| L2 | measuring | matrix complete (9/9 exit 0); admission REFUSED on 184.7 MiB of installed RAM |
| L3 | blocked | product artifact ceiling 256 MiB; L3 needs ~520 MiB. Not a host limit |
| L4–L6 | not started | same ceiling, plus 4–8 cores / 8–16 GiB host requirement |

## Hard rules inside the loop

- **No threshold is ever lowered to close a level.** A level that cannot be won
  stays open.
- **A sample is never presented as a full set.** Every sampled result carries
  its N, seed and CI.
- **A product that cannot attempt a segment is UNSUPPORTED**, never scored zero.
- **Coverage is declared beside every score.** Two products indexing different
  subsets are not comparable on raw totals.
- **Every improvement cycle ends in a ledger entry**, including the ones that
  fail. A failed fix with a named cause is worth more than a silent retry.