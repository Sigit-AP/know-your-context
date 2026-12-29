# L1 Next Findings Plan — post-run3 wave (W-A + W-C diagnosis, W-B closure, run4 gate)

**Date:** 2026-11-25
**Status:** PLAN (docs-only wave; no code, no benchmark, no commit in this wave)
**Baseline:** L1 run3, `VALID` — `docs/research/l1-run3-report.md`, independently verified `docs/research/l1-run3-verification.md` (caveats C1–C3 recorded, none falsifying)
**Evidence root:** `.cache/competitive-acquisition/benchmarks/L1/run3/`
**Protocol:** `docs/research/competitor-improvement-finding-schema.md` (discover → diagnose → build → audit → retest; Gates A–E)
**Predecessor plan:** `docs/research/l1-improvement-wave-plan.md` (run2 baseline; W-A/W-B/W-C defined there)

## 0. State of the world after run3

### 0.1 Run3 verdict matrix (median, 3 clean reps, intra-ledger only)

| metric | kyc | graphify | codegraph | vs graphify | vs codegraph |
|---|---|---|---|---|---|
| ingest_wall_s | 2.65 [2.35–3.27] | 5.70 | 5.34 | MENANG | MENANG |
| ingest_peak_rss_mb | 79.5 [79.4–79.8] | 183.8 | 304 | MENANG | MENANG |
| ingest_artifact_mb | 2.246 [2.246–2.246] | 0.74 | 0.85 | **KALAH** | **KALAH** |
| query_all_p50_ms | 670 [497–719] | 817 | 911 | MENANG | MENANG |
| solo_w1_p50_ms | 546 [431–546] | 741 | 839 | MENANG | MENANG |
| query_peak_agg_rss_mb | 51.6 [51.5–51.6] | 47.0 | 140 | **SETARA (behind)** | MENANG |
| w1_hit_rate | 1.0 | 1.0 | 1.0 | SETARA | SETARA |
| w2_hit_rate | 1.0 [1.0–1.0] | 1.0 | 1.0 | SETARA | SETARA |
| query_error_rate | 0 | 0 | 0 | SETARA | SETARA |
| query_sigkill | 0 | 0 | 0 | SETARA | SETARA |

### 0.2 Open findings consumed by this plan (run3 ledger emission)

| finding_id | metric | verdict | KYC median | opponent median | workstream |
|---|---|---|---|---|---|
| F-run3-graphify-ingest_artifact_mb | ingest_artifact_mb | KALAH | 2.246 MB | 0.738 MB | W-A |
| F-run3-codegraph-ingest_artifact_mb | ingest_artifact_mb | KALAH | 2.246 MB | 0.852 MB | W-A |
| F-run3-graphify-query_peak_agg_rss_mb | query_peak_agg_rss_mb | SETARA-behind | 51.60 MB | 47.00 MB | W-C |

The two `ingest_artifact_mb` entries are one KYC defect observed against two opponents; they are planned as one workstream (W-A) but **both ledger entries are updated independently** at every lifecycle step — pairwise comparisons are never merged (schema §1). W-C exists only against graphify; vs codegraph the cell is MENANG (51.6 vs 140) and needs no action.

### 0.3 W-B closure state (predecessor workstream, gates this wave's run4)

W-B (`w2_hit_rate`, F-run2-graphify-w2_hit_rate + F-run2-codegraph-w2_hit_rate) has **measured acceptance PASSED** in run3 (4/4 in all 3 reps, both pairwise verdicts KALAH→SETARA, payload verified to contain `adversarial_ccr_tests.py` nodes, zero protected-metric regression, anti-overfit rule-1 diff scan PASS). **Closure is BLOCKED on exactly one item:** the five frozen holdout probes (§5.2 of the predecessor plan: H1–H4 expected-file hits + H5 bounded-payload check) were not executed (`holdout_result: NOT_RUN` in every entry; run3 verification caveat C1).

**W-B closure step (coordinator-owned, this wave, before run4):** run H1–H5 against a fresh current-HEAD store built from the admitted L1 corpus, same `query` verb interface, budget 1024:

```bash
cd /root/know-your-context
.venv/bin/know-your-context --store /tmp/wb-holdout.sqlite3 ingest-directory .cache/competitive-acquisition/admitted/L1 --max-files 1024
# then one query call per holdout id, exact strings from l1-improvement-wave-plan.md §5.2:
.venv/bin/know-your-context --store /tmp/wb-holdout.sqlite3 query '{"purpose":"<H1..H5 purpose string>","token_budget":1024}'
```

Pass criteria (unchanged from predecessor plan): H1–H4 each return their expected file's nodes; H5 returns a bounded well-formed payload, `error_count` 0, results ≤ cap, exit 0. On pass: both w2 ledger entries move to `acceptance.decision: ACCEPTED` with `retest.holdout_result: PASS`, signed by the audit reviewer, and W-B is CLOSED. On any failure: W-B goes `REGRESSED`, rollback per predecessor §6, new diagnosis — the run4 gate does not proceed on a rolled-back HEAD. Also run the stale-store negative control (pre-fix store + post-fix binary must not crash) if not already recorded.

**The holdout queries remain withheld from all W-A/W-C subagent briefs in this plan.** They appear in the predecessor plan only; no brief below may quote them.

### 0.4 Verdict targets for this wave

| metric | current (run3) | acceptance target at run4 |
|---|---|---|
| ingest_artifact_mb | 2.246 MB | **< 0.852 MB median** (hard gate: not-KALAH vs codegraph); stretch ≤ 0.74 MB (not-KALAH vs graphify) |
| query_peak_agg_rss_mb | 51.60 MB vs graphify 47.00 | **≤ 47.0 MB median** (IMPROVED) **or** a signed `ACCEPT`-level audit decision that the gap is structural and bounded, with the diagnosis evidence attached; never regress vs codegraph (140 MB) |

Protected metrics (must not regress, recomputed from run4 raw rows; bands from run2/run3): `w1_hit_rate` 1.0, `w2_hit_rate` 1.0, `query_error_rate` 0, `query_sigkill` 0, `ingest_wall_s` median ≤3.29 s, `query_all_p50_ms` median ≤685 ms, `solo_w1_p50_ms` median ≤723 ms, `ingest_peak_rss_mb` ≤81 MB, frozen contract pins, all repo gates.

## 1. Root-cause evidence already in hand (read-only, this wave)

**W-A — artifact size is real content, not freelist (carried from run2 inspection, still valid at run3: store bytes identical 2,355,200 B in all reps).** `page_count 575 × 4096 = 2.246 MB`, `freelist 4 pages` — **VACUUM recovers ~16 KB, i.e. nothing; no VACUUM-based claim is admissible anywhere in this wave.** Row counts: `symbols 2607`, `graph_edges 2750`, `unresolved_refs 1121`, `files 45`, `event_log 5`. Graphify ships one 0.74 MB `graph.json`; codegraph ships 0.85 MB (sqlite + WASM grammars). The gap is ~1.4–1.5 MB of real KYC content/structure. The diagnosis must decompose the 2.23 MB by table **and index** (dbstat or equivalent page map) before any build is authorized. Candidate levers — to be ranked by measurement, not assumed: `unresolved_refs` payload column width, index fan-out on `symbols`/`graph_edges`, page_size vs row size fit, per-row payload width (e.g. duplicated file-path strings, redundant provenance columns), and whether every indexed structure is reachable by a query the product actually serves.

**W-C — RSS gap is 4.6 MB at concurrency 1 (declared degenerate metric, run2 limitation (d)).** KYC query peak aggregate RSS 51.60 MB [51.52–51.63] vs graphify 47.00 MB [46.96–47.01]. Known structural fact from prior waves: the read path still imports pydantic (`store.py`/`events.py` receipt models), per-process RSS floor ~40 MB; the earlier `domain` leaf-split did NOT remove pydantic from the read path (verified: `pydantic loaded: True` after that refactor). The band is tight (±0.1 MB) so the gap is real, not noise — but the metric aggregates one process at concurrency 1, so its product significance is bounded. Diagnosis is import-graph + allocation profiling of the exact W1 (`codeintel callers-of`) and W2 (`query`) argv, not a layering assumption. The deliverable explicitly includes a build-vs-accept recommendation.

## 2. Subagent briefs (exact, dispatch-ready)

Every brief below is binding text. Common preamble for ALL briefs (coordinator pastes verbatim into each dispatch):

> Repo root: `/root/know-your-context`. Interpreter: `.venv/bin/python` / `.venv/bin/pytest` — never system `python3`. **Do NOT run the benchmark harness, any stress/storm, or any multi-hundred-file ingest — the coordinator owns all measurement windows and is measuring on this 2-core host.** Diagnosis is read-only inspection plus small probes (≤200 files, single-file stores under `/tmp` or `scratch/<id>/`). Never commit. Never edit files outside your declared scope. Final reply ≤30 lines: state the verdict-shaped finding and the path to your full report; write all detail to `scratch/<id>/report.md` (create the dir). Do not paste diffs or long tables into the reply. Do not quote, reference, or search for any holdout query ids/strings (H1–H5) — they are frozen and withheld.

### 2.1 W-A brief — subagent `artifact-size-diagnosis`

**Scope (read-only + probes):** `src/know_your_context/store.py`, `src/know_your_context/ingest*.py`, `src/know_your_context/code_intel*` (schema/DDL and write paths only), `scratch/w-a/`. Do not touch `service.py` (W-B territory, frozen this wave) or any test file.

**Deliverable:** per-table **and per-index** byte decomposition of a fresh L1 ingest store, with the top 3 space consumers named with evidence and one falsifiable hypothesis each, in bytes (`X bytes/row × N rows = Y MB`).

**Required procedure:**
1. Build a fresh store from current HEAD on the admitted L1 corpus into `scratch/w-a/l1.sqlite3` (ingest-directory on `.cache/competitive-acquisition/admitted/L1`, `--max-files 1024`). Record its exact byte size; it must match run3's 2,355,200 B within page granularity or the probe is invalid.
2. Byte decomposition: use the `dbstat` virtual table if available in the bundled sqlite (`.venv/bin/python -c "import sqlite3; con=sqlite3.connect('scratch/w-a/l1.sqlite3'); print(con.execute(\"SELECT name, sum(pgsize) FROM dbstat GROUP BY name ORDER BY 2 DESC\").fetchall())"` — if `dbstat` is unavailable, fall back to `sqlite3_analyzer` if present, else page-map via `PRAGMA page_count`/`freelist_count` + per-table `COUNT(*)` × measured row width from sampled `SELECT` payloads). Report per-object: table name / index name, pages, bytes, share of total.
3. Content split control: ingest two more stores — one with only the 4 `.py` files of the corpus, one with only the 41 `.md` files — and decompose both. This separates code-index cost from knowledge cost.
4. Freelist/pragma control: record `page_size`, `page_count`, `freelist_count`, `journal_mode`, `auto_vacuum`. State in one line why VACUUM is not the lever (the evidence is already in §1; confirm it on your fresh store).
5. For each of the top 3 consumers: a falsifiable hypothesis naming the lever (payload column, index, page geometry) and the predicted reclaimable bytes if the lever is pulled.
6. Update the `root_cause` blocks of BOTH ledger entries (`run3/improvement-ledger-graphify.jsonl` `F-run3-graphify-ingest_artifact_mb` and `run3/improvement-ledger-codegraph.jsonl` `F-run3-codegraph-ingest_artifact_mb`) — hypothesis text identical, per-entry `evidence_refs` pointing at `scratch/w-a/report.md`. Preserve every other field byte-identically (mechanical JSONL edit, one record per line).

**Acceptance of the diagnosis (Gate B, independent reviewer):** decomposition sums to the measured store size within 5%; top-3 hypotheses each carry byte-level arithmetic; the code-vs-knowledge split is reported; no VACUUM claim appears.

### 2.2 W-C brief — subagent `query-rss-diagnosis`

**Scope (read-only + probes):** `src/know_your_context/cli.py`, `src/know_your_context/service.py` (read path only — no edits), `src/know_your_context/store.py`, `src/know_your_context/events.py`, `src/know_your_context/code_intel*`, `scratch/w-c/`. Do not touch ingest write paths (W-A territory) or any test file.

**Deliverable:** import-graph + allocation profile of the exact W1 and W2 argv from run3, naming the modules/allocation sites that put KYC 4.6 MB above graphify's 47.0 MB, and an explicit build-vs-accept recommendation.

**Required procedure:**
1. Build one fresh probe store (`scratch/w-c/probe.sqlite3`) from the admitted L1 corpus (same command shape as W-A step 1; coordinate nothing — your own copy).
2. Import profile, both verbs, against that store:
   ```bash
   .venv/bin/python -X importtime -c "import sys; sys.argv=['k','--store','scratch/w-c/probe.sqlite3','query','{\"purpose\":\"<one real W2 purpose string from the run3 manifest>\",\"token_budget\":1024}']; from know_your_context.cli import main; main(sys.argv[1:])" 2>&1 | grep 'import time' | sort -t'|' -k2 -rn | head -20
   .venv/bin/python -X importtime -c "import sys; sys.argv=['k','--store','scratch/w-c/probe.sqlite3','codeintel','callers-of','fn_0_0','--depth','1']; from know_your_context.cli import main; main(sys.argv[1:])" 2>&1 | grep 'import time' | sort -t'|' -k2 -rn | head -20
   ```
   (Read the exact argv/purpose strings from `run3/raw/kyc/rep1/` stdout filenames + the query manifest; do not invent them.)
3. Allocation profile: `tracemalloc` snapshot at end of each verb (start in `sitecustomize`-free wrapper: `python -c "import tracemalloc; tracemalloc.start(); <run main>; import sys; [print(s) for s in tracemalloc.take_snapshot().statistics('lineno')[:15]]"`), plus peak RSS of the process (`resource.getrusage` / `psutil` from the dev env) for both verbs, 3 runs each, report median.
4. Answer explicitly, with evidence: is the 4.6 MB gap (a) pydantic-on-read-path, (b) projection materialization, (c) per-query buffers, or (d) interpreter/stdlib baseline that no KYC change can remove? For (a), the proof bar is the known recipe: `.venv/bin/python -c "import sys, know_your_context.store; print('pydantic loaded:', 'pydantic' in sys.modules)"` — and if pydantic is loaded, trace which import chain pulls it in for each verb.
5. **Build-vs-accept recommendation (mandatory):** state whether closing ≤4.6 MB is worth product risk given the metric is degenerate at concurrency 1 (limitation (d)), given the fix class it implies (e.g. receipt-model rework touching frozen-adjacent code), and given KYC already beats codegraph 3× on this metric. If recommending ACCEPT-as-limitation, draft the exact audit-note text; if recommending build, name the smallest change and its predicted MB.
6. Update the `root_cause` block of `run3/improvement-ledger-graphify.jsonl` `F-run3-graphify-query_peak_agg_rss_mb` (same mechanical-edit rule as W-A).

**Acceptance of the diagnosis (Gate B):** both verbs profiled; the gap attributed to named modules/sites with MB arithmetic; the recommendation is one of {build: <named change, predicted MB>} or {accept: <draft audit note>} — "needs more research" is not a deliverable.

### 2.3 Explicitly not planned

No other run3 cells are KALAH or SETARA-behind. The run2 SETARA-ahead entries (`solo_w1_p50_ms` ×2, `ingest_wall_s` vs codegraph) were re-scored MENANG at run3 and stay closed-to-action. L2+ levels remain host-inadmissible (RAM floor / 2 cores) — nothing in this wave changes that.

## 3. Wave sequencing

1. **W-B closure (coordinator, §0.3):** run H1–H5 + stale-store probe; on pass, both w2 findings → `ACCEPTED`. This is the gate for everything below — run4 on a HEAD whose w2 fix is unaccepted is not a valid gate.
2. **Dispatch W-A and W-C diagnosis subagents in parallel** (disjoint scopes: store/ingest write path vs read-path import/allocation profiling; both read-only, no benchmark runs).
3. **Diagnosis review (Gate B):** one independent reviewer (not a diagnosis author) accepts/rejects each hypothesis per §2.1/§2.2 acceptance bullets. Rejected hypotheses stay recorded.
4. **Build waves (Gate C, separate future dispatches, one builder per accepted hypothesis):** isolated worktree; RED test first with recorded failing exit code; smallest original design; copy boundary honored (graphify/codegraph behavior observed, never source). For W-A the RED test is a store-size ceiling test on a fixed micro-corpus (fails at 2.246-class sizes, passes at target); for W-C, if build is recommended, the RED test asserts the read path does not load the named module (e.g. `pydantic not in sys.modules` after a query verb) — if ACCEPT is recommended and signed, no build wave exists for W-C.
5. **Independent audit (Gate D)** per finding: builder ≠ auditor.
6. **run4 gate (§5)** — the single shared retest window, run only after W-B is ACCEPTED and all accepted builds are landed and audited on one HEAD.

## 4. Anti-overfit rules (binding on every build this wave)

Per schema §4, sharpened for these two finding classes:

1. **General structure, not this corpus.** The W-A fix must remove/restructure **general** per-row or per-index cost. A diff that special-cases the L1 corpus shape (file-type mix, symbol-count thresholds tuned to 2607/2750/1121, path-prefix tables naming `headroom/`) is automatic REJECT.
2. **No content dropping.** W-A must not shrink the store by dropping indexed content any query could return. Tripwires: `w1_hit_rate` 1.0, `w2_hit_rate` 1.0, `codeintel` result totals, and the frozen contract pins — all recomputed at run4. A size win with a hit-rate or contract loss is `REGRESSED`.
3. **No cost displacement.** W-A must not merely move bytes into query latency (`query_all_p50_ms` median ≤685 ms guard) or into ingest wall/RSS (`ingest_wall_s` ≤3.29 s, `ingest_peak_rss_mb` ≤81 MB guards). Compression flags that trade into p50 are rejected by measurement, not by inspection.
4. **W-C honesty rule.** If the W-C build is attempted, it must reduce **measured** query peak RSS (median across 3 reps), not import-time proxies; an import-time win with flat RSS is `NO_CHANGE` (the repo has already shipped exactly that mirage once — the `domain` split). If the evidence says the gap is interpreter/pydantic structural and bounded, the correct outcome is the signed ACCEPT note, not a cosmetic refactor.
5. **Representative workload:** each fix is validated on at least one workload shape not used in diagnosis (for W-A: a store ingested from a different directory tree — e.g. a slice of this repo's own `src/` — must show the same proportional size reduction; for W-C: both W1 and W2 argv must improve, not only the profiled one).
6. **Adversarial case:** for W-A, a corpus slice with many small files (worst case for per-row overhead) must still ingest correctly with error_count 0 and contract pins green; for W-C, the deepest read path (`impact` verb, which carries the 500-row floor) must not regress in RSS or latency.
7. **Negative controls:** W2 hit behavior (post-W-B, 4/4) and all 6 W1 hits must be identical post-fix; payload digests may change only by added/re-ranked nodes; error counts may not regress.
8. **No opponent-specific conditions, no scorer exceptions, no fixture-specific branches** (schema §4 closing rule). If the only way to win is one of those, the finding is reframed as a scoped capability or rejected — not shipped.
9. **Repetition discipline:** acceptance reads the run4 median across 3 clean reps with the band; one favorable rep is insufficient (schema §6). RSS cells repeat 2–3× and report the band (memory numbers swing ±10–15% run to run on this host).

## 5. Re-run L1 gate (run4)

### 5.1 Gate definition

After W-B is ACCEPTED and all accepted builds land on one HEAD, the coordinator runs **one** fresh serial window, identical corpus/workload/harness invocation to run3:

```bash
cd /root/know-your-context
.venv/bin/python -m bench.competitive.runners.l1_baseline run --run-id run4
.venv/bin/python -m bench.competitive.runners.l1_baseline report --run-dir .cache/competitive-acquisition/benchmarks/L1/run4
```

Gate rules (standing benchmark rules + schema Gate E):

- **Same level, same manifest, same interface, 3 reps, serial, contamination-clean** (`ps` snapshot, no other agents/pytest live; the 2-core host rule: nothing else measures while the window runs).
- **Fresh current-HEAD stores** — the harness re-ingests per rep by construction; no run2/run3 store is reused.
- **Both opponents re-run in the same window** — verdicts are intra-ledger only; never diff run4 KYC against run3 opponent rows.
- **Full gates before the window, CI-mirrored:** `pytest` (background, ~10 min), `ruff check src tests bench tools scripts kernel-rust`, repo-wide `ruff format --check .`, `pyright`, `uv lock --check`, `license_guard`, `bench/run.py check`, `bandit -ll -r src`.
- **Verdict recomputed mechanically** from raw rows; the run4 report names deltas per finding.
- **Harness hygiene (closes run3 caveat C2):** the harness file is still untracked in git and its digest changed run2→run3. Before the run4 window, commit `bench/competitive/runners/l1_baseline.py` (and its package files) so run4 carries a tracked, digest-stable harness; record the digest in the run4 manifest. The measurement core must not change between the commit and the window.
- **Pass criteria:** ingest_artifact_mb median < 0.852 MB (both artifact findings not-KALAH vs codegraph; stretch ≤0.74 → not-KALAH vs both); W-C resolved per §2.2 (IMPROVED ≤47.0 MB median, or signed ACCEPT note attached to the finding); w2_hit_rate stays 4/4 every rep (W-B regression tripwire); zero protected-metric regressions; negative controls pass (§5.2).
- **Fail path:** any failed criterion → the implicated finding goes `REGRESSED`/`NO_CHANGE`, rollback per §6, new diagnosis — never a weakened threshold.

### 5.2 Negative controls (run4)

- All 6 `L1-W1-*` callers-of queries: identical hits (6/6), `solo_w1_p50_ms` median ≤723 ms.
- All 4 W2 queries: still hit 4/4 every rep (this is also the W-B regression tripwire).
- Stale-store probe: a store built by the run3 HEAD queried with the run4 binary must not crash — schema compatibility is a contract question, fail-closed. If W-A changes the store schema, this probe must be explicitly answered in the run4 report (either compatible, or the schema version bumped per contract rules with the migration path named).
- W-B holdout results carry forward: H1–H5 were run at closure (§0.3); if any W-A/W-C build touches the read path, the coordinator re-runs H1–H5 post-build and records the second result in `retest.holdout_result`.

### 5.3 Holdout posture for W-A/W-C

W-A and W-C are size/RSS findings, not retrieval findings; their holdout is the representative-workload and adversarial-slice checks of §4 rules 5–6, executed by the coordinator after build freeze, plus the W-B holdout re-run if the read path was touched. No new frozen query set is created for this wave.

## 6. Rollback plan (per finding, pre-declared)

- **Trigger:** any §4 rule violation, any protected-metric regression in run4, negative-control or carried-forward holdout failure, audit rejection, contract-pin failure, or a store-schema change without a migration answer (§5.2).
- **Last known good:** the run3 HEAD (W-B fix, verified VALID) — record its exact commit at W-B closure time; each builder's commit is recorded in `build.commit_or_artifact`; rollback target is the merge-base before that finding's build.
- **Procedure:** `git revert <build-commit>` (or `git show <last-good>:<path> > <path>` for partial landings), re-run the finding's RED test (must go RED again), re-run focused regression files, mark the finding `ROLLED_BACK` with evidence, open a new diagnosis. Coordinator executes; never `git reset`/`checkout` in a tree holding other agents' uncommitted work.

## 7. Can L1 be declared equivalent-or-better once W-B closes?

**No — not yet, and the blockers are exactly W-A and W-C.** Reading the run3 matrix (§0.1) mechanically:

- After W-B closure (holdout pass), the w2 row is SETARA vs both opponents with acceptance signed — that row no longer blocks the claim.
- **`ingest_artifact_mb` remains KALAH vs BOTH opponents** (2.246 vs 0.74 / 0.85). A KALAH cell in the matrix blocks any "equivalent-or-better overall" declaration by definition — the verdict arithmetic counts it as a loss, and no band reading rescues a 2.6–3.0× size gap.
- **`query_peak_agg_rss_mb` vs graphify remains SETARA with KYC nominally behind** (51.6 vs 47.0). SETARA does not formally block "equivalent-or-better" — the tie band is the standing rule for calls inside host noise — but the finding is OPEN and must be closed one way or the other (IMPROVED at run4, or the signed ACCEPT-as-structural-limitation audit note from §2.2) before the level can be called finished. An open finding is unfinished work, not a verdict.
- Every other row is already MENANG or SETARA with acceptance-grade evidence (3 clean reps, contamination-clean, arithmetic independently reproduced at 0 mismatches).

**Therefore the declaration rule is:** L1 = equivalent-or-better overall is declarable at the run4 gate if and only if (a) W-B is ACCEPTED (holdout pass), (b) both `ingest_artifact_mb` findings retest not-KALAH (median < 0.852 MB), (c) the W-C finding is closed IMPROVED or ACCEPTED-with-reason, and (d) zero protected-metric regressions. If W-A misses its hard gate but everything else passes, the honest declaration is "L1 equivalent-or-better on 9/10 pairwise metric cells, with ingest artifact size a recorded open KALAH finding" — never the blanket claim. Per the standing rule: never declare finish while a measured gap remains.

## 8. Ownership matrix

| role | who |
|---|---|
| W-B holdout closure (§0.3) | coordinator (this wave) |
| Harness commit (§5.1 hygiene) | coordinator, before run4 window |
| W-A diagnosis | subagent `artifact-size-diagnosis` (brief §2.1) |
| W-C diagnosis | subagent `query-rss-diagnosis` (brief §2.2) |
| Diagnosis reviewer | independent agent, not a diagnosis author (Gate B) |
| Builders | one per accepted hypothesis, isolated worktrees, never the diagnosis reviewer (Gate C/D separation) |
| Audit reviewer | independent from builder, per finding (Gate D) |
| run4 operator | coordinator; nobody else runs the harness |
| Acceptance signer | audit reviewer per finding (Gate E) |

## 9. Explicitly out of scope for this plan

- No code changes, no benchmark execution, no commits in this wave (docs-only deliverable). The W-B holdout probes (§0.3) are query-only CLI calls against a throwaway store — measurement-closure activity, not a benchmark window — and are the single exception.
- L2+ levels: L2 host-inadmissible (RAM floor), L3/L4 host-inadmissible (2 cores) per run2/run3 limitations — nothing in this wave changes that.
- The run3 verification caveats C1 (harness untracked) is scheduled for closure at §5.1; C3 (`query_all_p50_ms` rep2 max above run2's observed max) needs no action — the band is median-based and passed.
