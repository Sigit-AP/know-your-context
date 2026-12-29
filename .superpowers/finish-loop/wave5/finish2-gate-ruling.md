# Finish #2 — gate ruling under measured blockers

**Kind:** decision document (read-only investigation; no source, plan, contract, STATE, or benchmark touched).
**Repo HEAD observed:** `4064f32e9e79abe3ca0e9195f4373511894faf60` — working tree **dirty**: 2 modified (`README.md`, `README.id.md`), 88 untracked entries including the *entire* `bench/competitive/` tree.
**Date:** 2026-11-25 UTC.
**Authorities read in full:** `docs/plans/finish-2-competitive-verdict.md`, `docs/plans/finish-2-reference-coverage.md`, `docs/research/finish1-gap-register.md`, `docs/research/final-score-schema.md`, `docs/research/competitor-benchmark-execution-gate.md`, `docs/plans/finish-1-2-loop-engineering-operating-plan.md`, `docs/plans/FINISH-COORDINATOR.md`, `.superpowers/finish-loop/STATE.md`, `wave5/{capacity-audit.md,host-admission.json,l1-selection.json,l1-verification.json,level-plan-seven-source.json}`.
**Owned outputs:** this file and `finish2-gate-ruling.json`. Nothing else written.

---

## 0. RULING (one line)

> **L1-only is publishable only as a `PARSIAL` per-level, per-metric, per-opponent table — never as a "verdict", headline, total, or FINAL — and today it is not publishable at all, because 0 of the 20 L1 metric-opponent cells are measurable: the L1 corpus is admitted, but no frozen L1 query set, no L1-capable harness, and no canonical scorer exist.**

Corollary: **Finish #2 as an acceptance target is unreachable and must not be attempted.** The largest honest forward progress on Finish #2 today is *preparatory* (close gates G5–G7 without running a benchmark); the largest honest forward progress overall is on Finish #1 (§6), which is fully independent of corpus capacity and the host gate.

---

## 1. Gate list for a per-opponent L1 verdict, in dependency order

Legend: **[S]** satisfied, **[N]** not satisfied, **[?]** unknown/undecidable from artifacts on disk.

| # | Gate | Status | Deciding artifact / command | Why |
|---|---|---|---|---|
| **G1** | Host admission for the level | **[S] L1 only** | `.venv/bin/python -m bench.competitive.host_admission` → exit 0, `host-admitted: L1`, `host-blocked: L2,L3,L4,L5,L6` | Observed 2 physical cores / 3.82 GiB / 91.64 GiB free. L1 needs 1 core / 2 GiB / 1 GiB. L2 fails `ram_bytes` (4,101,312,512 < 4,294,967,296). L3+ fail cores. **Note:** direct invocation `python bench/competitive/host_admission.py` fails with `ImportError: attempted relative import`; only `-m` works. |
| **G2** | Corpus source pool can satisfy the level | **[S] L1, L2, L3** ; **[N] L4, L5, L6** | `wave5/level-plan-seven-source.json` → `levels.L1/L2/L3.status = PLANNED`, `deficits` all 0; `L4.status = INSUFFICIENT_CAPACITY` (short 329,309 loc / 1,972,103 B, files 0) | 7-source pool = 5,857 unique contents / 1,788,289 loc / 74,827,897 B. L4 is a **contract-vs-pool** wall, not a file-count wall. |
| **G3** | Corpus admitted (not merely selected) | **[S] L1** | `wave5/l1-selection.json` → `admission.status = admitted`, `admitted_levels: ["L1"]`; `schema competitive-corpus-source-selection.v3` | Explicitly scopes: *"L1 is admitted on this planner prefix only; L2-L4 need their own admission record."* |
| **G4** | Corpus materialized, exact totals, lower-bound declared | **[S] L1** | `wave5/corpus-L1/L1/manifest.json` → `admission_mode: lower_bound`, `exact: false` equivalent recorded in selection, `totals {100, 16860, 1307413}`, `requirements {100, 5843, 400000}` | Execution gate §2.2 requires "requested minima **and** exact observed totals are both recorded and `exact: false` is explicit" — done. L1 overshoots 2.9× on loc (16,860 vs 5,843); legitimate under `lower_bound`. |
| **G5** | Independent rehash reproduces manifest + corpus digest | **[S] — twice independent** | `wave5/l1-verification.json` → `status PASS`, `mismatch_count 0`, `git_blob_checks.verified 100/100`, `independent_recheck.status PASS`; **independently re-verified in this task**: 100/100 files, 0 sha256/byte/loc mismatches, `tree_digest 225a9f7a…19dc0` reproduced byte-exactly | Meets §2.2 "A second, independent inventory/rehash reproduces the manifest and corpus digest without trusting the builder's in-memory totals." |
| **G6** | Same-byte fan-out to the three products (per-product staging + rehash) | **[N]** | No fan-out report exists; `wave5/corpus-L1/L1/` is a single tree with no per-product staging inputs and no `fan-out` artifact | Execution gate §3 requires a fan-out report with canonical path / sha256 / bytes / product input path / match result **for every file**. Absent. |
| **G7** | Frozen query set with stable query IDs (L1: 10 total, 6 W1 + 4 W2) | **[N]** | Nothing to run. Only `bench/competitive/quality/fixtures/tiny_manifest.json` exists (5 queries, `corpus.sha256: "test-input-only"`) — a **unit fixture**, not a workload. `find . -name '*query*manifest*'` → no workload manifest. | Plan §3 mandates "Simpan query ID, bukan hanya query text". §8 mandates `quality/query-manifest.json` frozen **before** the run. Neither exists. **This is the hard stop.** |
| **G8** | Harness that can emit the required per-cell raw contract (per-query IDs, payload SHA-256, rss/CPU/timeout/sigkill, canonical flag) | **[N]** | The plan names `/root/.hermes/cache/scratch/stress3/harness_final.py` — **directory absent** (`ls` → No such file or directory). `bench/final_manifest.py check` → `INCOMPLETE: manifest missing: …/stress3/final-manifest.json`, **exit 1**. `bench/competitive/loop/wave_runner.py` is an explicit skeleton that only runs an adapter `probe` and never scores. `bench/competitive/run.py` is a *different* harness (pinned-codebase cold-start/concurrent/crash/determinism/tokens) that §2 forbids mixing into L1–L4 cells. | No harness on this host can produce a canonical L1 cell. |
| **G9** | Product identity pinned (one version per product) | **[N] — ambiguous, must be ruled** | `graphify --version` → **0.9.91** (`/usr/local/bin → /opt/graphify-venv`); `.venv/bin/graphify --version` → **0.9.95**; `pyproject.toml` pins `graphifyy[mcp]==0.9.95`; `wave3/preflight-after.json` records `graphify 0.9.95` via `.venv/bin/graphify`; `bench/competitive/run.py check` reports `graphify: available (graphify 0.9.91)` i.e. it resolves the **PATH** binary. CodeGraph: `READY 1.6.2` via npm-bundle shim on Node 24.16.0 while host node is 26.12.1 (declared unsupported). | Plan §1.2 requires one pinned product version per run; a mixed 0.9.91/0.9.95 arm is a §10 kill criterion. Two different resolvers currently disagree. |
| **G10** | Commit/window freeze with a clean or digest-frozen tree | **[N]** | `git status --short` → 2 modified + 88 untracked; `bench/competitive/` is **entirely untracked**, so HEAD `4064f32` does not contain the corpus/level/preflight code that decides admission. | Plan §7 preflight: *"The final run must refuse to start if the KYC tree is dirty"*. **Also** `FINISH-COORDINATOR.md` authorizes *"Freeze HEAD **or a content digest including uncommitted source**"*. These conflict — see Ambiguity **A1**. Untracked-but-authoritative code means a run identity of "HEAD" alone is not honest. |
| **G11** | Three clean repetitions per scored metric, serial window, no overlapping load | **[N]** | Cannot start: no harness (G8), no query set (G7). Execution gate §4 requires 3 repetitions per level×product with per-rep commands, fresh stores, and a declared median + min–max band. | Blocked downstream of G7/G8. |
| **G12** | Canonical scorer implementing `final-score-schema.md` (tie band, `MENANG/SETARA/KALAH/BELUM TERUKUR`, reconciliation) | **[N]** | `grep -rn 'MENANG' --include=*.py .` → **zero hits**. No `relative_tolerance` / `absolute_floor` / `observed_noise_half_band` implementation anywhere. `bench/competitive/verifier.py` validates manifest *structure* only and "never scores a cell". | The score schema is prose only. Without it, per-cell labels would have to be hand-computed — forbidden (hand-edited totals rejected, operating plan §2). |
| **G13** | Relevance/quality track (`quality/query-manifest.json` + labelled expected answers) | **[N]** | `bench/competitive/quality/contract.py` can *load* a manifest; only the tiny unit fixture exists. No `quality/query-manifest.json` with per-level labelled expected answers. | Plan §8 + §9 item 5. Quality claims stay `QUALITY/N/A`; hit-rate is retrieval hit/no-hit only (§1.4). |
| **G14** | Independent review/audit of the raw wave by a non-runner | **[N]** | Impossible before G7–G12. Execution gate §7 checklist (recompute every metric, confirm separate ledgers, no mixed HEAD/binary/corpus/window). | Blocked downstream. |
| **G15** | L2/L3/L4 cells (needed for acceptance, not for the L1 table) | **[N]** | L2: corpus legal (planner deficits 0) but **host-inadmissible** (RAM floor unsatisfiable on 4 GB hardware by construction — `4*1024**3` always exceeds MemTotal). L3: corpus legal, host-inadmissible (2 < 4 cores). L4: corpus-insufficient (loc/bytes). L5/L6: corpus-insufficient by a wide margin. | All four remain `BELUM TERUKUR`. |
| **G16** | Five-reference acceptance (Finish #2's second half) | **[N] — 3 of 5 BLOCKED** | `finish-2-reference-coverage.md §1`: superpowers / mattpocock-skills / pm-skills **ACQUIRED, acceptance not run**; TokenEconomizer and karpathy-skills snapshots **absent → BLOCKED**. `ls -d /root/.hermes/cache/scratch/learn-repos` → No such file or directory. `scratch/reference-closure/` does not exist. | Plan's own closure rule: *"Overall closure is **ACCEPTED only when all five rows pass** every required check."* Cannot reach ACCEPTED. |

**Gate count:** 2 satisfied end-to-end for a verdict (G1 host, plus G4/G5 corpus integrity), 11 not satisfied, 1 ambiguous-by-plan (G10), 1 structurally unreachable (G16 second half).

**Dependency chain, stated plainly:** G1 → G2 → G3 → G4 → G5 → **G9/G10 (freeze)** → G7 (query set) → G6 (fan-out) → G8 (harness) → G11 (reps) → G12 (scorer) → G13 (quality) → G14 (review) → G15/G16 (breadth). The chain is **broken at G7**, immediately after the corpus is proven good. Everything the team has built so far is upstream of the break; the corpus work is genuinely finished and genuinely verified.

---

## 2. The crux: is an L1-only verdict publishable?

### 2.1 What the plan actually says

Three separate rule clusters decide this, and they point the same way.

**(a) Partial publication is explicitly authorized — *as* partial.**

`docs/plans/finish-1-2-competitive-improvement-loop.md:82`:

> "Close a cycle only when L1–L6 pass; both competitors have separate raw evidence; … Close Finish #1/#2 only when every required matrix cell and rubric item independently satisfies its declared evidence class—otherwise publish `PARSIAL`/`BELUM TERUKUR`, never a final win."

Operative clause: *"otherwise publish `PARSIAL`/`BELUM TERUKUR`, never a final win."* — a partial result **is** publishable; what is forbidden is publishing it as final.

`docs/plans/finish-1-2-loop-engineering-operating-plan.md:39` defines the label precisely:

> - `PARSIAL`: some acceptance conditions pass; named gaps remain.

So the plan carries a purpose-built label for exactly this situation.

**(b) A product-level headline is gated on "no required cell is missing".**

`docs/plans/finish-2-competitive-verdict.md:230`:

> "A product-level headline may say "KYC menang atas Graphify on measured metrics" only if the denominator is stated and **no required cell is missing**. Never collapse the two pairwise verdicts into one."

**(c) Acceptance is defined over the full matrix, not one level.**

`finish-2-competitive-verdict.md:276`:

> "Acceptance is **not complete** until every required CLI cell is canonical, both pairwise tables reconcile, no missing cell is silently scored, and the report states the unmeasured daemon/server and relevance limitations."

`finish-2-competitive-verdict.md:269` (deliverable 2):

> "18 canonical raw cells: 6 levels × (`kyc`, `graphify`, `codegraph`), plus failed/attempt records."

**(d) The plan's own order starts at L1**, which is why an L1-first interim is not a deviation:

`finish-2-competitive-verdict.md:109`:

> "**Equal-level baseline:** run KYC and exactly one competitor at the same level (L1, then L2, L3, L4, and only then L5/L6) …"

### 2.2 Ruling

| Claim | Verdict |
|---|---|
| Publish a **per-level, per-metric, per-opponent L1 table** with `MENANG/SETARA/KALAH/BELUM TERUKUR` per cell, labelled `PARSIAL`, every missing cell explicitly `BELUM TERUKUR`, no total | **PERMITTED** — authorized by (a), ordered first by (d), and consistent with `final-score-schema.md:138-139` ("For an incomplete level, the right-hand side is `scored_metrics[level]`, and `10 - scored_metrics[level]` must equal the explicit `BELUM TERUKUR` count. No level is rounded up to ten.") |
| Publish an **L1 product-level headline** ("KYC wins on measured metrics") | **FORBIDDEN today.** Rule (b) conditions it on "no required cell is missing". Even on the level-scoped reading, no L1 cell is measurable at all (G7/G8 absent), so the condition fails twice over. |
| Publish an **L1–L4 total** or any cross-level aggregate | **FORBIDDEN.** `finish-2-competitive-verdict.md:240`: "A total across L1–L4 is descriptive only and **cannot override a missing L4** or a safety-critical failure." |
| Call Finish #2 **accepted / complete / final** | **FORBIDDEN.** Rules (a) and (c). |
| Publish a **`MENANG`/`KALAH` combined metric label** (as opposed to two separate pairwise verdicts) when either opponent is unavailable | **FORBIDDEN.** `final-score-schema.md:123`: "If either opponent's metric is unavailable, the combined metric is `BELUM TERUKUR`; do not score against an average or silently drop that opponent." Combined requires *both*: `MENANG iff (vs graphify == MENANG and vs codegraph == MENANG)`, `KALAH` likewise, `SETARA otherwise` (`:117-119`). |

**Note on the brief's "BOTH-BELUM_TERUKUR rule":** no literal `BOTH_BELUM_TERUKUR` token exists in the repo (`grep -rn 'BOTH'` → only vendored competitor sources). The rule it names **is** `final-score-schema.md:117-123` plus `finish-2-competitive-verdict.md:230` ("Never collapse the two pairwise verdicts into one"). I am treating those as the operative text rather than inventing a token.

### 2.3 Ambiguities — quoted, not resolved in the convenient direction

**A1 — dirty-tree freeze. Two authorities conflict.**
- `finish-2-competitive-verdict.md:146`: *"The final run must refuse to start if the KYC tree is dirty, a benchmark process/lock is active, or any corpus/tool digest differs from the manifest."*
- `docs/plans/FINISH-COORDINATOR.md`: *"Freeze HEAD **or a content digest including uncommitted source**, corpus/query/harness hashes, hardware, command, raw stdout/stderr, exit code and timestamps."*

The tree **is** dirty, and `bench/competitive/**` — the code that decides every gate above — is **untracked**, so `HEAD 4064f32` does not describe the measurement apparatus at all. I do **not** resolve this. Consequence for the ruling: even after G7/G8 are built, a run cannot honestly cite "HEAD" as its identity; it must cite a content digest of the dirty tree, and that requires an explicit coordinator ruling that the digest form satisfies §7 preflight. Until then G10 stays **[N]**.

**A2 — scope of "no required cell is missing" (`:230`).** It does not say whether "required" is level-scoped or matrix-scoped. Level-scoped would permit an L1 headline; matrix-scoped forbids every headline until L6. My ruling does not depend on which reading wins, because no L1 cell is measurable today — the safest reading is adopted for the headline question, and the per-level table is permitted under (a) independently of A2.

**A3 — L1 W1 target scarcity (new finding, this task).** The admitted L1 prefix is **documentation-heavy**: of 100 files, 41 are `.md`, 22 `.yml`, 16 extensionless (LICENSE/.gitignore/.dockerignore), 14 `.json`, **4 `.py`** (all `headroom/benchmarks/*.py`), **0 `.ts`**, 2 `.toml`. Plan §3 requires W1 targets "yang dibuktikan ada di setiap index" (proven present in *every* index). With 4 Python files and no TypeScript, the shared resolvable symbol surface is thin. **Risk:** up to 6 of the 10 L1 metric cells (`w1_hit`, `solo_w1_ms`, and their dependents) may be `BELUM TERUKUR` **for lack of a target that resolves in all three indexes**, not for lack of measurement. This must be **recorded as a corpus-composition limitation**, never fixed by swapping files post hoc (that would be a silent contract change and a §10 kill).

**A4 — `storm_rss_mb` is degenerate at L1.** L1 concurrency = 1, so there is no storm: the metric collapses toward single-process query RSS. It is computable, but it must be reported as a degenerate case, and per `F2-F` a single sample is not a win.

---

## 3. Which L1 cells can be filled today, and which must be `BELUM TERUKUR`

Ten metric cells per opponent (`final-score-schema.md §2`), two opponents → **20 cells**.

> **Today: 0 of 20 are fillable.** Not one — because the query set (G7), harness (G8) and scorer (G12) do not exist. Every one is `BELUM TERUKUR`, and `finish-2-competitive-verdict.md:236` (`BELUM TERUKUR` never treated as zero/pass/tie/loss) forbids reading that as parity or as a loss.

After G7/G8/G12/G6 close — i.e. the maximum reachable horizon on this host — the honest forecast is:

| Metric cell | vs Graphify | vs CodeGraph | Forecast |
|---|---|---|---|
| `ingest_wall_s`, `ingest_rss_mb`, `artifact_mb` | fillable | fillable | **Fillable** — but `artifact_mb` compares unlike artifacts (KYC sqlite vs Graphify `graph.json` vs CodeGraph sqlite+wasm); units and what-is-counted must be declared per product. |
| `q_p50_ms` | fillable | fillable | **Fillable** — 10 queries, CLI, fresh process, 120 s timeout. |
| `err_rate`, `sigkill` | fillable | fillable | **Fillable** — counts, not ratios. |
| `w2_hit` | fillable | fillable | **Fillable** — text/named lookup over 41 `.md` + 14 `.json` is a fair surface for all three. |
| `w1_hit` | **at risk** | **at risk** | Must be `BELUM TERUKUR` unless all 6 W1 targets resolve in **all three** indexes (A3). Deciding check: resolve each target against KYC `codeintel`, Graphify `path`/`explain`, CodeGraph `query` before freezing the set. |
| `solo_w1_ms` | **at risk** | **at risk** | Depends on the same 6 targets; degenerate at concurrency 1 (A4). |
| `storm_rss_mb` | fillable-but-degenerate | fillable-but-degenerate | Report as single-process query RSS at concurrency 1; needs ≥3 reps median+band or label as single-sample. |

So the **best case** is roughly **16 of 20 cells filled, 4 `BELUM TERUKUR`** (both W1 metrics × both opponents), and that best case is only reached *after* the four gates that are currently not satisfied are built. It is a **`PARSIAL` L1 table**, never a verdict.

**Practical consequence for planning:** the single highest-value Finish #2 action is to **pre-build the query set against the real L1 bytes and prove target resolvability in all three indexes** — that is cheap, capacity-free, needs no host gate, and it determines whether 16 or 12 cells are recoverable.

---

## 4. Does L4–L6 being unreachable invalidate an L1–L3 verdict?

**No — it is a separate, disclosed limitation. It does, however, invalidate any claim to have *finished*.**

Separate, because the plan separates them explicitly:

- `finish-2-competitive-verdict.md:5`: verdict is produced "pada L1–L4, lalu mengulang loop perbaikan dan eskalasi yang sama ke L5–L6" — escalation is a second phase, not a precondition of the first.
- `finish-2-competitive-verdict.md:116`: *"Escalate: **after L1–L4 pass their gates**, repeat the complete loop at L5 and L6. … if either level is not genuinely two levels above L4 or cannot run comparably, mark it `BELUM TERUKUR` and **do not claim superiority**."*
- `finish-2-competitive-verdict.md:296-298`: Finish #2 "should close the **CLI L1–L4 pairwise matrix** first … It should publish `BELUM TERUKUR` for daemon/server and relevance where the required evidence is not produced, rather than converting those gaps into a favorable headline."

So the plan **sanctions** publishing `BELUM TERUKUR` for unreachable levels, and forbids converting the gap into a favorable headline. But it also makes `FINAL`/accepted contingent on all 18 cells (§9 deliverable 2, §10 acceptance). Result:

| Question | Answer |
|---|---|
| Does L4–L6 unavailability invalidate an L1 table? | **No.** L1 stands or falls on its own cells. |
| Does it permit treating L1 as "the verdict"? | **No.** It forces `PARSIAL` and a prominent limitations block. |
| Does it forbid a total? | **Yes**, explicitly (`:240`). |
| Does it forbid "KYC beats <opponent>"? | **Yes** — superiority may not be claimed while L5/L6 are unmeasured (`:116`). |
| What must be printed beside any L1 table? | The L4 cause (L4 minima are a frozen measurement of a *different* corpus — `docs/research/stress-3-products.md:16`, the union of `/root/src` + `/usr/lib/python3.10` + site-packages; 412 loc/file at 36.3 B/line vs L3's 58.8 at 68.0 B/line), the L2 host-RAM impossibility (`4*1024**3` > MemTotal on 4 GB hardware, unsatisfiable by construction), and L3's core requirement. |

---

## 5. What must NOT be attempted (hard list)

1. **Any combined Graphify+CodeGraph number** — no average, no "best opponent", no composite headline. `finish-2-competitive-verdict.md:9`: *"Tidak ada "rata-rata lawan", "terbaik lawan", atau skor gabungan sebagai headline."* Also an explicit §10 kill: *"a proposed score requires combining Graphify and CodeGraph, or uses an arithmetic average to hide a loss to either product."*
2. **A "500%" / "5×" claim from unit probes or from `bench/verdict/run.py`.** That instrument is a 7-level *metric* instrument (`bench/verdict/results/ledger-20261109T192827Z.json` et al.), explicitly `HISTORICAL` at HEAD `bfc9cc2`-era, and §2 forbids mixing instruments. `:120`: *"never turn partial attainment into "500% overall.""*
3. **Lowering L4 minima** (or the L2 RAM floor) to make a level admissible. Execution gate §2.3: *"a changed contract requires an explicit reviewed amendment, not a silent adjustment."*
4. **Treating `BELUM TERUKUR` as zero, pass, tie, or loss** — `:13`: *"`BELUM TERUKUR`/`N/A` tidak pernah diperlakukan sebagai nol, pass, tie, atau kalah."* This includes silently dropping an unmeasured opponent from a metric (`final-score-schema.md:123`).
5. **Promoting the staged L4 acquisition into an admitted corpus.** `.cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json` reads `status: STAGED_NOT_ADMITTED`, `benchmark_authorized: false`, `files/totals/requirements: null`, 12,939 entries / 219,223,954 B, blocked on *independent license/security review, accepted L1–L3 ancestors, full anti-padding review, owner admission signature*. It is 9 repos (django, erpnext, vscode, fastapi, tokio, okhttp, gin, alamofire, excalidraw) that are **not** among the 7 pinned sources. Using it to "unblock L4" would be a fake unblock.
6. **Running benchmarks while other heavy work is live.** Execution gate §4: *"Do not run a second harness, test suite, agent, build, indexer, or unrelated workload concurrently on the measurement host."* (At the time of writing, a `pytest tests/competitive` run of 513 tests was live for ~7 min and has since exited 0 — a benchmark started during it would have been contaminated and, per §10, unrecoverable under the same run ID.)
7. **Rerunning only KYC to repair a pairwise comparison** (`:294`), or reusing a run ID after a kill.
8. **Filling daemon/server cells with CLI data, or vice versa** — `:46` and the CodeGraph raw-output rule (`:99`): *"never use daemon evidence to fill CLI cells."* Conversely `solo_w1_ms` may not be presented as daemon behaviour (`F2-I`).
9. **Feeding `stress3` numbers forward.** The directory, `harness_final.py`, and `results_final.jsonl` **do not exist on this host**. Any citation of `23/14/5` or `29/12/3` is historical, and `final_manifest.py check` exits **1 INCOMPLETE** — it must not be reported as passing, and no row may be reconstructed from memory.
10. **Changing thresholds, tie bands, or goldens after seeing results** — `:15`: *"Jangan mengubah threshold setelah melihat hasil."*
11. **Swapping L1 corpus files post hoc** to manufacture resolvable W1 targets (A3). Fixing the target scarcity by editing the corpus after measurement would be a silent contract change.
12. **Mixing Graphify 0.9.91 and 0.9.95** in one comparison arm (G9). One pinned version, one resolver, recorded.
13. **Committing or declaring "L1 verdict" from a dirty/untracked tree without an explicit A1 ruling.**

---

## 6. Finish #1 work that is genuinely independent of corpus capacity and the host gate

Selection rule applied: the row's **own listed acceptance command is `pytest`-only**, or is a formatter/static-gate/lint/yaml-doc check, and **no** acceptance criterion requires an L4-scale corpus, a benchmark window, a competitor arm, or ≥4 cores.

Measured on this host during this task (all exit codes observed):

| Probe | Result |
|---|---|
| `pytest tests/competitive -q` | **513 passed, exit 0**, 414.58 s |
| `pytest tests/ -q --collect-only` | **18 collection errors**, 11,493 collected → *root cause found, see F1-W* |
| `PYTHONPATH=src:tests pytest tests/ -q --collect-only` | **17,161 collected, 0 errors** |
| `ruff check src tests bench tools scripts` | **exit 1, 10 errors** (7× `final_manifest.py`, 1× test import, all in untracked/bench code) |
| `ruff check bench/competitive` | exit 0 |
| `uv lock --check` | exit 0 |
| `scripts/license_guard.py` | exit 0 |
| `bench/run.py check` | exit 0 |
| `pytest tests/test_chain_checkpoint.py` | 13 passed |
| `pytest tests/test_ops_watchtower_parallel.py` | 5 passed |
| `pytest tests/test_hardware_tiers.py tests/test_cli_tier_defaults.py` | 14 + 7 passed |
| `pytest tests/test_code_intel.py tests/test_codeintel_cli.py` | 94 + 34 passed |
| `pytest tests/test_serve_adaptive_batch.py` (with `PYTHONPATH=src:tests`) | 16 passed |
| `pytest tests/ -q -k 'ascii or sql'` (with `PYTHONPATH=src:tests`) | 112 passed, 17,049 deselected |

### Ranked by (impact × tractability)

**1. F1-W — Remove the untracked `tests/__init__.py` that silently breaks 18 test modules.**
`tests/__init__.py` (54 B, *untracked* — `git ls-files --error-unmatch` fails) turns `tests` into a package, which makes 290 modules' bare `from _serve_helpers import …` style unimportable. Proven in two ways: (a) in-repo, `pytest tests/ -q --collect-only` → 18 errors / 11,493 collected vs `PYTHONPATH=src:tests` → 17,161 / 0 errors; (b) isolated repro in a scratch copy — *with* `__init__.py` → collection error, *without* → 16 passed. `git log` shows the canonical style is bare (`bb22426 "unify test imports to bare style for ci pytest"`).
**Why it ranks first:** it is the precondition for `F2-N`'s `pytest tests/ -q` gate and for every "pytest-only" acceptance command in the gap register to run *as written*. It is one file, no source change, no corpus.
**Acceptance:** `cd /root/know-your-context && .venv/bin/python -m pytest tests/ -q --collect-only` → **17,161 collected, 0 errors**; then `.venv/bin/python -m pytest tests/ -q` → exit 0 (background, ≈10 min per F2-N).

**2. F2-C + F2-E method half — implement the canonical scorer (`final-score-schema.md §1–§4`).**
No `MENANG`/`SETARA`/`KALAH`, no `relative_tolerance`, no reconciliation code exists anywhere in `.py`. Build it pure-function: duplicate-rejecting canonicalizer (never `tail -1`), 5 % tie band + absolute floors, per-metric pairwise verdicts, both-opponent combine rule, `wins+ties+losses+missing+invalid == scored_metrics`, and `10 - scored == BELUM TERUKUR` per level.
**Why high:** capacity-free, corpus-free, pytest-testable from synthetic rows, and **simultaneously closes Finish #2 gate G12** — the one Finish #2 gate that can be closed today without a benchmark.
**Acceptance:** new `tests/…` suite exits 0 and reproduces the schema's own worked invariant (`23/14/5 (40 scored; 0 BELUM TERUKUR)`) from synthetic fixture rows; a duplicate `(level,product)` row must raise, and an absent opponent must yield `BELUM TERUKUR` not `SETARA`.

**3. F2-N — Fresh gate transcript at one stated HEAD (partial: the 6 gates that need no benchmark).**
`ruff` is currently **red (10 errors)** — a real, cheap defect in `bench/final_manifest.py` (unused `shutil`/`time`, 7 long lines) plus one test-module import. pyright/bandit status not yet captured fresh.
**Acceptance (all exit 0, one HEAD, timestamps):** `.venv/bin/ruff check src tests bench tools scripts` · `.venv/bin/pyright` · `/root/.local/bin/uv lock --check` · `.venv/bin/python scripts/license_guard.py` · `.venv/bin/python bench/run.py check` · `.venv/bin/bandit -ll -r src` · `.venv/bin/python -m pytest tests/ -q` (after item 1). Note `bench/final_manifest.py check` **must still be reported as exit 1 / INCOMPLETE** — it is not part of this gate and must not be "fixed" by writing a manifest.

**4. F2-K doc half — the hardware-tier spec status table is stale at this HEAD.**
`hardware-tiers-spec.md` still lists resolver + tier defaults as GAP while `hardware/tiers.py` and `cli._tier_defaults()` exist and are pinned green (14 + 7 passed here).
**Acceptance:** `.venv/bin/python -m pytest tests/test_hardware_tiers.py tests/test_cli_tier_defaults.py -q` → exit 0 **and** the spec's status table names the four pinning tests; the "quality scales with tier" claim stays marked unproven; W2 cap disclosure stays listed as **open**.

**5. F1-D / F1-E / F1-F — mechanism currency for P1/P2/P3 (proof half only).**
All three proof suites are green here (16 / 13 / 5). What is missing is the ≥3-repetition median+band, and `F1-D`'s script path (`/root/.hermes/cache/scratch/sub166/ab_adaptive.py`) **does not exist**, so that one needs a rewritten small A/B (seconds-scale, not a corpus benchmark).
**Acceptance:** `.venv/bin/python -m pytest tests/test_serve_adaptive_batch.py tests/test_chain_checkpoint.py tests/test_ops_watchtower_parallel.py -q` → exit 0, **plus** ≥3 small repetitions recorded as median + observed band, with a delta inside the band reported as `SETARA` (never a win) — and the 2-physical-core contention caveat stated for P3.

**6. F2-H / F2-G — unit-parity halves of non-ASCII and ambiguous-symbol.**
Both stress halves stay `BELUM TERUKUR` (they need a pinned corpus). The unit halves are green and closable now: 112 passed for `-k 'ascii or sql'` (after item 1), 128 passed for `test_code_intel.py` + `test_codeintel_cli.py`.
**Acceptance:** fix the selector with `.venv/bin/python -m pytest --collect-only -q -k 'ascii or sql'` (record the resolved selector), then run it → exit 0; document explicitly that *"unit proof is never presented as a head-to-head result"* and that the isolated-corpus stress remains `BELUM TERUKUR`.

**7. F2-O — make every published command venv-pinned and replayable.**
`final-head-to-head.md` reproduction commands are not `.venv/bin/`-pinned and point at scratch paths that no longer exist. Also relevant here: `python bench/competitive/host_admission.py` fails and requires `-m`.
**Acceptance:** `grep -rnE '(^|\s)python3? ' docs/research/*.md` returns no unpinned interpreter invocation; every cited scratch artifact is either present or labelled **unreproducible on this host**; each rewritten command's exit code recorded. (Grep-verifiable, zero capacity.)

**8. F2-P — per-reference acceptance for the 3 *available* snapshots only** (capacity-independent — 161/190/238 files, no host gate, no L4 corpus).
`/root/src/pm-skills`, `/root/src/superpowers`, `/root/src/skills` are present; TokenEconomizer and karpathy-skills are **BLOCKED / not proven** and must stay so.
**Acceptance:** per `finish-2-reference-coverage.md §7 A–F`, for each of the three: manifest → ingest (`guards_hit` must not include `max_files`) → count reconciliation → Markdown heading+phrase retrieval → dominant-language symbol → native-TS or explicit `native_typescript: false` → negative controls → byte-identical second isolated ingest; `acceptance.json` written per reference. Overall status stays **not ACCEPTED** (2 of 5 blocked) — that is the honest output.
**Caveat:** this involves ingestion runs, which this task was forbidden to perform; it is listed as the correct *next* work, not as work done.

**Explicitly NOT independent (do not attempt while blocked):** `F1-A/F1-B/F1-C/F1-G` and `F2-M` (need `bench/verdict/run.py run` — a fresh instrument run against live competitor checkouts), `F2-D` (needs `results_final.jsonl`), `F2-E` arithmetic half (same), `F2-F` (needs L4 storm, 2,500 MB × 50 processes on a 3.82 GiB host — host-inadmissible *and* corpus-absent), `F2-I` (needs a persistent-process harness), `F2-J` (needs a labelled corpus set), `F2-K` tier-matrix half, `F2-L` (needs a memory-limited MIN run).

---

## 7. Evidence log for this ruling (reproducible)

```
git rev-parse HEAD                      -> 4064f32e9e79abe3ca0e9195f4373511894faf60
git status --short                      -> 2 M (README.md, README.id.md) + 88 ?? (incl. all of bench/competitive/)
python -m bench.competitive.host_admission
                                        -> exit 0; host-admitted: L1; blocked L2-L6
                                           L2 first failing: ram_bytes below contract (4294967296)
python bench/competitive/host_admission.py
                                        -> ImportError (relative import); must use -m
python bench/final_manifest.py check    -> exit 1: INCOMPLETE (stress3/final-manifest.json missing)
ls /root/.hermes/cache/scratch/stress3  -> No such file or directory
ls /root/.hermes/cache/scratch/finish2  -> No such file or directory
ls -d /root/.hermes/cache/scratch/learn-repos -> No such file or directory
graphify --version                      -> 0.9.91   (/usr/local/bin -> /opt/graphify-venv)
.venv/bin/graphify --version            -> 0.9.95
python bench/competitive/run.py check   -> codegraph SKIP (no PATH cli); graphify 0.9.91; OK
python -c 'preflight_codegraph()'       -> READY 1.6.2, npm-bundle shim, runtime node v24.16.0 (host v26.12.1)
wave5/l1-selection.json                 -> status admitted; admitted_levels ["L1"]; L2-L6 not admitted
wave5/l1-verification.json              -> status PASS; 100 files; 0 mismatches; git_blob 100/100
independent rehash (this task)          -> 100/100 files; 0 sha256/byte/loc mismatch
                                           tree_digest 225a9f7a…19dc0 == manifest tree_digest
L1 extension census                     -> 41 .md, 22 .yml, 16 <none>, 14 .json, 4 .py, 2 .toml, 1 .mdc, 0 .ts
grep -rn 'MENANG' --include=*.py .       -> zero hits (no scorer implementation)
pytest tests/ --collect-only            -> 18 errors / 11,493 collected
PYTHONPATH=src:tests pytest tests/ --collect-only -> 17,161 collected / 0 errors
ruff check src tests bench tools scripts -> exit 1, 10 errors
uv lock --check / license_guard / bench/run.py check -> exit 0 / 0 / 0
```

**Not verified in this task (out of boundary):** full `pytest tests/ -q` execution; `pyright`; `bandit`; any ingestion; any benchmark; any competitor run. Their status is `NOT RUN HERE`, not PASS.

---

## 8. Bottom line for the coordinator

- The corpus work is **finished and independently verified for L1** — do not rebuild it, do not re-materialize it, reference `tree_digest 225a9f7a9b0a494f73c3fae795b70b97fb1b6d9cee4fb035129d96ea04719dc0`.
- The Finish #2 chain breaks at **G7 (no frozen L1 query set)**. Nothing downstream can be honestly attempted, and no L1 cell is publishable today.
- **L1-only is publishable as `PARSIAL`, per-level, per-metric, per-opponent — never as a verdict, headline, total, or FINAL.** Even at best case, `w1_hit` and `solo_w1_ms` × both opponents are likely `BELUM TERUKUR` on this documentation-heavy L1 prefix.
- **L4–L6 unreachable is a disclosed limitation, not an invalidation** of an L1 table — but it forbids `FINAL` and forbids any superiority claim.
- **Highest honest progress available now:** item 1 (one untracked file blocking 18 modules / 17,161 tests), item 2 (the scorer that closes both Finish #1 method gaps and Finish #2 gate G12), item 3 (the fresh static gate transcript, currently red on ruff).
