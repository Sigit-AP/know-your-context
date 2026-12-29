# Name anchor (lever H) — implementation notes

Code: `src/know_your_context/name_anchor.py`, wired in
`service._ordered_candidates` (after `_aggregate_candidates`).
Tests: `tests/test_name_anchor.py` (12).
Decision record: `docs/frameworks/records/decision-name-anchor.json`.
Measurement: `docs/institutional/lever-h-{results,comparison}.md`.

## What it does, in one paragraph

When the query text contains an identifier verbatim — exact case, at least 4
characters, CamelCase or snake_case — and that label appears as a label in
**exactly one file** of the active snapshot, and the node is not in a test path,
the highest-ranked such node is moved to the front of the candidate order. At
most one node is promoted. The index is not touched, the candidate set is not
changed, no artifact byte is written.

## Why it exists (measured, not assumed)

26 of 30 queries that do not name the gold file name a symbol that lives inside it.
The index already finds that symbol (django-11049: `DurationField` is lexical hit
#6) but `_aggregate_candidates` sums node scores per file, so a 649-node test file
with many weak hits outranks the 345-node file holding the exactly-named symbol.
The gap was ordering, not indexing.

## The four levers that failed before it (all pre-registered, all killed)

| lever | change | measured | why killed |
|---|---|---|---|
| C | index `source_file` into the summary slot | MRR 0.2133 → 0.3281 | global IDF dilution; 4 recall losses |
| D | query-time basename boost | 5 probes | helps only when the query names a file |
| E | density / max aggregation | 2 variants | too noisy (sphinx-8801 1→35, requests-2674 1→30) |
| F | promote every exact label match | MRR +20.6% / +72.1% | 1 recall loss per sample; labels like `_plot` exist in 9 files |
| G | F + test-path prior | 24 cells clean, 67 replay 2 losses | still promoted labels that identify no file |
| **H** | G + label unique to one file | 24 fresh + 91 replay, **0 recall loss** | not killed; applied |

## Cost (measured on the 55,826-node django-11049 store)

- label census: **132 ms**, once per snapshot (memoized as
  `_Snapshot.label_file_counts`)
- query median: **39.2 ms** (was 193 ms with the uncached per-query census)

## Fidelity check on the applied code

Running `src/` (no monkey-patch) over the two measurement sets reproduces the
recorded lever ranks exactly: **24/24** on the held-out H sample and **91/91** on
the replay.

## Revert

Delete `src/know_your_context/name_anchor.py`, drop the `label_file_counts`
property and the `eligible`/`promote` block in `_ordered_candidates`, and remove
the import. `tests/test_name_anchor.py` goes with the module. No schema, no
migration, no artifact change either way.
