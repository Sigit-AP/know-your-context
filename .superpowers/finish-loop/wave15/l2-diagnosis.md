# L2 Diagnosis — g11w12 KYC ingest findings (wave15)

Scope: DIAGNOSIS ONLY. No source edits, no benchmarks. Evidence from static reads of
`src/know_your_context/` at HEAD 4064f32e, a read-only copy of the wave12 KYC store
(`/root/.hermes/cache/scratch/g11-wave12/kyc/rep1/L1-kyc/kyc.sqlite3` → `/tmp/l2diag/kyc.sqlite3`,
1,712,128 B = 1.633 MiB, matching the finding), and cheap import/RSS probes in `/tmp/l2diag`.

Harness facts (read-only, `/root/.hermes/cache/scratch/stress3/harness_final.py`):
KYC ingest argv = `kyc --store <rep>/kyc.sqlite3 ingest-directory input --max-files 1024` (line 151);
RSS = `wait4` ru_maxrss of the whole ingest process (line 294); artifact = `kyc.sqlite3` bytes (line 190).

## RC-1: ingest_peak_rss_mb (KYC 80.16 vs graphify 69.38 MB)

**Hypothesis.** The gap is dominated by KYC's fixed process floor, not corpus scaling. Measured
floor: bare venv python 10.8 MB; `python -m know_your_context --version` 18.6 MB; a **1-file**
`ingest-directory` in /tmp peaks at **64.7 MB**. Corpus-dependent delta (1 file → 45 ingested files)
is only ~15 MB. Two import-time costs make the floor: (a) `pydantic` via `domain.py:30` (+8 MB
standalone, 11→19 MB); (b) **`pypdf` + `cryptography` (+24 MB, 10→34 MB)** pulled by
`ingest/documents.py:50` (`from pypdf import PdfReader`), which `ingest/pipeline.py:188-194` imports
unconditionally at module top level (try/except ImportError) — so every ingest pays for PDF support
even on a PDF-free corpus. The residual ~15 MB corpus term is the whole-corpus proposal graph:
`_RunState.proposals_nodes/proposals_edges` (`pipeline.py:523-524`) accumulate one pydantic
`GraphNode`/`GraphEdge` (`graph_model.py:383,450` — BaseModel, not dataclass) per symbol/contains-edge
for the entire run (`_collect_proposal_nodes`, `pipeline.py:1265,1480-1529`), then
`_primary_suggestions` (`pipeline.py:1531-1574`) re-inserts all of them into a `UniversalGraph`.
Probe: 2069 GraphNodes ≈ +4-5 MB, 2069 GraphEdges ≈ +2 MB, before the graph copy.

**Observations.** Import-ladder probe (ru_maxrss): start 11 MB → `store` 30 MB → `ingest.pipeline`
51 MB (new modules: `pypdf`, `cryptography`, `_openssl`, `cffi`). `store.py:191-234` already caps
mmap/cache on the ingest path (SUB-209 `plan_for_ingest_rss`), and the db is 1.6 MB, so SQLite
pragmas cannot explain 80 MB. Resolve pass is already batched (`RESOLVE_BATCH=4096`,
`pipeline.py:118,735-742`).

**Excluded causes.** (1) SQLite mmap/page-cache RSS — ruled out: `plan_for_ingest_rss` zeroes both
by default (store.py:232-233, tuning.py:192-209) and db is 1.6 MB. (2) Unbounded resolve pass —
ruled out: batched at 4096 since SUB-185 (pipeline.py:715-742). (3) Whole-corpus file bytes held —
ruled out: `_Analyzed` deliberately drops content (pipeline.py:491-504, SUB-186), Phase B window is
`workers*4` files (pipeline.py:1106). (4) Harness artifact — same wait4 method for both products;
graphify's lower floor reflects its smaller import graph.

**Controls.** Same harness/host/corpus for both products; KYC RSS band tight (80.04–80.18) across
3 reps → deterministic fixed cost, not GC noise. 1-file ingest reproduces 64.7 MB floor with an
empty store, proving corpus-independence of the dominant term.

**Diagnostic commands.**
```
/usr/bin/time -v /root/know-your-context/.venv/bin/python -c pass 2>&1 | grep Maximum
/usr/bin/time -v /root/know-your-context/.venv/bin/python -c "import pypdf" 2>&1 | grep Maximum
mkdir -p /tmp/x/input && echo 'def f(): pass' > /tmp/x/input/a.py && cd /tmp/x && \
  /usr/bin/time -v /root/know-your-context/.venv/bin/python -m know_your_context \
  --store /tmp/x/k.sqlite3 ingest-directory input 2>&1 | grep Maximum
python -c "import sys; import know_your_context.ingest.pipeline as p; \
  print([m for m in sys.modules if m.startswith(('pypdf','cryptography'))])"
```
Falsifier: if lazy-importing `documents` (move import inside the document branch at
pipeline.py:1126-1135) does not drop the 1-file floor by ~20 MB, the hypothesis is wrong.

**Smallest original design.** Make the document lane a lazy import: move `from ... import documents`
out of pipeline.py's module scope into `_analyze_one`'s document branch (or a per-process lazy
loader), so code-only ingests never load pypdf/cryptography (~-20 MB floor). Second, replace the
pydantic `GraphNode`/`GraphEdge` proposal accumulation with the plain dicts already normalized for
the store, building the `UniversalGraph` only when split suggestions are requested (~-8-10 MB at
L1). Both are behavior-preserving; determinism is unaffected (same rows, same report fields).

## RC-2: ingest_artifact_mb (KYC 1.633 vs graphify 0.685 MB)

**Hypothesis.** Three compounding structural choices, in size order: (1) **secondary indexes are
49% of the file** — 0.797 MiB of indexes vs 0.684 MiB for all four v3 data tables combined
(dbstat on the wave12 store); the 8 indexes on `symbols`/`graph_edges`/`unresolved_refs` alone are
0.625 MiB. (2) **Node proliferation in the document lane**: 40 markdown files mint 1377 `paragraph`
+ 418 `section` symbols (of 2069 total), each with a 41-char text `node_id`, a duplicated `path`
(61 KB aggregate), and a `contains` edge (2069 of 2227 edges) that re-stores both endpoint ids
(182 KB of source/target text). (3) **1279 unresolved_refs rows** (1059 `failed`, mostly markdown
link refs) at ~258 B/row. graphify's artifact for the same corpus: 1075 nodes / 1242 links in a
0.685 MiB JSON — i.e., KYC persists ~2x the entities *plus* index amplification.

**Observations.** dbstat: graph_edges 0.262 MiB + its 2 indexes 0.289 MiB; symbols 0.246 MiB + its
4 indexes/PK 0.314 MiB; unresolved_refs 0.164 MiB + 2 indexes 0.146 MiB. JSON-equivalent payload of
all rows ≈ 1.2 MB; page overhead + indexes account for the rest of 1.633 MiB. Schema refs:
indexes created in `store.py:305-349` (v3), `:420-421` (v6); v7 already dieted 3 indexes
(`store.py:425-442`). WAL mode + auto_vacuum=0 (pragmas read from the copy); freelist only 7 pages,
so the size is live data, not bloat from deletes.

**Excluded causes.** (1) Freelist/vacuum bloat — ruled out: 7 free pages of 418. (2) Event-sourcing
tables (event_log/node_revision/evidence) — ruled out: 5/0/0 rows, ~13 pages total. (3) Embeddings
or blob columns — ruled out: schema has none; all payloads are short TEXT/INTEGER. (4) Harness
measuring the wrong file — ruled out: harness_final.py:188-190 measures `kyc.sqlite3` only;
wal/shm sidecars are 0 B/32 KB and excluded.

**Controls.** Store copied read-only from the wave12 rep1 work root; size matches the finding
(1.633 MiB). Row counts are deterministic functions of the frozen corpus (pipeline contract,
pipeline.py:23-27). graphify artifact read from the same wave12 run for scale comparison only.

**Diagnostic commands.**
```
cp /root/.hermes/cache/scratch/g11-wave12/kyc/rep1/L1-kyc/kyc.sqlite3 /tmp/k.sqlite3
python - <<'EOF'
import sqlite3
c = sqlite3.connect('/tmp/k.sqlite3')
print(c.execute("SELECT name, SUM(pgsize) FROM dbstat GROUP BY name ORDER BY 2 DESC").fetchall())
print(c.execute("SELECT kind, COUNT(*) FROM symbols GROUP BY kind").fetchall())
print(c.execute("SELECT status, COUNT(*) FROM unresolved_refs GROUP BY status").fetchall())
EOF
```
Falsifier: if `DROP INDEX` on the 8 v3 secondary indexes + `VACUUM` on a copy does not yield
≈1.0 MiB, index amplification is not the dominant term.

**Smallest original design.** (a) Extend the v7 index diet: drop or make partial the indexes the
ingest/query hot paths provably don't need at L1 scale (`idx_symbols_kind`, `idx_symbols_path`,
one of the two edge adjacency indexes if the query planner tolerates it) behind a schema-v8
migration — measured v7 precedent shows ~0.3-0.6 MiB recoverable. (b) Intern repeated strings:
store `path` once per file (symbols reference `files.path` by FK) and consider integer surrogate
ids internally with text ids materialized at the boundary — removes the 3-4x duplication of 41-char
node ids. (c) Reconsider per-paragraph symbol granularity for markdown (section-level nodes with
paragraph offsets as metadata) — the single largest entity-count lever (~-1700 rows, ~-1700
contains edges).

```json
[
  {
    "root_cause_id": "RC-g11w12-graphify-ingest_peak_rss_mb",
    "finding_id": "F-g11w12-graphify-ingest_peak_rss_mb",
    "hypothesis": "KYC's ingest peak RSS is dominated by a fixed ~65 MB process floor (measured: 1-file ingest peaks at 64.7 MB vs 80.16 MB on the full corpus): pydantic via domain.py:30 (+8 MB) and pypdf+cryptography (+24 MB) imported unconditionally at module scope by ingest/pipeline.py:188-194 via ingest/documents.py:50, on top of the 18.6 MB CLI import baseline. The residual ~15 MB corpus term is the whole-run pydantic GraphNode/GraphEdge proposal accumulation (pipeline.py:523-524,1265,1480-1529) re-inserted into a UniversalGraph in _primary_suggestions (pipeline.py:1531-1574).",
    "controls": "Same harness (wait4 ru_maxrss, harness_final.py:294), host, and frozen corpus for both products; KYC band 80.04-80.18 MB across 3 reps is deterministic; 1-file ingest on an empty store reproduces the 64.7 MB floor, proving corpus-independence of the dominant term; mmap/page-cache already capped by default on the ingest path (store.py:232-233, hardware/tuning.py:192-209).",
    "observations": "Import ladder (ru_maxrss): bare python 10.8 MB; +store 30 MB; +ingest.pipeline 51 MB with new modules pypdf/cryptography/_openssl/cffi; pypdf alone 10->34 MB. 1-file ingest-directory peak 64.7 MB. Probe: 2069 GraphNodes +4-5 MB, 2069 GraphEdges +2 MB before the UniversalGraph copy. Resolve pass already batched (RESOLVE_BATCH=4096, pipeline.py:118,735-742); file bytes are not retained (pipeline.py:491-504, SUB-186).",
    "excluded_causes": [
      "SQLite mmap/page-cache RSS: plan_for_ingest_rss zeroes both by default and the db is 1.6 MB (store.py:191-234)",
      "Unbounded resolve pass materializing all refs: batched at 4096 since SUB-185 (pipeline.py:715-742)",
      "Whole-corpus content buffers: _Analyzed drops bytes by design; Phase B window is workers*4 files (pipeline.py:1106)",
      "Harness measurement artifact: identical wait4 method and env for both products"
    ],
    "confidence": "high",
    "diagnostic_commands": [
      "/usr/bin/time -v /root/know-your-context/.venv/bin/python -c \"import pypdf\" 2>&1 | grep Maximum",
      "mkdir -p /tmp/x/input && echo 'def f(): pass' > /tmp/x/input/a.py && cd /tmp/x && /usr/bin/time -v /root/know-your-context/.venv/bin/python -m know_your_context --store /tmp/x/k.sqlite3 ingest-directory input 2>&1 | grep Maximum",
      "/root/know-your-context/.venv/bin/python -c \"import sys, know_your_context.ingest.pipeline; print([m for m in sys.modules if m.startswith(('pypdf','cryptography'))])\""
    ],
    "status": "PROPOSED"
  },
  {
    "root_cause_id": "RC-g11w12-graphify-ingest_artifact_mb",
    "finding_id": "F-g11w12-graphify-ingest_artifact_mb",
    "hypothesis": "The 1.633 MiB KYC store is ~49% secondary indexes (0.797 MiB of indexes vs 0.684 MiB for all four v3 data tables; the 8 indexes on symbols/graph_edges/unresolved_refs are 0.625 MiB, store.py:305-349,420-421) stacked on entity proliferation: the document lane mints 1377 paragraph + 418 section symbols from 40 markdown files (2069 symbols total), each carrying a 41-char text node_id, a duplicated path (61 KB aggregate), and a contains edge (2069 of 2227 edges) that re-stores both endpoint ids (182 KB), plus 1279 unresolved_refs rows (1059 failed). graphify persists 1075 nodes/1242 links in 0.685 MiB of JSON for the same corpus.",
    "controls": "Byte breakdown measured with sqlite3 dbstat on a read-only copy of the wave12 rep1 store (size matches finding exactly: 1,712,128 B); freelist is 7 of 418 pages, so size is live data not vacuum bloat; row counts are deterministic functions of the frozen corpus (pipeline.py:23-27); harness measures kyc.sqlite3 only (harness_final.py:188-190).",
    "observations": "dbstat: graph_edges 0.262 MiB + 2 indexes 0.289 MiB; symbols 0.246 MiB + 4 indexes/PK 0.314 MiB; unresolved_refs 0.164 MiB + 2 indexes 0.146 MiB. JSON-equivalent row payload ~1.2 MB. Schema v7 already dropped 3 indexes for byte cost (store.py:425-442). event_log/node_revision/evidence are empty (5/0/0 rows). No embeddings or blob columns exist in the schema.",
    "excluded_causes": [
      "Freelist/auto_vacuum bloat: 7 free pages of 418; auto_vacuum=0 but nothing to reclaim",
      "Event-sourcing/audit tables: 5 event_log rows, 0 node_revision/evidence (~13 pages total)",
      "Embeddings or large blob payloads: schema contains only short TEXT/INTEGER columns",
      "Harness measuring sidecars: artifact_bytes targets kyc.sqlite3 alone; wal=0 B, shm=32 KB excluded"
    ],
    "confidence": "high",
    "diagnostic_commands": [
      "cp /root/.hermes/cache/scratch/g11-wave12/kyc/rep1/L1-kyc/kyc.sqlite3 /tmp/k.sqlite3 && python -c \"import sqlite3; c=sqlite3.connect('/tmp/k.sqlite3'); print(c.execute('SELECT name, SUM(pgsize) FROM dbstat GROUP BY name ORDER BY 2 DESC').fetchall())\"",
      "python -c \"import sqlite3; c=sqlite3.connect('/tmp/k.sqlite3'); print(c.execute('SELECT kind, COUNT(*) FROM symbols GROUP BY kind').fetchall(), c.execute('SELECT status, COUNT(*) FROM unresolved_refs GROUP BY status').fetchall())\""
    ],
    "status": "PROPOSED"
  }
]
```
