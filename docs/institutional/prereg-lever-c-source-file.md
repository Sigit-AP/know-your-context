# Pre-registration — lever C: index the existing `source_file` field

**Frozen:** 2026-12-27T—Z, before any lever-C full measurement exists.
**Status of the contract change this lever needs:** **pending operator decision (blocker class B).**
This pre-registration is prepared so that, once the decision is made, the measurement can run
without redesign.

Authority: `docs/plans/LEVEL-LOOP-V4.md` §3, §4, §5.
Evidence: `docs/frameworks/records/decision-source-file-index.json`.

## 1. The mechanism under test

| fact | value |
|---|---|
| projection nodes carrying `source_file` | 29,756 / 29,756 (astropy-12907) |
| distinct `source_file` values | 911 |
| does `LexicalIndex.from_graph_nodes` read it | **no** — "deliberately never read" |
| node `file:` id present in projection | 0 |
| node id of a symbol | hash (`function:4c0525…`) |

So a query that names a file has no indexed field to match. Measured: **6 of 35** queries name
the gold basename verbatim; **3 of those 6** still fail to return the file.

## 2. Change proposed (exactly one field, one slot)

Add `source_file` tokens to the **existing** `summary` field slot in
`LexicalIndex.from_graph_nodes`:

```
terms = set(tokenize(label)) | set(tokenize(source_file))
"summary": frozenset(terms)
```

No new field, no new bit, no schema change, **0 artifact bytes** (the value is already in
every projection node).

## 3. Gates (each must pass; any failure = KILLED)

| # | Gate | Requirement |
|---|---|---|
| G1 | artifact bytes | delta exactly **0** |
| G2 | per-instance recall@10 | must **never fall** on any of the 36 |
| G3 | pooled MRR@10 | strictly **increases** |
| G4 | name-hint subset (queries naming the gold) | MRR must **increase** |
| G5 | determinism | identical results across 3 reads |
| G6 | contract test | `tests/test_retrieval.py::test_ranking_ignores_provenance_and_source_paths` must be **rewritten** to encode the new decision, not deleted |
| G7 | suite | full institutional suites pass |

## 4. Decision block (§5)

```
DECISION: index source_file into the summary field slot
GOOD (0-100): 78.00 — 0 artifact bytes; targets the 6 queries that name the file
                       (3 currently fail), the easiest cases in the sample
BAD  (0-100): 40.00 — changes spec 13.1 (paths contribute zero relevance);
                       911 paths over 29,756 nodes can dilute IDF and pull whole
                       directories; a pinned contract test must be rewritten
Net: +38.00
Reversible: yes — one function, one field slot; no schema, no artifact
KILL CRITERION: per-instance recall falls on any instance, or MRR does not rise,
                or the name-hint subset regresses, or artifact delta != 0
```

## 5. Sample and metrics

Same frozen sample as cycles 1–4: **N=36**, seed 20261129, digest
`4bd7e6ae0956556cb262319e2ed920a62939852a0176c75488fc0e9f644f9a9b`.
Paired n=35 against run-1 opponents. Metrics: MRR@10, recall@10, MRR|found, name-hint
substring, per-repo breakdown, artifact bytes (`dbstat` + file bytes), token count, truncation.

## 6. What this pre-registration does NOT license

- It does not authorise the contract change. That is the operator's call (class B).
- It does not license any claim about the remaining 30 instances from the prototype.
- It does not change any other field, weight, or threshold.
