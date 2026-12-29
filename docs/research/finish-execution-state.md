# Finish execution state

**State:** `OPEN / BLOCKED` — durable coordinator checkpoint, not a finish claim.  
**Observed:** 2026-11-22 UTC, repository `/root/know-your-context`.  
**Observed HEAD:** `4064f32e9e79abe3ca0e9195f4373511894faf60` (verify immediately before execution).  
**Scope:** Finish #1/#2 evidence closure, corpus admission, and the next verification waves. This document changes no source, admits no corpus, and authorizes no benchmark result.

## Claim discipline

Use only these states:

- `DONE`: the named artifact exists, the exact command exited 0, and an independent check found the evidence complete.
- `OPEN`: a required action is defined but not verified in the current run.
- `BLOCKED`: an external prerequisite, failed gate, missing corpus, missing mode, or kill criterion prevents honest closure.
- `HISTORICAL`: useful evidence from another HEAD/window; never current proof.
- `BELUM TERUKUR`: absent, stale, contaminated, incomplete, or incomparable measurement; never zero and never a pass.
- `N/A`: genuinely outside the no-AI/runtime boundary, with the reason recorded.

A child’s prose is not evidence. The coordinator must inspect artifacts, `git diff --stat`, command exit codes, and raw ledger rows. No `FINAL`, “complete,” “above both competitors,” or repository-wide “100% understanding” claim is permitted while a required cell is `OPEN`, `BLOCKED`, `BELUM TERUKUR`, arithmetic is unreconciled, or a red gate remains.

## Current evidence ledger

| Area | State | Evidence / exact boundary |
|---|---|---|
| Product availability | `DONE` (availability only) | KYC, Graphify, and CodeGraph smoke/work exercises are recorded in `docs/research/benchmark-readiness-status.md`. Availability is not benchmark readiness. |
| Current L1–L6 benchmark matrix | `BLOCKED` | All 18 current cells remain `BELUM TERUKUR`; no admitted L1–L6 tree, manifest, independent rehash/fan-out proof, or current run identity exists. |
| Source inventory | `DONE` (audit only) | Seven pinned sources: 6,791 listed files, 6,484 unique content hashes after 307 duplicates; `docs/research/corpus-exact-admission-audit.md`. This is not a corpus. |
| L1–L3 lower-bound candidate | `OPEN / not admitted` | Candidates meet minima in isolation, but consume 6,100 unique files and leave only 384 for L4. Reserve one global allocation; do not admit L1–L3 independently. |
| L4 staged artifact | `BLOCKED / STAGED_NOT_ADMITTED` | `.cache/competitive-acquisition/20261122-l4/.../manifest.json` has observed 12,939 / 4,698,899 / 219,223,954, but lacks independent license decision, accepted ancestors, anti-padding review, signature, and atomic admitted publication. |
| L5/L6 capacity | `BLOCKED` | Current inventory is short by at least 3,483 and 13,757 files respectively before deduplication. Acquire new real, pinned sources; never duplicate, pad, truncate, or extrapolate. |
| Historical head-to-head | `HISTORICAL / not current proof` | `docs/research/final-head-to-head.md` contains useful L1–L4 stress evidence, but red-team findings identify mixed windows, stale L1, append-position selection, and arithmetic contradiction. Preserve as historical until regenerated. |
| Finish #1 | `OPEN / HISTORICAL` | Existing score uses older HEAD/ledger and must be rerun or explicitly labelled historical. |
| Finish #2 CLI stress | `OPEN / BLOCKED` | One serial all-product window is required after admitted corpus and canonical-row rules are satisfied. |
| Server/daemon mode | `BELUM TERUKUR` | No apple-to-apple persistent-process matrix for all products. Do not infer from CLI process-per-query runs. |
| Non-ASCII and isolated ambiguity | `BELUM TERUKUR` | Targeted proof may exist, but dedicated same-corpus cross-product stress is absent. |
| Retrieval quality | `N/A` for quality claim until labelled | Hit/no-hit is not relevance or accuracy. Require labelled ground truth and a defined metric, otherwise report only hit/no-hit. |
| Knowledge-query tier disclosure | `OPEN` | Code-intel `depth_capped` exists; W2/knowledge query disclosure is not proven. Do not reuse frozen `truncated` semantics. |
| Runtime/source safety | `DONE` as a standing constraint, not a closure result | No model/provider/embedding/vector runtime dependency; frozen contracts remain untouched. Re-run the policy tests in every execution wave. |

## Coordinator state and required persistence

The live run must persist outside large git artifacts:

```text
/root/.hermes/cache/scratch/finish-1-2-loop/STATE.md
/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/manifest.json
/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/run.log
/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/ledger.jsonl
/root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/verdict.json
```

Each checkpoint records: run ID; UTC time; frozen HEAD; worktree; active wave; child IDs and disjoint scopes; corpus/manifest/harness digests; exact command and interpreter; exit code; pending semantic cells; invalidated artifacts and reason; budget consumed/remaining; next safe command; and required verifier. Append events; never rewrite raw ledgers or select rows by `tail -1`.

## Wave board and dependencies

| Wave | Owner scopes (no overlap) | Depends on | Exit artifact / verifier |
|---|---|---|---|
| 0 — freeze/red-team | Evidence librarian; arithmetic adversary; reproducibility auditor; claim-language auditor; loop operator | None | Frozen manifest, contradiction list, blocker list, `STATE.md`; no benchmark. |
| 1 — corpus admission | Source/provenance owner; license/security reviewer; allocation owner; independent rehash verifier; publication/rollback checker | Wave 0; lower-bound vs exact decision | Accepted immutable L1–L4 allocation or explicit failed admission; two fresh verifier runs; no product run before this gate. |
| 2 — Finish #1 | Instrument owner; algorithm verifier; performance verifier; professionalism verifier; independent scorer | Frozen current HEAD; Wave 0; current instrument and raw ledger | Fresh Finish #1 ledger and mechanically generated score; all ratios trace to raw rows. |
| 3 — CLI head-to-head | Canonical-row verifier; L1/L2 reconciler; L3/L4 verifier; RSS stability verifier; matrix scorer | Admitted corpus; Wave 1; all three binaries; clean serial host | One run identity and separate KYC/Graphify/CodeGraph ledgers; repeated latency/RSS bands; reconciled verdict. |
| 4 — residual modes | Non-ASCII owner; ambiguous-symbol owner; daemon owner; relevance owner; tier/learning owner | Wave 3 and a stable admitted corpus | Each residual is `TERBUKTI`, `N/A`, or explicitly `BELUM TERUKUR` with test, denominator, and kill criterion. |
| 5 — release review | Five independent checkers: state, corpus, ledger, arithmetic, claim language | Waves 1–4 | Verifier result and operator decision. A failed checker rolls back the claim, not the evidence. |

Every substantive wave has at least five children, absolute paths, `.venv/bin/python`/`.venv/bin/pytest`, no commits, no background processes, and a 20–30 line report pointing to a durable artifact. The coordinator owns integration and verification.

## Kill and pause criteria

Create/observe the operator kill switch `loop-pause-all`. On detection: stop dispatch and mutation, mark `PAUSED_BY_OPERATOR`, record active children/commands, allow only safe cleanup/read-only checks, preserve all evidence, and require explicit acknowledgement to resume.

Kill the current wave (not the contract) on any of these:

- missing or changed HEAD, corpus, harness, binary, or manifest digest;
- failed/partial exit, SIGKILL, errors, stale store, concurrent activity, or incomplete query count;
- verifier disagreement, duplicate content, provenance/license/security failure, or non-atomic publication;
- arithmetic mismatch between raw rows, per-level totals, and headline;
- a required competitor/mode missing or inferred from another workload;
- two retries with the same normalized failure, budget/resource cap, or no measured improvement;
- pressure to lower minima, reuse hashes, pad/truncate files, change thresholds, redefine frozen fields, or fabricate a number.

A single favorable sample cannot overturn a repeated RSS band. If a gap remains after clean verification, retain `KALAH`/`BELUM TERUKUR` and write the root cause; do not relabel it.

## Exact baseline commands

Run from `/root/know-your-context` and do not substitute `python3` or a system pytest:

```bash
git rev-parse HEAD
git status --short
git diff --stat
.venv/bin/python --version
.venv/bin/pytest tests/competitive/test_corpus_builder.py -q
.venv/bin/pytest tests/competitive/test_acceptance_contract.py -q
.venv/bin/pytest tests/test_dependency_policy.py tests/test_no_ai_runtime.py tests/test_runtime_guard_parser_extension.py -q
.venv/bin/python tools/power_of_ten.py
.venv/bin/python bench/run.py check
.venv/bin/python bench/codebase/run.py check
```

Before any benchmark window, verify binaries and freeze the run manifest:

```bash
/root/.hermes/cache/scratch/install/graphify/bin/graphify --version
/root/.hermes/cache/scratch/install/codegraph/bin/codegraph --version
sha256sum /root/.hermes/cache/scratch/stress3/harness_final.py
sha256sum bench/competitive/corpus/source-selection.json
```

Only after the corpus is admitted and the coordinator explicitly opens the window:

```bash
.venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py
.venv/bin/python /root/.hermes/cache/scratch/stress3/compare_final.py
```

The full repository gates are a separate final gate, not evidence of corpus admission:

```bash
.venv/bin/pytest tests/ -q
.venv/bin/ruff check src tests bench tools scripts kernel-rust
.venv/bin/ruff format --check .
.venv/bin/pyright
/root/.local/bin/uv lock --check
.venv/bin/python scripts/license_guard.py
.venv/bin/bandit -ll -r src
```

## Recovery order

1. Stop and preserve raw artifacts; activate `loop-pause-all` if safety or provenance is uncertain.
2. Read `STATE.md`, run log, git status/diff, and the last verifier result; do not trust child prose.
3. Validate HEAD, worktree, interpreter, binaries, corpus, harness, and manifest digests.
4. Quarantine contaminated rows or staged corpus; mark dependent cells `BELUM TERUKUR`.
5. Keep completed sibling artifacts; re-dispatch only the missing disjoint scope after a provider/child failure.
6. For partial mutation, inspect every touched file and restore/quarantine before continuing; this documentation wave must not touch source.
7. For admission failure, repair evidence in a new generation and rerun both independent verifiers; never edit an admitted/staged manifest in place.
8. For ledger/schema/arithmetic failure, stop scoring, preserve raw rows, repair the scorer in isolation, and regenerate mechanically.
9. Re-run the affected complete product/window, not only KYC, after contamination.
10. Start a new run ID whenever any input digest changes; invalidate all dependent verdicts.

**Current coordinator handoff:** begin at Wave 0. Do not benchmark yet. The next safe decision is whether a globally feasible, lower-bound L1–L4 allocation exists; current evidence says the seven-source inventory cannot satisfy all four levels, while the staged L4 artifact is not admitted.
