# Finish #1/#2 acceptance checklist and test inventory

**Purpose.** This is the finish gate for the #1/#2 work. It is an acceptance
inventory, not a claim that every row is green. A row is **PASS** only when the
listed command exits 0 and its stated evidence is present. A row without a
fresh run is **UNVERIFIED**, never PASS. Do not run the full suite while using
this checklist; run the narrow commands first and schedule the full suite as a
separate final gate.

**Repository/interpreter:** `/root/know-your-context`, `.venv/bin/python`,
`.venv/bin/pytest`. **No source changes are required by this checklist.**
Existing proof tests are preferred; no new tests were added because the open
items are cross-product/performance/documentation checks rather than cheap,
isolated unit behavior.

## 1. Stop/go rules

- [ ] No frozen v1/v2 contract pin changed. Additive disclosure is allowed;
  redefining `truncated` is not. Check:
  ```bash
  .venv/bin/pytest tests/test_contract_v3_shape.py tests/test_write_contract_v5_shape.py tests/test_extraction_contract_v4_shape.py -q
  ```
- [ ] No model/provider/embedding/vector dependency entered runtime. Check:
  ```bash
  .venv/bin/pytest tests/test_dependency_policy.py tests/test_no_ai_runtime.py tests/test_runtime_guard_parser_extension.py -q
  ```
- [ ] Every performance number has the exact command, exit code, HEAD, corpus,
  and raw ledger row. Missing provenance = FAIL.
- [ ] A benchmark cell with errors, SIGKILLs, stale data, concurrent activity,
  or an absent competitor binary is **BELUM TERUKUR**, not a win/loss.
- [ ] Never compare values from different stress ledgers as an after/before
  claim. Compare all three products inside one serial ledger run.

## 2. Algorithm and correctness invariants

Run these as the cheap correctness gate. A failure blocks acceptance; do not
repair it by weakening an assertion or refreshing a golden without a two-run
proof.

| Invariant | Evidence / pass command |
|---|---|
| Graph containment and identity are canonical; invalid containment is rejected | `.venv/bin/pytest tests/test_graph_model.py tests/test_graph_model_containment_index.py -q` |
| AST extraction is deterministic and Python/Rust parity is preserved | `.venv/bin/pytest tests/test_adapter_validation_parity.py tests/test_kernel_rust.py -q` (if the optional Rust test file is absent, record that fact and run the available parity file) |
| Resolver ambiguity never silently guesses; failure reasons are stable | `.venv/bin/pytest tests/test_code_intel.py tests/test_codeintel_sql_graph.py tests/test_query_code_index_fallback.py -q` |
| SQL and in-memory code-intel answers are byte-identical where the contract says so | `.venv/bin/pytest tests/test_code_intel.py tests/test_codeintel_sql_graph.py tests/test_query_code_index_fallback.py -q` |
| Synthesis pass order, caps, provenance, and idempotence hold | `.venv/bin/pytest tests/test_synthesis.py tests/test_synthesis_properties.py tests/test_synthesis_query_batching.py tests/test_synthesis_hardware.py -q` |
| Analytics kernels match pinned references and remain deterministic | `.venv/bin/pytest tests/test_analytics_algorithms.py tests/test_property_scoring_invariants.py -q` |
| Hash chain, idempotency, OCC, audit exactly-once, and power-loss recovery hold | `.venv/bin/pytest tests/test_audit_final_flow.py tests/test_power_loss_recovery.py tests/test_property_mcp_server.py -q` |
| Serve invariants: fairness/accounting, ack-after-commit, admission, leases, and writer supervision | `.venv/bin/pytest tests/test_serve_invariants.py tests/test_serve_arbiter.py tests/test_serve_admission_eviction.py tests/test_serve_leases.py tests/test_serve_writer_supervision.py -q` |
| Route/framing/capability/deadline semantics are fail-closed | `.venv/bin/pytest tests/test_serve_protocol.py tests/test_serve_middleware.py tests/test_serve_config.py tests/test_flow_integration.py -q` |

**Algorithm acceptance:** all applicable rows PASS; any missing optional engine
proof is documented as a bounded gap, not silently counted as parity.

## 3. Retry route evidence

The retry route must demonstrate bounded backoff, retry classification,
propagated deadlines, cancellation, typed exhaustion, and deterministic replay.
These are injected-clock tests and are cheap/isolated.

- [ ] PASS:
  ```bash
  .venv/bin/pytest tests/test_flow_retry.py -q
  ```
- [ ] PASS: the route integration uses the same policy and does not retry
  cancellation/permanent errors:
  ```bash
  .venv/bin/pytest tests/test_flow_integration.py tests/test_serve_protocol.py -q
  ```
- [ ] PASS: watchdog restart budget is preserved when a crashed worker is still
  unwinding:
  ```bash
  .venv/bin/pytest tests/test_serve_watchdog.py -q
  ```
- [ ] Evidence required in the report: one successful first-attempt route, one
  transient failure recovered after backoff, one typed `RETRY_EXHAUSTED`, one
  cancellation during backoff, and the exact attempt count/delay sequence.

## 4. Performance gates (narrow first)

These are gates, not targets to be inferred from old prose. Record machine
(CPU/RAM/swap/disk), HEAD, repetitions, median and band. Timing gates run
serially and with no pytest or other harness active.

### 4.1 Cheap repository gates

```bash
.venv/bin/pytest tests/test_measurement_contracts.py tests/test_power_of_ten.py -q
.venv/bin/python tools/power_of_ten.py
.venv/bin/python bench/run.py check
.venv/bin/python bench/codebase/run.py check
```

Pass criteria: measurement-contract assertions pass; Power-of-Ten reports no
unjustified or stale entries; benchmark checks exit 0. A strict codebase count
drift requires two byte-identical runs and a written old→new explanation before
any baseline update.

### 4.2 Focused algorithm/performance evidence

```bash
.venv/bin/pytest tests/test_serve_adaptive_batch.py tests/test_chain_checkpoint.py -q
.venv/bin/pytest tests/test_serve_gates.py -q
.venv/bin/pytest tests/test_hardware_integration_stress.py tests/test_hardware_stress.py -q
```

Pass criteria: adaptive-batch and checkpoint tests are green; serve gates retain
zero acknowledged-write loss, typed overload responses, fairness, and the
recorded group-commit improvement; hardware stress tests pass without violating
scale-up/backpressure invariants. Do not call these tests a three-product
performance result.

### 4.3 Expensive evidence (run only when explicitly accepting the matrix)

The canonical harness is serial and append-only:

```bash
# Verify all binaries before measuring; any failure makes that cell UNVERIFIED.
/root/.hermes/cache/scratch/install/graphify/bin/graphify --version
/root/.hermes/cache/scratch/install/codegraph/bin/codegraph --version
.venv/bin/python --version

# One cell, then inspect the raw row and exit code.
.venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py L1 kyc

# Full L1–L4 × 3-product matrix (serial; can take hours).
.venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py

# Rebuild the verdict from the ledger; never hand-edit a score.
.venv/bin/python /root/.hermes/cache/scratch/stress3/compare_final.py
```

If the harness actually requires `python3` rather than the venv interpreter,
record that exception and the interpreter path used; do not mix environments
within a matrix. The matrix is admissible only if each product has the same
pristine corpus, workload, timeout, and measurement window.

## 5. Hardware tiers and downgrade/upgrade acceptance

The global profile is the only source of worker, batching, cache, depth, limit,
ambiguity, projection-wait, and parallel-query defaults. Higher tiers must
increase quality/range monotonically; they must not merely spend more hardware
for the same result. Probe failure must fail open to MIN.

- [ ] Tier shape, monotonic quality knobs, malformed override, and MIN fallback:
  ```bash
  .venv/bin/pytest tests/test_hardware_tiers.py tests/test_cli_tier_defaults.py -q
  ```
- [ ] Hardware plan derivations, probe, tuning, and switch precedence:
  ```bash
  .venv/bin/pytest tests/test_hardware_probe.py tests/test_hardware_plan_derivations.py tests/test_hardware_tuning.py tests/test_hardware_switches.py -q
  ```
- [ ] Every consumer reads the same plan (ingest, retrieval, serve, analytics,
  synthesis/I/O):
  ```bash
  .venv/bin/pytest tests/test_ingest_hardware.py tests/test_retrieval_hardware.py tests/test_serve_hardware.py tests/test_analytics_hardware.py tests/test_synthesis_hardware.py tests/test_io_hardware.py -q
  ```
- [ ] Tier result disclosure is additive: code-intel exposes `depth_capped` and
  preserves the historical meaning of `truncated`; knowledge/W2 disclosure is
  still an explicit open acceptance item until its contract and proof test land.
- [ ] Hardware evidence is reported by tier and host. The MIN floor is 2 cores,
  2.5 GiB free RAM, and 1 GB disk per 100k nodes; do not extrapolate HIGH or
  EXTREME batch sizes from this 2-core host.

For a measured tier cell, use the same harness and only change the documented
profile override, for example:

```bash
KNOW_YOUR_CONTEXT_TIER=0 .venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py L1 kyc
KNOW_YOUR_CONTEXT_TIER=2 .venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py L1 kyc
```

Record quality (depth/limit/candidate range), wall, RSS, errors, and hit rate;
a tier without a measured benefit is NOT ACCEPTED.

## 6. Professional dimensions

Score each dimension from evidence, not LOC volume. The five required axes are
**flow, core algorithm, architecture, creativity, and attention to detail**.
For each subsystem, attach one proof test/command, one performance or
correctness observation, and one named residual risk. Do not claim the old
instrument's 200% volume ratio as product quality.

| Dimension | Acceptance evidence | Fail condition |
|---|---|---|
| Flow | End-to-end ingest/query/write/retry/serve route is typed, bounded, and replayable; focused flow/retry/serve commands pass | silent truncation, unbounded retry, lost ack, or route behavior only proven by unit mocks |
| Core algorithm | graph/AST/resolver/synthesis/analytics invariants and parity commands pass; complexity hotspots are named | nondeterminism, ambiguity guessing, parity drift, or a benchmark win with rising errors |
| Architecture | one HardwarePlan, explicit contract versions, isolated lanes, no forbidden runtime dependency | per-module hardware guesses, import-cycle workaround, frozen-contract mutation, or stale read not disclosed |
| Creativity | adaptive batch/checkpoint/audit/recovery capabilities have a focused proof and a measurable benefit | novelty is only a renamed reference feature or has no proof/benefit |
| Attention to detail | typed errors, boundary tests, exact commands, raw ledger rows, nosec/license/dependency gates | unexplained baseline refresh, missing exit code, off-by-one boundary, or copied diff artifact |

Reference score evidence: `docs/research/task1-push200-verdict.md`,
`docs/research/cluster-a-verdict.md`, and `docs/research/cluster-b-verdict.md`.
Known honest limitation: professional-vs-CodeGraph volume/instrument score is
below 200%; do not inflate documentation/tests to close that gap.

## 7. Three-product L1–L4 acceptance matrix

Products: KYC (`kyc`), Graphify 0.9.111, CodeGraph 1.6.2. Levels are: L1
100 files/1 agent, L2 1,000/10 agents, L3 5,000/50 agents, L4 5,137 real-code
files/50 agents. Each cell requires ingest wall/RSS/artifact, query p50 and
solo probe, W1/W2 hit, error rate, SIGKILL, and storm RSS.

| Level | KYC | Graphify | CodeGraph | Acceptance requirement |
|---|---|---|---|---|
| L1 LOW | [ ] raw row + command | [ ] raw row + command | [ ] raw row + command | canonical ledger regenerated; old provisional table is not evidence |
| L2 MEDIUM | [ ] raw row + command | [ ] raw row + command | [ ] raw row + command | identical corpus/workload; 0 unexplained errors |
| L3 HIGH | [ ] raw row + command | [ ] raw row + command | [ ] raw row + command | retain W1/W2/error/SIGKILL alongside latency; no censoring |
| L4 SUPER | [ ] raw row + command | [ ] raw row + command | [ ] raw row + command | real corpus provenance, serial run, repeated RSS band; no cross-ledger comparison |

Verdict rules: lower is better for wall/latency/RSS/artifact/errors/SIGKILL;
higher is better for hit rate. `MENANG` means strictly better than both,
`SETARA` means tied or within the declared noise band, and `KALAH` means below
the stated comparison. `BELUM TERUKUR` is not a score.

Current evidence has two reconciliation obligations before this matrix can be
called final: (1) regenerate L1 from the current ledger (`tail -1` drift was
recorded), and (2) treat L4 `storm_rss_mb` as a repeated-band gate, not a
single-sample win. W2 hit rate is answerability only, not relevance accuracy;
there is no ground-truth quality claim here.

## 8. Final narrow-to-wide sequence

1. Run sections 2, 3, 4.1, 4.2, and 5; save command output and exit codes.
2. Resolve every FAIL before measuring the expensive matrix.
3. Run the serial three-product matrix only after binaries, corpus copies, and
   host isolation are verified.
4. Reconcile L1 and repeat L4 RSS if either is unstable; update the ledger and
   regenerate the verdict mechanically.
5. Only then run the repository's full CI-equivalent gates. Those are purposely
   not run by this checklist: `.venv/bin/pytest tests/ -q` is the full suite and
   can take about ten minutes.

**Finish decision:** #1/#2 is accepted only when no required row is FAIL,
all remaining UNVERIFIED rows are explicitly waived with a bounded reason, the
L1–L4 matrix has raw evidence for all three products, and every headline number
has a reproducing command.
