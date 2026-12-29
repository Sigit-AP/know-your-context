# K-2 ranking research — found gold, missing evidence, and byte-priced channels

Status: **doc1 REJECTED; path-token control merits a separate validation cycle only**. Throwaway prototype, no `src/` change, no commit, no threshold change, no full-36 run.

## Bottom line

The literal evidence gap exists: codegraph indexes docstrings and signatures, KYC does not. On the 7 small-tree instances where KYC finds gold, 7/7 gold files have issue terms in their first docstring lines that are absent from KYC's existing name/path token sets. But the causal hypothesis fails on this scope: all 4 below-rank-1 golds have an outranker with at least as much docstring evidence, and the cheapest new-text channel lowers MRR@10 from **0.308532 to 0.250000** and MRR|found from **0.528912 to 0.428571** despite costing only **16,384 B** and retaining both artifact wins.

A control that reuses existing path tokens moves in the opposite direction: **0.375000 MRR@10** (+0.066468) and **0.642857 MRR|found** (+0.113946), with **0 new source bytes**, 0 model tokens, and 0.244899 ms median in-process rerank cost. This is not a product win: it demotes three former rank-1 golds to rank 2 and regresses the 3-instance name-hint subset. It says the next hypothesis should be better use of existing name/path evidence, not a prose index.

The pooled measured facts remain binding and were not re-derived: MRR|found codegraph **0.6502**, graphify **0.5490**, KYC **0.4399**. This 12-instance study cannot explain or replace those pooled numbers; on its 7 found instances KYC actually beats codegraph on 4, ties 1, and loses 2.

## 1. Scope, inputs, and method

Fixed before channel measurement in `scratch/l1-ranking/PREREGISTRATION.md`; the post-evidence prototype decision is in `scratch/l1-ranking/PLAN.md`. Scope is the 12 run-1 instances in flask/requests/seaborn/xarray. Rankings are the existing run-1 raw top-10 lists; no new index run was needed. Gold is the derived SWE-bench patch path. Queries use the same 512-character prefix.

| Input | sha256 |
|---|---|
| `segment` | `88b16689daaa2ee47b0aadee6de1e997454904d69d63b3d7e2a270a997a69057` |
| `KYC raw run 1` | `a7918249cb9116daee28ee3ac74f5fae156f46b5b883c5ab4fbc0995c2feb86a` |
| `codegraph raw run 1` | `504cdbf80145f67d19aa738ea6435f306242d354da8381f9295bea0bb4219b1d` |
| `run-1 manifest` | `f5e9fe1ad7e851909d13641b7401f96ccf384df2bb2ad0378ad39085ade42635` |
| `run-11 KYC baseline store` | `c61aa2f5613097393b3c6f13762adc4a186f8ef73034f02e820706506bb092cd` |

Tokenization and AST views are implemented at `scratch/l1-ranking/evidence.py:123-156` and :158-221; per-instance extraction is `:241-307`. Exact normalized token overlap is used, with snake/camel splitting and a declared stop-word list. Signature hits are reported with declared names removed so existing symbol-name evidence is not mislabeled as new evidence. 'Novel' below means absent from the gold's existing name/path token sets; it does not mean codegraph used that term to produce its rank.

## 2. Step 1 — per-instance evidence table

All 12 gold files have a full-docstring hit, a doc1 hit, a raw signature hit, a name/path hit. After declared names are removed, 11/12 retain a signature hit (6/7 found). No instance has an issue term that occurs only in symbol names while absent from docstrings/signatures.

| qid | KYC rank | codegraph rank | doc1 novel issue terms | signature-no-name novel terms | symbol-name-only | gold path hits |
|---|---:|---:|---|---|---|---|
| `mwaskom__seaborn-2848` | miss | miss | contains, list, not, one, plot, points, subset, the | plot, the | — | seaborn |
| `mwaskom__seaborn-3010` | 4 | 3 | data | data | — | seaborn |
| `mwaskom__seaborn-3190` | 6 | 7 | mapping | false | — | core, seaborn |
| `pallets__flask-4045` | 7 | 1 | but, endpoint, for | endpoint, name | — | blueprints |
| `pallets__flask-4992` | 1 | 1 | load, the | load | — | config, flask |
| `pallets__flask-5063` | miss | miss | all, but, local, name | all, default, name | — | flask |
| `psf__requests-1963` | 1 | 2 | all, for, the | method | — | requests |
| `psf__requests-2148` | 1 | miss | and, connection, versions | — | — | models, requests |
| `psf__requests-2674` | miss | miss | not, urllib3 | timeout | — | requests |
| `pydata__xarray-3364` | 7 | 9 | concatenate, the, variables | different, for, the, them | — | concat |
| `pydata__xarray-4248` | miss | miss | and, for, the | and, for, max | — | xarray |
| `pydata__xarray-5131` | miss | 1 | list, the | example, the | — | groupby, xarray |

Found-subset coverage: full docstring 7/7; doc1 7/7; raw signature 7/7; signature after declared-name removal 6/7; doc1 novel-to-name/path 7/7; symbol-name-only 0/7; path 7/7. Availability is therefore common, not a discriminating explanation by itself.

### What outranks the gold

For each found gold below rank 1, the following table gives every file above it and the AST symbol with the largest exact issue-term overlap. `kind:name@line` is source-derived, not an inferred KYC score. The gold row is included for comparison. Rank-1 instances (`pallets__flask-4992`, `psf__requests-1963`, `psf__requests-2148`) have no outrankers.

| qid | rank | path | top symbol `kind:name@line` | shared issue terms |
|---|---:|---|---|---|
| `mwaskom__seaborn-3010` | 1 | `seaborn/_marks/line.py` | `class:Path@23` | data |
| `mwaskom__seaborn-3010` | 2 | `seaborn/_core/data.py` | `function:join@74` | add, data, none, plot |
| `mwaskom__seaborn-3010` | 3 | `seaborn/_core/plot.py` | `function:add@383` | add, data, method, none, not, plot |
| `mwaskom__seaborn-3010` | **4 GOLD** | `seaborn/_stats/regression.py` | `class:PolyFit@11` | data, fit, poly |
| `mwaskom__seaborn-3190` | 1 | `seaborn/_marks/bar.py` | `class:Bar@108` | and, bar, data, for |
| `mwaskom__seaborn-3190` | 2 | `seaborn/_core/data.py` | `function:_assign_variables@119` | and, color, data, for, mapping, plot, seaborn, spec, variables |
| `mwaskom__seaborn-3190` | 3 | `seaborn/distributions.py` | `function:histplot@1374` | color, data, false, mapping, scale, stat, true, variables |
| `mwaskom__seaborn-3190` | 4 | `seaborn/categorical.py` | `function:violinplot@2297` | color, data, false, scale, true |
| `mwaskom__seaborn-3190` | 5 | `seaborn/_oldcore.py` | `function:iter_data@973` | add, and, data, false, for, plot, semantic, true, variables |
| `mwaskom__seaborn-3190` | **6 GOLD** | `seaborn/_core/scales.py` | `class:PseudoAxis@791` | and, color, for, plot, scale, variables |
| `pallets__flask-4045` | 1 | `tests/test_async.py` | `class:BlueprintError@17` | blueprint |
| `pallets__flask-4045` | 2 | `tests/test_basic.py` | `function:test_disallow_string_for_allowed_methods@150` | for |
| `pallets__flask-4045` | 3 | `src/flask/wrappers.py` | `class:Response@102` | added, but, can, for |
| `pallets__flask-4045` | 4 | `src/flask/scaffold.py` | `function:add_url_rule@439` | added, already, but, endpoint, for, name, required |
| `pallets__flask-4045` | 5 | `src/flask/app.py` | `class:Flask@101` | added, can, contains, for, name, now, required, was |
| `pallets__flask-4045` | 6 | `src/flask/cli.py` | `class:FlaskGroup@476` | added, but, for |
| `pallets__flask-4045` | **7 GOLD** | `src/flask/blueprints.py` | `class:Blueprint@108` | added, blueprint, blueprints, but, can, endpoint, for, name, nested |
| `pydata__xarray-3364` | 1 | `xarray/core/duck_array_ops.py` | `function:_dask_or_eager_func@24` | create, for |
| `pydata__xarray-3364` | 2 | `xarray/backends/rasterio_.py` | `function:open_rasterio@165` | are, default, don, for, the, you |
| `pydata__xarray-3364` | 3 | `xarray/tests/test_computation.py` | `function:concatenate@370` | concatenate |
| `pydata__xarray-3364` | 4 | `xarray/core/dataarray.py` | `function:reindex_like@1166` | default, don, filled, for, missing, nan, the, variables |
| `pydata__xarray-3364` | 5 | `xarray/core/dataset.py` | `function:reindex@2236` | are, create, default, don, drop, filled, for, missing, nan, options, several, the, variables, you |
| `pydata__xarray-3364` | 6 | `xarray/core/variable.py` | `class:Variable@259` | are, datasets, for, take, the, them, variables, you |
| `pydata__xarray-3364` | **7 GOLD** | `xarray/core/concat.py` | `function:concat@10` | are, concat, concatenate, datasets, different, for, how, missing, option, the, variables |

| qid | gold doc1 hit count | maximum doc1 hit count above gold |
|---|---:|---:|
| `mwaskom__seaborn-3010` | 2 | 3 |
| `mwaskom__seaborn-3190` | 5 | 12 |
| `pallets__flask-4045` | 5 | 7 |
| `pydata__xarray-3364` | 4 | 12 |

On 4/4 the maximum is at least the gold's count. This is direct counterevidence to 'KYC loses because only the gold has useful docstring evidence'. The evidence is present on competing files too.

## 3. Step 2 — channels, independently priced

Pre-measurement prototype decision (`PLAN.md`): **GOOD 72.00 / BAD 34.00 / Net +38.00**, reversible scratch-only measurement. Each channel below was built separately twice on a fresh copy of the 729,088 B run-11 store, using one contentless FTS5 table plus `VACUUM`; both repetitions have identical bytes and sha256. The WAL is closed/checkpointed before measurement. An earlier draft that measured before close produced zero deltas and was discarded, not reported as a result.

| channel | mechanism | rows / text B | standalone artifact B | Δ B | query-view Δ B | vs graphify | vs codegraph |
|---|---|---:|---:|---:|---:|---|---|
| `doc1` | first physical line of each docstring | 4 / 3422 | 745,472 | **+16,384** | n/a — new text must be counted | MENANG (-27,891 B) | MENANG (-159,973 B) |
| `name_stem` | split existing symbol/file-stem names | 45 / 2510 | 749,568 | **+20,480** | 0 | MENANG (-23,795 B) | MENANG (-155,877 B) |
| `path_tokens` | split existing path components | 45 / 1416 | 749,568 | **+20,480** | 0 | MENANG (-23,795 B) | MENANG (-155,877 B) |
| `signature` | declaration headers only | 3 / 4316 | 749,568 | **+20,480** | n/a — new text must be counted | MENANG (-23,795 B) | MENANG (-155,877 B) |

All four standalone variants remain **MENANG** against both opponents. Doc1 is the cheapest new-evidence channel at +16,384 B. Name/path need no additional source storage when implemented as query-time views; their +20,480 B column is the separately measured standalone-index upper bound, not a hidden cost assigned zero.

## 4. Step 3 — prototype result

The fixed rule (`scratch/l1-ranking/proto.py:29-53`) counts distinct issue tokens per channel, then sorts by `(match_count DESC, baseline_rank ASC)`. It reranks only the existing KYC top-10; no file can enter, so found count and recall cannot improve. No weights were tuned after seeing scores.

| variant | MRR@10 | Δ overall | MRR@10 \| baseline-found (n=7) | Δ found | found before→after |
|---|---:|---:|---:|---:|---:|
| baseline | 0.308532 | — | 0.528912 | — | 7→7 |
| `doc1` | 0.250000 | -0.058532 | 0.428571 | -0.100340 | 7→7 |
| `signature` | 0.220238 | -0.088294 | 0.377551 | -0.151361 | 7→7 |
| `name_stem` | 0.209127 | -0.099405 | 0.358503 | -0.170408 | 7→7 |
| `path_tokens` | 0.375000 | +0.066468 | 0.642857 | +0.113946 | 7→7 |

Per-instance ranks (dash = miss):

| qid | no-name | baseline | doc1 | signature | name-stem | path | codegraph |
|---|---|---:|---:|---:|---:|---:|---:|
| `mwaskom__seaborn-2848` | yes | — | — | — | — | — | — |
| `mwaskom__seaborn-3010` | no | 4 | 6 | 7 | 7 | 4 | 3 |
| `mwaskom__seaborn-3190` | no | 6 | 6 | 6 | 6 | 4 | 7 |
| `pallets__flask-4045` | yes | 7 | 2 | 4 | 4 | 1 | 1 |
| `pallets__flask-4992` | yes | 1 | 1 | 3 | 4 | 1 | 1 |
| `pallets__flask-5063` | yes | — | — | — | — | — | — |
| `psf__requests-1963` | yes | 1 | 2 | 1 | 1 | 2 | 2 |
| `psf__requests-2148` | no | 1 | 2 | 2 | 2 | 2 | — |
| `psf__requests-2674` | yes | — | — | — | — | — | — |
| `pydata__xarray-3364` | yes | 7 | 6 | 4 | 5 | 1 | 9 |
| `pydata__xarray-4248` | yes | — | — | — | — | — | — |
| `pydata__xarray-5131` | yes | — | — | — | — | — | 1 |

Path-token gains are concentrated in the no-name view, but the named subset regresses:

| subset | n | baseline MRR | doc1 MRR | path MRR |
|---|---:|---:|---:|---:|
| name/path hint present | 3 | 0.472222 | 0.277778 | 0.333333 |
| no-name | 9 | 0.253968 | 0.240741 | 0.388889 |

### Cost in the same measurement

| channel | artifact before→after, standalone | Δ bytes | rerank median ms | p95 ms | max ms | model tokens |
|---|---:|---:|---:|---:|---:|---:|
| `doc1` | 729,088→745,472 | +16,384 | 3.180621 | 10.039599 | 56.345268 | 0 |
| `signature` | 729,088→749,568 | +20,480 | 7.581240 | 17.564704 | 33.995347 | 0 |
| `name_stem` | 729,088→749,568 | +20,480 | 1.791326 | 3.933715 | 8.460748 | 0 |
| `path_tokens` | 729,088→749,568 | +20,480 | 0.244899 | 0.461497 | 0.731972 | 0 |

Timing covers 2,400 in-process reranks per channel over already-loaded top-10 strings; it excludes CLI, source parsing, and SQLite query time. The path query-time view is **729,088→729,088 B (+0 B)** because it reuses paths already in KYC. Doc1 cannot honestly use that accounting: its required text is new, so its prototype artifact is **729,088→745,472 B (+16,384 B)**.

## 5. Measured decisions

### Doc1 — REJECTED

```text
DECISION: do not develop the first-docstring-line channel for K-2
GOOD  28.00 — +16,384 B retains both MENANG cells; found stays 7/7; flask-4045 improves 7→2 and xarray-3364 7→6; 0 model tokens
BAD   86.00 — MRR@10 −0.058532 and MRR|found −0.100340; 3 found golds fall, only 2 rise; 4/4 low-ranked golds have equal/stronger doc1 outrankers
Net   −58.00
Evidence: results/prototype.json; results/channels.json; results/evidence.json
Reversible: yes — no product change was made
```

Signature and name-stem are also rejected on ranking: MRR@10 **0.220238 / 0.209127**, MRR|found **0.377551 / 0.358503**. Signature also misses the 5 ms median cost kill at **7.581240 ms**.

### Path-token control — NEXT VALIDATION ONLY, not a build decision

```text
DECISION: carry existing-path reranking forward as a hypothesis for a separately scoped validation, not into src
GOOD  70.00 — MRR@10 +0.066468; MRR|found +0.113946; 0 new source bytes; both artifact wins retained; 0.244899 ms median; 0 model tokens
BAD   48.00 — three rank-1 golds fall to rank 2; name-hint subset MRR 0.472222→0.333333; selected n=12, aggressive fixed rule, no significance or full-sample evidence
Net   +22.00
Evidence: results/prototype.json per-instance and subset rows; results/channels.json
Reversible: yes — scratch only
```

This margin authorizes research only. It does not close K-2, does not authorize `src/`, and does not turn a control into new evidence. Codegraph's own query path supports the more complex explanation: BM25 weights name 20 / qualified name 5 / docstring 1 / signature 2, then adds kind, path-relevance, and name-match bonuses (`codegraph .../queries.js:1492-1500` and `:1297-1318`).

## 6. What this does NOT show

- It does not show that docstrings never help, or that the pooled KYC/codegraph gap is caused by path scoring. Twelve selected instances are descriptive and rank-gap unrepresentative.
- It does not prove codegraph used any listed docstring/signature term on any listed rank. The source-derived table proves evidence availability; codegraph source inspection proves its channels and scoring stack, not per-hit attribution.
- It does not measure candidate generation or improve recall. Every prototype candidate set is fixed to the raw KYC top-10; misses stay misses by design (LEDGER L-022 truncation warning respected).
- It is not an integrated KYC implementation. The rank rule is offline, and byte deltas are exact for the measured standalone contentless-FTS prototype shape, not a prediction of a future integrated-column layout.
- Latency is only in-process rerank cost over loaded text, not end-to-end query latency. No CLI/SQLite/source-parse delta is claimed.
- The L1 doc1/signature byte cost is measured on only 4 accepted Python files in the docs-heavy run-11 corpus. It is not an L2/L3 or non-Python scaling estimate.
- No significance, Holm, Cliff, power, CLOSED-WON, or pooled 0.4399/0.6502 recomputation is claimed. No threshold was changed and no full-36 run was performed.

## 7. Research depth and verification

Rubric: 8 decision areas, full = 1, partial = 0.5. Six full and two partial give **7.0/8 = 87.5%**; this is rubric depth, not repository coverage.

| area | depth | evidence / boundary |
|---|---|---|
| sample and raw integrity | full | 12 qids, raw and manifest hashes |
| gold docstring/signature evidence | full | 12/12 AST records |
| existing KYC name/path evidence | full | per-instance token sets plus FTS schema |
| outranker kind/name/path | full | every above-gold file on 4 low-ranked found instances |
| codegraph per-rank mechanism | partial | schema/query source inspected; no codegraph per-hit trace |
| independent channel bytes | full | 4 channels × 2 identical store builds |
| prototype ranking and subset effects | full | 4 channels, 12 instances, repeated identical rankings |
| latency/token cost | partial | 2,400 reranks/channel, in-process only; 0 model tokens |

Adoption is separate: **4/4 candidate channels measured and prototyped in scratch; 0/4 adopted into product code**. Focused tests: **7 passed** (RED first: import failure exit 2 because modules were absent; behavioral failures were then fixed; final GREEN exit 0). `ruff check scratch/l1-ranking` and `ruff format --check scratch/l1-ranking` both pass. Two consecutive prototype executions have identical channel scores and per-instance rankings; each artifact channel's two builds are identical in bytes and sha256.

### Reproduce

```bash
cd /root/know-your-context
.venv/bin/python -m pytest -q scratch/l1-ranking/test_k2.py
.venv/bin/python -W ignore::SyntaxWarning scratch/l1-ranking/proto.py
.venv/bin/python scratch/l1-ranking/artifacts.py
.venv/bin/python scratch/l1-ranking/render.py
.venv/bin/ruff check scratch/l1-ranking
.venv/bin/ruff format --check scratch/l1-ranking
```

Raw outputs: `scratch/l1-ranking/results/evidence.json`, `channels.json`, `prototype.json`; pre-registration and decision: `PREREGISTRATION.md`, `PLAN.md`. Instrument hashes:

- `evidence.py`: `7d9f8e9398d4ece10f7411cdeea748044fd1954b136412ca5e233cabfa12a1df`
- `proto.py`: `39b779aa400b83549410263f238722ee94f6bc059173962cfba3014cc617bf37`
- `artifacts.py`: `3aa28982d0d926e8437b9eacbe61f141876e961dd75e21ddf8a16b7bf47ac7ee`
- `test_k2.py`: `4fe5ce993837306baa48ee5f86e0253f2bec1d37eb4a054fde2ea9ccb8d45e21`
- `render.py`: `20d46176418616853dd4daf007dd55047b69695e1559eba30c3cfddd4f519803`

