# Finish #1 Evidence Gap Register

**Audit target:** Finish #1–#2 evidence at repository HEAD `bfc9cc1`  
**Scope:** documentation/research only. No source changes, no retry-system changes, no commits.  
**Reading rule:** a capability claim is not a stress result, and a learning score is not product validation.

## Evidence classes

- **LE — learning evidence:** reading and citing reference repositories/skills, or proving that an internal process pattern is understood. Proves understanding only. Never proves product behavior, performance, or superiority.
- **PP — product proof:** product tests, gates, deterministic fixtures, or source/contract inspection. Proves implementation or a bounded behavior. Does not prove production-scale behavior under load.
- **PS — product stress evidence:** a real product **and** competitor run under the same harness, corpus, workload, timeout, and measurement window. The only class admissible for head-to-head latency, RSS, error, and hit-rate verdicts.

Confidence below means confidence in the **current evidence**, not confidence that the missing behavior is absent.

---

## F1-A — Algorithms ≥200% per opponent

- **Current evidence:** `task1-push200-verdict.md` reports instrument level L2 at **1019.48% vs CodeGraph** and **3736.31% vs Graphify**, with the anti-inflation rules stated.
- **Evidence class:** PP + benchmark ledger (historical).
- **Confidence:** Medium-high on the historical ledger; low on "current".
- **Missing proof:** the referenced official ledger is `20261109T192827Z` (HEAD `b58bfd2` + uncommitted changes), not `bfc9cc1`. No rerun, no raw ledger attached to the claim.
- **Exact command:** `.venv/bin/python bench/verdict/run.py run`
- **Acceptance criterion:** fresh ledger at one stated HEAD records command, raw per-repo values, exit status, and deterministic repeat; recomputing the reported percentages from raw rows reproduces them exactly; no zero-denominator ratio is expressed as a number.

## F1-B — Performance ≥200% per opponent

- **Current evidence:** verdict reports performance L4 **455.34%** / L7 **685.97%** vs CodeGraph, L4 **2145.85%** / L7 **1144.95%** vs Graphify; mechanisms P1/P2/P3 listed with numbers.
- **Evidence class:** PP + benchmark ledger (historical).
- **Confidence:** Medium.
- **Missing proof:** the receipt is old-HEAD, and cross-ledger deltas are explicitly not valid as current results. Mechanism numbers exist, but their A/B environment is not re-established here.
- **Exact command:** `.venv/bin/python bench/verdict/run.py run`
- **Acceptance criterion:** same as F1-A, plus every mechanism ratio traceable to one row with its own reproducing command; ratios vs zero rendered `unbounded`, never numeric.

## F1-C — Professionalism ≥200% (explicitly not achieved)

- **Current evidence:** verdict states **78.35% vs CodeGraph** and **118.36% vs Graphify** and refuses volume inflation as the route.
- **Evidence class:** PP / metric audit.
- **Confidence:** High that 200% is **not** met against CodeGraph; low for any "current score" claim.
- **Missing proof:** current-HEAD rerun; and a quality-bearing rubric if the target is to be revisited. Nine of ten l1 metrics are pure volume scaled by codebase size, so the gap cannot be closed honestly by writing more comments/LOC/changelog.
- **Exact command:** `.venv/bin/python bench/verdict/run.py run`
- **Acceptance criterion:** the non-achievement is preserved in the headline unless a *named, non-volume* professional criterion (with proof test) is adopted and measured. Never re-label, never add filler volume, never drop the weaker opponent split.

## F1-D — P1 adaptive group-commit

- **Current evidence:** 150-write daemon A/B: mean **36.84 → 34.85 ms** (−1.99 ms), p95 **−10.8%**, 16 proof tests, kill switch `daemon.adaptive_batch`.
- **Evidence class:** PP.
- **Confidence:** Medium-high that the mechanism exists and was measured once.
- **Missing proof:** current-HEAD rerun; host-noise band (this host needs medians + band, not one sample); explicit statement that the delta exceeds the observed band.
- **Exact command:** `.venv/bin/python /root/.hermes/cache/scratch/sub166/ab_adaptive.py 150 && .venv/bin/pytest tests/test_serve_adaptive_batch.py -q`
- **Acceptance criterion:** script and tests exit 0; ≥3 repetitions recorded with raw values; the improvement is reported as median + band; a delta inside the band is called SETARA, not a win.

## F1-E — P2 incremental chain verification

- **Current evidence:** 161k events: full re-audit **6.83 s** → checkpoint **0.0005 s** (0-tail) / **0.043 s** (tail 1000); 14 proof tests.
- **Evidence class:** PP.
- **Confidence:** Medium.
- **Missing proof:** the documented command uses a placeholder store path (`/path/copy.sqlite3`); fixture identity/sha256 and a current run output are absent, so the 161k magnitude is not reproducible as written.
- **Exact command:** `.venv/bin/pytest tests/test_chain_checkpoint.py -q` then, on a real pinned copy, `.venv/bin/python -c "from know_your_context.store import EventStore; s=EventStore('/root/.hermes/cache/scratch/<pinned>.sqlite3'); print(s.verify_chain()); print(s.verify_chain(incremental=True))"`
- **Acceptance criterion:** fixture path, event count, and hash recorded; both full and incremental results agree on validity; raw timings from the same fixture; ≥3 repetitions reported as median + band.

## F1-F — P3 parallel watchtower

- **Current evidence:** serial **1.80 s → 0.60 s (2.99×)** with deterministic name-ordering; 5 proof tests; switch `watchtower.serial`.
- **Evidence class:** PP.
- **Confidence:** Medium-high on the unit mechanism; low on fleet-scale behavior.
- **Missing proof:** current-HEAD rerun; contention behaviour on this 2-core host (parallelism gains can invert under load).
- **Exact command:** `.venv/bin/pytest tests/test_ops_watchtower_parallel.py -q`
- **Acceptance criterion:** tests exit 0 and a fan-out run records worker count, ordering proof (byte-identical), raw wall times for serial vs parallel across ≥3 repetitions, and degradation behaviour when cores are saturated.

## F1-G — Finish #1 official instrument currency

- **Current evidence:** `task1-push200-verdict.md` names the instrument and ledger; `finish-1-2-audit.md` correctly marks the rerun as not done in the documentary audit.
- **Evidence class:** PP / ledger metadata.
- **Confidence:** Medium (metadata) / High that currency is unproven.
- **Missing proof:** no official ledger at `bfc9cc1`; the verdict itself says it "needs a rerun if numbers are current", then later finish language treats it as current.
- **Exact command:** `git rev-parse HEAD && .venv/bin/python bench/verdict/run.py run`
- **Acceptance criterion:** saved ledger carries HEAD, command, exit code, raw values, deterministic repeat, and a per-opponent verdict; old ledger is labelled **historical** wherever quoted.

---

## F2-A — Learning study of five reference repos

- **Current evidence:** `skill-repos-study.md` documents 5 repos, 10 questions each, **50/50**, with file:line citations and per-repo reading limits (superpowers 4/15 skills read fully; mattpocock 2 full + 6 headers; pm-skills 2 full + 1 partial; TokenEconomizer `experiments/` structure only).
- **Evidence class:** **LE only.**
- **Confidence:** High for the bounded 50-question score; **zero** evidentiary weight for product quality.
- **Missing proof:** no independent replay of the cited lines in this audit, and the two clone paths the study cites are **gone**: `ls -d /root/.hermes/cache/scratch/learn-repos/*` → *No such file or directory* (so TokenEconomizer and karpathy-skills citations cannot be re-verified on disk, only trusted from the document). "50/50" also does not mean full-repo comprehension — the document's own limits say so.
- **Exact command:** `wc -l docs/research/skill-repos-study.md && grep -nE 'Skor pemahaman|Batas jujur|Total' docs/research/skill-repos-study.md && ls -d /root/.hermes/cache/scratch/learn-repos/* /root/src/pm-skills /root/src/superpowers /root/src/skills`
- **Acceptance criterion:** the percentage is always printed with its denominator ("50 selected questions, citations per answer") and its coverage exclusions; every cited source path either still resolves or the citation is labelled **unverifiable on disk**; no product, benchmark, or "finished learning the repo" claim rides on it.

## F2-B — Learning → product adoption

- **Current evidence:** study classifies each pattern as dipakai / belum / bisa dipinjam; `finish-1-2-audit.md` notes the pm-skills planning mandate exists but has **no explicitly named PRD/pre-mortem artifact**.
- **Evidence class:** LE + PP (partial).
- **Confidence:** Medium-low.
- **Missing proof:** no artifact shows the learned workflow was *executed* (TDD RED→GREEN with exit codes, plan → pre-mortem → acceptance), only that it was read and mandated.
- **Exact command:** `git grep -nE 'EXPERT-THINKING|RED|GREEN|pre-mortem|acceptance|verification-before' -- .superpowers docs/research`
- **Acceptance criterion:** for each claimed adoption, one artifact + one command/exit code prove execution; everything else stays labelled "read, not adopted". Reading a skill is never reported as applying it.

## F2-C — 3-product head-to-head, harness identity and canonical row selection

- **Current evidence:** `final-head-to-head.md` states harness identity (`harness_final.py` vs `harness2.py` differ by one output-path line) and a single serial window at HEAD `6cd3168`; `finish-1-2-audit.md` warns that only intra-ledger comparison is valid.
- **Evidence class:** PS.
- **Confidence:** Medium on harness identity; **low** on canonical selection.
- **Missing proof:** canonical rows are chosen by **file position** (`tail -1`) in an append-only ledger; nothing binds a row to run ID, HEAD, harness digest, exit status, or full query count. A later failed or partial row can silently become "canonical". The document itself lists non-canonical duplicate KYC L4 rows (`err 49 %/99 %`, `w2 1/50`).
- **Exact command:** `grep '"level": "L4"' /root/.hermes/cache/scratch/stress3/results_final.jsonl | grep '"product": "kyc"' | .venv/bin/python -m json.tool` (repeat per level/product; compare `run_id`-equivalent fields before selecting)
- **Acceptance criterion:** rows selected by semantic identity (run id, HEAD, harness digest, exit status, query count, canonical marker) — never by `tail`; every headline cell traces to one row of one immutable run; duplicate/stale rows are either absent or explicitly rejected with the reason.

## F2-D — L1 canonical synchronization

- **Current evidence:** `final-head-to-head.md` states the KYC L1 table row (2.61 s / 746 ms) is **not** the current `tail -1` (2.8 s / 1089.5 ms) and defers the regeneration.
- **Evidence class:** PS gap.
- **Confidence:** High that the gap exists.
- **Missing proof:** reconciled L1 table and score; the audit also flags L1 workload/denominator inconsistency (10 queries vs `6/6 + 4/4`).
- **Exact command:** `grep '"level": "L1"' /root/.hermes/cache/scratch/stress3/results_final.jsonl | grep '"product": "kyc"' | .venv/bin/python -m json.tool`
- **Acceptance criterion:** one selected L1 row per product from the same window; table metrics, per-level score, and total regenerated mechanically from those rows; query counts and denominators printed.

## F2-E — L3/L4 verdict and headline arithmetic

- **Current evidence:** detailed tables give **23 MENANG / 14 SETARA / 5 KALAH** (L1 4/5/1, L2 6/4/0, L3 7/1/2, L4 6/4/2). A later update claims L3 **10/1/0**, L4 **11/0/0**, yet keeps the total **29/12/3**.
- **Evidence class:** PS + arithmetic reconciliation.
- **Confidence:** High that the headline is **internally inconsistent**.
- **Missing proof:** the claimed per-level scores sum to **31/10/1**, and the detailed table sums to 23/14/5; neither equals 29/12/3. Competitor rows were not remeasured when KYC rows changed, so the "synced" table mixes windows.
- **Exact command:** `.venv/bin/python /root/.hermes/cache/scratch/stress3/compare_final.py`
- **Acceptance criterion:** one generated matrix where each level's counts and the headline total are computed from the same selected rows and sum correctly; mixed-window cells labelled *indicative*, not final.

## F2-F — L4 `storm_rss_mb` stability

- **Current evidence:** audit records stability runs **2556.4 / 2583.6 / 2630.3 MB** vs Graphify **2413 MB**; the same document also quotes a favorable **2268.4 MB** sample. Root cause (pydantic per-process floor, ~40 MB/query process, 50 processes) is discussed.
- **Evidence class:** PS, with a documented band.
- **Confidence:** High that the cell is **unresolved**; any single-sample WIN has low confidence.
- **Missing proof:** no ≥3-run median + band per product in one clean window, no process-RSS breakdown, no contamination statement for the runs being compared.
- **Exact command:** `for i in 1 2 3; do .venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py L4 kyc; done` (competitors measured in the same controlled window, serially)
- **Acceptance criterion:** median and observed band for all three products from one clean window; a KYC median inside the Graphify band is **SETARA**, not MENANG; the 2268.4 MB outlier is either reproduced or demoted from headline.

## F2-G — Ambiguous-symbol post-fix stress

- **Current evidence:** fix described as union-on-ambiguous in traversal ops with strict endpoints; final L4 storm shows w1 **50/50**, err 0, with `parse_args` inside the mixed query set.
- **Evidence class:** PP + PS partial.
- **Confidence:** Medium — the mixed workload is suggestive, not isolated.
- **Missing proof:** no dedicated ambiguous workload with a known candidate count; no byte-diff proof retained that non-ambiguous output is unchanged; endpoint strictness proven only by pin tests.
- **Exact command:** `.venv/bin/pytest tests/test_code_intel.py tests/test_codeintel_cli.py -q` then an isolated `.venv/bin/know-your-context codeintel callers-of parse_args --depth 1` against the L4 store, with the raw row appended to the ledger
- **Acceptance criterion:** isolated workload returns the documented `ambiguous` + `candidates` payload, strict endpoint (`dependency_path`) still refuses, non-ambiguous output byte-identical to pre-fix, zero errors, compared with both competitors on the same isolated workload.

## F2-H — Non-ASCII SQL post-fix stress

- **Current evidence:** `finish-1-2-audit.md` records unit/area proof (SQL ASCII-CI + Python CI pass, cached per instance) and explicitly marks a dedicated corpus stress as **BELUM TERUKUR**. Competitors were never compared on non-ASCII.
- **Evidence class:** PP only — **not PS**.
- **Confidence:** High that stress proof is missing.
- **Missing proof:** correctness/latency/RSS/error numbers on a pinned non-ASCII corpus; competitor comparison on the same corpus.
- **Exact command:** `.venv/bin/pytest --collect-only -q -k 'ascii or sql' ` (to fix the exact selector) then `.venv/bin/pytest -q -k '<collector-approved selector>'`, followed by the common harness on a pinned non-ASCII corpus
- **Acceptance criterion:** unit parity green **and** an isolated stress run shows expected names/edges found, zero fallback errors/timeouts, raw latency/RSS recorded; unit proof is never presented as a head-to-head result.

## F2-I — Server / daemon / MCP mode comparison

- **Current evidence:** capability table marks KYC `serve` and Graphify MCP as source/handshake-audited; the whole L1–L4 stress is **CLI process-per-query**; CodeGraph daemon mode unmeasured.
- **Evidence class:** PP/source audit only — **not PS**.
- **Confidence:** High that apple-to-apple server comparison is absent.
- **Missing proof:** no shared persistent-process harness with equal lifetime, query mix, timeout, and RSS sampling; therefore `solo_w1_ms` startup-heavy results do not generalize to daemon mode.
- **Exact command:** `git grep -nE 'serve|daemon|MCP|mcp_server' -- src tests docs/research` (to pin surfaces), then one common persistent-process harness across all available products
- **Acceptance criterion:** one harness, equal lifetime/workload/timeouts, recording startup, steady-state p50, errors, hit rate, RSS per product; anything not covered stays **BELUM TERUKUR** and is excluded from the "above both competitors" claim.

## F2-J — Retrieval quality / relevance

- **Current evidence:** audit states W1/W2 hit counts are found/not-found only; no relevance labels, no ground truth, no ranking metric. `finish-1-2-audit.md` explicitly forbids calling this accuracy.
- **Evidence class:** PS gap.
- **Confidence:** High that quality is unproven.
- **Missing proof:** labelled query set, metric definition, and independent judgments; also no statement of what a "hit" counts (any match? correct symbol? correct answer?).
- **Exact command:** `git grep -RniE 'ground.?truth|relevance|precision|recall|MRR|nDCG|labelled|labeled' -- docs/research bench tests`
- **Acceptance criterion:** a pinned query+label fixture and a defined metric produce a number with its denominator; otherwise the report says **hit/no-hit only, relevance N/A** and no superiority claim in quality.

## F2-K — Hardware tier quality proof

- **Current evidence:** `hardware-tiers-spec.md` defines MIN/STANDARD/HIGH/EXTREME, claims higher tiers return deeper/more complete answers, and marks depth 10/12 cost as **[estimasi]**. Its status table still says resolver + tier defaults are GAP, which is stale at this HEAD (`hardware/tiers.py`, `cli._tier_defaults()` exist, pinned by `tests/test_hardware_tiers.py`, `tests/test_cli_tier_defaults.py`).
- **Evidence class:** PP partial — **no PS**.
- **Confidence:** High that the document is stale; low for any "quality scales with tier" claim.
- **Missing proof:** no tier matrix recording `entries_returned` / `depth_reached` plus wall/RSS/errors per simulated tier; no proof that knowledge-query (W2) discloses caps — tier defaults are wired to **codeintel** traversal only.
- **Exact command:** `.venv/bin/pytest tests/test_hardware_tiers.py tests/test_cli_tier_defaults.py -q` then `KNOW_YOUR_CONTEXT_TIER=0 .venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py L4 kyc` and the same with `KNOW_YOUR_CONTEXT_TIER=2`
- **Acceptance criterion:** tests green; per-tier run records depth/limit/candidates, entries returned, depth reached, wall, RSS, errors; a higher tier must improve a **named quality output** at a stated cost, not merely run slower; spec status table corrected; W2 cap disclosure listed as open (not implied done).

## F2-L — Minimum-hardware guarantee and degradation

- **Current evidence:** spec floor 2 cores / 2.5 GiB free / 1 GB disk per 100k nodes / GPU 0 %, backed by L4 ingest 718–727 MB and storm 2556–2630 MB on a 2 vCPU host.
- **Evidence class:** PS partial (one host, one window family).
- **Confidence:** Medium.
- **Missing proof:** no controlled low-memory/low-disk run proving automatic downgrade, typed failure at the floor, and semantic preservation of answers; no evidence the floor was tested rather than inferred from a single host.
- **Exact command:** `.venv/bin/pytest tests/test_hardware_tiers.py -q` plus a harness run with the tier forced to MIN and a memory-limited probe supported by the existing code (no source change)
- **Acceptance criterion:** MIN is selected deterministically under constraint, downgrade is observable, answers stay semantically identical (only disclosed depth/limit truncation may change), and resource exhaustion surfaces as a typed error rather than a crash or silent wrong answer.

## F2-M — Before/after and cross-ledger validity

- **Current evidence:** both source docs warn that different host windows/ledgers invalidate before/after, and mark old→new deltas as *indications*; audit repeats the rule.
- **Evidence class:** Method rule.
- **Confidence:** High (rule) — the docs agree.
- **Missing proof:** Finish #1's current headline still points at an old ledger, and some tables update only KYC rows into an older competitor window.
- **Exact command:** `git rev-parse HEAD && .venv/bin/python bench/verdict/run.py run` (record full output + exit code + ledger path)
- **Acceptance criterion:** every before/after comparison is same-window or explicitly labelled *indicative*; no cross-ledger delta, stale-store number, or contaminated cell is promoted to a verdict.

## F2-N — Fresh gate evidence for the audited scope

- **Current evidence:** `finish-1-2-audit.md` lists the required gates (pytest, ruff, pyright, `uv lock --check`, license guard, `bench/run.py check`, bandit). The five requested documents contain **no** fresh gate transcript.
- **Evidence class:** PP/process evidence.
- **Confidence:** Low-medium — not disproven, just unproven at this HEAD.
- **Missing proof:** exit codes at `bfc9cc1`; full-suite result (this suite takes ~10 min and must run in the background, not foreground).
- **Exact command:** `.venv/bin/pytest tests/ -q` · `.venv/bin/ruff check src tests bench tools scripts kernel-rust` · `.venv/bin/pyright` · `/root/.local/bin/uv lock --check` · `.venv/bin/python scripts/license_guard.py` · `.venv/bin/python bench/run.py check` · `.venv/bin/bandit -ll -r src`
- **Acceptance criterion:** all seven exit 0 at one stated HEAD with timestamps; a docs-only audit explicitly does **not** imply source gates are green.

## F2-O — Reproducibility of published commands

- **Current evidence:** `final-head-to-head.md` reproduction commands are not venv-pinned and use scratch paths outside the repo; `finish-1-2-audit.md` cites ledger paths under `/root/.hermes/cache/scratch/`.
- **Evidence class:** Method/reproducibility.
- **Confidence:** High that the commands are not venv-pinned as published.
- **Missing proof:** no pinned harness/corpus digest, no statement of which scratch artifacts are required and immutable, no proof a clean checkout reproduces a row.
- **Exact command:** `.venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py L1 kyc` (then the same row compared against the ledger line it claims to reproduce)
- **Acceptance criterion:** every published command uses `.venv/bin/python` / `.venv/bin/<tool>`; harness, corpus, and ledger digests recorded; replay produces the same raw row (or the difference is explained).

## F2-P — Per-reference-repo acceptance (the "complete repo learning" claim)

- **Current evidence:** `docs/research/reference-repo-coverage-audit.md` states none of the five references has an `ingest → status/counts → retrieval → deterministic re-run` record. Three of five have local source/installed copies (`/root/src/pm-skills`, `/root/src/superpowers`, `/root/src/skills` — verified present); the TokenEconomizer and karpathy-skills clones are absent, so even the study's source of truth is no longer on disk.
- **Evidence class:** **LE for the study; missing PS/PP for ingestion**.
- **Confidence:** High that per-reference acceptance is unproven.
- **Missing proof:** a per-reference run of the product's own ingest/query path over each studied repo, with counts, hit results, and a byte-identical second run. Reading a repo as a skill (LE) is not the same as ingesting it as a corpus, and neither is an end-to-end acceptance test.
- **Exact command:** for each reference root `R` (and store `S=/root/.hermes/cache/scratch/refcheck/$(basename "$R").sqlite3`): `.venv/bin/know-your-context --store "$S" ingest "$R" --apply --json` → `.venv/bin/know-your-context --store "$S" health` → one `.venv/bin/know-your-context --store "$S" codeintel callers-of <known-symbol> --depth 1`; run the ingest twice and diff the JSON. (`status` is **not** a verb — verified against `--help`; `health`/`metrics` are the count surfaces.)
- **Acceptance criterion:** for each of the five references: ingest exit 0 with node/edge/file counts, a query whose answer is checked against the known file:line, and a second run producing byte-identical counts/output. Unavailable clones are recorded as **unverifiable**, not silently skipped or replaced by a synthetic corpus.

---

## Bottom line

| Area | Status | Why |
|---|---|---|
| Learning (LE) | **Complete in the bounded sense only** | 50 selected questions answered with citations; coverage limits stated; no product meaning |
| Finish #1 algorithms | **Historically proven, not current** | strong L2 ratios, but old-HEAD ledger |
| Finish #1 performance | **Historically proven, not current** | mechanisms measured; instrument not rerun |
| Finish #1 professionalism | **Not achieved vs CodeGraph** | 78.35%; must stay reported as such |
| Finish #2 learning + product tests | **Partly closed** | L1 reconciliation, headline arithmetic, L4 RSS band, isolated ambiguous/non-ASCII, server mode, relevance all still open |
| Fresh gates at `bfc9cc1` | **Unproven** | no transcript in the audited documents |

**Do not close any row with a plan, a source capability, a unit test, or a favorable single sample.** Every future claim must carry its class (LE / PP / PS), its window, and its reproducing command.