# Can each product attempt CodeXGLUE AdvTest?

Investigation, not measurement. The question is structural: can `know-your-context`
(henceforth KYC), `graphify` and `codegraph` take the CodeXGLUE AdvTest segment —
**natural-language docstring → function body** — and return an identity that maps to
the gold function, without a driver inventing the capability the product lacks.

Everything below was produced on this host from the artifacts under
`.cache/institutional/normalized/codexglue-advtest/` (gitignored). No product code
was modified, no benchmark runner was touched, nothing was committed. Scratch
workspace: `/root/.hermes/cache/scratch/cxg/`.

| Product | Version / path | Structurally attemptable? | Valid on `code_nodoc`? |
|---|---|---|---|
| know-your-context | this repo, `.venv` | **Partly** — `query` returns no candidates; `/api/search` does emit ranked ids | **No** — no channel reads a function body |
| graphify | `0.9.91`, `/usr/local/bin/graphify` | **No** — no scored candidate list | **No** — keyword match on labels/paths only |
| codegraph | `1.6.2`, `/root/src/codegraph/dist/bin/codegraph.js` | **Yes** (only one with a native ranked id list) | **No** — indexes name + docstring + signature, not body |

The short version: **all three rank by symbol name and file path, and AdvTest masks
every function name to `Func`.** None of the three has an index over function bodies.
On the honest variant the only surviving signal is the file path, which the dataset
supplies and which the masking does not remove — so each product produces a number
that measures filename coincidence, not docstring→body retrieval.

---

## 1. Corpus shape as shipped

```console
$ cd .cache/institutional/normalized/codexglue-advtest
$ /root/know-your-context/.venv/bin/python - <<'EOF'
import json
d=json.loads(open('corpus.jsonl').readline()); print(list(d.keys()))
EOF
['code', 'code_nodoc', 'corpus_id', 'doc_id', 'language', 'path', 'segment']
```

The documented variant exists, on every row, for both query splits:

```console
corpus rows: 45244   rows with code_nodoc: 45244
test queries: 19210
```

Corpus geometry, measured over `corpus.jsonl` (the file a driver would materialize):

| Property | Value |
|---|---|
| Rows (candidate functions) | 45,244 |
| Distinct `path` values | 9,573 |
| Functions per path | mean 4.73, max 180 (`yinkaisheng/Python-UIAutomation-for-Windows/uiautomation.py`) |
| `code_nodoc` total bytes | 34.7 MB |
| `code_nodoc` body size | mean 767 B, median 434 B |
| Bodies under 60 B after stripping | 0 (0.0 %) |

**What the tree would look like.** One function per file is the only shape KYC's
`ingest-directory` accepts (it indexes symbols per file, and the corpus ships one
function per row). That means 45,244 `.py` files, and it forces a choice that has a
direct bearing on every result below:

- **Keep the real path** (`nwo/path/to/file.py`) → 9,573 paths for 45,244 functions,
  so up to 180 functions collide on one filename and all but one is lost.
- **Disambiguate the filename** (`…/file__017.py`) → no collisions, but the path is
  now synthetic, and the path is *the only channel any of these three products has*
  (proved in §3.3). A disambiguated tree therefore manufactures the signal it then
  measures.

The 50-file probe below used the second option with the real directory prefix
retained (`buckket/twtxt/twtxt/cache.py`, collisions suffixed), which is the most
generous shape for the products and still the shape that biases upward.

---

## 2. Leakage: the clause that invalidates any other measurement

In this dataset the published code carries its own docstring, so the gold function
literally contains the query. Measured with the builder's probe
(`" ".join(query.split())[:60] in " ".join(body.split())`, i.e. first 60 normalized
characters of the docstring searched in the whitespace-normalized gold body):

```console
$ /root/know-your-context/.venv/bin/python - <<'EOF'   # replay of .cache/institutional/build_dataset.py:222-259
...
EOF
leak in code       : 17730/19210 = 92.30%
still in code_nodoc:    23/19210 =  0.12%
```

`.cache/institutional/normalized/build-report.json` pins
`"test_gold_docstring_leaks_into_code": "17730/19210"` (= **92.3 %**) and
`"test_gold_docstring_still_in_code_nodoc": "111/19210"` (= **0.58 %**).

> **Any measurement on CodeXGLUE AdvTest computed over `code` is invalid.** 92.3 % of
> the gold functions contain the query verbatim, so a substring matcher scores near
> ceiling with no retrieval ability. The only admissible field is `code_nodoc`, where
> leakage falls to 0.58 % (my replay of the same probe: 0.12 % — same conclusion, and
> the pinned 0.58 % is the conservative figure to quote).

One discrepancy is recorded rather than papered over: replaying the builder's own
probe against `test_code.jsonl` reproduces 92.30 % exactly but gives **23** residual
leaks, not the pinned **111**. Both are ≈ 0 and neither changes the ruling; the
pinned number is used in the claim above because it is the stricter of the two. A
naive exact-substring probe (no whitespace normalization) under-reports the leak at
84.35 %, which is why the whitespace-normalized definition is the one quoted.

---

## 3. KYC — the empirical run

### 3.1 Structural facts (file:line)

The store keeps no function text. Every column that could hold it:

```console
$ /root/know-your-context/.venv/bin/python -c "import sqlite3; c=sqlite3.connect('store.sqlite3'); ..."
symbols                    ['node_pk','name','kind_id','path_id','line','col']
files                      ['path','sha256','size','mtime','language','generated_hint','extraction_version']
retrieval_v2_symbols_fts   ['name','kind','path']
retrieval_v2_symbols_trigram ['name','path']
```

`files` stores a **sha256 of the content, not the content**. The two lexical indexes:

- `src/know_your_context/retrieval_v2/fts.py:124` —
  `fts5(name, kind, path, content='', contentless_delete=1)`
- `src/know_your_context/retrieval_v2/trigram.py:122` —
  `fts5(name, path, ..., tokenize='trigram')`
- `src/know_your_context/retrieval_v2/lookup.py:19-30` — the cascade is
  FTS5/BM25 over `(name, kind, path)` with weights `name 20, kind 5, path 1`, then
  exact-name, then LIKE on name/path, then bounded fuzzy on name.

No column, index or code path anywhere holds a function body. That is the root cause,
and it is a design choice (store size, and the no-embedding boundary), not a bug.

### 3.2 Build and ingest the 50-file tree

```console
$ cd /root/.hermes/cache/scratch/cxg            # 50 files, one gold function each, code_nodoc only
$ /root/know-your-context/.venv/bin/know-your-context --store store.sqlite3 ingest-directory tree --max-files 100
{"stats":{"proposed":50,...},"proposal":{"edges":61,"nodes":111,"refs_parked":293},"status":"proposal",...}
$ /root/know-your-context/.venv/bin/know-your-context --store store.sqlite3 apply-ingest --json
{"file_nodes":50,"files_applied":50,"nodes_applied":111,"symbol_nodes":61,...}
```

### 3.3 The query verb returns no candidates

Note the contract: `knowledge.query` takes **`purpose`**, not `query`
(`src/know_your_context/contracts.py:218-237`), and the mandatory response metadata
alone exceeds a 1024-token budget:

```console
$ echo '{"purpose":"Try loading given cache file.","token_budget":1024}' | ... query -
{"error":{"code":"METADATA_EXCEEDS_BUDGET","message":"mandatory metadata alone needs 1278 tokens over the 1024-token budget"}}
```

At a workable budget, the gold query returns a *structural* graph answer, not a
retrieval answer:

```console
$ echo '{"purpose":"Try loading given cache file.","token_budget":4096}' | ... query - | jq '{candidates, confidence, routing, results: [.results[] | {node_id, summary, p}][0:3]}'
{"candidates": [], "confidence": "0.000000000000", "routing": "ranked",
 "results": [{"node_id":"module:5f74…","summary":"cache.py","p":"0.000000000000"},
             {"node_id":"function:1702907227dda53f7b572c2dfe971cd4","summary":"Func","p":"0.000000000000"},
             {"node_id":"module:dc47…","summary":"files.py","p":"0.000000000000"}]}
```

`candidates` is empty and **every `p` is `0.000000000000`** — including for the query
`"Func"`, which returns 49 results all at `p = 0.0`. On a fresh store the query verb
has no relevance signal to emit, so a benchmark driver cannot read a ranking from it
at all.

The scored symbol surface is the webview route (`src/know_your_context/serve/webview.py:946`
→ `SymbolLookup`), which is what `/api/search` serves. It works, and it returns a
mappable identity:

```console
$ curl -s -H "Authorization: Bearer $TOKEN" \
   "http://127.0.0.1:8731/api/search?q=Try%20loading%20given%20cache%20file.&limit=5"
{"count":2,"query":"Try loading given cache file.","results":[
  {"kind":"function","line":1,"name":"Func",
   "node_id":"function:42624b91f20817fed02f452a2f4e1cf7",
   "path":"buckket/twtxt/twtxt/cache.py","score":24.066896082621493,"source":"fts"},
  {"kind":"function","line":1,"name":"Func",
   "node_id":"function:98ca0d4a6bb1d003e1e4fea058177fe0",
   "path":"tnkteja/myhelp/.../coverage/files.py","score":13.128381602016535,"source":"fts"}]}
```

So the returned `node_id` **is** mappable to the gold: `path` is returned directly, and
`get-node` on the id confirms it (`"provenance":["code://buckket/twtxt/twtxt/cache.py#L1"]`).
Identity resolution is not the problem. The problem is what produced the score.

### 3.4 The decisive experiment: replace every body, keep every path

Two trees with identical paths and identical `def Func(...)` lines; in the second,
every body was replaced with `return zzz_unrelated_placeholder_token_xyz`.

```console
$ graphify update .   # (treeB built the same way for KYC)
$ ... SymbolLookup().search(store, 'Try loading given cache file.', limit=5)

tree  (real code_nodoc bodies): 2 hits
   score=24.0669 name='Func' path=buckket/twtxt/twtxt/cache.py
   score=13.1284 name='Func' path=tnkteja/.../coverage/files.py

treeB (all bodies replaced with a placeholder): 2 hits
   score=23.8250 name='Func' path=buckket/twtxt/twtxt/cache.py
   score=12.9354 name='Func' path=tnkteja/.../coverage/files.py
```

Same documents, same order. The 0.24 score delta is a BM25 collection statistic
(61 vs 50 symbols changes average document length), not evidence of body text. The
gold was "retrieved" because the docstring says **cache** and the file is **cache.py**.

Corroborating probes:

```console
$ # tokens that exist ONLY in a body and never in a path
  'nonperiodic_lightcurve_features' -> 0 hits
  'current_user'                    -> 0 hits
  'annotation_metadata'             -> 0 hits
  'cpu_other_load'                  -> 0 hits   (7/7 such probes: 0 hits)
$ # the masked name, which is the same for every function
  query "Func" -> 0 candidates, 49 results, all p=0.0
```

### 3.5 What the hits actually are, across the 50 queries

Split by whether any docstring content-word appears as a substring of the gold *path*:

| Subset | n | KYC hit@10 |
|---|---|---|
| docstring word appears in gold path | 21 | **20 / 21** |
| no docstring word in gold path | 29 | **5 / 29** (17 %, i.e. at chance for k=10 over 50 docs) |
| all | 50 | 25 / 50 (rank-1: 15 / 50) |

A channel that hits 95 % when the word is in the filename and 17 % when it is not is
a filename matcher.

### 3.6 Verdict — KYC: **UNSUPPORTED**

Structural reason: `retrieval_v2` indexes `symbols(name, kind, path)` and the store
persists only a sha256 of file content, so **no code path in KYC ever reads a function
body**. AdvTest masks every function name to `Func`/`arg_0`, removing the name channel
by design. The one signal left is the path, which is not what the task asks about.
KYC can be *made to emit numbers* on this segment (via `/api/search`, not via
`query`), and those numbers are path-coincidence artifacts — they are not a
CodeXGLUE result and must not be reported as one.

---

## 4. graphify

```console
$ cd …/cxg/gfy && graphify update .          # code extraction needs no LLM
  warning: 2 file(s) had syntax errors and may be partially extracted: …
[graphify watch] Rebuilt: 99 nodes, 54 edges, 46 communities
Code graph updated.                              (2.09 s, exit 0)

$ graphify query "Try loading given cache file."
Graph: graphify-out/graph.json (99 nodes) | Traversal: BFS depth=2
       | Start: ['cache.py', 'entrypoints.py', 'oauth_filename (str): …'] | 7 nodes found
NODE cache.py [src=buckket/twtxt/twtxt/cache.py loc=L1 community=cache.py]
NODE Func()   [src=buckket/twtxt/twtxt/cache.py loc=L1 community=cache.py]
…
```

It indexes the tree correctly and its output carries `src=` file paths, so a driver
can map a node to the gold file. But:

- **No score and no ranked candidate list.** `query` returns "N nodes found" as BFS
  context (max depth 2, `--budget` 2000 tokens). Order is traversal order from
  keyword-selected seeds, not relevance. The help states the contract: `query, path
  and explain exit 0 with an answer, 3 when a name is ambiguous` — an ambiguous name
  is an error, not a ranking.
- **It does not index body text.** Probes that exist only inside bodies:

```console
$ graphify query "shelve"      -> No matching nodes found.
$ graphify query "Loading"     -> No matching nodes found.
$ graphify query "zzz_unrelated_placeholder_token_xyz" -> No matching nodes found.
```

- Its seed selection is keyword matching against node labels, and every label in this
  corpus is `Func` (`graphify query "Func"` → 3 nodes, all `Func()`/`file.py` pairs,
  no discrimination).

50-query profile: 21/21 hit when a docstring word is in the gold path, 4/29 when it
is not — the same filename-matching profile as KYC.

**Verdict — graphify: UNSUPPORTED as a retrieval scorer.** It can ingest the tree and
name the right file, but it answers with unordered BFS context. A driver that sorts
those nodes and calls the result a ranking has authored the metric itself; the run
would measure the driver.

---

## 5. codegraph

`which codegraph` → not found, so the binary is not installed; the source tree at
`/root/src/codegraph` is built (`dist/bin/codegraph.js`, v1.6.2) and runs under Node
26 only with the override (the CLI prints an unsupported-version banner on every
invocation and still exits 0 — recorded, not silently suppressed):

```console
$ CODEGRAPH_ALLOW_UNSAFE_NODE=1 node /root/src/codegraph/dist/bin/codegraph.js init .
◆  Indexed 49 files
●  104 nodes, 60 edges in 1.4s          exit 0
```

It is the only one of the three with a native ranked candidate list:

```console
$ CODEGRAPH_ALLOW_UNSAFE_NODE=1 node …/codegraph.js query "Try loading given cache file." -j -l 10
[{"node":{"id":"file:buckket/twtxt/twtxt/cache.py","kind":"file","name":"cache.py",
          "filePath":"buckket/twtxt/twtxt/cache.py","startLine":1,"endLine":9},
  "score":21.915066272691476},
 {"node":{"id":"file:takluyver/entrypoints/entrypoints.py","kind":"file",…},"score":15},
 {"node":{"id":"function:4c95ce…","kind":"function","name":"Func",
          "docstring":"oauth_filename (str): The filename of the oauth credentials file…"},
  "score":10.091273382788874}, …]
```

Two findings matter more than the ranking:

1. **The identity it ranks first is a `file:` node, not the gold function.** Asking for
   function-kind hits changes the answer completely:

```console
$ … codegraph.js query "Try loading given cache file." -j -l 5 -k function
score=10.091 Func thebigmunch/gmusicapi-wrapper/gmusicapi_wrapper/musicmanager.py:1
```

   The gold function in `buckket/twtxt/twtxt/cache.py` is **absent** from the
   function-kind list, even though its file node scored 21.9. A valid run has to
   report file-level and function-level separately, because they are different tasks.

2. **It indexes the docstring, not the body.** The codegraph database makes this
   explicit — `nodes_fts` is `(id, name, qualified_name, docstring, signature)`:

```console
$ /root/know-your-context/.venv/bin/python -c "
import sqlite3; c=sqlite3.connect('cg/.codegraph/codegraph.db')
print([r[1] for r in c.execute('PRAGMA table_info(nodes_fts)')])"
['id', 'name', 'qualified_name', 'docstring', 'signature']
```

   `code_nodoc` strips exactly the `docstring` field, so on the honest variant codegraph's
   function-level FTS is reduced to `Func` for all 45,244 candidates. Body-only tokens
   are invisible:

```console
$ … codegraph.js query "shelve" -j -l 3      -> hits: 0
$ … codegraph.js query "zzz_unrelated_placeholder_token_xyz" -j -l 3 -> hits: 0
```

   One indexing caveat, recorded rather than hidden: codegraph indexed **49 of the 50**
   files — it silently skipped
   `tnkteja/myhelp/virtualEnvironment/lib/python2.7/site-packages/coverage/files.py`,
   which parses cleanly under Python's own `ast.parse`. So its counts here are on 49
   documents while KYC's and graphify's are on 50; the direction of every comparison
   below is unaffected, but the denominators are not identical.

50-query profile: 19/21 hit when a docstring word is in the path, 5/29 (5/29 at
function-kind) when it is not.

**Verdict — codegraph: ATTEMPTABLE structurally, not validly scoreable on
`code_nodoc`.** It is the only product whose output is already a ranked
`(id, score)` list that maps to the gold. But its FTS is
`(id, name, qualified_name, docstring, signature)` with no body column, so on the
honest variant only `file:` nodes score, via the path. A real run is possible only as
a file-level retrieval, which is not the published function-level task.

---

## 6. Side-by-side, 50 queries, one tree

Same 50 `code_nodoc` functions, same queries, run serially on this host:

| Subset | n | KYC hit@10 | codegraph hit@10 (function-kind) | graphify hit |
|---|---|---|---|---|
| all queries | 50 | 25/50 | 24/50 (17/50) | 25/50 |
| docstring word in gold path | 21 | 20/21 | 19/21 (12/21) | 21/21 |
| no docstring word in gold path | 29 | 5/29 | 5/29 (5/29) | 4/29 |

All three collapse onto the same line. Chance for hit@10 over 50 documents is 20 %
(10/50); on the subset the task actually tests, all three sit at or below it.

---

## 7. Smallest enabling change, per product

| Product | Smallest change that makes an honest attempt possible | In scope of current claims? |
|---|---|---|
| **KYC** | Persist normalized **body text** per symbol (new `symbols.body` or sidecar `symbol_bodies(node_pk, text)`, populated at ingest from the extractor's own slice) and add `body` to the FTS5 column list `(name, kind, path, body)` with a weight. Schema v9 + SQL-migration parity + ingest write + lookup weight — three modules plus a migration. | **New capability**, not a config change. The store is deliberately digest-only (`files.sha256`); keeping bodies makes the artifact O(corpus) instead of O(symbols) and moves the protected artifact-size baseline. FTS is deterministic and stays inside the no-model boundary — this is allowed, it is just not built. |
| **codegraph** | Put the **function body** into the same lexical index that already holds `docstring` on the node — `nodes_fts` is `(id, name, qualified_name, docstring, signature)`, so this is one more column plus the extractor writing it. | Opponent-side change; not ours to make. |
| **graphify** | Emit a **scored candidate list** from `query` instead of unordered BFS context. | Opponent-side change; not ours to make. |

To size the KYC change honestly, a pure-Python BM25 over the same `code_nodoc` bodies
was run **outside the product** as a bound on what a body-FTS would buy. This is a
simulation of the proposed change, not a KYC result:

```console
SIMULATED body-FTS (BM25 over code_nodoc): rank1=22/50 (44%) hit@10=34/50 (68%)
vs. KYC today (path-only, /api/search):    rank1=15/50 (30%) hit@10=25/50 (50%)
```

So the minimal change roughly doubles rank-1 — and still leaves a *lexical* matcher,
which is structurally behind the embedding-based retrievers the segment is published
against. The change makes the segment **attemptable**; it does not make KYC
**competitive** on it.

---

## 8. The answer

**Can KYC claim CodeXGLUE competitiveness today? No.**

Three reasons, in order of strength:

1. **No run exists.** Nothing in this repo has ever produced a CodeXGLUE number —
   `.cache/institutional/` contains a normalized dataset and instruments, not a
   result. A claim needs a run.
2. **No channel exists to run it on.** `retrieval_v2` indexes `(name, kind, path)` and
   the store persists a sha256 rather than file content, so KYC never reads a function
   body. AdvTest masks names by construction. The only surviving signal is the file
   path, and a body-swap experiment (§3.4) shows the ranking is unchanged when every
   body is replaced — so any number KYC produces here measures filename coincidence.
3. **The published task is semantic.** Docstring → body needs meaning, not tokens;
   even the smallest enabling change (§7) lands at a lexical ceiling.

The per-product ruling, restated plainly:

| Product | Ruling |
|---|---|
| know-your-context | **UNSUPPORTED.** No body index; of the three indexed fields, `name` is what AdvTest masks and `path` is all that is left. |
| graphify | **UNSUPPORTED** as a scorer; indexes the tree correctly but returns unordered BFS context with no score. |
| codegraph | **ATTEMPTABLE** mechanically (native ranked ids, mappable to gold); **not valid** on `code_nodoc`, where its function-level channel is the stripped docstring and only `file:` nodes score. |

This is the finding, not a gap to be closed with a shim. Building a driver that ranks
CodeXGLUE candidates for KYC would produce a number about the driver.

---

## Reproduction

```bash
# corpus shape + leakage replay
cd .cache/institutional/normalized/codexglue-advtest     # corpus.jsonl, test.jsonl
# tree, ingest, query, body-swap, 50-query sweep
ls /root/.hermes/cache/scratch/cxg/       # probe.py, manifest.json, results50.json, tree/, treeB/, gfy/, cg/
/root/know-your-context/.venv/bin/python /root/.hermes/cache/scratch/cxg/probe.py
```

Artifacts on disk: `probe.py` (the 50-query sweep), `results50.json` (per-query
ranks for all three), `manifest.json` (gold mapping for the 50 files), `store.sqlite3`
/ `storeB.sqlite3` (the body-swap pair), `gfy/graphify-out/graph.json`,
`cg/.codegraph/`.
