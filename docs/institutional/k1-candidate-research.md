# K-1 candidate research — why gold is absent, and a zero-body-byte prototype

**Status: measurement only; prototype KILLED by its pre-registered cost gates.**
No `src/` edit, commit, threshold change, or 36-instance rerun. Code and raw
artifacts live in `scratch/l1-candidates/`.

Binding: `docs/plans/LEVEL-LOOP-V4.md` §3/§5 and LEDGER L-017…L-026. Baseline is
SWE-bench-Lite run 2 (H installed), whose raw rows are top-10 truncated. Thus
“18 golds never become candidates” is **not established by run 2 itself**
(L-022). This cycle measures the untruncated response and captured candidate set.

## 1. Selected misses and coverage

Selection rule: every run-2 KYC top-10 miss whose accepted tree has at most 152
files. That yields exactly four instances, two seaborn and two xarray. This is
the complete small-tree subset, not a mechanism-selected sample. Flask and
requests have no run-2 misses after H, so adding them would measure hits rather
than misses.

| qid | files | gold | pool/tree digest | Why included | Coverage of the 18 misses |
|---|---:|---|---|---|---:|
| `mwaskom__seaborn-2848` | 146 | `seaborn/_oldcore.py` | `dbd37500661b…c171` | small-tree miss; no-name issue | 1/18 |
| `mwaskom__seaborn-3010` | 145 | `seaborn/_stats/regression.py` | `83ec2ef26152…c05` | small-tree miss; explicit-name contrast | 1/18 |
| `pydata__xarray-4248` | 146 | `xarray/core/formatting.py` | `39d50516d47c…f6f` | small-tree miss; no-name issue | 1/18 |
| `pydata__xarray-5131` | 152 | `xarray/core/groupby.py` | `2e8d27d72069…175` | small-tree miss; no-name issue | 1/18 |

Together they cover **4/18 (22.22%)** of the run-2 paired misses. All four
ingests accepted every offered file and exited 0. Ingest wall was
36.363/38.173/72.315/76.997 s respectively; raw records and command exits are in
`results/ingest.jsonl`.

## 2. Failure classification with per-instance evidence

The proposed labels overlap: (a) no matching symbol contains (b), and a file can
also satisfy structural (c). I therefore record every predicate and choose the
actionable class. A direct edge from an **already admitted symbol-matching file**
is the (c) test. A gold already in the captured candidate set is labelled
`outside-ranking`, not forced into “semantic gap” (d).

| qid | a: no symbol | b: path only | c: direct neighbour | d: none | Primary class | Evidence |
|---|---|---|---|---|---|---|
| `seaborn-2848` | **yes** | yes, weak | **yes** | no | **c** (a and b also hold) | **0/79** gold symbol nodes match. Only path term `seaborn`, shared by 55 files. **9** admitted source files have a direct edge. Witness: `seaborn/_core/scales.py` —`calls`→ gold. Gold absent from candidates/response. |
| `seaborn-3010` | no | no | no | no | **outside-ranking** | **10/10** gold symbols match (`polyfit`, `method`, `__call__`, `python`); best node rank **10**. Gold **is a candidate** and full-response file rank **14**. |
| `xarray-4248` | no | no | **yes** | no | **c** | **6/61** symbols match `variable`; best node rank **158**, beyond the 128-node seed budget. Path matches only `xarray` (124 files). **9** admitted direct sources. Witness: `xarray/coding/times.py` —`calls`→ gold. Gold absent from candidates/response. |
| `xarray-5131` | no | no | no | no | **outside-ranking** | **78/78** gold symbols match; best node rank **95**. Gold **is a candidate** and full-response file rank **83**. Path terms `groupby`, `xarray` are not a generation gap. |

Only **2/4** selected top-10 misses are actual candidate-generation misses. Both
are class c; one also has no symbol evidence. The other **2/4 are ranking
misses inside the existing candidate set**. No class-d instance occurs here.

Machine-readable evidence: `results/diagnostics.jsonl`, including query terms,
gold hit-node ranks, candidate membership, full-response ranks, direct source
paths, and witness edge kinds. The baseline top 10 reproduced run 2 exactly on
**4/4 instances × 3/3 measured reps**.

## 3. Candidate-source plan and measured evidence bytes

All evidence below already exists. `paths` logical payload and physical bytes
were measured from SQLite; physical sizes are `dbstat` table + its indexes. No
body bytes are read or added.

| qid | path payload B | `paths` physical B | call/import rows | `graph_edges` physical B |
|---|---:|---:|---:|---:|
| seaborn-2848 | 3,675 | 24,576 | 4,274 | 753,664 |
| seaborn-3010 | 3,668 | 24,576 | 4,620 | 798,720 |
| xarray-4248 | 3,939 | 24,576 | 9,757 | 1,597,440 |
| xarray-5131 | 4,117 | 24,576 | 10,998 | 1,785,856 |
| **total** | **15,399** | **98,304** | **29,649** | **4,935,680** |

`graph_edges` includes all relation kinds physically; the row count is the
call/import subset actually read. Existing bytes are the price of the evidence,
not a new charge from this prototype.

| Failure class | One candidate source and mechanism | Measured evidence cost | Pre-prototype decision score |
|---|---|---|---|
| **a — no symbol match** | Direct file-level call/import neighbour of an admitted lexical hit; representative inherits strongest source-file sum | seaborn-2848 graph evidence **753,664 B existing; 0 B incremental; 0 body B** | GOOD **72.00**, BAD **34.00**, Net **+38.00** |
| **b — path-only** | Match normalized directory/module/basename terms from `paths` | **24,576 B/store existing; 0 B incremental; 0 body B** | GOOD **22.00**, BAD **82.00**, Net **−60.00**: rejected without a query run because the observed matches are generic package terms covering 55/146 and 124/146 files |
| **c — structural neighbour** | Same direct call/import source as (a), restricted to neighbours of the current admitted hit files | two absent-gold stores: **753,664 + 1,597,440 B existing; 0 B incremental** | GOOD **72.00**, BAD **34.00**, Net **+38.00**; this is the implemented prototype |
| **d — genuine semantic gap** | Same-directory sibling fanout from `paths` | **24,576 B/store existing**, but no observed class-d case | GOOD **10.00**, BAD **75.00**, Net **−65.00**: no query-specific evidence and no observed case; not prototyped |

The full decision blocks were frozen at **2026-12-07T03:23:45Z**, before any
neighbour-augmented query, in `decisions.md` (sha256
`d91cc3d64a8a863028a611f4fb3f6995b007276a5b64c15c36722600a25151ef`).

### Pre-registered kill criterion for the implemented source

Require both absent golds to become candidates and recall@10 to reach at least
2/4, with no top-10 loss. Also kill on any new index/body bytes, any truncation,
mean tokens >25% above baseline, or pooled median warm latency >2.0× baseline.
Three warm measured reads per variant were interleaved AB/BA in one serial
window. No criterion was relaxed after measurement.

## 4. Prototype

`candidate_proto.py` aggregates the admitted lexical score per source file,
adds one deterministic representative for each direct file-level call/import
neighbour not already admitted, and gives it the strongest source file's score.
Lever H then aggregates/orders the augmented set. It does not perform the killed
global lexical pass and never opens source bodies.

TDD evidence: before implementation,
`pytest -q scratch/l1-candidates/test_candidate_proto.py` reported **3 failed,
pytest exit 1** (`candidate source is not implemented`). After the minimal
implementation: **3 passed, exit 0**.

### Per-instance result

Values are deterministic across three reps; latency is the per-instance median.

| qid | gold candidate before → after | files added | gold file rank before → after | tokens before → after | median ms before → after | neighbour truncated |
|---|---|---:|---|---|---|---|
| seaborn-2848 | absent → **present** | 36 | absent → **5** | 5,259 → 7,101 | 19.444 → 25.979 | 0/3 |
| seaborn-3010 | present → present | 34 | 14 → **38** | 4,977 → 6,744 | 120.359 → 139.129 | 0/3 |
| xarray-4248 | absent → **present** | 52 | absent → **6** | 4,938 → 7,767 | 35.231 → 55.274 | 0/3 |
| xarray-5131 | present → present | 41 | 83 → **124** | 6,222 → 8,165 | 148.793 → 293.046 | **3/3** |

### Pooled before/after

| Measure | Baseline | Direct-neighbour prototype | Delta |
|---|---:|---:|---:|
| Actual absent golds recovered as candidates | 0/2 | **2/2** | **+2** |
| Recall@10 | **0/4 = 0.0000** | **2/4 = 0.5000** | **+0.5000** |
| MRR@10 (secondary) | 0.0000 | 0.0917 | +0.0917 |
| Mean response tokens | 5,349 | 7,444.25 | **+2,095.25 (+39.1709%)** |
| Pooled median warm latency, 12 reads/variant | 62.927 ms | 84.889 ms | **+21.962 ms (+34.9015%; 1.3490×)** |
| Worst per-instance median latency ratio | — | 1.9695× | below 2.0× |
| Artifact bytes, four cloned stores + projections | 132,934,293 | 132,934,293 | **0 B** |
| New path/symbol/edge evidence bytes | — | 0 | **0 B** |
| New source-body bytes | — | 0 | **0 B** |

The two recovered golds enter at ranks 5 and 6. There is no top-10 loss, but the
two pre-existing candidates regress from ranks 14→38 and 83→124. The xarray-5131
response trims on every rep despite reporting 8,165 estimated tokens against the
8,192 budget.

### Verdict against the frozen gate

**KILLED: `no_truncation_pass`, `token_pass`.** Candidate recovery, recall,
no-top-10-loss, zero-new-evidence, and pooled-latency gates pass. Token cost is
39.1709% against the 25% ceiling and one instance truncates 3/3. This is a failed
lever, not a product-change recommendation. The executable gate and raw rows are
in `results/prototype.json`; its verdict is computed, not transcribed.

## 5. Verification and reproduction

```bash
cd /root/know-your-context
# On a fresh checkout where scratch/l1-candidates/work does not yet exist:
.venv/bin/python scratch/l1-candidates/build_stores.py
.venv/bin/python scratch/l1-candidates/diagnose.py
.venv/bin/python scratch/l1-candidates/run_prototype.py
.venv/bin/python scratch/l1-candidates/verify.py
.venv/bin/pytest -q scratch/l1-candidates/test_candidate_proto.py
.venv/bin/ruff check scratch/l1-candidates/*.py
```

Fresh final exits: diagnosis **0**, prototype **0**, independent verifier
**PASS / exit 0** (4 instances, 24 measured query rows), tests **3 passed /
exit 0**, ruff **All checks passed / exit 0**. All four ingest command exit codes
are 0. The verifier independently recomputes recall, MRR, token means, latency
medians, artifact deltas, candidate recovery, and every quality-gate predicate
from raw per-rep rows. Output: `results/verification.json`.

Instrument pins in `results/prototype.json`: HEAD
`4064f32e9e79abe3ca0e9195f4373511894faf60`, segment sha256
`88b16689daaa2ee47b0aadee6de1e997454904d69d63b3d7e2a270a997a69057`,
run-2 raw sha256 `c878d87477727e2c5156c604e35853007e6c758bd2aad035fe3d45079a98eb0a`,
runner sha256 `b69e6b74e62bd85bc2663a9af2cdc84811ccb6fe9412bb7d818a96b4d79ab54f`,
and candidate-source sha256
`abb33484193766fe4bdff655987d6de9c4fbf0b76427674c5cfda430ca7e9282`.

## 6. What this does **NOT** show

- **Small-tree subset only:** 4/18 misses on 145–152-file seaborn/xarray trees.
  It does not estimate the a/b/c/d distribution over all 18, the other 14 misses,
  large repositories, or the 300-instance segment.
- It does **not** prove that all 18 run-2 misses lack candidates. Run 2 stored
  only `ranked[:10]`; on this subset, 2/4 golds were already candidates. A full
  candidate audit would need an uncapped/full-list instrument, not another
  top-10 inference.
- Two recovered instances and 24 warm reads provide **no statistical
  significance, power, opponent comparison, or CLOSED-WON claim**. No full
  36-instance run and no RepoBench regression check were performed.
- The graph channel uses **undirected file projection** of resolved call/import
  edges and inherited source scores. The result does not show that directed
  traversal, deeper traversal, another score decay, or a larger neighbour cap is
  safe or effective; those are new levers requiring new pre-registration.
- Zero artifact delta applies to this scratch implementation on the four cloned
  stores. It is not a production schema, ingest-time, large-tree latency, or
  memory certification.
- L1 remains **OPEN**; this research does not promote code into `src/` or alter
  any product threshold.
