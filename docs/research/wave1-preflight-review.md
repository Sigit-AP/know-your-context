# Wave 1 Preflight Review — Checklist and Status Template

**Purpose:** independent preflight gate for the Wave 1 measurement window. This document is a checklist and a fill-in report, not a benchmark result.

**Evidence rule:** record only facts supported by a file, a captured command, or a raw artifact with a digest. If required evidence is absent, stale, partial, contaminated, or not comparable, write `BELUM TERUKUR` and the reason. Never replace it with zero, an estimate, or a result copied from another window.

## 1. Verified baseline

The following facts were verified from repository files during this review:

- `docs/research/competitive-wave0-review.md` defines exactly 18 canonical cells: `L1`–`L6` × `kyc`, `graphify`, and `codegraph`.
- The same Wave 0 review requires separate Graphify and CodeGraph ledgers, at least three distinct clean repetitions per side, median plus observed band, exact commands, exit codes, raw output, and artifact digests.
- The same review defines `500%` as a per-metric claim, not a combined opponent or composite score. It requires direction-specific arithmetic and rejects zero denominators as a numeric percentage.
- `docs/plans/finish-1-2-loop-engineering-operating-plan.md` requires a frozen run manifest, append-only run log, raw ledger, generated verdict, semantic cell identity, independent verification, and `loop-pause-all` handling.
- `docs/plans/finish-1-performance-hardware.md` requires exact raw values, universal exit/error/completeness gates, three clean repetitions for contested metrics, median and min/max band, and mechanical arithmetic.
- The repository command output inspected for this review showed untracked Wave 0/competitive artifacts and `docs/plans/`; no Wave 1 measurement was run by this review.

**Current preflight status:** `BELUM TERUKUR` — no fresh Wave 1 matrix, run identity, corpus manifest, competitor pair, or three-run evidence was produced by this review. This status is not a performance verdict.

## 2. Wave 1 admission gate

Do not start a measurement cell until every applicable item below is checked and linked to evidence.

### 2.1 Immutable run identity

- [ ] `run_id` is unique, recorded in the manifest, raw rows, logs, and report.
- [ ] KYC `HEAD` is recorded; dirty/clean state is recorded; the policy for any dirty tree is explicit.
- [ ] Harness path, version/commit if available, and SHA-256 are recorded.
- [ ] Corpus manifest path, generator/version if applicable, file list, file count, LOC, seed (if applicable), and SHA-256 are recorded.
- [ ] Query manifest path, ordered query IDs, expected denominators, and SHA-256 are recorded.
- [ ] Mode/interface, timeout, tier/profile, environment allowlist, and concurrency are recorded.
- [ ] Host identity is recorded: OS/kernel, CPU model and core count, RAM, storage, interpreter path/version, and relevant tool versions.
- [ ] Start/end UTC timestamps and the serial-window lock/process check are recorded.
- [ ] Every cell points to its own raw stdout, stderr, exit code, sampler record, and artifact digest.

**Status:** `BELUM TERUKUR` until the complete manifest and linked raw artifacts exist.

### 2.2 Corpus and store integrity

- [ ] The exact corpus bytes are frozen before the first product run.
- [ ] Per-file hashes and the aggregate corpus hash are present.
- [ ] Each product store/index/graph is freshly built from the frozen corpus and current declared revision.
- [ ] Store/index artifact hash and size are recorded per product and level.
- [ ] No output, graph, store, cache, or generated file is inside the pristine input tree unless explicitly excluded by the manifest.
- [ ] A changed corpus, store, harness, binary, query manifest, or identity invalidates dependent cells and requires a new `run_id`.

### 2.3 Contamination controls

- [ ] No other benchmark, test suite, agent, build, sampler, or competing product is running during a cell.
- [ ] Product order and serial scheduling are recorded.
- [ ] CPU, memory, disk, swap, and process-pressure observations are recorded for the window.
- [ ] Timeouts, OOM, SIGKILL, process loss, retries, partial output, and silent truncation are recorded explicitly.
- [ ] A cell measured under contention, with a stale store, mixed identity, incomplete workload, or non-zero exit is `BELUM TERUKUR`; it is not scored.
- [ ] If contamination is detected, preserve the raw evidence, mark the cell invalid, and rerun the complete affected pair/window—not KYC alone.

## 3. Required evidence before each L1–L6 cell

The 18 cells are independent. A level cannot be promoted because another level passed. For every `LEVEL × PRODUCT` row, attach all evidence below.

| Required evidence | L1 | L2 | L3 | L4 | L5 | L6 |
|---|---:|---:|---:|---:|---:|---:|
| Frozen corpus manifest + aggregate/per-file hashes | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| Expected file/LOC/query/concurrency counts | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| Current revision/store/index identity | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| Exact argv, environment allowlist, timeout, mode | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| Host/interpreter/tool manifest | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| Fresh product artifact + SHA-256 | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| Raw stdout/stderr + exit code | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| Complete query/ingest counts and error semantics | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| Contamination/serial-window record | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| Three distinct clean repetitions (where metric is scored) | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |
| Independent verifier decision | [ ] | [ ] | [ ] | [ ] | [ ] | [ ] |

**Per-cell admission:** all applicable boxes must be checked. Otherwise status is `BELUM TERUKUR` with a named missing artifact or failed gate. L5/L6 require a separately frozen, genuinely comparable scale contract; an unavailable scale is `BELUM TERUKUR`, not an extrapolation from L4.

### 3.1 Cell record (repeat for each product and level)

```text
cell_key: <L1|L2|L3|L4|L5|L6>/<kyc|graphify|codegraph>
run_id: <...>
status: BELUM TERUKUR | TERBUKTI | INVALID
level_manifest_sha256: <... or BELUM TERUKUR>
corpus_sha256: <... or BELUM TERUKUR>
query_manifest_sha256: <... or BELUM TERUKUR>
head_or_product_revision: <... or BELUM TERUKUR>
harness_sha256: <... or BELUM TERUKUR>
mode_timeout_tier_concurrency: <... or BELUM TERUKUR>
hardware_interpreter_tools: <manifest path or BELUM TERUKUR>
exact_command_and_env: <path or BELUM TERUKUR>
raw_stdout: <path>
raw_stderr: <path>
exit_code: <integer or BELUM TERUKUR>
expected_vs_observed_workload: <...>
errors_timeouts_sigkills_truncation: <...>
store_or_index_sha256: <... or BELUM TERUKUR>
clean_repetition_ids: <r1,r2,r3 or BELUM TERUKUR>
median_and_observed_band: <... or BELUM TERUKUR>
contamination_decision: CLEAN | INVALID | BELUM TERUKUR
verifier_artifact: <path>
blocker_or_reason: <...>
```

## 4. Separate competitor gates

Run and score these as separate pairwise comparisons:

### Graphify gate

- [ ] Graphify binary/version and digest verified.
- [ ] Graphify command, mode, timeout, corpus, query IDs, and workload match the KYC pair.
- [ ] Graphify raw ledger path is separate from KYC and CodeGraph.
- [ ] Graphify has complete exit/error/timeout/SIGKILL/query-count evidence.
- [ ] Graphify has three distinct clean repetitions for each scored contested metric.
- [ ] Graphify-only limitations are recorded as evidence-backed findings, not converted into KYC wins.
- **Gate status:** `BELUM TERUKUR` until all required evidence exists.

### CodeGraph gate

- [ ] CodeGraph binary/version/bundle and digest verified.
- [ ] CodeGraph command, mode (CLI or daemon), timeout, corpus, query IDs, and workload match the KYC pair.
- [ ] CodeGraph raw ledger path is separate from KYC and Graphify.
- [ ] CodeGraph has complete exit/error/timeout/SIGKILL/query-count evidence.
- [ ] CodeGraph has three distinct clean repetitions for each scored contested metric.
- [ ] CLI evidence is not used to fill daemon cells, or vice versa.
- **Gate status:** `BELUM TERUKUR` until all required evidence exists.

A missing or failed competitor cell does not establish a KYC win. Record the pair as `BELUM TERUKUR` or `INVALID` with the reason.

## 5. Repetition and scoring rules

- Use three distinct clean run IDs (`r1`, `r2`, `r3`) at minimum for each scored latency/RSS/performance metric; retain all raw artifacts.
- Report the median and observed min–max band. Do not select the fastest repetition.
- Reject latency claims when error counts differ or when failures exit early and censor the percentile.
- Deterministic payload/output hashes must match where the contract requires byte identity; explicitly volatile fields must be named.
- Report raw SI values; round only display values.

### 500% arithmetic gate

`500%` is a per-metric aspiration, never an overall score:

- Higher-is-better: `gap_pct = 100 × (kyc − opponent) / opponent`.
- Lower-is-better: `gap_pct = 100 × (opponent − kyc) / opponent`.
- A metric passes only when `gap_pct >= 500`, operands are finite, same-level parity holds, successful-work counts match, all universal gates pass, and every required clean repetition meets the registered target.
- Zero denominator: report `null`/unbounded handling as defined by the scorer; never print infinity or fabricate a percentage.
- Never average Graphify and CodeGraph, unlike metrics, levels, or repetitions into one 500% claim.
- Recompute from raw rows with exact decimal arithmetic and assert the per-level and headline totals reconcile.

## 6. Independent reviewer gate

The implementer/operator and reviewer must be different people/agents. The reviewer must inspect raw artifacts, not rely on the operator report.

- [ ] Reviewer identity and timestamp recorded.
- [ ] Reviewer checked manifest, hashes, exact commands, exit codes, raw outputs, and repetition IDs.
- [ ] Reviewer independently recomputed the scored metrics and arithmetic.
- [ ] Reviewer checked pairwise competitor separation and contamination controls.
- [ ] Reviewer checked no dummy/smoke/placeholder/historical/stale-store evidence was scored.
- [ ] Reviewer checked no open safety, correctness, comparability, or reproducibility blocker.
- [ ] Reviewer decision and findings are stored in a separate artifact.
- [ ] Operator accepted/rejected each finding without editing raw evidence.

**Reviewer decision:** `PASS | PASS WITH NAMED GAPS | BLOCKED | BELUM TERUKUR`

## 7. Pause, kill, and recovery conditions

Pause immediately and persist the run log/checkpoint when `loop-pause-all` is present, the operator requests pause, a budget/resource cap is reached, or a child/process becomes unaccounted for. Do not delete or rewrite evidence.

Kill the current measurement window and start a new `run_id` if any of these occurs:

- HEAD, corpus, harness, query manifest, store/index, binary, host identity, or run identity changes mid-window.
- A required artifact, hash, exact command, exit code, denominator, or workload count is missing.
- Any cell is contaminated, stale, mixed-window, partial, censored, OOM, timed out, SIGKILLed, or non-zero-exit.
- A competitor is unavailable or cannot run comparably.
- Deterministic output diverges without a documented volatile-field exception.
- Arithmetic does not reconcile mechanically.
- Reviewer independence or evidence cannot be established.
- Two consecutive improvement iterations show no improvement, or a change violates a safety/correctness guardrail.
- L5/L6 cannot meet the pre-registered scale contract without dummy or synthetic-as-real data.

Recovery: preserve raw files, mark affected cells `BELUM TERUKUR`/`INVALID`, record the reason, verify the new manifest, and rerun the complete affected pair/window. Never repair a pairwise result by rerunning only KYC.

## 8. Wave 1 status report template

```markdown
# Wave 1 Preflight Status — <run_id>

status: BELUM TERUKUR | PARTIAL | TERBUKTI | BLOCKED
review_date_utc: <...>
operator: <...>
independent_reviewer: <...>

## Identity
- KYC HEAD: <...>
- dirty/clean state: <...>
- harness + sha256: <...>
- corpus manifest + sha256: <...>
- query manifest + sha256: <...>
- host/kernel/cpu/cores/ram/storage: <...>
- interpreter + tool versions: <...>
- mode/timeout/tier/concurrency: <...>
- run log/checkpoint: <path>

## Matrix status
| Level | KYC | Graphify | CodeGraph | Missing/blocker |
|---|---|---|---|---|
| L1 | BELUM TERUKUR | BELUM TERUKUR | BELUM TERUKUR | <...> |
| L2 | BELUM TERUKUR | BELUM TERUKUR | BELUM TERUKUR | <...> |
| L3 | BELUM TERUKUR | BELUM TERUKUR | BELUM TERUKUR | <...> |
| L4 | BELUM TERUKUR | BELUM TERUKUR | BELUM TERUKUR | <...> |
| L5 | BELUM TERUKUR | BELUM TERUKUR | BELUM TERUKUR | <...> |
| L6 | BELUM TERUKUR | BELUM TERUKUR | BELUM TERUKUR | <...> |

## Repetition evidence
- required repetitions: 3 clean runs per scored metric
- observed repetition IDs/bands: <... or BELUM TERUKUR>
- contamination exclusions: <none / paths and reasons>

## 500% arithmetic
- metric registrations and direction: <path or BELUM TERUKUR>
- raw-row scorer: <path or BELUM TERUKUR>
- Graphify pairwise results: <per metric, or BELUM TERUKUR>
- CodeGraph pairwise results: <per metric, or BELUM TERUKUR>
- reconciliation assertion: PASS | FAIL | BELUM TERUKUR

## Review and decision
- reviewer artifact: <path or BELUM TERUKUR>
- reviewer decision: <...>
- open blockers: <...>
- pause/kill events: <... or none verified>
- next safe action: <...>
```

**Permitted conclusion while any required field is absent:** `Wave 1 preflight is BELUM TERUKUR; no performance or 500% claim is admitted.`
