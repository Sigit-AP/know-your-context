# Loop v3 state — per-level closure

Contract: `docs/plans/per-level-improvement-loop-v3.md`. This file records the
state of each level and the cycle currently running. Updated whenever a cycle
step completes; never rewritten to look better than the evidence.

## Status board

| Level | State | Current cycle step | Open minus | Next action |
|---|---|---|---|---|
| L1 | MEASURING | 1 — institutional measure in progress | P5/P6/P7 INDETERMINATE (window spread 1.1981 > 1.15); CodeXGLUE attemptability unproven | finish RepoBench institutional run, then name minuses |
| L2 | MEASURING | 1 — engineering matrix complete | admission REFUSED (−184.7 MiB RAM); W2 not a relevance signal (no prose index) | institutional segments at L2 scale |
| L3 | BLOCKED | 2 — minus named | product artifact ceiling 256 MiB vs ~520 MiB needed | requires architectural decision (raise ceiling + streaming) |
| L4 | NOT STARTED | — | — | gated on L3 |
| L5 | NOT STARTED | — | — | gated on L4 |
| L6 | NOT STARTED | — | — | gated on L5 |

## Cycle log (append-only)

### L1 · cycle 1 · step 1 — measure (in progress)

- Institutional dataset layer landed: CodeXGLUE AdvTest test 19,210 queries /
  45,244 candidates (`eb0d6134…`); RepoBench python test 15,636 queries /
  33,931 docs (`cf48f5b1…`). Gold resolvability 100% both.
- Leakage guard recorded: 92.3% of CodeXGLUE gold functions contain their own
  docstring; `code_nodoc` reduces it to 0.58%. Any CodeXGLUE number without
  `code_nodoc` is invalid.
- Metrics/stats layer landed: 67 tests, conventions pinned, `power_note`
  refuses claims below n=6.
- Engineering harness (self-authored queries) is NOT the gate for this level —
  it stays as a regression detector only.

### L1 · known minus from the engineering harness

- Latency cells P5/P6/P7 never certified: three consecutive runs missed the
  spread rule (1.1594, 1.1594, 1.1981 against a 1.15 limit). Cause measured as a
  per-block cold-start artefact, not drift.
- Correction already applied to the docs: wave-22 artifact cell is KALAH
  (+39,575 B / 5.5%) on the staging corpus, while run11 on the admitted corpus
  is MENANG (−44,275 B). The sign depends on corpus; both must be quoted with
  their digest.

### L2 · cycle 0 — engineering measurement complete

- 9/9 cells exit 0; KYC artifact 9.26 MiB over 845 files vs graphify 7.16 MiB
  over 481 (per-file KYC is 26% smaller — raw totals are not comparable).
- Query workload repaired: 32 errors/rep → 0; W1 40/40; W2 20/20 present.
- Structural minus: W2 is not a relevance signal because no table holds prose.
  142/204 results were symbol-name coincidences.

### L3 · cycle 0 — blocked, with the ceiling named

- Ingest failed after 21,578 s: `nodes has 140819 entries; max is 131072`.
- Store on disk 520.3 MiB against a 256 MiB artifact ceiling. This is a product
  limit, not a host limit; the device ran at 100% CPU without OOM.
- Requires an architectural change (raise ceiling + streaming projection), which
  is a product decision, not a flag.