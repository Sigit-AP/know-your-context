# Next benchmark wave — L1 serial baseline plan

**Status:** `PLANNED — NOT YET RUN.` Corpus admitted (G1–G5 closed); execution chain still broken at G7 (no frozen query set), G6 (no fan-out), G8 (no harness), G9 (product identity unresolved), G10 (freeze unresolved), G12 (no scorer). This document is the exact plan to close those gates and run the first measurable wave. Nothing in it is a result.

**Authorities:** `docs/plans/finish-2-competitive-verdict.md` (§3 workload table, §5 raw contract, §6 loop, §7 commands), `docs/research/competitor-benchmark-execution-gate.md` (§2–§7), `docs/research/final-score-schema.md` (§1–§4), `docs/plans/FINISH-COORDINATOR.md`, `.superpowers/finish-loop/wave5/finish2-gate-ruling.md` (G1–G16 status, A1–A4 ambiguities).

**Frozen corpus identity (do not rebuild, do not re-materialize):**

- Corpus root: `/root/know-your-context/.superpowers/finish-loop/wave5/corpus-L1/L1/`
- 100 files / 16,860 loc / 1,307,413 bytes; admission mode `lower_bound` (minima 100 / 5,843 / 400,000)
- `tree_digest` (`git-blob-path-sha256-v1`): `225a9f7a9b0a494f73c3fae795b70b97fb1b6d9cee4fb035129d96ea04719dc0`
- Selection manifest: `.superpowers/finish-loop/wave5/l1-selection.json`, sha256 `82cb6d7e1977942f6e76ad7dae86dacc79bcdce11043addb8988613ab92801fc`
- Composition warning (ruling A3): 41 `.md`, 22 `.yml`, 16 extensionless, 14 `.json`, 4 `.py`, 2 `.toml`, 1 `.mdc`, **0 `.ts`**. W1 symbol targets are scarce; up to 4 of 20 cells may land `BELUM TERUKUR` for target non-resolvability. This is recorded, never fixed by post-hoc corpus edits.

---

## 0. Pre-conditions that must close before any timed command runs

These are gates, in dependency order. A timed repetition started with any of them open is contaminated evidence and must be discarded.

| Gate | Closure artifact | Owner scope |
|---|---|---|
| G9 product identity | `wave6/product-identity.json` — one pinned executable per product, version probe output, sha256 of the executable/entrypoint | coordinator |
| G10 run freeze | `wave6/run-freeze.json` — content digest of the dirty tree (see §1.2) | coordinator |
| G7 query manifest | `bench/competitive/quality/query-manifest-L1.json` + `wave6/query-resolvability.json` | query-set author |
| G6 fan-out | `wave6/fan-out-report.json` — per-file canonical path/sha256/bytes/product input path/match | fan-out builder |
| G8 harness | `bench/competitive/loop/l1_harness.py` + tests; emits the §5 raw contract | harness builder |
| G12 scorer | `bench/competitive/score.py` + tests implementing `final-score-schema.md` | scorer builder |

### 0.1 G9 — pin product identity (resolve the 0.9.91/0.9.95 split)

Ruling G9 found two resolvers disagreeing on Graphify. Pin exactly one per product; record the loser as unused:

| Product | Pinned executable | Version | Identity proof |
|---|---|---|---|
| kyc | `/root/know-your-context/.venv/bin/know-your-context` | `know-your-context 0.3.0` | `sha256sum` of the entrypoint + `pip show know-your-context` digest |
| graphify | `/root/know-your-context/.venv/bin/graphify` | `graphify 0.9.95` | sha256 of entrypoint; `/usr/local/bin/graphify` (0.9.91) is **excluded** from PATH for the window |
| codegraph | `/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph` | `1.6.2` | sha256 of the resolved JS entrypoint; runtime node v24.16.0 behind the shim recorded (host node v26.12.1 declared unsupported — record as limitation, do not "fix" by switching node) |

Verification commands (exit 0 required, output captured into `product-identity.json`):

```bash
cd /root/know-your-context
.venv/bin/know-your-context --version
.venv/bin/graphify --version
/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph --version
sha256sum .venv/bin/know-your-context .venv/bin/graphify \
  /root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph
```

### 0.2 G10 — freeze the dirty tree honestly (ambiguity A1)

The KYC tree is dirty and `bench/competitive/**` is untracked, so `HEAD 4064f32e9e79abe3ca0e9195f4373511894faf60` does not describe the measurement apparatus. Per `FINISH-COORDINATOR.md` ("Freeze HEAD **or a content digest including uncommitted source**"), freeze a **content digest**, and get an explicit coordinator ruling recorded in `wave6/run-freeze.json` that the digest form satisfies the §7 preflight. Until that ruling exists in writing, G10 stays `[N]` and no timed run starts.

```bash
cd /root/know-your-context
git rev-parse HEAD
git status --short
# content digest over tracked+untracked source that decides gates:
git ls-files --cached --others --exclude-standard -z \
  | sort -z | xargs -0 sha256sum > wave6/tree-content-manifest.txt
sha256sum wave6/tree-content-manifest.txt   # this digest is the run identity
```

---

## 1. G7 — frozen L1 query manifest (the hard stop; build this first)

Plan §3: L1 = 10 queries total, **6 W1 + 4 W2**, concurrency 1, one query per agent. W1 = callers/traversal depth-1 against a target **proven present in every index**; W2 = named/text lookup with frozen budget. Store query **IDs**, not just text.

### 1.1 Target resolvability probe (before freezing anything)

For each candidate W1 target symbol `S` (drawn from the 4 `.py` files — the only shared symbol surface), prove it resolves in all three products on the real L1 bytes. Untimed; this is capability probing, not measurement:

```bash
cd /root/know-your-context
# KYC (fresh store per probe root)
.venv/bin/know-your-context --store /tmp/probe-kyc.sqlite3 ingest-directory \
  .superpowers/finish-loop/wave5/corpus-L1/L1 --max-files 1024
.venv/bin/know-your-context --store /tmp/probe-kyc.sqlite3 \
  codeintel callers-of '{"symbol": "S"}'
# Graphify (build once into a probe dir outside the corpus)
.venv/bin/graphify update /tmp/probe-graphify-input   # staged copy, see §2
.venv/bin/graphify explain "S" --graph /tmp/probe-graphify-input/graphify-out/graph.json
# CodeGraph
/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph init -y /tmp/probe-codegraph-input
/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph query "S" \
  -p /tmp/probe-codegraph-input --json
```

A target that fails to resolve in **any one** product is rejected as a W1 target (per ruling §3: `w1_hit` must be `BELUM TERUKUR` rather than measured against a target one product cannot see). Record every candidate and its verdict in `wave6/query-resolvability.json`. If fewer than 6 targets survive, the shortfall is recorded as corpus-composition limitation (A3) — **never** repaired by swapping corpus files.

### 1.2 Manifest format

`bench/competitive/quality/query-manifest-L1.json`, schema `competitive-quality-query-manifest.v1` (the existing `bench/competitive/quality/contract.py:load_manifest` validates it):

```json
{
  "schema": "competitive-quality-query-manifest.v1",
  "level": "L1",
  "corpus_sha256": "225a9f7a9b0a494f73c3fae795b70b97fb1b6d9cee4fb035129d96ea04719dc0",
  "comparison": {"mode": "equal-level"},
  "frozen_at": "<utc>",
  "queries": [
    {"id": "L1-W1-1", "workload": "W1", "intent": "caller",
     "target": "<symbol>", "depth": 1,
     "expected": {"label": "relevant", "answer_ids": ["<symbol>"]}},
    "... 6 W1 total ...",
    {"id": "L1-W2-1", "workload": "W2", "intent": "text",
     "query": "<frozen text>", "budget_tokens": 1024,
     "expected": {"label": "relevant", "answer_ids": ["<path-or-node-id>"]}},
    "... 4 W2 total ..."
  ]
}
```

Freeze rule: after this file is written and its sha256 recorded in the run manifest, **no threshold, target, text, budget, or golden may change** (verdict doc §10 kill; execution gate §5). `sha256sum` of this file goes into every ledger row as `workload_id`.

---

## 2. G6 — same-byte fan-out to three product input trees

One canonical corpus, three read-only staged inputs, independently rehashed. Outputs always outside the input tree.

```bash
cd /root/know-your-context
CANON=.superpowers/finish-loop/wave5/corpus-L1/L1
OUT=/root/.hermes/cache/scratch/finish2/<RUN>
for p in kyc graphify codegraph; do
  mkdir -p "$OUT/inputs/$p"
  cp -a "$CANON/." "$OUT/inputs/$p/"          # byte-identical copy
done
# independent rehash per product tree, compared file-for-file to the manifest:
.venv/bin/python -m bench.competitive.corpus.verify_materialized \
  --plan .superpowers/finish-loop/wave5/level-plan-seven-source.json \
  --inventory bench/competitive/corpus/canonical-inventory.json \
  --level-dir "$OUT/inputs/kyc" --level L1 \
  --json wave6/fanout-kyc.json
# (repeat for graphify, codegraph)
```

`wave6/fan-out-report.json` must contain, per file: canonical path, sha256, bytes, product input path, match result — 100 rows × 3 products, 0 mismatches required. Graphify's `graphify-out/` and CodeGraph's `.codegraph/` are written under `$OUT/stores/<product>/`, never inside `$OUT/inputs/<product>/`.

---

## 3. G8 — harness emitting the §5 raw contract

New `bench/competitive/loop/l1_harness.py` (the existing `wave_runner.py` is a probe-only skeleton; `run.py` is a different instrument and must not be mixed in). Per `(level, product, repetition)` it must emit one JSON row with:

- `run_id`, `level`, `product`, `repetition`, `corpus_id`, `corpus_sha256`, `workload_id` (query manifest sha256), `harness_sha256`, product version + executable sha256, host id, start/end UTC;
- `ingest`: `wall_s`, child CPU s, `peak_rss_mb`, files selected/indexed/failed, `artifact_mb` (declare per product what is counted: KYC sqlite bytes / Graphify `graph.json` bytes / CodeGraph sqlite+wasm bytes), `exit`, `timed_out`;
- `query`: per query ID — workload (W1/W2), target, `wall_ms`, exit code, timeout, typed error, hit boolean, result count, payload sha256, payload bytes;
- aggregate: `query.all.p50_ms` (nearest-rank, convention recorded), `query.w1.{hits,n}`, `query.w2.{hits,n}`, `query.error_count`, `query.queries` (must equal `w1.n + w2.n` = 10), `query.sigkill`, `query.peak_agg_rss_mb`, `query.solo_w1.{p50_ms,n}`;
- raw stdout/stderr file paths + sha256, exit code.

Peak RSS: sample `/proc/<pid>/status` `VmHWM` of the child process tree at exit (plus poll during run); record the sampling method in the manifest. Timeout: 120 s per query, 600 s per ingest (L1 scale); a timeout is an error and its latency is censored at the timeout value, counted separately.

### Exact per-cell commands (what the harness executes)

Fresh store per repetition; serial; nothing else running.

**KYC**

```bash
# ingest
/usr/bin/time -v .venv/bin/know-your-context \
  --store "$OUT/stores/kyc/rep<N>/kyc.sqlite3" \
  ingest-directory "$OUT/inputs/kyc" --max-files 1024
# W1 (6×): callers-of, depth 1
.venv/bin/know-your-context --store "$OUT/stores/kyc/rep<N>/kyc.sqlite3" \
  codeintel callers-of "{\"symbol\": \"<target>\", \"depth\": 1}"
# W2 (4×): text/named lookup, budget 1024
.venv/bin/know-your-context --store "$OUT/stores/kyc/rep<N>/kyc.sqlite3" \
  query "{\"text\": \"<frozen>\", \"token_budget\": 1024}"
```

**Graphify** (0.9.95, venv binary; PATH stripped of `/usr/local/bin/graphify`)

```bash
# ingest (build graph from staged input; no LLM labeling — --no-label keeps it deterministic)
.venv/bin/graphify update "$OUT/inputs/graphify" --force
#   graph artifact: $OUT/inputs/graphify/graphify-out/graph.json — but per §5 the
#   artifact must live outside the input tree; run with cwd=$OUT/stores/graphify/rep<N>
#   and pass --graph explicitly for queries.
# W1 (6×): traversal depth 1 equivalent
.venv/bin/graphify explain "<target>" \
  --graph "$OUT/stores/graphify/rep<N>/graphify-out/graph.json"
# W2 (4×):
.venv/bin/graphify query "<frozen text>" --budget 1024 \
  --graph "$OUT/stores/graphify/rep<N>/graphify-out/graph.json"
# exit semantics: 0 answer / 3 ambiguous (record `ambiguous` flag + candidate count) / 4 no-match (hit=false, not an error)
```

**CodeGraph** (1.6.2, npm-bundle shim)

```bash
# ingest
/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph init -y "$OUT/inputs/codegraph"
#   artifact: $OUT/inputs/codegraph/.codegraph/ — relocate/copy to $OUT/stores/codegraph/rep<N>/
#   after build and rehash; input tree must remain pristine for the next rep.
# W1 (6×):
/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph callers "<target>" \
  -p "$OUT/inputs/codegraph" --json
# W2 (4×):
/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph query "<frozen text>" \
  -p "$OUT/inputs/codegraph" --json --limit 10
```

If a product cannot execute a workload shape as specified (e.g. Graphify `explain` has no depth-1 callers mode), record the exact capability gap in the ledger and mark dependent cells `BELUM TERUKUR` — do not substitute a different command and call it the same metric.

---

## 4. Run window — serial, 3 clean repetitions, contamination controls

Execution gate §4, verbatim obligations:

1. **One clean window.** Before starting: assert no other harness, test suite, agent, build, indexer, or unrelated workload is live (`ps aux` snapshot into the manifest; check for `pytest`, `node`, `codegraph` daemons, `graphify watch`). CodeGraph daemons: `codegraph daemons` must show none running against any input path; stop leftovers first.
2. **Serial order.** `for rep in 1 2 3: for product in kyc graphify codegraph: ingest; 10 queries; 6 solo W1 probes`. Never two products concurrently. L1 concurrency = 1, so `storm_rss_mb` is degenerate (ruling A4): report it as single-process peak query RSS, label degenerate, and per F2-F a single sample is never a win — the 3-rep band is mandatory for this metric.
3. **Fresh stores.** Each `(product, rep)` starts from an empty store dir; stale stores are never reused (§4 checkbox).
4. **Contamination rule.** If any unexpected load is detected during a rep (another process, a cron tick, a coordinator child), that rep is **discarded and rerun** — never averaged or annotated into validity.
5. **Failure semantics.** A fast run with failed queries is not a latency win: `q_p50_ms`/`solo_w1_ms` are unscorable when `error_count > 0` (score schema §2); non-latency metrics may still score if their own values are valid.
6. **Instability rule.** If the three reps of a metric disagree beyond the declared stability rule (5 % relative tolerance + absolute floors from score schema §3), the metric is not publishable until investigated and the clean set regenerated.

### Separate ledgers (execution gate §5)

Three append-only ledgers, never merged except by join key:

```
$OUT/ledger-kyc.jsonl
$OUT/ledger-graphify.jsonl
$OUT/ledger-codegraph.jsonl
```

Join key per row: `run_id + level + corpus_id + corpus_sha256 + workload_id + product + repetition`. Each row carries every field from §3 plus `parser/scorer version`. `tail -1` is never a canonicalization rule; duplicate `(level, product, rep)` keys are rejected.

### Reported statistic

Per metric per product: **median of the 3 clean reps + observed min–max band**. The band feeds `observed_noise_half_band` in the scorer's tolerance. No favorable-sample selection.

---

## 5. G12 — canonical scorer (build before the run; it is capacity-free)

`bench/competitive/score.py`, pure functions, implementing `final-score-schema.md` exactly:

- duplicate-rejecting canonicalizer (never `tail -1`);
- per-metric direction and denominators per the §2 registry (10 metrics);
- tolerance: `max(absolute_floor[metric], 0.05 * max(|a|,|b|), observed_noise_half_band)` with floors `wall_s:1.0, rss_mb:10.0, artifact_mb:1.0, p50_ms:100.0, rate:0.01, sigkill:1.0`; hit rates exact-fraction zero-tolerance;
- pairwise `MENANG/SETARA/KALAH` vs graphify and vs codegraph separately; combined per §3 (`MENANG` iff both pairwise `MENANG`, `KALAH` iff both `KALAH`, else `SETARA`; either opponent missing → `BELUM TERUKUR`);
- reconciliation: `wins+ties+losses == scored_metrics`, `10 - scored == BELUM TERUKUR` per level; no rounding before verdict;
- 500% arithmetic per execution gate §6: per-metric only, direction-correct formula, raw values shown, zero/absent opponent → `null` + `unbounded: true`, both-zero → `SETARA`. Never averaged across metrics or products.

Tests from synthetic rows must reproduce the schema's worked invariant and reject duplicates; an absent opponent must yield `BELUM TERUKUR`, not `SETARA`.

---

## 6. Publication shape (what may be claimed from this wave)

Per the gate ruling §2.2:

- **Permitted:** a per-level (L1), per-metric, per-opponent table labelled **`PARSIAL`**, every missing cell explicitly `BELUM TERUKUR`, pairwise verdicts kept separate, no total across levels, no combined opponent number.
- **Forbidden:** any L1 product-level headline ("KYC wins on measured metrics"), any L1–L4 aggregate, any claim that Finish #2 is accepted/complete/final, any superiority claim while L5/L6 are unmeasured, any 500% claim not computed per-metric from raw values.
- **Mandatory limitations block beside any table:** (a) L2 host-inadmissible by construction (`4*1024**3` RAM floor > MemTotal on this 4 GB host — unsatisfiable, needs bigger hardware or a reviewed contract amendment); (b) L3/L4 host-inadmissible (2 < 4 physical cores) and L4 additionally corpus-insufficient (short 329,309 loc / 1,972,103 B; L4 minima are a frozen measurement of a different, now-absent corpus); (c) L1 corpus is documentation-heavy (4 `.py`, 0 `.ts`) — W1 target scarcity is a corpus-composition limitation; (d) `storm_rss_mb` degenerate at concurrency 1; (e) CodeGraph ran on node v24.16.0 behind the shim while host node is v26.12.1.

---

## 7. First improvement-finding intake (loop step 2, verdict doc §6)

After the L1 table exists, open the failure/weakness ledger — **separate ledgers per opponent**, entries only from measured cells:

- `wave6/improvement-ledger-graphify.jsonl` and `wave6/improvement-ledger-codegraph.jsonl`, each entry: `ledger_id`, competitor, level `L1`, metric, observed value + denominator, expected contract, raw-artifact paths/digests, severity, reproducibility (rep count), whether KYC or competitor behavior.
- Intake rule: every `KALAH` cell and every `SETARA`-within-band cell where KYC is nominally behind generates exactly one entry; `BELUM TERUKUR` cells generate a gap entry classified as corpus/harness/capability, never as a loss.
- Then loop steps 3–7 (root-cause → plan → build in isolated worktree → independent review → same-level retest from fresh pristine artifacts). Kill criteria per §6.2 apply. No patch is justified by a headline alone; no retest reuses the baseline run ID.

---

## 8. L2/L3/L4 gates — honest status

| Level | Corpus | Host | Status |
|---|---|---|---|
| L2 | legal (planner deficits 0, 1,000 files planned) | **INADMISSIBLE** — RAM floor `4,294,967,296` > MemTotal `4,101,312,512` (short 184.7 MiB); unsatisfiable by construction on 4 GB hardware | `BELUM TERUKUR` — record, do not fake; needs bigger host or reviewed contract amendment |
| L3 | legal (5,000 files / 1,514,460 loc / 64,635,428 B planned, deficits 0) | **INADMISSIBLE** — 2 < 4 physical cores, RAM short | `BELUM TERUKUR` |
| L4 | **INSUFFICIENT** — short 329,309 loc / 1,972,103 B beyond the entire 7-source eligible pool; minima are frozen measurements of a corpus that no longer exists | also inadmissible (cores, RAM) | `BELUM TERUKUR` — only eligible-pool growth (new external sources, own admission review) or a reviewed contract amendment can move it; the staged L4 acquisition (`.cache/competitive-acquisition/20261122-l4`, `STAGED_NOT_ADMITTED`) must **not** be promoted |
| L5/L6 | unreachable by a wide margin | inadmissible | `BELUM TERUKUR`; no extrapolation from L4 |

Gate order for any future level: corpus admission → materialization → independent rehash → host admission → fan-out → query manifest → harness → 3 clean reps → scorer → independent review. No level inherits admission from another.

---

## 9. Sequenced work orders (disjoint paths, no two agents on one file)

1. **Scorer** (capacity-free, closes G12 + Finish #1 method gaps): `bench/competitive/score.py` + `tests/competitive/test_score.py`.
2. **Query manifest** (closes G7): resolvability probe → `bench/competitive/quality/query-manifest-L1.json` + `wave6/query-resolvability.json`.
3. **Product identity + freeze** (G9/G10): `wave6/product-identity.json`, `wave6/run-freeze.json` + coordinator ruling on A1.
4. **Harness** (G8): `bench/competitive/loop/l1_harness.py` + tests; must emit §3 row contract.
5. **Fan-out** (G6): `wave6/fan-out-report.json`.
6. **Run window** (only after 1–5 verified): serial 3×3, ledgers, raw logs under `$OUT`.
7. **Score + review** (G14): scorer over ledgers; independent non-runner reviewer recomputes every metric, median, band, verdict from raw rows and signs `wave6/audit-L1.json`.
8. **Improvement intake**: §7 ledgers.

Hard stops throughout: no commits/resets/stashes; no corpus edits after freeze; no threshold changes after seeing results; no daemon evidence in CLI cells; no historical numbers promoted forward; `BELUM TERUKUR` never read as zero/pass/tie/loss.
