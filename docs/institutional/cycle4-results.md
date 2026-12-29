# Cycle 4 — verdict (36 cells, 35 evaluated)

**Status: COMPLETE.** Both levers **KILLED**. QC: `qc_recompute.py` → `QC PASS — recomputation
agrees with the records` (independent recomputation, does not import the runner).

Pre-registration: `docs/institutional/prereg-cycle4.md` (frozen 2026-12-07T03:40:43Z).
Runner: `scratch/l1-cycle4/run_cycle4.py`. Records: `scratch/l1-cycle4/results/instances/`.
Summary: `scratch/l1-cycle4/results/summary.json`.

Excluded: `sympy__sympy-24066` → `UNSUPPORTED` (`refs budget exceeded: 496402 > 496308`,
fail-closed) — the same exclusion as run 1. Paired n=35.

---

## 1. Pooled result

| | baseline | lever A | lever B |
|---|---|---|---|
| MRR@10 | 0.2137 | **0.1714** (−19.8%) | 0.2137 (0.0%) |
| recall@10 | 0.4857 | **0.2571** (−47.1%) | 0.4857 (0.0%) |
| per-instance improved | — | 3 | **0** |
| per-instance regressed | — | **18** | 0 |

## 2. Lever A — KILLED

**Failed gates:** `no_recall_regression_pass`, `candidate_value_pass`.

- recall@10 fell on **18 of 35** instances, against a pre-registered gate that says "kill on
  the first fall".
- Recall fell 0.4857 → 0.2571; MRR 0.2137 → 0.1714. Net **negative**.
- Mechanism: replacing the lowest-scoring candidates removes files that were ranking *above*
  the gold; the inherited neighbour scores then outrank the original gold file.

## 3. Lever B — KILLED

**Failed gates:** `quality_pass`, `same_candidates_tokens_pass`.

- Rank changed on **0 of 35** instances; `baseline top-10 == lever top-10` everywhere;
  `rank1_pinned True` on all 35.
- A lever that changes nothing cannot satisfy "MRR strictly increases" → KILLED as inert.
- Diagnosis: the rank-1 guard is what makes it inert. `rank1_pinned` is True on every cell,
  so the re-rank never gets to act. That is a *design* finding, not a measurement gap: to
  make lever B live it would have to be allowed to move rank 1, which is a different
  pre-registration.

## 4. Gate defect found and corrected (recorded honestly)

`zero_new_bytes_pass` failed in **both** arms — including baseline, 35/35 — because it had been
written against the **event log** (every query appends audit events), not the artifact.
`artifact_delta` is 0 in all 35 for both arms. The gate was corrected post-hoc to test what the
pre-registration actually said ("0 artifact bytes"); the event-log growth stays recorded per
instance for audit. This changed no verdict: A still fails two gates, B still fails two.

## 5. Independent QC corrections (found in my own QC, then fixed)

The QC script had two definition errors, both caught because it disagreed with the runner:

| error | wrong | right |
|---|---|---|
| recall@10 counted rank>10 as found | 0.6571 | 0.4857 (= runner) |
| MRR counted 1/rank past 10 | 0.2223 | 0.2137 (= runner) |

Both fixed; QC now reproduces the runner exactly. Logged rather than patched away silently.

## 6. What this does not show

- Not a claim about the excluded instance (`sympy__sympy-24066`).
- Not a claim that lever B's *idea* is wrong — only that the guarded version as
  pre-registered is inert.
- No artifact claim beyond the 0-byte delta measured per instance.

## 7. Where this leaves L1

Both pre-registered levers for L1 are now dead. The remaining lever with evidence is **C**
(`source_file` indexing): it changes spec 13.1 and still requires the operator's decision.
Pre-registration prepared: `docs/institutional/prereg-lever-c-source-file.md`.
