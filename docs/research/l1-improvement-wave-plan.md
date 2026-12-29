# L1 Improvement Wave Plan — run2 baseline

**Date:** 2026-11-25
**Status:** PLAN (docs-only wave; no code, no benchmark, no commit in this wave)
**Baseline:** L1 run2, `VALID_WITH_LIMITATIONS` — `docs/research/l1-run2-report.md`, independently verified `docs/research/l1-run2-verification.md`
**Evidence root:** `.cache/competitive-acquisition/benchmarks/L1/run2/`
**Protocol:** `docs/research/competitor-improvement-finding-schema.md` (discover → diagnose → build → audit → retest; Gates A–E)

## 0. Inputs

### 0.1 Findings consumed (7 ledger entries → 6 planned)

| finding_id | metric | verdict | KYC median | opponent median | planned |
|---|---|---|---|---|---|
| F-run2-graphify-ingest_artifact_mb | ingest_artifact_mb | KALAH | 2.246 MB | 0.738 MB | yes (W-A) |
| F-run2-graphify-solo_w1_p50_ms | solo_w1_p50_ms | SETARA (KYC ahead 713 vs 845 ms) | 713.2 ms | 844.9 ms | no — §0.3 |
| F-run2-graphify-w2_hit_rate | w2_hit_rate | KALAH | 0.75 | 1.0 | yes (W-B) |
| F-run2-codegraph-ingest_wall_s | ingest_wall_s | SETARA (KYC ahead 2.97 vs 4.64 s) | 2.97 s | 4.64 s | no — §0.3 |
| F-run2-codegraph-ingest_artifact_mb | ingest_artifact_mb | KALAH | 2.246 MB | 0.852 MB | yes (W-A) |
| F-run2-codegraph-solo_w1_p50_ms | solo_w1_p50_ms | SETARA (KYC ahead 713 vs 745 ms) | 713.2 ms | 745.2 ms | no — §0.3 |
| F-run2-codegraph-w2_hit_rate | w2_hit_rate | KALAH | 0.75 | 1.0 | yes (W-B) |

The two `w2_hit_rate` entries and the two `ingest_artifact_mb` entries are one KYC defect each observed against two opponents; they are planned as one workstream each (W-B, W-A) but **both ledger entries are updated independently** at every lifecycle step — pairwise comparisons are never merged (schema §1).

### 0.2 Verification-caveat intake correction (C2)

`l1-run2-verification.md` C2 found the intake rule ("every KALAH + every SETARA where KYC is nominally behind") was misapplied. Corrections, to be applied to the ledgers **before any build starts** (mechanical, coordinator-owned):

1. **Add** `F-run2-graphify-query_peak_agg_rss_mb` — SETARA-behind, KYC 51.66 MB vs graphify 47.11 MB. Planned as workstream **W-C** below.
2. **Annotate** the three SETARA-ahead entries (`graphify-solo_w1_p50_ms`, `codegraph-ingest_wall_s`, `codegraph-solo_w1_p50_ms`) with `observed_competitor_weakness.statement` prefixed `INTAKE-CORRECTION: KYC nominally ahead on median; entry retained per run2 emission, no build authorized`. They stay `OPEN` as records but receive **no root-cause subagent and no build** — improving a metric KYC already leads is not an improvement-loop action. They are re-scored automatically at the run3 gate.

### 0.3 Verdict targets for this wave

| metric | current | acceptance target |
|---|---|---|
| w2_hit_rate | 0.75 (3/4, all reps) | **1.0 (4/4) in every rep, both pairwise verdicts MENANG/SETARA→not-KALAH** |
| ingest_artifact_mb | 2.246 MB | **≤ 1.0 MB** (between graphify 0.74 and codegraph 0.85 is ideal; hard gate: strictly below codegraph 0.852 MB → not-KALAH vs codegraph; stretch: ≤0.74 → not-KALAH vs both) |
| query_peak_agg_rss_mb | 51.66 MB vs graphify 47.11 | close the nominal gap (≤47.1 MB) **or** accept SETARA with a recorded reason; never regress vs codegraph (141 MB) |

Protected metrics (must not regress, per `metric_registration.guardrails`): `w1_hit_rate` 1.0, `query_error_rate` 0, `query_sigkill` 0, `ingest_wall_s` median ≤3.29 s (run2 band max), `query_all_p50_ms` median ≤685 ms, `ingest_peak_rss_mb` ≤81 MB, frozen contract pins, all repo gates.

## 1. Root-cause evidence already in hand (read-only, this wave)

These observations ground every workstream's starting hypothesis; they were produced by read-only inspection of run2 artifacts, no new measurement.

**W2 miss is one query, deterministic.** `L1-W2-2 "adversarial cache test error detection"` is `hit=false` in all 3 reps with `result_count=1`; the other three W2 queries hit in all reps. The failing payload (`raw/kyc/rep1/L1-W2-2.stdout`) returns a single `import` node — `cache — import in headroom/benchmarks/agent_cost_benchmark.py:292` — with `routing: "code_index_fallback"`. The expected file `headroom/benchmarks/adversarial_ccr_tests.py` is absent from the payload even though the same file is returned for `L1-W2-4 "concurrent store evict feedback"` (10 results, all from `adversarial_ccr_tests.py`). So the store has the symbols; the fallback's matching stage misses them for this query shape.

**Fallback mechanism (code pointer for the diagnosis subagent):** `src/know_your_context/service.py` `_code_index_results()` (SUB-177 lane, ~line 913). Tokens are `_PURPOSE_TOKEN_RE.findall(purpose)[:8]` → `["adversarial","cache","test","error","detection"]`. Stage 1 `symbols_named(token)` exact + case-insensitive; stage 3 `symbols_containing(token)` **only fires when `ranked` is empty after stages 1–2**. For W2-2, stage 1/2 hit `cache` (an import in `agent_cost_benchmark.py`) → `ranked` non-empty → substring recall never runs → the 40 `test_*`/`adversarial` symbols in `adversarial_ccr_tests.py` are invisible. W2-4 hits because `concurrent`, `store`, `evict`, `feedback` are exact symbol-name matches in that file. **Starting hypothesis: exact-token short-circuit starves substring recall for queries whose tokens are common identifiers; the fix is a general ranking/recall change, not a query-specific branch.**

**Artifact size is real content, not freelist.** run2 KYC store: `page_count 575 × 4096 = 2.246 MB`, `freelist 4 pages` — VACUUM recovers ~16 KB, not the gap. Table row counts: `symbols 2607`, `graph_edges 2750`, `unresolved_refs 1121`, `files 45`, `event_log 5`. Graphify ships one 0.74 MB `graph.json`; codegraph ships 0.85 MB (sqlite + WASM grammars). The diagnosis must decompose the 2.23 MB by table/index (dbstat or equivalent) before any build: candidate levers are `unresolved_refs` payload columns, index fan-out on `symbols`/`graph_edges`, page_size, and per-row payload width — chosen by measurement, not assumed.

**RSS gap (W-C):** KYC query peak aggregate RSS 51.66 MB vs graphify 47.11 MB at concurrency 1 (declared degenerate metric, limitation (d)). Known structural fact from prior waves: the read path still imports pydantic (`store.py`/`events.py`), per-process RSS floor ~40 MB. Diagnosis is import-graph + allocation profiling of the exact W1/W2 argv, not a layering assumption.

## 2. Workstreams (one root-cause subagent each, disjoint scopes)

Every subagent brief MUST state: repo root `/root/know-your-context`; interpreter `.venv/bin/python` / `.venv/bin/pytest` (never system `python3`); **do not run the benchmark harness or any storm — the coordinator owns all measurement windows**; diagnosis is read-only + small probes (≤200 files); final reply ≤30 lines with details written to `scratch/<id>/report.md`; never commit.

### W-A — ingest_artifact_mb (F-run2-graphify-ingest_artifact_mb, F-run2-codegraph-ingest_artifact_mb)

- **Root-cause subagent:** `artifact-size-diagnosis`. Deliverable: per-table/per-index byte decomposition of a fresh L1 ingest store (dbstat or page-map), naming the top 3 space consumers with evidence, plus a falsifiable hypothesis for each (e.g. "`unresolved_refs` rows carry X bytes/row across 1121 rows = Y MB"). Controls: fresh store from current HEAD on the admitted L1 corpus (re-ingest, not the run2 store), and a byte-level diff against a store ingested with only the 4 `.py` files vs only the 41 `.md` files to separate code-index cost from knowledge cost. Output: `scratch/w-a/report.md` + updated `root_cause` blocks in both ledger entries.
- **Target metric:** `ingest_artifact_mb` median ≤ 1.0 MB (acceptance), ≤ 0.74 MB (stretch), with `ingest_wall_s` and `ingest_peak_rss_mb` inside run2 bands.
- **Expected retest command:**
  ```bash
  cd /root/know-your-context && .venv/bin/python -m bench.competitive.runners.l1_baseline run --run-id run3
  .venv/bin/python -m bench.competitive.runners.l1_baseline report --run-dir .cache/competitive-acquisition/benchmarks/L1/run3
  ```
  plus a direct size probe per rep: `stat -c%s .cache/competitive-acquisition/benchmarks/L1/run3/stores/kyc/rep{1,2,3}/kyc.sqlite3`.
- **Acceptance:** run3 `ingest_artifact_mb` KALAH→not-KALAH vs codegraph (median < 0.852 MB) in the recomputed verdict JSON; both ledger entries move `status: RETESTED` with `retest.result: IMPROVED`; no protected-metric regression; RED test (a store-size ceiling test on a fixed micro-corpus) fails pre-fix and passes post-fix.

### W-B — w2_hit_rate (F-run2-graphify-w2_hit_rate, F-run2-codegraph-w2_hit_rate)

- **Root-cause subagent:** `w2-recall-diagnosis`. Deliverable: confirm or refute the §1 short-circuit hypothesis by tracing `_code_index_results()` token-by-token for all 4 W2 queries (which stage produced each returned node, which candidate symbols were never reached); enumerate every query shape where stage-1/2 non-empty suppresses substring recall; check whether ranking (exact > ci-exact > substring, dedupe by node_id, cap 16) orders the expected file's nodes into the payload once recall is fixed. Controls: the 3 W2 queries that already hit must still hit with identical or better rank (negative control: `L1-W1-*` callers-of path untouched — fallback only fires on router `no_match`/`ambiguous`); a stale-store control (query the run2 store vs a fresh HEAD store) to rule out ingest drift. Output: `scratch/w-b/report.md` + `root_cause` blocks.
- **Target metric:** `w2_hit_rate` = **1.0 (4/4) in every rep** — this is the wave's headline acceptance.
- **Expected retest command:** same run3 commands as W-A (one shared run3 window, §5), plus the focused pre-benchmark probe the coordinator runs first:
  ```bash
  cd /root/know-your-context && .venv/bin/know-your-context --store /tmp/w2probe.sqlite3 ingest-directory .cache/competitive-acquisition/admitted/L1 --max-files 1024
  .venv/bin/know-your-context --store /tmp/w2probe.sqlite3 query '{"purpose":"adversarial cache test error detection","token_budget":1024}'
  ```
  (probe must list `adversarial_ccr_tests.py` nodes; then the timed window re-measures.)
- **Acceptance:** run3 `w2.hits/n` = 4/4 in all 3 reps; both w2 ledger entries `RETESTED/IMPROVED`; RED test (a service-level test: ingest a small tree, query a phrase whose tokens partially match common identifiers, assert the substring-reachable symbol appears) fails pre-fix, passes post-fix; **anti-overfit rules §4 are mandatory for this fix in particular**.

### W-C — query_peak_agg_rss_mb (new entry per C2 correction)

- **Root-cause subagent:** `query-rss-diagnosis`. Deliverable: allocation/import profile of the exact W1 (`codeintel callers-of`) and W2 (`query`) argv from run2 (`-X importtime` + tracemalloc on a fresh store), naming the modules/allocation sites that put KYC 4.55 MB above graphify's 47.11 MB; state explicitly whether the gap is pydantic-on-read-path, projection materialization, or per-query buffers. Note the metric is degenerate at concurrency 1 (limitation (d)) — the deliverable includes a recommendation on whether closing 4.5 MB is worth product risk at all, or whether to accept SETARA with reason. Output: `scratch/w-c/report.md` + the new ledger entry's `root_cause`.
- **Target metric:** `query_peak_agg_rss_mb` ≤ 47.11 MB, **or** a recorded `ACCEPT`-level decision that the gap is structural and bounded, with evidence.
- **Expected retest command:** same run3 window (the harness already samples per-query RSS and aggregates).
- **Acceptance:** run3 cell recomputed; either IMPROVED (≤47.11 MB median) or a signed audit note closing the finding as accepted-limitation; no latency regression (`query_all_p50_ms` ≤685 ms, `solo_w1_p50_ms` ≤723 ms).

### Explicitly not planned

`F-run2-graphify-solo_w1_p50_ms`, `F-run2-codegraph-ingest_wall_s`, `F-run2-codegraph-solo_w1_p50_ms` — SETARA with KYC nominally ahead (§0.2). No subagent, no build. They are re-scored at run3; if a wave fix regresses them into KALAH, rollback triggers (§6).

## 3. Wave sequencing

1. **Coordinator (this wave's only write):** apply the §0.2 ledger corrections (add W-C entry, annotate 3 SETARA-ahead entries). Mechanical JSONL edit; preserve every other field byte-identically.
2. **Dispatch W-A, W-B, W-C diagnosis subagents in parallel** (disjoint scopes: store schema/ingest vs `service.py` query lane vs import/allocation profiling). All read-only; no benchmark runs.
3. **Diagnosis review (Gate B):** independent reviewer accepts/rejects each hypothesis. Rejected hypotheses stay recorded.
4. **Build waves (Gate C, separate future dispatches):** one builder per accepted hypothesis, isolated worktree, RED test first with recorded failing exit code, smallest original design, copy boundary honored (graphify/codegraph behavior observed, never source).
5. **Independent audit (Gate D)** per finding: builder ≠ auditor.
6. **run3 gate (§5)** — the single shared retest window.

## 4. Anti-overfit rules (binding on every build)

Per schema §4, and sharpened for the two KALAH classes:

1. **General retrieval, not this query.** The W2 fix must change matching/ranking **policy** (e.g. recall-stage eligibility, score composition), never a per-query, per-token, per-file, or per-corpus branch. A diff containing the literals `adversarial`, `cache`, `adversarial_ccr_tests`, `L1-W2`, or any manifest query id is automatic REJECT.
2. **Representative workload:** the W2 fix is validated on at least one text-query shape not among the 4 manifest queries (the holdout set §5.2) with equal-or-better hit behavior.
3. **Adversarial case:** at least one query designed to break the shortcut — e.g. a phrase whose tokens are ALL common identifiers (`import`, `main`, `run`, `test`) where naive substring-everything would flood the payload; the fix must keep result quality (expected file present, payload within budget, no error).
4. **Holdout slice:** §5.2 queries are invisible to the builder; thresholds/limits are not tuned against them.
5. **Negative control:** the 3 already-hitting W2 queries and all 6 W1 queries must produce identical hits post-fix (payload digests may change only by added/re-ranked nodes; hits and error counts may not regress).
6. **Protected metrics:** §0.3 list, recomputed from run3 raw rows — a latency/error/RSS regression with a hit-rate win is `REGRESSED`, not a win.
7. **Artifact fix (W-A):** must shrink the store by removing/restructuring **general** per-row or per-index cost, not by dropping indexed content that any query could return (W1/W2 hit rates and `codeintel` totals are the tripwire), and not by a compression flag that merely moves cost into query latency (`query_all_p50_ms` guard).
8. **No opponent-specific conditions, no scorer exceptions, no fixture-specific branches** (schema §4 closing rule). If the only way to win is one of those, the finding is reframed as a scoped capability or rejected — not shipped.
9. **Repetition discipline:** acceptance reads the run3 median across 3 clean reps with the band; one favorable rep is insufficient (schema §6).

## 5. Re-run L1 gate (run3)

### 5.1 Gate definition

After all accepted builds land on one HEAD, the coordinator runs **one** fresh serial window, identical corpus/workload/harness invocation to run2:

```bash
cd /root/know-your-context
.venv/bin/python -m bench.competitive.runners.l1_baseline run --run-id run3
.venv/bin/python -m bench.competitive.runners.l1_baseline report --run-dir .cache/competitive-acquisition/benchmarks/L1/run3
```

Gate rules (all from the standing benchmark rules and schema Gate E):

- **Same level, same manifest, same interface, 3 reps, serial, contamination-clean** (`ps` snapshot, no other agents/pytest live; the 2-core host rule: nothing else measures while the window runs).
- **Fresh current-HEAD stores** — the harness re-ingests per rep by construction; no run2 store is reused.
- **Both opponents re-run in the same window** — verdicts are intra-ledger only; never diff run3 KYC against run2 opponent rows.
- **Full gates before the window:** `pytest`, `ruff`, `pyright`, `uv lock --check`, `license_guard`, `bench/run.py check`, `bandit -ll -r src` (CI-mirrored invocations).
- **Verdict recomputed mechanically** from raw rows; the run3 report names deltas per finding.
- **Pass criteria:** w2_hit_rate 4/4 every rep; ingest_artifact_mb < 0.852 MB median; W-C resolved per §2; zero protected-metric regressions; holdout + negative controls pass (§5.2).
- **Fail path:** any failed criterion → the implicated finding goes `REGRESSED`/`NO_CHANGE`, rollback per §6, new diagnosis — never a weakened threshold.

### 5.2 Holdout queries (frozen now, withheld from builders)

Held-out W2-shaped probes against the same admitted L1 corpus, run by the coordinator **after** the build freeze, same interface (`query` verb, budget 1024). Expected answers derived from the store's own symbol table (verified present in run2 store):

| id | query | expected answer_id | rationale |
|---|---|---|---|
| H1 | `hash collision attempt boundary` | `headroom/benchmarks/adversarial_ccr_tests.py` (`test_hash_collision_attempt`) | same file as the missed query, different token shape — tests generalization within the failure family |
| H2 | `unicode emoji handling strings` | `headroom/benchmarks/adversarial_ccr_tests.py` (`test_unicode_and_emoji_handling`) | same family, no token is an exact symbol name |
| H3 | `conversation scaling quality preservation` | `headroom/benchmarks/agent_cost_benchmark.py` (`benchmark_conversation_scaling` / `benchmark_quality_preservation`) | different file, mixed exact/substring tokens |
| H4 | `markdown report terminal format` | `headroom/benchmarks/bench_latency.py` (`format_markdown_report` / `format_terminal_report`) | tokens split across two candidate files — ranking check |
| H5 (adversarial) | `import main run test` | payload well-formed, `error_count` 0, results ≤ cap, no timeout | all-common-identifier flood; checks the fix doesn't open the recall firehose (SUB-177 storm regression: 46/50 timeouts when substring ran unconditionally) |

Holdout pass = H1–H4 each return their expected file's nodes, H5 returns a bounded well-formed payload with exit 0. Holdout results are recorded in each finding's `retest.holdout_result`; a holdout failure blocks acceptance and triggers rollback or a new cycle (schema §5). These ids/queries must not appear in any builder brief, test name, or tuning note.

### 5.3 Negative controls

- All 6 `L1-W1-*` callers-of queries: identical hits (6/6), and `solo_w1_p50_ms` median ≤ 723 ms.
- W2-1/3/4: still hit.
- A store built pre-fix queried with the post-fix binary (stale-store probe) must not crash — schema compatibility is a contract question, fail-closed.

## 6. Rollback plan (per finding, pre-declared)

- **Trigger:** any §4 rule violation, any protected-metric regression in run3, holdout failure, audit rejection, or contract-pin failure.
- **Last known good:** run2 HEAD `4064f32` (plus whatever commits the wave lands — each builder's commit is recorded in `build.commit_or_artifact`; rollback target is the merge-base before that finding's build).
- **Procedure:** `git revert <build-commit>` (or `git show <last-good>:<path> > <path>` for partial landings), re-run the finding's RED test (must go RED again), re-run focused regression files, mark the finding `ROLLED_BACK` with evidence, open a new diagnosis. Coordinator executes; never `git reset`/`checkout` in a tree holding other agents' uncommitted work.

## 7. Ownership matrix

| role | who |
|---|---|
| Ledger correction (§0.2) | coordinator (this wave) |
| W-A diagnosis | subagent `artifact-size-diagnosis` |
| W-B diagnosis | subagent `w2-recall-diagnosis` |
| W-C diagnosis | subagent `query-rss-diagnosis` |
| Diagnosis reviewer | independent agent, not a diagnosis author (Gate B) |
| Builders | one per accepted hypothesis, isolated worktrees, never the diagnosis reviewer (Gate C/D separation) |
| Audit reviewer | independent from builder, per finding (Gate D) |
| run3 operator | coordinator; nobody else runs the harness |
| Acceptance signer | audit reviewer per finding (Gate E) |

## 8. Explicitly out of scope for this plan

- No code changes, no benchmark execution, no commits in this wave (docs-only deliverable).
- L2+ levels: L2 host-inadmissible (RAM floor), L3/L4 host-inadmissible (2 cores) per run2 limitations — nothing in this wave changes that.
- The C1 (`run-freeze.json` at repo root) and C3 (`PARSIAL-verdict-L1.md` naming) caveats from verification — documentation/process hygiene, handled separately from the improvement loop.
