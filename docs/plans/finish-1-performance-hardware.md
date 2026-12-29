# Finish #1 — Performance & Hardware Tiers Plan

> **Status:** planning only. This document does not claim Finish #1 is closed and does not modify product source.

## Goal

Produce one current, reproducible performance/hardware-tier evidence window for KYC at L1–L6, proving real-workload latency, throughput, RSS, batches, workers, projection wait, and tier-quality trade-offs without AI/model/provider/vector/embedding runtime components. L5 and L6 are new stress levels, not extrapolations from L4.

## Non-negotiable constraints

- Repository: `/root/know-your-context`; interpreter is always `.venv/bin/python` or `.venv/bin/<tool>`.
- No source changes in this planning wave; no commit.
- No AI, model, provider, vector, or embedding dependency/runtime path.
- Use available CPU/RAM/disk aggressively; do not introduce throttling, artificial CPU quotas, or resource caging. Overload is measured and handled by typed backpressure/failure, not by hiding capability.
- One frozen HEAD, one serial measurement window, one harness digest, one corpus manifest/digest, and one hardware/tool manifest.
- All products in a comparison use the same corpus, workload, timeout, query count, and window. Cross-ledger before/after numbers are indicative only.
- A missing, partial, contaminated, stale, or failed cell is `BELUM_TERUKUR`, never zero and never estimated from another row.

## Evidence verdict: claims versus proof

| Claim/area | Evidence found | Classification now | Required closure |
|---|---|---|---|
| MIN/STANDARD/HIGH/EXTREME resolver | `src/know_your_context/hardware/tiers.py`; frozen profiles; selection and monotonicity tests | PP (bounded implementation) | PS tier matrix on real stores/queries |
| Tier quality increases | `default_depth` 6/8/10/12, `limit` 100/200/500/1000, candidate caps 5/20/100/all | PP only; no measured quality curve | Record `entries_returned`, `depth_reached`, candidate count and semantic identity per tier |
| Tier spec MIN floor | 2 cores, 2.5 GiB free RAM, 1 GB/100k nodes; inferred from a 2-core host and prior stress | PS partial, not a general guarantee | Constraint/degradation runs and typed failure proof |
| Workers/commit batches | Existing profiles and integration tests exercise live parameters; older evidence says 2 workers/32 batch on one host | PP + historical micro-evidence | Matrix records selected workers/batch and A/B output/wall/RSS |
| Resolve batches | Real historical L3: 4,096 ≈97 s; 16,384 ≈102 s; 65,536 ≈145 s on 2 cores | PS historical, host-specific | Re-measure; do not assume larger is better |
| SQLite mmap/cache | Historical probe: full recipe +59 MB RSS versus capped +3 MB for one count; write-path cap is now default | PS historical | Read back pragmas and repeat ingest/read RSS separately |
| Projection wait | Historical flock/liveness change removed 49/50 stale-projection failures | PP/PS historical | Fresh concurrent ingest→read run; record wait distribution and typed errors |
| L1 latency | Published tables disagree with current append-only ledger; prior p50 bands vary materially | BELUM TERUKUR as current verdict | Select semantic canonical rows and repeat ≥3 times |
| L2 latency/throughput | Published KYC values exist, but source documents mix windows/HEADs | Historical only | Re-run all three products in one window |
| L3/L4 latency and RSS | Final-head-to-head reports KYC L3/L4 wins in many cells, but prior stable L4 RSS was 2556/2584/2630 MB versus a 2268 MB outlier; docs use `tail -1` | PS historical but canonical selection invalid | New immutable run; median + band; no `tail -1` selection |
| L1–L6 throughput | Existing harness reports ingest wall and query wall, but not a dedicated tier throughput contract | Partial PS | Add ops/s, files/s, LOC/s, successful queries/s, CPU seconds and query counts to ledger |
| Reproducibility | Published commands use scratch paths and sometimes `python3`; scratch harness files are absent in this checkout | Method gap | Restore/pin harness and corpus artifacts, hash them, record exit code/stdout/stderr |
| Finish #1 performance ≥200% | Old verdict has historical ratios, not current HEAD proof | Not current | Run `bench/verdict/run.py run` at frozen HEAD; retain raw values and per-opponent calculations |

**Current repository fact:** `git rev-parse HEAD` returned `4064f32e9e79abe3ca0e9195f4373511894faf60`. The cited research documents refer to older HEADs (`bfc9cc1`, `04bccd6`, `6cd3168`, `496ae9f`). Therefore none of those numbers is a current-HEAD Finish #1 result.

## Measurement matrix

### Workloads

| Level | Corpus | Concurrent agents | Queries | Required modes |
|---|---|---:|---:|---|
| L1 | deterministic 100-file corpus, seed 7 | 1 | 10 | 6 W1 + 4 W2; 3 solo W1 probes |
| L2 | deterministic 1,000-file corpus, seed 7 | 10 | 60 | 4 W1 + 2 W2; 3 solo W1 probes |
| L3 | deterministic 5,000-file corpus, seed 7 | 50 | 100 | 1 W1 + 1 W2; 3 solo W1 probes |
| L4 | pinned real union, 5,137 files / ~2.12M LOC | 50 | 100 | 1 W1 + 1 W2; 3 solo W1 probes |
| L5 | pinned real union, 10,274 files / ~4.24M LOC (two disjoint manifests, same generator/version) | 100 | 200 | 1 W1 + 1 W2; 3 solo W1 probes |
| L6 | pinned real union, 20,548 files / ~8.48M LOC (four disjoint manifests, same generator/version) | 200 | 400 | 1 W1 + 1 W2; 3 solo W1 probes |

L5/L6 are real workload contracts: materialized, hashed files and stores, not synthetic row multiplication or extrapolated timings. If the approved corpus cannot satisfy a level, the level is `BELUM_TERUKUR`; never silently substitute a smaller corpus. W1 is exact callers/traversal; W2 is text/knowledge query. Hit rate means found/not-found only, not relevance accuracy. The L1–L3 hub topology must be called out; it is not a neutral quality benchmark.

### Level contracts and hardware profiles

Each level freezes corpus manifest, file/LOC counts, concurrent agents, query count, W1/W2 mix, timeout, and expected answer hashes before measurement. The host profile must record physical/logical CPUs, RAM, available disk, swap policy, and whether the level is admissible. L1–L4 use the existing proven profile; L5 requires ≥4 physical cores, ≥8 GiB RAM, and ≥2× corpus artifact bytes free; L6 requires ≥8 physical cores, ≥16 GiB RAM, and ≥2× corpus artifact bytes free. These are admission gates, not promises that a level will fit. If RAM, disk, or timeout is exhausted, preserve the raw evidence and mark the cell `BELUM_TERUKUR` with `resource_oom`, `disk_exhausted`, or `timeout`; do not call it a pass or zero.

For every L1–L6 level, run all KYC tiers and the same-window KYC/Graphify/CodeGraph comparison under identical workload contracts. Same-level parity means identical manifest digest, query list/order, concurrency, timeout, repetition count, clean-window rules, and scoring version; a competitor missing a level is missing evidence, not a KYC win. A level passes only when expected files/queries and all declared W1/W2 counts complete with no untyped crash, silent truncation, OOM/SIGKILL, or unexplained timeout.

### Tier matrix

For each level, run KYC with `KNOW_YOUR_CONTEXT_TIER=0,1,2,3`, plus automatic probe selection. Each tier cell must record the actual resolved profile: workers, commit batch, resolve batch, mmap bytes, cache KiB, depth, limit, ambiguous candidates, projection wait, and query parallelism. Competitors are not assigned KYC tier values; they are measured in the same product comparison window.

Required observations per cell:

- ingest: wall seconds, files/s, LOC/s, CPU seconds, peak process-tree RSS, nodes, edges, unresolved references, artifact bytes, exit code;
- query: total/success/error/timeout/SIGKILL, p50/p95/p99, successful queries/s, W1/W2 hits, solo W1 p50, peak aggregate RSS, CPU seconds/utilization;
- quality: entries returned, maximum reached depth, candidate count, truncation/depth-cap flags, canonical response hash;
- system: MemAvailable before/after, swap in/out, disk free before/after, load average, governor state, process count, kernel/Python/Node/product versions.

Higher tier passes quality only if it produces a named, reproducible quality increase on the same store/query (for example, more returned entries or greater depth reached) and does not silently alter non-cap semantics. A tier that only costs more without a measured benefit fails.

## Exact command set

Run from `/root/know-your-context`; never use system Python.

### Freeze and static preflight

```bash
cd /root/know-your-context
HEAD=$(.venv/bin/git rev-parse HEAD 2>/dev/null || git rev-parse HEAD)
.venv/bin/python -V
.venv/bin/python -m pip freeze --all
.venv/bin/pytest tests/test_hardware_tiers.py tests/test_cli_tier_defaults.py tests/test_hardware_stress.py tests/test_hardware_integration_stress.py -q
.venv/bin/python bench/verdict/run.py check
.venv/bin/python bench/run.py check
```

Record the actual `HEAD`; do not proceed as a current result if the tree is dirty or a test fails. `git status --short` must be empty for a clean reproducibility run.

### Harness and competitor preflight

The documented stress harness is external to this checkout and currently absent at `/root/.hermes/cache/scratch/stress3/harness_final.py`; restore it from the approved artifact before measuring and record its SHA-256. Do not recreate or silently substitute it.

```bash
SHA256SUMS=/root/.hermes/cache/scratch/stress3/SHA256SUMS
sha256sum -c "$SHA256SUMS"
test -x /root/.hermes/cache/scratch/install/graphify/bin/graphify
test -x /root/.hermes/cache/scratch/install/codegraph/bin/codegraph
/root/.hermes/cache/scratch/install/graphify/bin/graphify --version
/root/.hermes/cache/scratch/install/codegraph/bin/codegraph --version
```

If a binary is missing, stop the window and restore it. A missing competitor is `BELUM TERUKUR`, not a competitor failure.

### KYC tier cells

```bash
RUN=/root/.hermes/cache/scratch/finish1-hardware/<run-id>
mkdir -p "$RUN"; umask 077
for tier in 0 1 2 3; do
  for level in L1 L2 L3 L4 L5 L6; do
    env KNOW_YOUR_CONTEXT_TIER="$tier" \
      .venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py "$level" kyc \
      >"$RUN/kyc-${level}-tier${tier}.stdout" \
      2>"$RUN/kyc-${level}-tier${tier}.stderr"
    printf '%s\n' "$?" >"$RUN/kyc-${level}-tier${tier}.exit"
  done
done
```

The harness must accept the documented `LEVEL PRODUCT` interface. If it does not, stop and document the incompatibility rather than changing the command ad hoc. Run the automatic-probe variant separately with the exact same corpus/store recipe.

### Same-window three-product matrix

```bash
for level in L1 L2 L3 L4 L5 L6; do
  for product in kyc graphify codegraph; do
    .venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py "$level" "$product" \
      >"$RUN/${product}-${level}.stdout" 2>"$RUN/${product}-${level}.stderr"
    printf '%s\n' "$?" >"$RUN/${product}-${level}.exit"
  done
done
```

Run serially: no pytest, benchmark, indexing, child agent, or second harness may run. Repeat each contested latency/RSS cell three times in the same clean window, in a predeclared order, with fresh stores where ingest is part of the cell.

### Finish #1 instrument

```bash
.venv/bin/python bench/verdict/run.py run \
  >"$RUN/finish1-verdict.stdout" 2>"$RUN/finish1-verdict.stderr"
printf '%s\n' "$?" >"$RUN/finish1-verdict.exit"
```

The generated ledger must be copied into the run directory or referenced by immutable path and hash. Its current helper emits `python bench/...` command text; the plan acceptance requires those reproduction strings to be normalized to `.venv/bin/python` before treating them as publishable evidence.

## Measurement window and contamination controls

1. Freeze HEAD, dependency lock, product versions, harness/corpus digests, host manifest, and run ID before the first cell.
2. Reboot is not required, but record uptime and clear unrelated work. Stop pytest, editors doing indexing, background agents, package managers, and competing benchmark processes. Verify with `ps -eo pid,ppid,stat,pcpu,pmem,cmd --sort=-pcpu`.
3. Measure serially. No two products or tiers concurrently on the 2-core host.
4. Use fresh pristine corpus copies per product and level; products write artifacts into their corpus. Never let one product's artifacts enter another product's input.
5. Re-ingest stores from the frozen HEAD. A query against a pre-fix or unknown-HEAD store is `stale-store` and excluded.
6. Capture stdout, stderr, exit code, wall clock, `/proc`/psutil samples, and the exact argv for every cell. A p50 with errors is invalid for latency comparison.
7. RSS sampling must be process-tree/aggregate for storms and peak, not a final point sample. Sample at ≤100 ms; record sampler interval and whether children were included.
8. Keep the run append-only but select rows by semantic key `(run_id, head, harness_sha256, corpus_sha256, product, level, tier, repetition, exit_code, expected_query_count)`, never by append position or `tail -1`.
9. Any concurrent process, missing artifact, timeout in the harness, failed binary, stale store, or unexplained query-count mismatch contaminates that cell. Mark it `BELUM TERUKUR` and rerun the complete cell.
10. Report memory bands from ≥3 repetitions; a single favorable RSS sample cannot override the band.

## Raw ledger schema

Use JSON Lines, one immutable record per product × level × tier × repetition. Values are raw SI units plus derived fields; no hand-edited headline rows.

```json
{
  "schema": "finish1.hardware.v1",
  "run_id": "2026...Z-<random>",
  "status": "PASS|FAIL|BELUM_TERUKUR",
  "head": "<git sha>",
  "dirty": false,
  "product": "kyc|graphify|codegraph",
  "product_version": "...",
  "level": "L1|L2|L3|L4|L5|L6",
  "tier": 0,
  "repetition": 1,
  "harness_sha256": "...",
  "corpus_sha256": "...",
  "store_sha256": "...|fresh-ingest",
  "argv": ["..."],
  "command": "...exact .venv command...",
  "started_at": "UTC",
  "duration_s": 0.0,
  "exit_code": 0,
  "expected": {"files": 0, "queries": 0, "w1": 0, "w2": 0},
  "observed": {"files": 0, "queries": 0, "success": 0, "errors": 0, "timeouts": 0, "sigkills": 0, "w1_hits": 0, "w2_hits": 0},
  "ingest": {"wall_s": null, "files_per_s": null, "loc_per_s": null, "cpu_s": null, "peak_rss_bytes": null, "nodes": null, "edges": null, "artifact_bytes": null},
  "query": {"p50_ms": null, "p95_ms": null, "p99_ms": null, "successful_qps": null, "solo_w1_p50_ms": null, "peak_aggregate_rss_bytes": null, "cpu_s": null, "cpu_util": null},
  "quality": {"entries_returned": null, "depth_reached": null, "candidate_count": null, "truncated": null, "depth_capped": null, "response_sha256": null},
  "profile": {"workers": null, "commit_batch": null, "resolve_batch": null, "mmap_bytes": null, "cache_kib": null, "depth": null, "limit": null, "ambiguous_candidates": null, "projection_wait_s": null, "query_parallel": null},
  "host": {"cpu_count": null, "mem_available_before": null, "mem_available_after": null, "ram_bytes": null, "swap_in_bytes": null, "swap_out_bytes": null, "disk_free_bytes": null, "load1": null, "kernel": null, "python": null},
  "contamination": {"clean_window": true, "other_benchmark": false, "stale_store": false, "missing_binary": false, "notes": ""}
}
```

A scorer must recompute medians, observed bands, throughput, and verdicts from raw rows, assert expected-count arithmetic, and print the selected semantic row IDs. Never calculate a ratio against zero as a number: use `null` plus `unbounded=true`.

## Pass/fail thresholds

Thresholds are gates for evidence quality and safety, not invented claims of superiority.

### Universal gates (every admissible cell)

- exit code 0;
- observed files and queries equal expected counts;
- zero untyped crashes, unexplained process loss, or silent truncation;
- errors/timeouts/SIGKILL are reported with exact counts; latency is not scored if errors differ between compared products;
- repeated deterministic ingest/query output hashes match, excluding explicitly volatile audit IDs;
- profile fields match the resolved tier, and all four tier profiles remain monotonic for quality knobs;
- no AI/model/provider/vector/embedding import or runtime artifact.

### Product and tier gates

- MIN must complete the documented L1–L6 workload on an admitted host, or return a typed resource/backpressure error before silent corruption; a crash or wrong answer fails.
- For a healthy comparison cell: `errors == 0`, `timeouts == 0`, `sigkills == 0`, expected W1/W2 query counts complete, and answer hashes are deterministic.
- Scale-up is accepted only when throughput at 10 agents is at least 1.10× the 1-agent throughput on the same store; 100-agent overload must retain at least 0.30× the 10-agent throughput and must not silently drop operations. These are existing stress-test contracts, not superiority claims.
- p99 must remain below the existing 5,000 ms bounded-stress gate where that gate applies; every L1–L6 head-to-head uses its declared 120 s/query timeout and reports timeout rate separately.
- A higher tier passes its quality claim only if `entries_returned` or `depth_reached` strictly increases on a named query/corpus, output remains semantically valid, and the added wall/RSS cost is recorded. No quality increase means `FAIL_NO_BENEFIT`, even if faster.
- Projection wait passes when no false `STALE_PROJECTION` occurs for a valid watermark and all waits terminate within the configured hard cap (120 s for a wedged peer); typed retryable errors are counted, never hidden.
- RSS has no universal fixed ceiling beyond available host memory: pass means the measured band is reproducible, no unexplained swap/OOM/SIGKILL occurs, and the profile's measured cache/mmap benefit is evidenced. Do not claim "memory efficient" from one run.

### Finish #1 performance target and mechanically computed 500% gap

Run `bench/verdict/run.py run` and report each opponent and each level separately. The existing ≥200% target remains a distinct Finish #1 gate. The new 500% gap target is computed per metric, never inferred from a composite or an average:

- For a higher-is-better metric (throughput, successful queries/s, files/s, LOC/s): `gap_pct = 100 * (kyc_value - opponent_value) / opponent_value`.
- For a lower-is-better metric (wall time, p50/p95/p99 latency, RSS, CPU seconds): `gap_pct = 100 * (opponent_value - kyc_value) / opponent_value`.
- A target passes only if `gap_pct >= 500` for the named opponent × level × metric, with both values finite, same-level parity, equal successful-work counts, and all universal gates passing. Opponent value zero yields `unbounded=true` only for a separately reported rate metric; it cannot be used to claim a 500% target.
- Recompute from raw rows using exact decimal arithmetic (retain raw SI values; round only display output). Require ≥3 clean repetitions per contested metric, report median and min/max band, and require every repetition to meet the target; a single favorable run, mean across levels, or cherry-picked tier cannot claim 500%.
- Missing/partial/contaminated cells, OOM, timeout, SIGKILL, unequal errors, or divergent deterministic output are `BELUM_TERUKUR`, not failures converted to zeros. A 500% claim is forbidden if any required cell is missing.

The generated verdict must print formula direction, operands, repetition IDs, parity checks, and pass/fail reason for every metric. Keep competitor numbers in a separate comparison section; never use competitor measurements to define KYC tier quality, resource admission, or hardware claims.

## Reproducibility and reporting outputs

The run directory must contain:

- `MANIFEST.json` with HEAD, dirty state, all hashes, versions, hardware, kernel, env allowlist, and timestamps;
- one stdout, stderr, exit-code, and sampler record per cell;
- `raw.jsonl` and a generated `verdict.md`;
- corpus file list with per-file SHA-256 and generator seed/version;
- a machine-generated table for L1–L6 and tier matrix, with medians and bands;
- a contamination report listing every excluded cell and reason;
- two-run determinism comparison for each KYC tier's canonical output.

The final document must distinguish `PP` (tests/source proof), `PS` (same-window stress), and `BELUM TERUKUR`. It must state that hit-rate is not relevance and that CLI process-per-query numbers do not prove daemon/server performance.

## Execution order

1. Restore and hash the approved harness/corpus/competitor binaries; freeze manifest.
2. Run in-repo tier and hardware tests; stop on failure.
3. Run KYC tier matrix serially, including ≥3 repetitions for latency/RSS cells.
4. Run the same-window three-product L1–L6 matrix serially.
5. Generate the raw-ledger scorer and arithmetic reconciliation; reject duplicate/stale rows.
6. Run the current Finish #1 instrument and attach its ledger.
7. Review every KALAH and every `FAIL_NO_BENEFIT`; do not tune thresholds to erase it.
8. Only after the measurement artifact is complete may implementation planning for a gap begin. This document itself does not authorize source changes.

## Kill criteria

Stop the run and preserve artifacts when any condition holds:

- harness, corpus, store, or binary hash changes mid-window;
- any competitor is missing or cannot run with the declared command;
- another benchmark/process contaminates a cell and the cell cannot be isolated;
- expected query/file counts differ, a timeout is mistaken for a fast result, or a stale store is detected;
- two repetitions disagree beyond the declared band without a diagnosed host cause;
- RSS reaches swap/OOM, the OS kills processes, disk free falls below the manifest safety reserve, or the host becomes unresponsive;
- a tier adds wall/RSS cost but produces no measured quality benefit;
- any output changes outside disclosed depth/limit/candidate caps, or determinism hashes diverge;
- any AI/model/provider/vector/embedding artifact appears;
- a proposed fix requires weakening frozen contracts, hiding errors, caging hardware, or changing the scoring formula.

A kill is not a failure verdict for the product; it is `BELUM TERUKUR` for the affected cell with the raw evidence retained.

## Acceptance checklist

- [ ] Current HEAD and clean tree recorded.
- [ ] Harness/corpus/products are present, versioned, hashed, and reproducible.
- [ ] L1–L6 × KYC/Graphify/CodeGraph same-window rows complete or explicitly `BELUM_TERUKUR` with parity metadata.
- [ ] KYC tiers 0–3 record actual profile, quality, latency, throughput, RSS, errors, and projection waits at L1–L6.
- [ ] L5/L6 real manifests, stores, hardware admission, and resource failure reasons are recorded; no extrapolation is used.
- [ ] Every latency/RSS contested cell has ≥3 serial repetitions and a median/band.
- [ ] 500% gap output is mechanically recomputed per metric/direction with all repetitions clean; no missing cell is claimed.
- [ ] Competitor measurements are isolated from KYC tier/hardware claims.
- [ ] Raw JSONL, commands, exit codes, sampler data, and contamination report exist.
- [ ] Generated arithmetic reconciles per-level and total counts.
- [ ] Finish #1 verdict is current-HEAD and per-opponent; historical claims are labelled historical.
- [ ] No claim of relevance accuracy, server-mode performance, or universal hardware behavior is made without its own PS evidence.
