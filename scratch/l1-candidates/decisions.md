# K-1 candidate-source decisions — frozen before prototype measurement

Frozen: 2026-12-07T03:23:45Z. The four stores and
`results/diagnostics.jsonl` existed; no neighbour-augmented query had been run.
The unit test was RED (`3 failed`, pytest exit 1) because
`augment_with_direct_neighbours` did not exist.

## Observed evidence used for the decisions

- `seaborn-2848`: gold absent; 0/79 gold symbol nodes match; only generic path
  term `seaborn` matches (55 path-hit files); nine direct call/import source
  files are already baseline candidates.
- `xarray-4248`: gold absent; 6/61 gold symbol nodes match `variable`, but the
  node budget does not admit it; only generic path term `xarray` matches (124
  path-hit files); nine direct call/import source files are already baseline
  candidates.
- `seaborn-3010` and `xarray-5131`: gold is already a candidate and occurs in
  the untruncated response at file ranks 14 and 83. They are ranking misses,
  not candidate-generation misses, and must not be used to inflate the
  prototype's candidate-recovery count.

Existing physical evidence (sum of table + its indexes, measured with
`sqlite3.dbstat`): paths = 24,576 B on each store. Call/import evidence lives in
`graph_edges`: 753,664 B (seaborn-2848), 798,720 B (seaborn-3010),
1,597,440 B (xarray-4248), 1,785,856 B (xarray-5131). These are existing bytes,
not an incremental charge. The prototype writes no path, symbol, or edge row.

## Path-only class (b)

```
DECISION: do not prototype a whole-pool path matcher on this subset
GOOD (0-100): 22.00 — zero body bytes and zero incremental index bytes; the
          two absent golds have a path term in the issue.
BAD  (0-100): 82.00 — the terms are only `seaborn`/`xarray`; matching them
          admits 55/146 and 124/146 files, repeating the already-killed broad
          global-candidate mechanism without discriminating evidence.
Net: -60.00
Evidence: results/diagnostics.jsonl; candidate-generation-cycle2.md §5 (G killed)
Reversible: yes
KILL CRITERION: any path source that requires admitting >10% of the pool for
          either absent-gold instance is killed without a response-level run.
```

## No-symbol class (a) and structural class (c)

The one candidate source for both is a **direct file-level call/import
neighbour** of an already admitted, lexically matched file. For each new file,
its representative inherits the strongest source file's summed admitted-node
score; lever H then orders the augmented set. This is not the killed global
lexical pass: it reads only resolved `calls`/`imports` edges touching the
current candidate set.

```
DECISION: prototype direct call/import file-neighbour candidates
GOOD (0-100): 72.00 — both genuinely absent golds (2/2) have a one-hop witness
          from the existing candidate set; seaborn has no symbol evidence at
          all, so this tests a genuinely new channel. Existing edge storage
          means zero body bytes and zero incremental evidence bytes.
BAD  (0-100): 34.00 — expanding all direct neighbours can add irrelevant files,
          response tokens and local ranking work; inherited scores can displace
          an existing hit. The subset has only four instances and no statistical
          claim is licensed.
Net: +38.00
Evidence: results/diagnostics.jsonl graph_baseline_witness and physical_bytes;
          LEDGER L-017/L-023
Reversible: yes (scratch only)
KILL CRITERION: kill unless BOTH absent-gold instances become candidates AND
          pooled recall@10 rises from 0/4 to at least 2/4, with no loss on the
          two ranking-only instances. Also kill on any new index/body bytes,
          any response truncation, mean tokens >25% above baseline, or median
          paired query latency >2.0x baseline (three warm reads per variant,
          interleaved in one serial window). Do not relax any criterion after
          seeing the result.
```

## Genuine semantic gap (d)

No selected instance is class d: every absent gold has a direct structural
witness. The only zero-body-byte fallback would be same-directory sibling
fanout from `paths`; it has no query-specific evidence and was not prototyped.

```
DECISION: reject sibling fanout for unobserved class d
GOOD (0-100): 10.00 — uses existing paths and could accidentally include a file.
BAD  (0-100): 75.00 — no semantic evidence, unbounded precision cost, and no
          observed class-d instance on which to justify it.
Net: -65.00
Evidence: diagnostics contain zero class-d instances; global all-file candidate
          expansion was already killed in candidate-generation-cycle2.md §5.
Reversible: yes
KILL CRITERION: no class-d evidence, no prototype.
```
