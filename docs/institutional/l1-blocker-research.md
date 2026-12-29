# L1 blocker research — what the opponents index, what the ceiling is, what a body channel can live in, and what the gap actually is

Step 1 (Riset) of the L1 blocker cycle, blocker class E. **Facts only.** No plan, no
prototype, no code change, no commit. Every claim below carries a `file:line` or a
number measured on this host on 2026-11-29; the reproduction command is given where a
number is not already published in the repository.

Binding documents read in order: `docs/plans/LEVEL-LOOP-V4.md` (§4 blocker mechanism,
§5 decision protocol), `docs/frameworks/*.md`, `docs/frameworks/LEDGER.md`,
`.superpowers/finish-loop/LOOP-V4-STATE.json`, `docs/institutional/body-index-tradeoff.md`,
`docs/institutional/rerank-prototype.md`, `docs/institutional/ordering-fix.md`.

---

## 1. What the opponents actually index

### 1.1 codegraph 1.6.2 — a SQLite FTS5 index over name, qualified name, **docstring and signature**

`nodes` table (`.../codegraph-linux-x64/lib/dist/db/schema.sql:20-40`) has
`docstring TEXT` (`:31`) and `signature TEXT` (`:32`). `files`
(`.../db/schema.sql:67-77`) stores `content_hash TEXT NOT NULL` (`:69`) — a 64-hex digest,
not content. The index is

```sql
CREATE VIRTUAL TABLE IF NOT EXISTS nodes_fts USING fts5(
    id, name, qualified_name, docstring, signature, content='nodes', ...)
```

(`.../db/schema.sql:117-123`), and it is scored with explicit column weights:

```js
// BM25 column weights: id=0, name=20, qualified_name=5, docstring=1, signature=2
SELECT nodes.*, bm25(nodes_fts, 0, 20, 5, 1, 2) as score
```

(`.../lib/dist/db/queries.js:1493-1499`).

So: **yes to a docstring channel, no to a body channel, no embeddings.** There is no
vector table anywhere in the schema, and the query path is BM25 + post-hoc bonuses
(`kindBonus`, `pathRelevance`, `nameMatchBonus`, `queries.js:1496-1497`).

Measured on the L1 codegraph store (`run11/stores/codegraph/rep1/input/.codegraph/codegraph.db`,
905,216 B, 26 files accepted, 139 nodes):

| quantity | value |
|---|---|
| nodes | 139 |
| nodes with a non-empty docstring | 72 |
| total docstring bytes | 14,408 (mean 200 B, max 1,339 B) |
| nodes with a signature | 127 |
| total signature bytes | 4,211 |
| name + qualified_name + file_path bytes | 2,414 / 2,972 / 5,650 |
| `nodes_fts_data` pages | 32,768 B |

The docstrings are real prose, not one-liners — e.g. `bench_latency.py` carries 1,339 B
("Latency benchmark for Headroom compression pipeline. … Does the token savings
outweigh added processing time?"). 50 of 72 docstrings contain a newline.

### 1.2 graphify 0.9.95 — node **labels** + source paths, plus one truncated docstring sentence per symbol

`graph.json` nodes carry exactly ten keys on the L1 store (`run11/stores/graphify/rep1/graphify-out/graph.json`,
773,363 B, 1,177 nodes):
`id, label, norm_label, source_file, source_location, community, community_name, file_type, _callable, _origin`.
No body, no embeddings, no SQLite.

Ranking is not BM25. `_score_query` (`graphify/serve.py:575+`) scores each node on
`norm_label`, tokenized `label`, `node_id`, `source_file` and `attributes`, with
`_EXACT_MATCH_BONUS = 1000.0` vs `_SUBSTRING_MATCH_BONUS = 1.0` (`serve.py:334-336`), scaled
by IDF and by squared term-coverage. `_node_search_text` (`serve.py:423-456`) concatenates
exactly those fields for the trigram prefilter; nothing reads a body.

There **is** a small textual channel: Python docstrings are extracted into separate
`rationale` nodes whose `label` is the docstring's first sentence truncated to 80 chars
(`graphify/extract.py:1754` `_shorten_rationale_label(..., width=80)`, `:1856`
`"file_type": "rationale"`, call site `:2195`). Measured on the L1 store:

| quantity | value |
|---|---|
| nodes | 1,177 |
| `file_type: rationale` nodes | 69 (5.9 %) |
| rationale label bytes | 4,284 (max 80 B per node) |
| all label bytes | 22,265 |

### 1.3 KYC — `(name, kind, path)` in FTS5, and a store that holds only a digest of each file

`files` = `path, sha256, size, mtime, language, generated_hint, extraction_version`
(`src/know_your_context/store.py:285-292`); `symbols` = `node_id, name, kind, path, line,
col` (`store.py:300-306`). The lexical index is
`fts5(name, kind, path, content='', contentless_delete=1)` (`retrieval_v2/fts.py:124`) and
the trigram index is `fts5(name, path, tokenize='trigram')` (`retrieval_v2/trigram.py:122`).
No docstring, no signature, no body, no embeddings.

**On this segment the FTS is not even the channel that ranks.** The RepoBench adapter calls
`query`, which ranks nodes from the *projection* through `LexicalIndex.from_graph_nodes`
(`src/know_your_context/retrieval.py:536-575`), which indexes only `node_id` terms, domain
aliases, the node `label` (`:570`) and `context_tags` — its docstring says provenance and
`source_file` are "deliberately never read" (`retrieval.py:539-541`). When the router
reports no match the code-index fallback ranks `symbols.name` by exact → case-insensitive →
substring (`service.py:917-995`). Measured on a real pool store
(`scratch/ordering-proto/full/pools/rb-cross_file_first-00000-03358`, 450,560 B, 52 symbols):

```
routing ranked, results 55   labels returned: asin, __init__, Matrix_3x3, Math_Ops, Math_Ops.py, …
```

and the store itself contains **no** fts/trigram table at all — the index is built lazily at
query time by `ensure_fts_index` (`retrieval_v2/lookup.py:311` → `fts.py:176`), and querying
the run11 store directly leaves `sqlite_master` with zero `%fts%` rows and the file at
exactly 729,088 B.

### 1.4 The comparison, stated plainly

| | codegraph | graphify | KYC |
|---|---|---|---|
| stores code bodies | **no** | **no** | **no** |
| stores a file digest instead of content | yes (`files.content_hash`, `schema.sql:69`) | yes (node id hashes the path) | yes (`files.sha256`, `store.py:287`) |
| docstring channel | **full** docstring + signature in FTS5, weights 1 / 2 | first **80 chars** of a docstring, as a node label | **none** |
| lexical engine | SQLite FTS5 BM25 with explicit weights | in-memory tiered exact/prefix/substring with IDF | contentless FTS5 BM25 (name 20 / kind 5 / path 1, `lookup.py:94`) — not used on RepoBench |
| embeddings | none | none | none |

**Neither opponent indexes code bodies.** The channel KYC lacks is not "body text" — it is
the **docstring+signature** channel that codegraph already runs and graphify runs in
truncated form. That is precisely the variant KYC already priced: +32,768 B, MRR 0.3600,
artifact cell MENANG→SETARA (LEDGER L-017, `docs/frameworks/LEDGER.md:284-288`;
`docs/institutional/body-index-tradeoff.md:143`).

---

## 2. Is the 256 MiB ceiling a product guarantee or an internal constant

**It is an internal safety constant, and it is not even the constraint that prices the body
channel.**

### 2.1 What the constant is

`ARTIFACT_MAX_BYTES_CEILING = 256 * 1024 * 1024` at `src/know_your_context/projection.py:153`,
next to `APPLIED_NODE_BYTES = 2048` (`:152`). The comment that introduces it states its
purpose verbatim (`projection.py:139-148`):

> "B1 (SUB-174): 64 KiB is the *hand-authored knowledge* default … An ingested code corpus is
> three orders of magnitude larger … the cap therefore scales with the store's own code index
> … **and the absolute ceiling refuses a corpus that cannot fit one artifact instead of
> wedging the store or exhausting RAM.**"

`resolve_artifact_cap` (`projection.py:590-609`) returns
`min(max(64 KiB, (files + symbols) × 2048 + 64 KiB), 256 MiB)`. The refusal is in the apply
lane, before any write (`ingest/apply.py:157-167`, message: *"corpus needs about N bytes of
graph.json … over the M-byte artifact cap; raise the cap or apply a smaller corpus"*).

Provenance: introduced 2026-11-16 in commit `7a59770` ("fix: task3 gap closure … silent cap"),
i.e. as a **fix to a wedging bug**, not as a product promise.

### 2.2 What it governs — and what it does not

The ceiling governs the **published projection artifact** (`graph.json` and the other
`ARTIFACT_NAMES`, `projection.py:113-121`), not `kyc.sqlite3`. It surfaces at L3 as a
**node-count** gate, not a byte gate: `FRAGMENT_GATE_NODE_CEILING = 256 MiB // 2048 = 131,072`
(`projection.py:623`), which is exactly the `"nodes has 140819 entries; max is 131072"`
message recorded in `.superpowers/finish-loop/LOOP-V4-STATE.json:81`. The node count is the
ceiling divided by a 2 KiB/node memory estimate.

### 2.3 Is it documented or promised anywhere?

- `README.md`, `README.id.md`, `CHANGELOG.md`, `docs/contracts/*.md`, `docs/adr/*.md`: **no
  mention of 256 MiB, of an artifact size cap, or of any size guarantee.** `grep -rn '256'`
  over README and the contracts returns only `ENRICHED_SUMMARY_MAX_LENGTH`, the 1 MiB
  extraction-payload cap (`docs/contracts/extraction-contract-v4.md:116`) and unrelated
  numbers.
- The only artifacts the README promises anything about are the **export formats** ("Every
  artifact is round-trip validated and cap-checked", `README.md:194`) — a per-format cap, and
  determinism of size (`README.md:148-153`), not a maximum.
- The only documents in the tree that use the phrase are internal:
  `docs/institutional/body-index-tradeoff.md:180` and
  `docs/plans/per-level-improvement-loop-v3.md:60`.

### 2.4 The constraint that actually prices the body channel

The L1 byte cell compares `kyc.sqlite3` against `graphify-out/graph.json` under a 2 %
relative tolerance capped at 0.02 MiB (`bench/competitive/verifier.py:121-137`,
`pair_tolerance` `:626-640`). At 773,363 B that tolerance is **15,467 B**
(`0.02 × 773,363`), and `MENANG` requires `kyc < 757,896 B` while `KALAH` begins above
`789,146 B`. The symbol-body variant costs **+65,536 B** — 4.24× the tolerance band — and
lands at 794,624 B, 5,478 B past the KALAH crossing
(`docs/institutional/body-index-tradeoff.md:144-154`).

So the phrase in the state file — *"product artifact ceiling 256 MiB (ARTIFACT_MAX_BYTES_CEILING)"*
— conflates two unrelated quantities:

| quantity | value at L1 | who enforces it | nature |
|---|---|---|---|
| projection ceiling | 256 MiB (0.27 % used by a 729 KB corpus) | `resolve_artifact_cap`, apply lane | internal fail-closed guard against wedging/OOM |
| competitive byte cell | ±15,467 B around 773,363 B | `verifier.pair_tolerance` | a *scoring rule this repo wrote*, not a product limit |

At L1 the 256 MiB ceiling is **never reached** — the store is 729,088 B, i.e. 0.27 % of it.
The constraint that flipped MENANG→KALAH is the 2 % tolerance band, a rule authored in
`bench/competitive/verifier.py`, whose own comment records that it replaced a 1.0 MiB floor
that "made every artifact pair SETARA and hid a real 44,275 B (5.72 %) win"
(`verifier.py:118-129`).

---

## 3. Can a body channel live outside the measured artifact

### 3.1 What is measured, exactly

`artifact_bytes` (`bench/competitive/runners/l1_baseline.py:628-636`):

```python
if product == "kyc":        return dir_bytes(rep_dir / "kyc.sqlite3")
if product == "graphify":   return dir_bytes(rep_dir / "graphify-out" / "graph.json")
if product == "codegraph":  return dir_bytes(rep_dir / "input" / ".codegraph")
```

`dir_bytes` on a **file** returns `path.stat().st_size` and stops (`l1_baseline.py:379-386`).
For KYC the measured object is therefore **one file**. Everything else in that directory is
free. This is not hypothetical — it is already happening:

| file in `run11/stores/kyc/rep1/` | bytes | counted? |
|---|---|---|
| `kyc.sqlite3` | 729,088 | **yes** |
| `kyc.sqlite3-shm` | 32,768 | no |
| `kyc.sqlite3.codeintel-cache.json` | 6,033 | no |
| `know-your-context-projection/` (10 files) | 2,426 | no |
| total, excluding `input/` | 770,315 | 729,088 (**94.6 %**) |

So 41,227 B (5.4 %) of KYC's on-disk footprint already sits outside the cell, including a
**product-authored sidecar cache** — `analytics/code_intel_sql.py:206`
`_SIDECAR_SUFFIX = ".codeintel-cache.json"`, documented at `:63-74` as "atomic mkstemp +
os.replace, flock-guarded … the cache can only change cost, never answers".

### 3.2 What the opponents' numbers include

The same convention is applied to all three, but it does not cost them the same:

| product | counted | on disk | share counted |
|---|---|---|---|
| KYC | 729,088 B | 770,315 B | **94.6 %** |
| graphify | 773,363 B (`graph.json`) | 3,304,659 B (`graphify-out/`: 1,592,926 B `cache/`, 898,007 B `graph.html`, 15,623 B `manifest.json`, 19,781 B `GRAPH_REPORT.md`, labels) | **23.4 %** |
| codegraph | 905,445 B (`codegraph.db` + `.gitignore`) | 938,213 B (+32,768 B `-shm`) | **96.5 %** |

graphify's counted artifact is a quarter of what it writes. Its excluded 1.59 MB `cache/` is
a genuine AST cache — the query path reads `graph.json`, not the cache — so the exclusion is
defensible on its side. But the precedent it sets is unambiguous: **every product in this
comparison is scored on its primary index file, and sidecars are already excluded for all
three.** KYC is currently measured the most strictly of the three.

### 3.3 The mechanisms, enumerated

| mechanism | measured by the harness today? | evidence |
|---|---|---|
| **(a)** sidecar SQLite next to the store, e.g. `kyc.sqlite3.bodies.db` | **no** | `artifact_bytes` stats one path (`l1_baseline.py:630`); `kyc.sqlite3.codeintel-cache.json` (6,033 B) is already uncounted |
| **(b)** external FTS5 db opened with `ATTACH` | **no** | same path rule |
| **(c)** mmap'd index file | **no** | same path rule |
| **(d)** index built lazily at first query | **no** | the cell is sampled immediately after ingest, before queries: `row["ingest"]` is written at `l1_baseline.py:797-810`, query rows begin at `:812` |
| **(e)** extra tables/columns inside `kyc.sqlite3` | **yes** | this is the +65,536 B already measured |
| **(f)** projection artifact (`graph.json`, `graph.html`, …) | **no** for KYC | KYC's cell is the sqlite file; the projection lives in `know-your-context-projection/` (2,426 B, uncounted) |

### 3.4 Would a reviewer call it cheating

There is a clean, mechanical test that separates (a)–(d) from a real artifact:

> **Delete the file. Does the product still answer?**
> If yes, it is a cache and excluding it is fair — that is what
> `kyc.sqlite3.codeintel-cache.json` is ("can only change cost, never answers",
> `code_intel_sql.py:74`) and what graphify's `cache/` is.
> If no, it is the artifact, and excluding it makes the cell compare an index against a
> cache.

A body FTS sidecar fails that test: bodies are not derivable from the store (the store keeps
`files.sha256`, not content), so the sidecar **would be required to answer** and its exclusion
would be an accounting trick, not a cache. Under the current harness it would score 0 bytes
and the cell would read MENANG. That is the exact failure mode
`docs/frameworks/LEDGER.md` L-017 warns about, inverted: the cost would move, not vanish.

Two mechanisms survive that test:

- **(d) lazily built at first query** — legally uncounted today because the sample is taken
  before queries run. But bodies still have to come from somewhere, and the store does not
  hold them; the only source is the corpus directory, which is present at ingest and absent
  in any real deployment where the store is the artifact.
- **(f) the projection artifact** — KYC's `graph.json` is genuinely uncounted, but it is
  built by `GraphProjector` from store rows, so it cannot carry data the store lacks.

The honest conclusion is a fact, not a plan: **a body channel can be made to score 0 bytes
under the current harness, and that move is indistinguishable from lowering the cell** —
the same class of change condition 10 of CLOSED-WON forbids ("No threshold was lowered",
`docs/plans/LEVEL-LOOP-V4.md:70`).

---

## 4. The statistical question: what n resolves a 0.0092 gap

### 4.1 The measured per-query data

From `bench/institutional/results/repobench-run1/summary.json` (`per_query`, 484 paired qids,
same pairing the published run used):

| quantity | value |
|---|---|
| paired queries | 484 |
| mean MRR@10, KYC | 0.353521 |
| mean MRR@10, codegraph | 0.362602 |
| mean paired difference | **−0.009082** |
| SD of paired differences | 0.372508 |
| SE of the mean | 0.016932 |
| t | −0.536 |
| two-sided p (normal approx.) | ≈ 0.59 (published Wilcoxon p = 0.56, `p_holm` 1.0) |
| queries where KYC > codegraph / < / = | 182 / 185 / 117 |
| Cliff's delta (all pairs) | −0.0123 |

The min-detectable-effect note published with the run — `|d| ≥ 0.13` at n = 484 — corresponds
to a raw MRR difference of `0.13 × 0.3725 = 0.0474`, i.e. **5.2× the observed 0.0091 gap**
(`bench/institutional/stats.py:276-292`, `min_detectable_effect = (z_{1−α/2} + z_power)/√n`).

### 4.2 Required n

Paired design, two-sided, power 0.80/0.90, holding the observed SD and the observed effect
fixed:

| α | power | required n | available paired queries in the segment |
|---|---|---|---|
| 0.05 (uncorrected) | 0.80 | **13,205** | 15,136 (484/500 × 15,636) |
| 0.05 (uncorrected) | 0.90 | 17,677 | 15,136 |
| 0.00833 (Holm, 6 metrics) | 0.80 | **20,373** | 15,136 |
| 0.00833 (Holm, 6 metrics) | 0.90 | 25,849 | 15,136 |

Arithmetic: `n = ((z + z_power) · SD / Δ)² = (2.8016 × 0.372508 / 0.009082)² = 13,205`.

### 4.3 What that means — and the fact that decides it

1. **Uncorrected p < 0.05 is reachable** inside the existing 15,636-query segment:
   13,205 < 15,136. At n = 15,136 the same effect gives p ≈ 0.0027.
2. **Holm-corrected significance is not reachable**: 20,373 > 15,136. The published run
   corrects across 6 metrics per opponent (`summary.json.manifest.correction`,
   `"holm per opponent over 6 metrics"`).
3. **The direction is negative.** KYC is behind by 0.0091. More samples do not turn the TIE
   into a win — they turn it into a **certified loss**. At n = 15,136 the same signed effect
   is p ≈ 0.0027 *against* KYC. The current TIE exists only because n = 484 is too small to
   resolve 0.0091; enlarging the sample is the one action guaranteed to make the level
   worse, not better.
4. **Sampling cannot move the effect-size gate at all.** CLOSED-WON condition 3 requires
   |Cliff's δ| ≥ 0.147 (`docs/plans/LEVEL-LOOP-V4.md:63`). Cliff's δ is a dominance
   proportion: its expectation is fixed by the two distributions and does not grow with n —
   more data tightens its interval around −0.012, it does not push it toward 0.147. To reach
   δ = 0.147 by changing the ranking, KYC would need MRR ≈ 0.4295 against codegraph's 0.3626
   (measured by shifting the per-query KYC values until δ crosses 0.147): **+0.076 MRR, i.e.
   8.4× the observed gap**, and above the largest point estimate any lever has produced
   (+0.0294 reranker, `rerank-prototype.md:154`; +0.0267 body, `body-index-tradeoff.md:78`).

So the answer to "is the TIE under-sampled or true" is: **the TIE is under-sampled, and that
under-sampling is the only thing keeping L1 from being a measured loss.** The statistical
question is not how to sample to a win; it is that no sample size in this segment can
produce one.

---

## 5. What the metric rewards, and where KYC's strength would decide

### 5.1 What RepoBench-v1.1 actually asks

From `docs/institutional/segments.md:163-169` and `.cache/institutional/normalized/repobench-v1.1-python/test.jsonl`:
the query is `import_statement + "\n\n" + cropped_code` (a file with one line removed); the
candidate pool is that row's own `context[]` snippets (2–75, mean 11.29); the gold is the
snippet that defines the identifier the removed line used.

Measured on the 484 paired queries:

| property | value |
|---|---|
| queries in which the **gold identifier name** appears verbatim | **484 / 484 (100 %)** |
| queries in which the gold's dotted module path appears verbatim | 303 / 484 (62.6 %) |
| pool size, mean / median | 10.29 / 8 |
| corpus | 4,309 unique snippets, mean 3,764.2 B |

The identifier is in the query **by construction** — the removed line uses it — and the
answer is "which of ~10 snippets defines this name you were just handed". That is a
name/path-association task with a small pool. It is not a repository-structure task, and a
product's import graph, call edges and node hierarchy have nothing to bind to: 95 % of
candidate documents carry no import statement at all, and the querying file is never in the
pool (`docs/institutional/ordering-fix.md:88-100`).

This is consistent with everything three independent levers measured: body +0.0267, reranker
+0.0294, line-aware tokenizer +0.0226 — all "landing at +0.02–0.03 on the same segment is the
segment's ceiling, not a coincidence" (`ordering-fix.md:289-293`).

### 5.2 One alternative public segment where the graph is the deciding factor

**SWE-bench-Lite file localization.** Public (300 test instances, 12 repos, MIT), already on
this host (`.cache/institutional/swebench-lite/test.parquet`, sha256 `7a21f37b…3551b4`,
recorded at `docs/institutional/segments.md:245-247`). Derived label: the file(s) touched by
the gold patch. Repos are required on disk, which is what makes it a structural task.

Measured on the 300 test instances:

| property | value |
|---|---|
| instances / repos | 300 / 12 (`django` 114, `sympy` 77, `matplotlib` 23, `scikit-learn` 23, rest ≤17) |
| files touched per gold patch | mean **1.00**, median 1, max 1 — **100 % single-file** |
| issue text contains the gold file's **basename** | **69 / 300 (23.0 %)** |
| issue text contains the gold file's **full path** | **48 / 300 (16.0 %)** |
| issue text contains a `File "…py"` traceback frame | 49 / 300 (16.3 %) |
| issue text contains no gold basename and no path | **231 / 300 (77.0 %)** |

Stated as a fact: **for 77 % of instances a filename/path matcher has nothing to match on.**
Locating the file requires following the reported behaviour — the failing symbol, its callers,
the module that defines it — which is what `graph_edges` (`calls`, `imports`) and the import
resolver are for. On a real repository KYC does build those edges: measured on `gin`
(109 files accepted, 3,280 symbols) — `calls` 2,078, `imports` 47, `references` 5,
`contains` 3,280. RepoBench builds `imports: 226` across 491 pools because its corpus
structurally cannot supply them (`ordering-fix.md:55-63`).

Caveats a reader must be given with that number:

- the label is **derived** (the patch's file paths), not published as a retrieval gold set;
  it must be declared as derived in any pre-registration, not presented as an official metric;
- the task needs the 12 repositories cloned at their base commits — `django` alone is 114
  distinct commits;
- `docs/institutional/segments.md:245-253` currently records SWE-bench-Lite as *not* a
  retrieval segment for the opposite reason (no candidate set, no relevance label). That
  entry describes the patch-generation task; the localization label above is a different,
  derivable quantity, and the difference has to be stated rather than glossed.

A second candidate, with its cost measured: **CrossCodeEval** (NeurIPS 2023 D&B, Apache-2.0,
`python/line_completion_rg1_bm25.jsonl`, 2,665 Python examples, 471 repos), designed so the
completion *requires* cross-file context. Downloaded and inspected on this host
(`data.tar.xz`, 41,997,264 B, HTTP 200). It is a better conceptual fit — the gold file is the
one defining a symbol used elsewhere, and the needed file is named in the prompt only
**6 / 2,665 (0.2 %)** of the time, with its module stem present in the prompt's import lines
**718 / 2,665 (26.9 %)** — but it ships prompts and three retrievers' outputs, **not the
repositories** ("Please email us if you need the raw data", `cceval/README.md`), so scoring a
retriever on it means cloning 471 repos. That is a cost, not a blocker, but it is larger than
SWE-bench-Lite's 12.

---

## What the evidence rules out

| option | why it is off the table |
|---|---|
| **"The opponents win because they index code bodies; add bodies."** | False premise. codegraph stores `docstring` + `signature` and no body (`schema.sql:31-32`, `files.content_hash` only, `:69`); graphify stores an 80-char docstring sentence (`extract.py:1754`) and no body. Neither has embeddings. The channel KYC lacks is docstring+signature — already priced at +32,768 B → MRP 0.3600, `p_holm` 0.93, cell MENANG→SETARA (LEDGER L-017). |
| **"The 256 MiB ceiling is a product promise blocking the body channel."** | The ceiling is an internal RAM/wedge guard (`projection.py:139-153`, added 2026-11-16 in a bug-fix commit), undocumented in README/contracts/ADRs, and governs `graph.json` — not `kyc.sqlite3`. At L1 the store is 0.27 % of it. The constraint that flipped the cell is a ±2 % tolerance this repo wrote (`verifier.py:121-137`). Treating the ceiling as a promise inflates an internal constant into an external contract. |
| **"Move the body index to a sidecar and the artifact cell stays MENANG."** | Mechanically true — `artifact_bytes` stats one file (`l1_baseline.py:630`) and KYC already keeps 41,227 B (5.4 %) uncounted, including a product sidecar. But it fails the delete-test: bodies are not derivable from a digest-only store, so the sidecar would be required to answer and its exclusion would be a redefinition of the cell, which CLOSED-WON condition 10 forbids. graphify's 76.6 % exclusion is legitimate only because its cache is not on the query path. |
| **"The TIE may just be under-sampled; get more queries."** | It is under-sampled — 13,205 pairs are needed for uncorrected p < 0.05, and 15,136 are available. But the effect is **negative**, so at full n the TIE becomes a certified loss (p ≈ 0.0027 against KYC), and Holm (20,373 needed) is out of reach anyway. Sampling cannot move Cliff's δ, which is 12× below the 0.147 gate and would need +0.076 MRR to reach it. |
| **"RepoBench is measuring what KYC competes on."** | The gold identifier is in the query in 484/484 cases and the pool averages 10.29 snippets; 95 % of candidate documents carry no import statement. The task is name→definition over a tiny pool. Three independent levers all saturated at +0.02–0.03 MRR, which is the segment's ceiling. |
| **"A better ranker closes the last 0.009."** | MRR ≤ Recall@10 (0.3535 vs 0.8347), so reordering has headroom, but the measured best stable reranker reaches 0.3829 and still fails the δ gate at +0.0365. The gap to the gate is 8.4× the gap to codegraph. |
| **"Publish a win on the strength of p or of recall@10."** | recall@10 is already Holm-significant against both opponents (0.8347 vs 0.7769 / 0.7397) and is *not* the level's primary metric; MRR@10 is, and it is a loss in point estimate. Recording recall@10 as the win would be a metric substitution, which condition 1 ("ahead of both opponents on the level's primary metric") and the ledger's L-017 both exclude. |

---

## Reproduction

```bash
cd /root/know-your-context

# Q1 — opponent schemas and stores (read-only)
sed -n '20,40p;67,77p;117,123p' \
  /root/.hermes/tools/codegraph-env/node_modules/@colbymchenry/codegraph-linux-x64/lib/dist/db/schema.sql
sed -n '1493,1500p' \
  /root/.hermes/tools/codegraph-env/node_modules/@colbymchenry/codegraph-linux-x64/lib/dist/db/queries.js
.venv/bin/python - <<'PY'
import sqlite3; p=".cache/competitive-acquisition/benchmarks/L1/run11/stores/codegraph/rep1/input/.codegraph/codegraph.db"
c=sqlite3.connect(f"file:{p}?mode=ro",uri=True)
print(c.execute("select count(*),sum(length(ifnull(docstring,''))),sum(length(ifnull(signature,''))) from nodes").fetchone())
PY

# Q2 — the constant and its only refusal site
sed -n '137,167p' src/know_your_context/projection.py
sed -n '590,625p' src/know_your_context/projection.py

# Q3 — what is measured, and the uncounted bytes already present
sed -n '379,386p;628,636p' bench/competitive/runners/l1_baseline.py
du -b .cache/competitive-acquisition/benchmarks/L1/run11/stores/kyc/rep1/* \
      .cache/competitive-acquisition/benchmarks/L1/run11/stores/graphify/rep1/graphify-out/graph.json

# Q4 — paired statistics and required n
.venv/bin/python - <<'PY'
import json, statistics as st, math
s=json.load(open("bench/institutional/results/repobench-run1/summary.json"))
q=sorted(set(s["per_query"]["kyc"]) & set(s["per_query"]["codegraph"]))
d=[s["per_query"]["kyc"][i]["mrr@10"]-s["per_query"]["codegraph"][i]["mrr@10"] for i in q]
m, sd = st.mean(d), st.stdev(d)
print(len(q), "mean", round(m,6), "sd", round(sd,6), "n_req", round(((1.959964+0.8416212)*sd/abs(m))**2))
PY

# Q5 — RepoBench query composition and SWE-bench-Lite localization label
.venv/bin/python - <<'PY'
import json, os
rows={json.loads(l)["qid"]: json.loads(l) for l in open(".cache/institutional/normalized/repobench-v1.1-python/test.jsonl")}
s=json.load(open("bench/institutional/results/repobench-run1/summary.json"))
n=h=0
for qid in sorted(set(s["per_query"]["kyc"]) & set(s["per_query"]["codegraph"])):
    r=rows[qid]; n+=1; h += r["gold_ids"][0].split("::")[2].lower() in r["query"].lower()
print("gold identifier in query: %d/%d"%(h,n))
PY
.venv/bin/python - <<'PY'
import re, os, pyarrow.parquet as pq   # pyarrow installed into .venv for this read only
d=pq.read_table(".cache/institutional/swebench-lite/test.parquet").to_pydict()
f=lambda p: re.findall(r"^diff --git a/(\S+) b/", p or "", flags=re.M)
n=len(d["instance_id"]); base=sum(1 for p,q in zip(d["problem_statement"],d["patch"]) if f(q) and os.path.basename(f(q)[0]).lower() in (p or "").lower())
print(n, "instances; gold basename in issue text:", base)
PY
```

Environment note: `pyarrow==26.0.1` was installed into `.venv` to read the SWE-bench-Lite
parquet for the §5.2 counts; no repository file, dataset or threshold was modified, and
nothing was committed.