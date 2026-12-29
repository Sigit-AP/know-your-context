# Would a body-text channel close the RepoBench tie, and what does it cost in bytes?

Prototype + measurement (loop v3, steps 3–5). **No product code was changed, no
threshold moved, nothing committed.** Everything below comes from
`scratch/body-index-proto/`, which builds the index outside the product store.

## The answer in one paragraph

A body channel buys a **real but small** gain — MRR@10 0.3535 → 0.3722 (+0.0187
absolute, +5.3 % relative) on the same 484 paired queries — and the gain is **not
statistically established** (Cliff's d +0.039, Holm p 0.408). Against codegraph it
still leaves Cliff's d +0.012 (Holm p 0.565) where the pre-registered bar for a WIN
is |d| ≥ 0.147. So it does **not** close the tie. It also **flips the artifact cell
from MENANG to KALAH**: +65,536 B on the L1 artifact (729,088 → 794,624 B, +8.99 %)
takes the byte cell from 5.72 % below graphify to 2.75 % above it. Indexing every
accepted file rather than only python symbol bodies costs +417,792 B (+57.3 %) and
loses the cell against **both** opponents. The honest recommendation is **do not
build it** for the retrieval gain; if a body channel is wanted for other reasons
(CodeXGLUE attemptability), it must be scoped to symbol bodies and accepted as a
MENANG→KALAH move on the artifact cell.

---

## 1. What was measured, and on what

| item | value |
|---|---|
| segment | `repobench-v1.1-python` |
| sample | N = 500 of 15,636 queries, seed 20261129 |
| sample id digest | `fb91791e711a421dceff06cc40b4802cbc4d71259df7083845c842c813a2d513` (recomputed, matches the manifest) |
| paired denominator | 484 (Amendment 1 exclusions, read from `summary.json`) |
| candidate documents | 4,309 unique snippets, mean 3,764.2 B |
| query text | first 512 characters — identical to what all three products saw |
| engine | SQLite FTS5 / BM25, the same engine `retrieval_v2` already uses |
| instrument | `bench.institutional.metrics` + `stats` (bootstrap 10,000, seed 20261129) |

**Reproduction of the published number.** Two independent checks before any new
number was trusted:

1. Recomputing MRR@10 from `raw/kyc.jsonl` on the 484 paired queries gives
   **0.3535** — exactly the published cell, with the same recall@10 0.8347 and
   nDCG@10 0.4676.
2. Forty randomly ordered pools were re-ingested and re-queried through the real
   adapter (`runner.KycAdapter`, current store code, current build): **40/40
   ranked lists identical to the run-1 raw records**, 0 different.

So `current` in every table below is the product as it stands, not a model of it.

### The three variants

| variant | what is indexed | why it is the right shape |
|---|---|---|
| `current` | `(name, kind, path)` — the run-1 ranking | the product today |
| `docstring` | signature line + docstring of every `def`/`class` in the snippet | the cheap channel: prose a human wrote to describe the symbol |
| `body` | the whole snippet | the expensive channel: everything the file says |

Two families are reported because they answer different questions:

- **replace** — the text channel alone. An upper bound on the signal in the text,
  with name and path removed.
- **blend** — the product's own FTS with one more column, weights
  `name 20 / kind 5 / path 1 / text w` (the weights `lookup.py` uses). `sim_base`
  (w = 0) reproduces the current channel *inside the simulation* at MRR 0.3455 vs
  the real 0.3535 (−0.008, 2.3 % relative); the blend deltas are marginal
  contributions measured against that control, not against zero.

---

## 2. Retrieval — same 500 queries, n = 484 paired

| variant | MRR@10 [95 % CI] | nDCG@10 | recall@1 | recall@10 | empty lists |
|---|---|---|---|---|---|
| **current** (run 1, reproduced) | **0.3535** [0.3250, 0.3833] | 0.4676 | 0.1612 | 0.8347 | 8 |
| docstring — replace | 0.3312 [0.3007, 0.3621] | 0.4198 | 0.1653 | 0.7004 | 14 |
| body — replace | 0.3670 [0.3367, 0.3971] | 0.4717 | 0.1798 | 0.8058 | 0 |
| sim_base (name/kind/path, w = 0) | 0.3455 [0.3173, 0.3750] | 0.4525 | 0.1508 | 0.7934 | 4 |
| sim_docstring (base + docstring, w = 1) | 0.3600 [0.3306, 0.3898] | 0.4681 | 0.1632 | 0.8120 | 2 |
| **sim_body (base + body, w = 1)** | **0.3722** [0.3417, 0.4024] | 0.4791 | 0.1860 | 0.8202 | 0 |
| sim_body_w5 (body weight 5) | 0.3687 [0.3386, 0.3983] | 0.4763 | 0.1798 | 0.8202 | 0 |

All intervals overlap. Raising the body weight from 1 to 5 makes it slightly worse,
so the ranking is not a weight-tuning artefact.

### Paired tests — did the channel move anything?

Against the product's own simulated baseline (`sim_base`), so this isolates the
added column:

| comparison | metric | Δ mean | Cliff's d | p | p (Holm) |
|---|---|---|---|---|---|
| docstring vs sim_base | mrr@10 | +0.0145 | +0.0276 | 0.310 | 0.930 |
| body vs sim_base | mrr@10 | **+0.0267** | +0.0389 | 0.175 | **0.408** |
| body vs sim_base | ndcg@10 | +0.0266 | +0.0389 | 0.107 | 0.408 |
| body vs sim_base | recall@1 | +0.0351 | +0.0351 | 0.059 | 0.296 |
| body vs sim_base | recall@10 | +0.0269 | +0.0269 | 0.102 | 0.408 |

Nothing is significant after Holm. The `d` values are an order of magnitude below
the 0.147 the decision rule requires.

Per-query direction (MRR, body-in-blend vs base): **157 queries better, 195 equal,
148 worse** — a coin flip with a small tilt, not a channel that finds gold where the
current one cannot.

### Against the opponents (the tie this was supposed to close)

| variant | vs codegraph MRR | Cliff's d | p (Holm) | vs graphify MRR | Cliff's d | p (Holm) |
|---|---|---|---|---|---|---|
| current (validation row) | 0.3535 vs 0.3626 | **−0.0123** | 1.000 | 0.3535 vs 0.3532 | +0.0155 | 0.659 |
| docstring — replace | 0.3312 vs 0.3626 | −0.0772 | 0.032 | 0.3312 vs 0.3532 | −0.0503 | 0.368 |
| body — replace | 0.3670 vs 0.3626 | +0.0027 | 0.988 | 0.3670 vs 0.3532 | +0.0292 | 0.289 |
| sim_body | 0.3722 vs 0.3626 | **+0.0119** | **0.565** | 0.3722 vs 0.3532 | +0.0381 | 0.168 |

The validation row reproduces the published Cliff's d of −0.0123 exactly, so the
pipeline is the run's instrument. With a body channel the best case is d = +0.012
against codegraph and p (Holm) = 0.565 — **a three-way tie with a slightly different
centre, still a tie.** The graphify nDCG cell reaches p (Holm) = 0.049 but at
d = +0.038, far under the 0.147 bar, so the pre-registered rule still returns
NO CLAIM.

**One cost the tables hide.** The cell where KYC currently has its only
Holm-significant win is recall@10 (0.8347 vs 0.7397 graphify, p 1.26e-06, Holm-significant; vs
0.7769 codegraph, 0.019). Replacing the lexical channel with a body index *drops*
recall@10 to 0.8058 (−0.0289); blending holds it at 0.8202. A change that converts a
defensible win into a marginal one while producing no defensible MRR win is a net
loss under the closure criteria.

---

## 3. Bytes — measured, not estimated

### L1 is exact

The published L1 artifact is the run11 rep1 store, 729,088 B, built from the
admitted L1 tree (100 files offered, **45 accepted**, 1,173,532 B of accepted
content, 4 of them python, 88 python symbols). A copy of that store gained one
contentless FTS5 table built the way `retrieval_v2/fts.py` builds its own
(`content='', contentless_delete=1`), then `VACUUM`. The delta is the artifact cost
of the change on the exact corpus the artifact cell is scored on:

| variant | rows | text indexed | artifact bytes | Δ vs current | vs graphify 773,363 | cell |
|---|---|---|---|---|---|---|
| current | — | — | **729,088** | — | −44,275 (−5.72 %) | **MENANG** |
| symbol docstring+signature | 88 | 11,313 B | 761,856 | +32,768 (+4.49 %) | −11,507 (−1.49 %) | **SETARA** |
| symbol body | 88 | 135,552 B | 794,624 | +65,536 (+8.99 %) | **+21,261 (+2.75 %)** | **KALAH** |
| every accepted file's text | 45 | 1,166,595 B | 1,146,880 | +417,792 (+57.3 %) | +373,517 (+48.3 %) | **KALAH** |

Against codegraph (905,445 B) the first two still win (−143,589 / −110,821) and the
file-body variant loses too (+241,435).

The artifact cell's own band (`verifier.pair_tolerance`: 2 % of the larger value,
capped at 0.02 MiB) leaves **+28,808 B of headroom** before MENANG becomes SETARA
(757,896 B) and **+60,058 B** before it becomes KALAH (789,146 B). The symbol-body
delta is 65,536 B — 5,478 B past the KALAH crossing. This is not a close call
between MENANG and SETARA; it lands on the losing side.

Why file-scope is so much worse: **91 % of the files KYC accepts on the L1 corpus
are markdown.** A file-body channel indexes prose no query asks for. A symbol-body
channel only touches the 4 python files and costs 65 KB; a file-body channel touches
all 1.17 MB and costs 418 KB.

### Per file, and at scale

| variant | bytes/doc (RepoBench, 4,309 docs) | Δ per accepted file (measured, L1) | L1, measured at 45 accepted | if L1 accepted 100 | L2 at 845 accepted |
|---|---|---|---|---|---|
| current | 0 | 0 | **729,088 B** | 729,088 B | 9.26 MiB (published) |
| docstring+signature | 259.5 B/doc | +728 B | 761,856 B | 801,906 B | ≈ 0 — see note |
| symbol body | 903.0 B/doc | +1,456 B | 794,624 B | 874,724 B | +19–24 MB (artifact 3.0–3.5×) |
| every accepted file | — | +9,284 B | 1,146,880 B | 1,657,515 B | +19–24 MB (artifact 3.0–3.5×) |

The measured L1 column is the one the artifact cell is scored on (45 accepted files,
1,173,532 B of content). The 100-accepted column exists only to show the scaling
slope — it is an extrapolation, and L1 does not currently accept 100 files.

Index-to-text ratio measured: **0.240 B per body byte** on code snippets (4,309
docs), 0.358 B per byte on the L1 markdown file bodies, 0.483 B per byte on the tiny
L1 python symbol set (dictionary overhead dominates at 88 symbols). Applying
0.24–0.30 B per body byte to the L2 corpus (938 text files, 88.8 MB; 845/938 ≈ 90 %
acceptance → ≈ 80 MB indexed) gives **19–24 MB** of extra artifact on a 9.26 MiB
baseline — the L2 artifact becomes **3.0–3.5×** its current size. That is below the
256 MiB L3 ceiling, but it ends the byte cell at L2 by a wide margin.

Note on the docstring variant at L2: it is a **python-only** channel. The L2 corpus
is 75 % `.ts`, 28 `.rs`, 20 `.go`, 3 `.py`; there is no docstring extractor for any
of those, so at L2 the cheap variant indexes almost nothing and buys almost nothing.
It is cheap because it is nearly empty, not because it is efficient.

---

## 4. Decision table

| variant | Δ MRR@10 (n = 484) | significant? | Δ recall@10 | bytes/file | L1 artifact | artifact cell | risk |
|---|---|---|---|---|---|---|---|
| **current** | — | — | — | 0 | 729,088 B | MENANG vs both | none |
| **docstring+signature** | +0.0145 vs base (0.3600 abs) | no (Holm 0.93) | +0.019 | 728 B | 761,856 B | **SETARA** vs graphify, MENANG vs codegraph | spends 32 KB of a 60 KB budget for no measurable gain; python-only, worthless at L2 |
| **symbol body** | **+0.0267 vs base (0.3722 abs)** | no (Holm 0.408) | +0.027 | 1,456 B | 794,624 B | **KALAH** vs graphify, MENANG vs codegraph | loses a cell the product wins today; +19–24 MB at L2 |
| **file body** | (not measured for retrieval — the L1 corpus is 91 % markdown) | — | — | 9,284 B | 1,146,880 B | **KALAH vs both** | −57 % on the artifact cell for prose no query asks for |
| *body, replace-style* | +0.0135 vs current (0.3670 abs) | no (p 0.58) | **−0.029** | — | — | — | throws away the name/path channel and the recall@10 win |

Read the middle column honestly: +0.0267 MRR is about thirteen rank-1 hits spread
over 484 queries, in a design whose minimum detectable effect at n = 484 is
|d| ≥ 0.13. The gain is inside the noise this instrument can resolve.

---

## 5. Recommendation

**Do not add a body channel to `retrieval_v2`.** Three reasons, in order:

1. **It does not close the tie.** Against codegraph, Cliff's d goes from −0.012 to
   +0.012 with Holm p 0.565. The pre-registered bar is |d| ≥ 0.147 with Holm
   p ≤ 0.05. The channel changes the sign of a difference the design already
   declared undefendable; it does not produce a defendable one.
2. **It costs the artifact cell.** The cheapest body variant is +65,536 B, which is
   5,478 B past the point where the graphify cell flips from MENANG to KALAH. The
   product would trade a 5.72 % byte win for a 2.75 % byte loss to buy an MRR gain
   it cannot claim.
3. **It degrades the one cell it currently wins.** recall@10 is Holm-significant
   against both opponents today; any body variant either lowers it (replace) or
   leaves it unchanged (blend).

If a body channel is wanted anyway, the **symbol-body** variant is the only
defensible shape: it is the smallest thing that makes CodeXGLUE attemptable, it
costs +65,536 B at L1 rather than +417,792 B, and it should be recorded as
"artifact KALAH vs graphify, accepted deliberately" before any build starts — not
discovered afterwards.

What would change the recommendation, in order of leverage:

- **A bigger byte budget.** If the artifact cell moved to SETARA by design (e.g. the
  tolerance band widened, or graphify's own artifact grew), the cost objection
  becomes a preference and symbol-body becomes a reasonable "attemptability" buy.
- **A semantic channel** (embeddings), which is outside the no-model boundary and
  was not measured here.
- **A query-side improvement**, which is cheaper: the queries are import blocks and
  the body index's gain concentrates where identifiers repeat, so weighting
  identifier tokens from the query's imports is a zero-byte hypothesis with the same
  target. Not measured; named as the next experiment rather than assumed.

---

## 6. Smallest product change that would realise the symbol-body variant

Not implemented. Recorded so the cost is not re-derived later:

| file | change |
|---|---|
| `src/know_your_context/store.py` | `SCHEMA_VERSION` 9 → 10; `symbols` gains `body TEXT` (or a sidecar `symbol_bodies(node_pk, text)`); both `INSERT INTO symbols` sites (`:1500`-adjacent pipeline path, `:2384`) write it |
| `src/know_your_context/migrations/versions/0010_up.sql` / `0010_down.sql` | parity for the schema change (AGENTS.md invariant 2) |
| `src/know_your_context/ingest/pipeline.py` | slice the symbol's source span (already available — the file bytes are in hand at ingest) and pass it through the proposal |
| `src/know_your_context/ingest/apply.py` | persist the slice on `apply-ingest` |
| `src/know_your_context/retrieval_v2/fts.py` | column list `(name, kind, path)` → `(name, kind, path, body)`; index the body in `rebuild_fts_index` |
| `src/know_your_context/retrieval_v2/lookup.py` | add the `body` weight to the cascade (start at 1, per `sim_body`) |
| `docs/…` artifact baseline | the 729,088 B protected baseline moves to 794,624 B and the cell verdict changes |

That is six modules plus a migration — the same shape the CodeXGLUE feasibility
study predicted (`docs/institutional/codexglue-feasibility.md` §7), now with a
measured price.

---

## 7. Limits

- **This is a prototype, not a KYC result.** The body index is built in
  `scratch/body-index-proto/`, not inside the product; `sim_base` reproduces the
  channel at 0.3455 vs the real 0.3535, so blend deltas carry an 0.008 control gap.
- **n = 484.** Intervals are ±0.03 on MRR; nothing smaller than |d| ≈ 0.13 is
  detectable by this design, by construction.
- **The L1 corpus is docs-heavy** (45 accepted files, 91 % markdown), so the L1 byte
  deltas are the cost of indexing prose. The RepoBench per-doc figures (903 B/doc
  for code bodies) are the better guide to a code-heavy corpus; both are reported.
- **L2 is a projection.** It uses the measured index-to-text ratio on the real L2
  text volume (88.8 MB across 938 text files), not a built L2 store.
- **Still lexical.** A body index is BM25 over more tokens; the published task
  rewards meaning. The channel makes the segment attemptable, not winnable — the
  same conclusion the CodeXGLUE study reached on a different dataset.

## Reproduction

```bash
cd /root/know-your-context
.venv/bin/python -W ignore scratch/body-index-proto/proto.py            # retrieval, ~90 s
.venv/bin/python -W ignore scratch/body-index-proto/artifacts.py       # bytes
.venv/bin/python -W ignore scratch/body-index-proto/compare_opponent.py
.venv/bin/python -W ignore scratch/body-index-proto/analyse.py
.venv/bin/python -W ignore scratch/body-index-proto/live_repro.py 40   # 40/40 identical, ~2 min
```

Outputs: `scratch/body-index-proto/results/{results,artifacts,analysis,opponent-tests,live-repro}.json`.
