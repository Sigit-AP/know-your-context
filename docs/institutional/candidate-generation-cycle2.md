# Candidate generation, cycle 2 — the funnel, the decision, the prototype

Status: **measurement only. No product change, no commit, no threshold moved.**
Read-only on `src/`; every prototype lives in `scratch/candidate-proto/`.
Binding: `docs/plans/LEVEL-LOOP-V4.md` §3–§5, `docs/frameworks/LEDGER.md`
L-017…L-020, `.superpowers/finish-loop/LOOP-V4-STATE.json`.

Cycle-2 question as posed: *why does the gold file not become a KYC candidate on
repo-scale trees — the 128-node traversal window, or the primary-root gate at
`service.py:1172`?*

Measured answer: **neither.** The gate blocks 0–1 lexical hits in five instances
and disabling it reproduces the shipped ranked list exactly. The traversal
window is not 128 nodes wide — it is cut by `max_edges` at depth 2 and reaches
1–15 nodes (0–14 files). The real defect is one layer later: the collapse emits
files in **first-occurrence node order**, which discards the file's aggregated
lexical evidence. Fixing the collapse alone (variant `H`, shipped seed budget
untouched) moves recall@10 from 0/5 to 2/5, MRR@10 from 0.000 to 0.300, and
**reduces** tokens 34 % — while every candidate-set expansion measured here
(`B`, `E`, `F`, `G`) adds nothing on top.

## §0. Decision block — recorded before the prototype was measured

Timestamp: **2026-11-30T03:19:00Z**. `probe.py` variant `G_filescore` was first
read at 03:24Z. Step-1 funnel numbers cited here were measured 02:40–03:13Z.

```
DECISION: replace the node-order candidate collapse with a global lexical pass
          that admits one node per file and orders files by aggregated idf score
GOOD (0-100): 62.00 — the gold file moves from first-occurrence rank 12/28/84/98
          to aggregated-score rank 4/1/30/80 on the four instances where the gold
          has any lexical hit at all (pallets/flask, psf/requests,
          pydata/xarray, sphinx-doc/sphinx). Two of those four land inside
          top-10 where KYC currently scores 0.00: +40 points of recall@10 on a
          five-instance failing subset that currently scores 0/5.
          Evidence: scratch/candidate-proto/rank-ceiling.jsonl
          (file_rank_first_occurrence vs file_rank_sum_score), §3 table.
BAD  (0-100): 41.00 — the candidate node count grows from 36–138 to 88–327 and the
          response grows with it: xarray already returns 122 candidate nodes at
          7,524 of the 8,192-token budget (91.8 %), sphinx has 327 lexical-hit
          files against a 146–514-file pool, and warm latency rises from
          28–73 ms to 68–775 ms. On xarray (rank 30) and sphinx (rank 80) the
          gain does not reach top-10, so the whole cost is paid for a coin flip;
          a lexical pass can never reach the gold file when the issue text
          shares **no** term with it (mwaskom/seaborn: 0 hit nodes on the gold
          file out of 105 lexical hits).
          Evidence: §3 funnel table, §4 variant table.
Net: GOOD − BAD = +21.00
Reversible: yes (src untouched; the change is one ordering function)
KILL CRITERION (declared here, before measurement): the lever survives only if
          recall@10 on the measured instance set rises by ≥ 0.20 absolute
          (from 0/5 toward the ≥ 3/5 that the graphify gap of
          0.4286 → 0.6857, +0.2571, requires) AND MRR@10 rises by ≥ 0.10 on the
          same instances. Any result below that kills the lever and it is
          recorded as a lesson; no threshold is moved to rescue it.
```

### Two corrections, recorded not retrofitted

1. **File mapping.** The ranks quoted above (`4/1/30/80`) came from the first
   `rank_ceiling.py` run, whose node→file map used only `nodes ⋈ symbols ⋈
   paths`. File-branch nodes carry no symbol row, so that map under-counted the
   traversal window's files. §3 recomputes with `code://` provenance added.
2. **Harness bug in the prototype, found at 03:52Z.** The first `G` run scored
   *every* lexical hit when ordering files, including nodes that were never
   admitted to the candidate set — so `G` was measuring an unbounded pass dressed
   as a file pass, and `H` (intended as the aggregation isolation) was
   contaminated by the same loop. With the admission filter in place (§4.1),
   `G` degrades and `H` improves. **The kill in §5 is based on the corrected
   run**; the earlier reading is discarded, not averaged.

## §1. Instance set — which, and why not twelve

Twelve instances (one per repository) were attempted. The product's own
whole-tree ingest is the cost — 15 s at 83 files, 216 s at 514, 362 s at 894,
1,133 s at 724 — and it, not the measurement, decided the set. **Five instances
across five repositories were probed to completion**; matplotlib reached the
funnel stage only; the rest did not finish inside the cycle.

| qid | repo | `.py` files | projection nodes | ingest s | gold | stage reached |
|---|---|---|---|---|---|---|
| `pallets__flask-5063` | pallets/flask | 80 | 2,506 | 19.8 | `src/flask/cli.py` | full (A–H) |
| `psf__requests-2674` | psf/requests | 83 | 1,769 | 15.1 | `requests/adapters.py` | full (A–H) |
| `mwaskom__seaborn-2848` | mwaskom/seaborn | 146 | 4,126 | 56.2 | `seaborn/_oldcore.py` | full (A–H) |
| `pydata__xarray-4248` | pydata/xarray | 146 | 7,063 | 157.5 | `xarray/core/formatting.py` | full (A–H) |
| `sphinx-doc__sphinx-8273` | sphinx-doc/sphinx | 514 | 11,919 | 215.9 | `sphinx/builders/manpage.py` | full (A–H) |
| `matplotlib__matplotlib-23964` | matplotlib | 894 | — | 362.3 | `lib/matplotlib/backends/backend_ps.py` | funnel + A/B/C only |
| `pytest-dev__pytest-7168` | pytest-dev/pytest | 207 | — | 150.4 | `src/_pytest/_io/saferepr.py` | ingest only |
| `scikit-learn__scikit-learn-14092` | scikit-learn | 724 | — | 1,132.9 | `sklearn/neighbors/nca.py` | ingest only |
| django / astropy / pylint / sympy | — | 899–2,574 | — | — | — | not measured |

Every probed instance is a **run-1 failure** (gold outside KYC's top 10), so this
measures the miss mechanism, not the 42.9 % that already hit. The 36-instance
re-measure is explicitly withheld (§5).

## §2. Funnel per instance

All columns measured on the store the product built
(`scratch/candidate-proto/rank-ceiling.jsonl`, `results/*.json`).

| qid | files in pool | nodes | depth-2 window (nodes/files) | window guard | deep window d6/e4096 | lexical hits (nodes/files) | gate-blocked hits | gold nodes hit | gold's best node rank | seed budget | A: candidate files | A: gold file rank |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `flask-5063` | 80 | 2,506 | 10 / 9 | `max_edges` | 1,024 / 80 | 148 / 61 | 0 | 5 | 16 | 128 | 54 | **12** |
| `requests-2674` | 83 | 1,769 | 15 / 14 | `max_edges` | 1,024 / 83 | 78 / 34 | 0 | 9 | 56 | 128 | 36 | **28** |
| `seaborn-2848` | 146 | 4,126 | 5 / 4 | `max_edges` | 145 / 144 | 105 / 82 | 0 | **0** | — | 128 | 80 | absent |
| `xarray-4248` | 146 | 7,063 | 6 / 5 | `max_edges` | 86 / 85 | 696 / 121 | 0 | 6 | **158** | 128 | 79 | absent |
| `sphinx-8273` | 514 | 11,919 | 1 / 0 | `max_edges` | 191 / 190 | 1,863 / 330 | 1 | 7 | **138** | 128 | 97 | absent |
| `matplotlib-23964` | 894 | — | 1 / 0 | `max_edges` | — | 4,683 / 877 | — | — | — | 128 | — | — |

*Candidate files* is the shipped candidate set after the adapter's node→file
collapse; *gold file rank* is its position in that collapsed list — the **full**
list, not the k-truncated one the metric records.

**Measurement correction to the run-1 fact.** Run 1 stored `ranked[:k]` with
k = 10 (`bench/institutional/runner.py:326`), so its recorded list lengths are
exactly {0, 3, 10} and `gold anywhere` could not differ from `gold in top-10` —
the two statistics were the same by construction. "Gold absent from the
candidate set" was inferred, not observed. On the full list the gold is
*present* in 2 of 5 misses (12th, 28th) and absent in 3. That distinction is the
finding: two misses are ordering misses inside a candidate set that already
holds the gold.

## §3. Which constraint binds

### 3.1 The primary-root gate (`service.py:1172`) is inert on this corpus

| variant | gold file rank (flask / requests / seaborn / xarray / sphinx) | tokens | latency |
|---|---|---|---|
| A baseline (gate on) | 12 / 28 / absent / absent / absent | 5,512–7,958 | 18–58 ms |
| C gate off | **12 / 28 / absent / absent / absent** | identical | identical |

`gate_blocked_hits` = 0 in four instances, 1 in sphinx; `primary_root_of`
returned one root for every hit in four instances (two in sphinx). A whole-tree
ingest attributes every code node to a single primary domain, so the gate has
nothing to exclude. **Hypothesis falsified.** It is a defensible guard for
multi-domain stores and worthless as an explanation of the L1 miss.

### 3.2 The "128-node window" is not a 128-node window

Traversal is BFS at `depth=2` with `max_edges=256`. It exhausts the **edge**
budget on branch→file edges before the node budget matters: `guards_hit` is
`['max_edges']` in all six instances, and the window holds 1–15 nodes.
Raising `max_nodes` to 1024 (the contract ceiling) leaves `window_nodes`
unchanged and does not move the gold by one position:

| variant | window nodes (flask/requests) | gold rank | tokens | latency | truncated |
|---|---|---|---|---|---|
| A `max_nodes=128` | 10 / 15 | 12 / 28 | 7,958 / 5,512 | 27 / 18 ms | no |
| B `max_nodes=1024` | **10 / 15** | **12 / 28** | 8,180 / 5,512 | 299 / 41 ms | yes / no |

On xarray, sphinx and matplotlib, variant B does not merely fail to help — it
**fails typed**: `MetadataExceedsBudget: mandatory metadata alone needs 8,458
tokens over the 8,192-token budget` (xarray), `12,070` (sphinx), `11,911`
(matplotlib). `node_versions` is O(candidates), so every extra seeded node is
charged to the response. Variant D (window + gate at once) fails the same way at
8,458 and 21,626 tokens. The window lever is not only inert on the metric, it is
destructive above 146 files.

### 3.3 What binds: a node-denominated seed budget, then the collapse order

`_ordered_candidates` spends `request.max_nodes` (128) on **node** hits while the
metric is over **files**. A tree has ~25–40 nodes per file, so 128 node seeds
cover 36–97 files — and the gold's best-ranked node can sit past the budget
entirely: rank 158 (xarray), 138 (sphinx), 16 (flask), 56 (requests). Two of
five misses are therefore coverage misses.

Once the gold *is* a candidate, the ordering wastes it: the collapse emits files
in first-occurrence node order, so a file supported by five nodes ranks no
better than by its best single node. Ranking the same hits by summed idf per
file:

| qid | first-occurrence rank (shipped) | max-score rank | **sum-score rank** |
|---|---|---|---|
| flask | 12 | 10 | **6** |
| requests | 31 | 31 | **1** |
| xarray | 85 | 96 | **31** |
| sphinx | 107 | 102 | **80** |
| seaborn | — | — | — (gold has no hit) |

Two footnotes so the two tables cannot be read as contradicting each other:
this table ranks the gold among **hit files only**, i.e. it is the ceiling a
pass that admitted every hit file would reach, and it is computed from the index
without the window candidates (`rank_ceiling.py`). The shipped rank in §2 (e.g.
requests 28) comes from the full candidate collapse including window-contributed
files, and is therefore a little better than the ceiling's first-occurrence
number (31). Both agree on the conclusion: first-occurrence order sits far
outside top-10, aggregated order does not.

And seaborn is a third, irreducible class: the gold file shares **no index term
with the issue text** (0 of 79 gold nodes matched, of 105 lexical hits in the
tree). 1 of 5 misses — consistent with the 23 % of issue texts that name the
gold — is unreachable by any lexical candidate generation, window or gate
change. Only a structural or embedding channel reaches it, and that is a
different lever with its own price (L-017 territory).

## §4. Prototype

### 4.1 Variants

| name | gate | seed budget | candidate set | ordering | emitted |
|---|---|---|---|---|---|
| `A_baseline` | on | 128 nodes | window + 128 seeded | first occurrence | all nodes |
| `B_window1024` | on | 1024 nodes | window 1024 + seeds | first occurrence | all nodes |
| `C_gateoff` | off | 128 nodes | window + seeds | first occurrence | all nodes |
| `D_global_nodes` | off | unbounded | window 1024 + every hit node | first occurrence | all nodes |
| `E_filepass` | off | unbounded | every hit file (1 node each) | first occurrence | one per file |
| `F_allfiles` | off | unbounded | **every file in the projection** | first occurrence | one per file |
| `G_filescore` | off | unbounded | every hit file (1 node each) | **aggregated idf** | one per file |
| `H_agg_cap128` | on | **128 nodes** | window + 128 seeded | **aggregated idf** | one per file |

`G` is the lever as pre-registered in §0. `H` is the aggregation change alone at
the shipped seed budget — found only after the harness bug in §0 correction 2,
so it is reported as an **unregistered probe**, not as the declared lever.

### 4.2 Per instance — `pos` is the gold file's rank, `R@10` is 1 iff `pos ≤ 10`

| qid | A | B | C | E | F | G (declared lever) | **H (aggregation only)** |
|---|---|---|---|---|---|---|---|
| flask | 12 / 0.000 / 7,958 | 12 / 0.000 / 8,180 | 12 / 0.000 / 7,958 | 12 / 0.000 / 4,770 | 12 / 0.000 / 5,737 | 10 / 0.100 / 4,271 | **2 / 0.500 / 4,024** |
| requests | 28 / 0.000 / 5,512 | 28 / 0.000 / 5,512 | 28 / 0.000 / 5,512 | 28 / 0.000 / 3,733 | 28 / 0.000 / 6,230 | 28 / 0.000 / 3,143 | **1 / 1.000 / 3,142** |
| seaborn | absent / 0 / 6,569 | absent / 0 / 6,569 | absent / 0 / 6,569 | absent / 0 / 5,423 | 123 / 0 / 8,158 | absent / 0 / 5,139 | absent / 0 / 5,139 |
| xarray | absent / 0 / 7,784 | **ERROR** 8,458 tok | absent / 0 / 7,784 | 85 / 0 / 7,524 | 85 / 0 / 8,148 | 96 / 0 / 7,472 | absent / 0 / 5,159 |
| sphinx | absent / 0 / 7,514 | **ERROR** 12,070 tok | absent / 0 / 7,470 | absent / 0 / 8,183 | absent / 0 / 8,159 | absent / 0 / 8,181 | absent / 0 / 5,877 |
| matplotlib | (funnel only) | **ERROR** 11,911 tok | — | — | — | — | — |

Cells are `gold rank / RR / response estimated_tokens`.

### 4.3 Pooled on the five fully probed instances

| variant | recall@10 | MRR@10 | mean tokens | median latency | max latency |
|---|---|---|---|---|---|
| A baseline | 0.000 | 0.000 | 7,067 | 27.0 ms | 58.1 ms |
| G declared lever | 0.200 | 0.020 | 5,641 | 31.2 ms | 2,238.0 ms |
| **H aggregation only** | **0.400** | **0.300** | **4,668 (−34 %)** | **21.0 ms** | **47.7 ms** |

Same instances, same queries, same stores, paired. `H`'s MRR is
`0.300 = (0.500 + 1.000 + 0 + 0 + 0)/5`: requests ranks the gold **first**,
flask **second**.

Before → after, `A` → `H`, on the same five instances:

| quantity | before (A) | after (H) | delta |
|---|---|---|---|
| recall@10 | 0.000 | 0.400 | **+0.400** |
| MRR@10 | 0.000 | 0.300 | **+0.300** |
| mean response tokens | 7,067 | 4,668 | **−2,399 (−34.0 %)** |
| median latency | 27.0 ms | 21.0 ms | −6.0 ms (−22.2 %) |
| max latency | 58.1 ms | 47.7 ms | −10.4 ms (−17.9 %) |
| truncated responses | 0 / 5 | 0 / 5 | — |
| artifact bytes | 0 | 0 | 0 |

### 4.4 The mechanism that separates G from H (the actual lesson)

`G` deduplicates to one node per file *before* scoring, so a file with nine
supporting hit nodes is scored on one of them. `H` keeps every admitted node for
scoring and emits one node per file afterwards. On requests the gold file has 9
hit nodes whose best single node ranks 56th; that is why `G` leaves it at 28
while `H` puts it first. **File-level aggregation needs the node-level evidence
it is aggregating; dedupe-first destroys it.** That is the difference between
"widen the candidate set" (adds 0) and "use the evidence already admitted"
(adds 2/5), and it is worth a ledger entry.

### 4.5 Cost — measured, not estimated

- **Tokens fall 34 %**: one node per file is emitted instead of every candidate
  node (flask 138 → 63 emitted nodes, tokens 7,958 → 4,024).
- **No truncation**: `H` stays at 4,024–5,877 of the 8,192 budget on all five
  instances (`truncated=False`), so the gold is never dropped by the trim.
  `G` truncates on sphinx (8,181) and lands at 2,238 ms there.
- **The prototype's worst-case latency is not the candidate work.** Same
  instance, same candidate set, budget raised so nothing is trimmed:

  | sphinx, variant G | latency | results | tokens | truncated |
  |---|---|---|---|---|
  | budget 8,192 (shipped) | **2,478 ms** | 90 | 8,177 | yes |
  | budget 65,536 (no trim) | **82 ms** | 330 | 18,347 | no |

  The cost is the trim loop at `service.py:1321-1353`: it drops one result per
  iteration and re-estimates the whole canonical payload each time, so trimming
  330 results to 90 is ~240 full re-serialisations. `H` never grows the
  candidate set, so it never pays this; `G` does.
- **Artifact bytes: unchanged.** The scores are already in the index; nothing is
  written. This is what distinguishes the lever from the body-index lever L-017
  rejected.

## §5. Verdict against the kill criterion

Declared: recall@10 ≥ +0.20 absolute **and** MRR@10 ≥ +0.10 on the measured set.

- **`G`, the lever as pre-registered: KILLED.** Measured +0.20 recall@10 but
  **+0.020 MRR@10** — an order of magnitude below the declared floor, and it
  costs a 42× latency outlier and truncation on the 514-file instance. The
  candidate-set expansion bought nothing: `E` (coverage only) moves recall@10 by
  exactly 0.00 on all five instances, and `F` (every file in the projection)
  moves it by 0.00 as well. Recorded as a lesson; not to be re-run with a
  different seed.
- **`H`, aggregation at the shipped budget: passes the same criterion**
  (+0.40 recall@10, +0.30 MRR@10, −34 % tokens, latency unchanged or better) —
  but it is a **different lever** from the one §0 scored, discovered after the
  harness correction. Per §4 anti-silly-loop, it must get its own decision block
  and its own pre-registration before it is measured on 36 instances. It is not
  licensed to inherit this cycle's kill criterion by convenience.

**Do not run the full 36 yet.** What would license it: a decision block for `H`
written first, then the same five-instance measurement under it (already
available as the baseline for comparison), then the 36-instance run. Projecting
"2 of 5 misses converted" onto run 1's 20 misses would give recall@10
`0.4286 → ~0.66` against graphify's 0.6857 and MRR `0.2004 → ~0.29` against
0.3765 — **arithmetic on an assumption, not a measurement**, and the MRR
projection still loses to graphify. The 36-instance run is the only thing that
settles it, and it should be commissioned only against `H`, not `G`.

## §6. Smallest product change `H` would require (not implemented)

1. `src/know_your_context/service.py::KnowledgeService._ordered_candidates`
   (≈L1140–1190). Keep the candidate set exactly as it is — same window, same
   128-node seed budget, same `primary_root_of` skip. Replace only the final
   ordering: group admitted nodes by `code://` path, score each file by the sum
   of its nodes' index scores, emit the file's best-scoring node first (one node
   per file), then the unranked remainder in the existing evidence order. ~30
   lines, one function, no new field, no schema change.
2. Nothing else is required for `H`. The trim-loop fix
   (`service.py:1321-1353`, binary search over prefix length) is **only** needed
   if a later lever grows the candidate set; `H` lowers node count, so it is
   deferred, not bundled.
3. `bench/institutional/runner.py::KycAdapter.query` (L272–326) — record the
   **full** collapsed list in the raw row (the metric still uses `[:k]`), so
   "gold anywhere" is measured instead of being identical to "gold in top-10"
   by construction. Measurement-only change to the instrument, no product code.

Files that would **not** change: ingest, projection, artifact layout, token
estimator, `QueryRequest`, every threshold.

## §7. Reproduction

```bash
cd /root/know-your-context
.venv/bin/python scratch/candidate-proto/ingest_one.py <qid>       # one store
.venv/bin/python scratch/candidate-proto/probe.py <qid>           # A-H
.venv/bin/python scratch/candidate-proto/run_subset.py <qid>      # A / G / H only
.venv/bin/python scratch/candidate-proto/rank_ceiling.py <qid>    # funnel + rank ceilings
.venv/bin/python scratch/candidate-proto/check_fidelity.py        # A == run 1 top-10
.venv/bin/python scratch/candidate-proto/aggregate.py             # §2/§4 tables
.venv/bin/python scratch/candidate-proto/trim_cost.py <qid>       # trim-loop cost
```

**Fidelity gate:** variant `A` reproduced run 1's recorded ranked list **10/10
identical on all five instances** (`check_fidelity.py`). `A` is the shipped
`_ordered_candidates` with counters added, so the harness is the instrument —
the only thing this document changes is what it observes.

Artifacts: `scratch/candidate-proto/results/<qid>.json` (A–H, full lists),
`results-subset/<qid>.json` (A/G/H after the admission fix),
`rank-ceiling.jsonl`, `ingest-log.jsonl`, `probes3.log`, `probes4.log`.

No commit, no `src` edit, no threshold change, no full run.