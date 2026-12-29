# Cycle 4 pre-registration — K-1 and K-2

**Frozen:** 2026-12-07T03:40:43Z, before either cycle-4 variant was executed.
**Authority:** `docs/plans/LEVEL-LOOP-V4.md` §3 and §5; LEDGER L-017…L-028.
**Scope:** SWE-bench-Lite file localization only. No threshold, schema, store, source-text, or opponent change; no commit.

## Common design

- **sample_size: 36**
- **seed: 20261129**
- **sample_digest: 4bd7e6ae0956556cb262319e2ed920a62939852a0176c75488fc0e9f644f9a9b**
- Sample: exactly the IDs in `bench/institutional/results/swebench-run1/manifest.json`; query prefix 512 characters; file top-10.
- Reference KYC baseline: the current H-enabled implementation, required to reproduce run-2 KYC top-10 on every answered instance. Run-1 graphify/codegraph raw rows are the only opponent rows. The paired opponent denominator remains n=35; `sympy__sympy-24066` is excluded from opponent pairing because run-1 did not produce a complete three-product cell. Per-lever KYC tables report all 36 cells and mark a failed cell rather than dropping it silently.
- Each lever is measured independently against the same baseline, never as a combined A+B variant. Query order is serial and warm, three interleaved AB/BA reads per variant. Deterministic ranks are required on every repetition.
- Metrics per instance: gold rank, recall@10, reciprocal rank, response estimated tokens, truncation, warm latency, candidate membership/recovery (A), added/replaced files (A), and rank-1/name-hint guards (B). Pooled: recall@10, MRR@10, MRR|baseline-found, per-repository MRR, name-hint and no-name MRR, token delta, latency, artifact/source-evidence bytes.
- **artifact bytes:** query-time views must add 0 store/projection bytes and 0 source-body bytes. Any delta is explicitly reported and fails both levers.
- Shipping requires every hard gate plus the stated quality improvement. A failed hard gate means **killed**, irrespective of an MRR gain. An unchanged or negative quality result is not shipped even if every guard passes.

## Lever A / K-1 — bounded replacement by direct call/import neighbours

### Frozen mechanism

1. Read only existing resolved `calls`/`imports` edges and existing node paths. Project them to an undirected file adjacency; no source file is opened and no store text is added.
2. A source file must already be an admitted lexical candidate. For each absent direct neighbour, inherit the strongest admitted source file's summed lexical score. Choose at most **N=8** distinct new file candidates, ordered by inherited score descending then path ascending.
3. New files **replace** the same number of lowest-scoring existing file candidates (unranked files score zero; ties by reverse baseline order then path, with path ascending as the final deterministic key). Never append. The number of candidate files after replacement is no greater than baseline.
4. Emit the new file's deterministic best existing symbol representative and rerun the existing H aggregation. Baseline rank/order, traversal caps, token budget, and all other ranking rules are unchanged.

### Hard gates and decision

| Gate | Pass requirement | Failure action |
|---|---|---|
| candidate value | at least 1 baseline-absent gold becomes a candidate; pooled recall@10 strictly increases | kill if no recovery or no pooled recall gain |
| per-instance recall | recall@10 never falls on any of the 36 instances | kill on first fall; report all cells |
| truncation | no Lever-A response truncates on any measured repetition | kill |
| tokens | every instance's A estimated tokens ≤ 105% of its paired baseline | kill on any breach |
| bytes | 0 new artifact/source-evidence/source-body bytes | kill on any delta |
| determinism | identical ranks/tokens/truncation across three reads | kill on drift |
| latency | report per-instance median and pooled median; no latency threshold is invented | descriptive only |

```text
DECISION: build and measure at most eight direct neighbours by replacement, not append
GOOD (0-100): 74.00 — the prior append prototype recovered 2/2 genuinely absent golds and moved recall 0/4→2/4 using existing edges; replacement plus N=8 directly targets its failure mechanism.
BAD  (0-100): 43.00 — the prior response cost was +39.1709% and one instance truncated 3/3; inherited scores can also displace existing hits, so per-instance recall is a hard gate.
Net: +31.00
Evidence: docs/institutional/k1-candidate-research.md §3–§4; LEDGER L-027.
Reversible: yes — independently selectable query variant; no schema or artifact change.
```

## Lever B / K-2 — guarded path/name evidence for weak-symbol files

### Frozen mechanism

1. Reuse only the existing `code://` path and existing node labels. Tokenization is the existing `query_terms`/`normalize_term` machinery. No docstring, signature, source body, model, or new stored text.
2. **The current rank-1 file is always pinned.** No rank-1 item can move; this is a gold-independent structural guard, not gold leakage.
3. If the query contains the basename stem or full suffixless path of any current top-10 file (exact normalized token/sequence match), leave that instance's whole ranking unchanged. This freezes explicit name/path-hint cases rather than retuning against gold.
4. For ranks 2…10, compute distinct query/path term overlap and distinct query/existing-symbol-label overlap. Symbol evidence is **weak** exactly when the path-overlap count is greater than the symbol-label-overlap count. Only weak files receive a rerank score, equal to their path-overlap count; all other files receive zero. Sort ranks 2…10 by score descending, then baseline rank ascending. Candidates and response bytes are unchanged.

### Hard gates and decision

| Gate | Pass requirement | Failure action |
|---|---|---|
| quality | pooled MRR@10 strictly increases and MRR|baseline-found does not decrease | do not ship; kill if any hard guard also fails |
| rank-1 guard | every baseline rank-1 gold remains rank 1; structurally, every baseline rank-1 file remains pinned | kill on any demotion |
| name-hint subset | name-hint MRR@10 does not decrease | kill on any decrease |
| candidate/bytes | identical candidate files and response tokens; 0 artifact/source-evidence/source-body delta | kill on any delta |
| per-repo/no-name | report all cells; no hidden averaging | descriptive except where a hard gate fails |
| determinism | identical ranks across three reads | kill on drift |

```text
DECISION: test path/name evidence only where path evidence exceeds existing symbol-label evidence, with rank-1 and explicit-hint freezes
GOOD (0-100): 68.00 — the unguarded path control gained +0.066468 MRR and +0.113946 MRR|found with 0 new source bytes and 0.244899 ms median rerank cost; the new guards address its two observed regressions without gold-dependent branching.
BAD  (0-100): 38.00 — the control demoted three rank-1 golds and reduced name-hint MRR 0.472222→0.333333; guarding those cases can also remove all useful movement and leave an inert lever.
Net: +30.00
Evidence: docs/institutional/k2-ranking-research.md §4–§5; LEDGER L-028.
Reversible: yes — independently selectable rerank over existing candidates; no schema or artifact change.
```

## Definition of done and review

- Pre-registration mtime/content hash is recorded in the measurement manifest before the first variant row.
- Focused tests first fail for the missing behavior, then pass; `ruff` and `pyright` cover every touched source/test file.
- `docs/institutional/cycle4-results.md` contains per-lever gate tables, per-instance and pooled raw-derived numbers, test counts, byte deltas, and one verdict each: **shipped / killed / indeterminate**.
- Out of scope: opponent reruns, new samples, threshold edits, new source channels, combined A+B tuning, commits, and any CLOSED-WON claim.
