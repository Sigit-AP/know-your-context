# L1 run4 Gate Plan — W-A + W-C retest, equivalent-or-better declaration

**Date:** 2026-11-25
**Status:** PLAN (docs-only; no code, no benchmark, no commit in this wave)
**Baseline:** L1 run3, `VALID` — `docs/research/l1-run3-report.md`, independently verified `docs/research/l1-run3-verification.md`
**Predecessor plan:** `docs/research/l1-next-findings-plan.md` (W-A/W-C diagnosis briefs, W-B closure, anti-overfit rules)
**Acceptance record:** `docs/research/l1-wb-acceptance.md` (W-B ACCEPTED, Gate E signed)
**Protocol:** `docs/research/competitor-improvement-finding-schema.md` Gate E
**Evidence root (to be created):** `.cache/competitive-acquisition/benchmarks/L1/run4/`

## 0. Purpose

Run4 is the single shared retest window for the two open run3 findings after their builds land:

| finding_id | metric | run3 verdict | workstream |
|---|---|---|---|
| F-run3-graphify-ingest_artifact_mb | ingest_artifact_mb | KALAH (2.246 vs 0.738 MB) | W-A |
| F-run3-codegraph-ingest_artifact_mb | ingest_artifact_mb | KALAH (2.246 vs 0.852 MB) | W-A |
| F-run3-graphify-query_peak_agg_rss_mb | query_peak_agg_rss_mb | SETARA, KYC behind (51.60 vs 47.00 MB) | W-C |

W-B (`w2_hit_rate`) is already ACCEPTED (Gate E signed, holdout PASS 5/5) and is not retested for acceptance at run4 — it appears only as a regression tripwire (§3).

## 1. Preconditions (all must hold before the window opens)

1. **W-B ACCEPTED** — done 2026-11-25 (`l1-wb-acceptance.md`). No further action.
2. **W-A build landed and audited** on the gate HEAD: RED test (store-size ceiling on fixed micro-corpus) went RED pre-fix and passes post-fix; Gate D audit signed by a reviewer independent of the builder.
3. **W-C resolved one of two ways**, per the diagnosis recommendation (plan §2.2):
   - **Build path:** build landed and audited; RED test (read path must not load the named module, e.g. `pydantic not in sys.modules` after a query verb) went RED pre-fix, passes post-fix; Gate D signed. **OR**
   - **Accept path:** signed `ACCEPT`-level audit decision that the 4.6 MB gap is structural and bounded, with the diagnosis evidence attached to `F-run3-graphify-query_peak_agg_rss_mb`. If this path is taken, there is no W-C build to retest; run4 verifies only that the cell does not regress (§2, W-C row).
4. **Anti-overfit evidence collected** (plan §4, coordinator-executed after build freeze):
   - W-A representative workload: a store ingested from a different directory tree (e.g. a slice of this repo's own `src/`) shows the same proportional size reduction.
   - W-A adversarial slice: many-small-files corpus ingests with `error_count` 0 and contract pins green.
   - W-C (if built): both W1 (`codeintel callers-of`) and W2 (`query`) argv improve, not only the profiled one; deepest read path (`impact` verb, 500-row floor) does not regress in RSS or latency.
   - W-B holdout re-run H1–H5 **if and only if** any W-A/W-C build touched the read path; second result recorded in `retest.holdout_result`.
5. **Harness hygiene (closes run3 caveat C2):** `bench/competitive/runners/l1_baseline.py` and its package files committed before the window; digest recorded in the run4 manifest; measurement core unchanged between commit and window.
6. **Full repo gates green, CI-mirrored:** `pytest`, `ruff check src tests bench tools scripts kernel-rust`, repo-wide `ruff format --check .`, `pyright`, `uv lock --check`, `license_guard`, `bench/run.py check`, `bandit -ll -r src`.
7. **Last-known-good recorded:** exact run3 HEAD commit (W-B fix, verified VALID) and each builder's `build.commit_or_artifact`, for rollback targeting (plan §6).

## 2. The window

One fresh serial window, identical corpus/workload/harness invocation to run3:

```bash
cd /root/know-your-context
.venv/bin/python -m bench.competitive.runners.l1_baseline run --run-id run4
.venv/bin/python -m bench.competitive.runners.l1_baseline report --run-dir .cache/competitive-acquisition/benchmarks/L1/run4
```

Standing rules (benchmark rules + schema Gate E):

- Same level, same manifest, same interface, **3 reps, serial, contamination-clean** (`ps` snapshot pre-window; nothing else measures on this 2-core host during the window).
- Fresh current-HEAD stores per rep (harness re-ingests by construction); no run2/run3 store reused.
- **Both opponents re-run in the same window** — verdicts are intra-ledger only; run4 KYC is never diffed against run3 opponent rows.
- Verdicts recomputed mechanically from raw rows (5% tie band, median of 3 reps with min/max band); the run4 report names deltas per finding.
- RSS cells repeat 2–3× per rep and report the band (host memory swing ±10–15%).

## 3. Pass criteria — exact, per metric

### 3.1 Targeted findings (the reason run4 exists)

| # | criterion | pass threshold | fail result |
|---|---|---|---|
| T1 | `ingest_artifact_mb` vs codegraph (F-run3-codegraph-ingest_artifact_mb) | KYC median **< 0.852 MB** → verdict not-KALAH | finding `REGRESSED`/`NO_CHANGE`, rollback per plan §6 |
| T2 | `ingest_artifact_mb` vs graphify (F-run3-graphify-ingest_artifact_mb) | **stretch:** KYC median ≤ 0.74 MB → not-KALAH vs both. Below 0.852 but above graphify's run4 median → still KALAH vs graphify, recorded honestly as a remaining open cell; does not fail T1 | recorded as-is; no weakened threshold |
| T3 | `query_peak_agg_rss_mb` vs graphify (F-run3-graphify-query_peak_agg_rss_mb), **build path** | KYC median **≤ 47.0 MB** → IMPROVED; must be a measured RSS reduction (median across 3 reps), never an import-time proxy (anti-overfit rule 4: import-time win with flat RSS = `NO_CHANGE`) | finding `NO_CHANGE`/`REGRESSED`, rollback |
| T4 | `query_peak_agg_rss_mb` vs graphify, **accept path** | signed ACCEPT note attached pre-window; run4 cell must stay SETARA-or-better and **never regress vs codegraph** (run3: 51.6 vs 140 MB) | ACCEPT is void; finding reopens, new diagnosis |

Both artifact ledger entries are updated independently at every step — pairwise comparisons are never merged (schema §1).

### 3.2 Protected metrics (recomputed from run4 raw rows; bands from run2/run3)

| # | metric | pass threshold |
|---|---|---|
| P1 | `w1_hit_rate` | 1.0 (6/6 every rep) |
| P2 | `w2_hit_rate` | 1.0 (4/4 every rep) — **also the W-B regression tripwire** |
| P3 | `query_error_rate` | 0 |
| P4 | `query_sigkill` | 0 |
| P5 | `ingest_wall_s` | median ≤ 3.29 s |
| P6 | `query_all_p50_ms` | median ≤ 685 ms |
| P7 | `solo_w1_p50_ms` | median ≤ 723 ms |
| P8 | `ingest_peak_rss_mb` | ≤ 81 MB |
| P9 | frozen contract pins, all repo gates | green |

Any protected-metric regression ⇒ implicated finding `REGRESSED`, rollback per plan §6 — a size or RSS win bought with a hit-rate, latency, or contract loss is not a win (anti-overfit rules 2–3).

### 3.3 Negative controls

| # | control | pass threshold |
|---|---|---|
| N1 | all 6 `L1-W1-*` callers-of queries | identical hits (6/6), `solo_w1_p50_ms` median ≤ 723 ms |
| N2 | all 4 W2 queries | hit 4/4 every rep |
| N3 | stale-store probe: run3-HEAD store queried with run4 binary | no crash; if W-A changed the store schema, the run4 report must explicitly answer compatibility (compatible, or schema version bumped per contract rules with migration path named) — fail-closed |
| N4 | W-B holdout carry-forward | H1–H5 results from closure stand; if the read path was touched, coordinator re-ran H1–H5 post-build and the second PASS is recorded |

### 3.4 Integrity checks (same shape as run3)

9 cells (3 products × 3 reps), unique ledger keys; 9/9 ingest exits 0; all query exits 0; fan-out count matches manifest; corpus digest identical across manifest and all rows; workload digest unchanged (`2d61b086…`); harness digest recorded and stable; contamination `clean=true`; single serial window.

## 4. Declaration rule — can L1 be called equivalent-or-better overall?

**Declarable at the run4 gate if and only if all four hold:**

- **(a)** W-B is ACCEPTED — already true (holdout PASS 5/5, Gate E signed);
- **(b)** both `ingest_artifact_mb` findings retest **not-KALAH** — hard gate is T1 (median < 0.852 MB, not-KALAH vs codegraph); full closure is T2 (not-KALAH vs both);
- **(c)** the W-C finding is **closed** — IMPROVED (T3) or ACCEPTED-with-reason (T4); an open finding is unfinished work, not a verdict;
- **(d)** zero protected-metric regressions (P1–P9) and all negative controls pass (N1–N4).

**Honest partial declarations (binding wording rules):**

- If T1 passes but T2 does not (artifact below codegraph, still above graphify): declare "L1 equivalent-or-better on 9/10 pairwise metric cells, with `ingest_artifact_mb` vs graphify a recorded open KALAH finding" — never the blanket claim.
- If T1 fails but everything else passes: declare "L1 equivalent-or-better on 9/10 pairwise metric cells, with ingest artifact size a recorded open KALAH finding vs both opponents" — never the blanket claim.
- If W-C took the accept path (T4): the declaration names it — "…with `query_peak_agg_rss_mb` vs graphify accepted as a structural, bounded limitation (signed audit note, degenerate metric at concurrency 1)" — the SETARA-behind cell is disclosed, not absorbed into the tie band silently.
- Any protected-metric regression or failed negative control: **no declaration of any kind**; the implicated finding goes `REGRESSED`, rollback executes, new diagnosis opens. Thresholds are never weakened to reach a declaration.

A KALAH cell in the matrix blocks "equivalent-or-better overall" by definition — the verdict arithmetic counts it as a loss and no band reading rescues a multi-x gap. SETARA does not formally block the claim, but an **open** SETARA-behind finding blocks calling the level finished. Per the standing rule: never declare finish while a measured gap remains.

## 5. Fail path and rollback (pre-declared, per finding)

- **Trigger:** any §3 criterion failed — T1/T3 miss, protected-metric regression, negative-control or carried-forward holdout failure, contract-pin failure, or a store-schema change without a migration answer.
- **Rollback target:** merge-base before the implicated finding's build commit (run3 HEAD is last known good; recorded at precondition 7).
- **Procedure:** `git revert <build-commit>` (or `git show <last-good>:<path> > <path>` for partial landings); re-run the finding's RED test (must go RED again); re-run focused regression files; mark the finding `ROLLED_BACK` with evidence; open a new diagnosis. Coordinator executes; never `git reset`/`checkout` in a tree holding other agents' uncommitted work.

## 6. Ownership

| role | who |
|---|---|
| Harness commit (precondition 5) | coordinator, before the window |
| Anti-overfit controls (precondition 4) | coordinator, after build freeze |
| run4 operator | coordinator; nobody else runs the harness |
| Verdict recomputation + report | coordinator, mechanical from raw rows |
| Acceptance signer per finding (Gate E) | audit reviewer, independent from builder |
| Declaration wording | audit reviewer countersigns against §4 before any claim is published |

## 7. Explicitly out of scope

- No code changes, no benchmark execution, no commits in this wave — this document is the gate definition only.
- L2+ levels remain host-inadmissible (RAM floor / 2 cores); nothing at run4 changes that.
- No new frozen query set is created (plan §5.3); W-A/W-C holdout posture is the representative-workload and adversarial-slice checks of precondition 4.
