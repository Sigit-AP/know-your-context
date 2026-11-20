# Finish #1 professional verdict closure

**Audit target:** repository HEAD `bfc9cc1`  
**Scope:** red-team closure of the five professional dimensions and algorithm/performance claims. Documentation/research only; no source change is implied.  
**Decision rule:** a capability, learning score, estimate, or plan is not a measured product result. Every headline claim must carry its evidence class, HEAD/window, corpus, command, and raw result.

## 1. Evidence classes

| Class | Meaning | Admissible for |
|---|---|---|
| **Measured fact (MF)** | A command or harness actually ran and returned an observable result. It must identify the repository HEAD, host, corpus, repetitions, exit code, and raw row where relevant. | Correctness, bounded behavior, and same-window performance claims. |
| **Bounded rubric learning (BRL)** | A rubric, reference-repository reading, or source inspection demonstrates that a pattern was understood or is present. It does not prove that KYC behaves well under production load. | Professional practice, design intent, and learning coverage only. |
| **Estimate (EST)** | A projection from measured points or a stated model. It must show the inputs, model, scale range, and uncertainty. | Planning and capacity sizing, never a shipped-performance headline. |
| **Unsupported claim (UC)** | A number or conclusion without current, reproducible evidence; a claim copied from an old HEAD; a single unstable sample; or a source/plan capability presented as a result. | Nothing. It must be removed, demoted, or measured. |

**Red-team rules**

1. A unit/proof test is **product proof**, not a three-product stress result. A same-harness run against KYC, Graphify, and CodeGraph is required for comparative latency, RSS, error, hit, or overload claims.
2. A source inspection or reference study is **BRL**, not product validation. The documented `50/50` reference study is bounded selected-question coverage, not full-repository comprehension.
3. A result from an old HEAD, stale store, mixed ledger, contaminated host window, failed query, or unverified competitor binary is not a result. Mark it **BELUM TERUKUR**.
4. Never use a lower error count to claim faster performance: failed queries censor latency. Compare latency only when error counts and workloads match.
5. Repeated latency/RSS cells require at least three serial repetitions. Report median and observed band. A result inside the band is **SETARA**, not **MENANG**.
6. `hit/query` means answerability only. Without labels and ground truth it is not relevance, precision, recall, or accuracy.
7. `200%` instrument ratios for algorithm/performance are historical rubric outputs, not proof that the product is twice as good. The professional instrument was **78.35% vs CodeGraph** and **118.36% vs Graphify** in the cited historical run; the weaker split must remain visible.

## 2. Current verdict at `bfc9cc1`

| Area | Verdict | Evidence status | Red-team reading |
|---|---|---|---|
| Five professional dimensions | **Not closed as a current comparative score** | BRL + historical MF/PP; current rerun absent | The dimensions have useful acceptance definitions, but no current five-axis score can be promoted from the old instrument. |
| Core algorithm | **Partly proven; hotspot and parity gaps remain** | MF on selected tests/benchmarks; historical cluster measurements | Determinism, typed failure, and several kernels are proven in bounded scopes. Known scans, N+1 work, and real-corpus kernel gaps prevent an unconditional superiority claim. |
| Flow engineering / overload | **Bounded behavior proven; broad performance claim conditional** | MF in focused flow tests and selected stress rows | Fairness, typed backpressure, ack-after-commit, and crash-path behavior have proof. Sustained scale and every mode/competitor require fresh same-window evidence. |
| Architecture | **Design largely evidenced; operational completeness not established** | BRL + PP | One hardware profile, versioned contracts, isolated lanes, and no-AI boundary are documented/tested. A design intention is not proof that every consumer and mode uses it correctly. |
| Creativity | **Several differentiated mechanisms proven; benefit is uneven** | MF for selected mechanisms; BRL for novelty comparison | Adaptive batching, checkpoint verification, deterministic fan-out, and auditable memory are credible only where their proof test and measured delta are attached. Novelty without benefit is not acceptance. |
| Attention to detail | **Strong controls, open reproducibility debt** | PP/BRL | Typed errors, deterministic ordering, pins, nosec rationale, and boundary tests are positive. Stale commands, `tail -1` row selection, missing raw artifacts, and stale status tables fail closure. |
| Overload performance | **Do not generalize from one favorable L4 sample** | Mixed MF; repeated RSS conflict | KYC has a favorable final-document sample, but earlier repeated L4 RSS was 2556.4/2583.6/2630.3 MB versus Graphify 2413 MB. The band must be re-established before a win. |
| 5–10 GB claims | **5 GB bounded/mechanically evidenced in one path; 10 GB not accepted** | MF at ~5.17 GB; EST at 5–10 GB; UC if stated as guaranteed | A working 5.17 GB graph and indexed seeks do not prove 10 GB interactive latency, ingest practicality, or audit safety. |

## 3. Five professional dimensions

The score is five independent dimensions, not LOC volume. Score each dimension only from evidence attached to the current run. A dimension is **accepted** only if all mandatory rows pass; averaging partial rows may describe progress but cannot close the gate.

### 3.1 Flow engineering

**Acceptance meaning:** the complete ingest → resolve → write → audit → projection → query/serve path is typed, bounded, durable, cancelable, and replayable under overload.

**Measured facts already available:** focused evidence records fair queues, typed `SERVER_BUSY`/deadline responses, audit-before-ack/group-commit behavior, crash recovery, and zero acknowledged-write loss in selected gates. Historical store measurements also show serial append degradation while batched writes remain comparatively flat. These prove bounded mechanisms, not universal throughput.

**Acceptance criteria**

- [ ] `tests/test_flow_retry.py`, `tests/test_flow_integration.py`, `tests/test_serve_protocol.py`, `tests/test_serve_watchdog.py`, and the applicable serve invariant/admission/lease/writer-supervision suites exit 0 at `bfc9cc1`.
- [ ] A replay record shows: first-attempt success; transient retry with exact backoff sequence; permanent-error non-retry; cancellation during backoff; typed `RETRY_EXHAUSTED`; and ack only after durable commit.
- [ ] A serial overload run records offered load, accepted/rejected work, queue depth, fairness by actor, deadline outcomes, acknowledged writes, journal completeness, and crash/restart recovery. No silent drop, unbounded retry, or indefinite wait is allowed.
- [ ] For comparative overload claims, all products use one immutable corpus/workload/timeout/window. Report median and band for wall time, p50/p95, errors, SIGKILL, hit counts, and RSS. Missing or contaminated cells stay `BELUM TERUKUR`.
- [ ] A writer, projection builder, or worker failure is observable as a typed health/liveness result; a half-alive daemon is not accepted.

**Residual risk:** a focused gate can pass while persistent server mode, projection rebuild, or audit cost becomes the bottleneck at larger stores. The report must name the saturated lane, not call the whole flow fast.

### 3.2 Core algorithm

**Acceptance meaning:** algorithms are deterministic, contract-compatible, bounded where required, honest about ambiguity/caps, and have named complexity rather than only favorable examples.

**Measured facts already available:** selected analytics/reference tests report deterministic kernels and parity; the resolver is designed not to guess ambiguous symbols; synthesis and traversal caps fail closed; retrieval has pinned hit examples. Historical cluster-B measurements also identify real hotspots: tail candidate `LIKE` scans, freshness fingerprint scans, N+1 synthesis work, and Rust/Python fallback/GIL behavior.

**Acceptance criteria**

- [ ] Graph/AST extraction, Python/Rust parity, resolver ambiguity, SQL/in-memory parity, synthesis idempotence/caps, analytics reference parity, and hash-chain/OCC/idempotency suites all exit 0.
- [ ] Every complexity hotspot has an `EXPLAIN`/profile artifact and a bounded complexity statement. A scan is not called O(log N); an estimate is not called a benchmark win.
- [ ] Ambiguity returns the documented candidate/reason payload for traversal operations and remains strict where the contract requires strict endpoints. Non-ambiguous output is byte-identical in a regression fixture.
- [ ] A real-code corpus, not only fixtures, exercises every active extraction engine. Fallback counts, fallback cost, supported-language routing, and GIL/parallel behavior are recorded.
- [ ] Retrieval quality is either measured on a pinned labelled query set with a named metric and denominator, or explicitly reported as **answerability only; relevance N/A**.
- [ ] Any cap reports what was capped and why. Historical `truncated` semantics are not redefined; additive disclosure is required.

**Residual risk:** correctness parity on a small fixture does not close real-corpus coverage, and Decimal/reference fidelity may intentionally trade speed for semantics. Report that trade-off instead of hiding it in a ratio.

### 3.3 Architecture

**Acceptance meaning:** boundaries, contracts, hardware policy, persistence, and failure semantics compose without hidden global coupling or forbidden runtime dependencies.

**Bounded rubric learning:** the repository documents a single `HardwarePlan`, frozen v1/v2 contracts, additive newer contracts, Rust hot-path/Python-core split, loopback webview defaults, and the no-model/provider/embedding/vector boundary. This is useful architectural evidence, but source inspection alone is BRL/PP, not load proof.

**Acceptance criteria**

- [ ] Dependency/runtime guard tests pass; no model/provider/embedding/vector dependency enters runtime.
- [ ] Contract pins pass; frozen field meanings are unchanged; new disclosure is additive and has a proof test.
- [ ] Hardware probe, tier resolver, tuning, ingest, retrieval, serve, analytics, synthesis, and I/O consumers read one plan. A grep or design diagram is insufficient: consumer tests must observe the same resolved profile.
- [ ] Upgrade/downgrade behavior is deterministic: probe failure falls back to MIN, resource pressure is observable, semantic answers remain stable except for explicitly disclosed depth/limit caps, and resource exhaustion is typed.
- [ ] Read, write, audit, projection, and heavy work have named ownership and lock/backpressure rules. Import boundaries do not add unrelated startup cost or cycles.
- [ ] Architecture claims include current file:line evidence and a current command. Stale status tables are corrected before a verdict is published.

**Residual risk:** one successful CLI process-per-query run does not establish persistent daemon/MCP architecture parity. Server-mode comparisons remain open unless the same lifetime and workload are measured across products.

### 3.4 Creativity

**Acceptance meaning:** a mechanism is differentiated in the relevant comparison, solves a real failure/cost, and has a reproducible benefit without sacrificing correctness.

**Measured facts already available:** historical artifacts report adaptive group commit, incremental/checkpoint chain verification, deterministic watchtower fan-out, auditable experience/reranking, proposal/debt mechanisms, and liveness-based projection waiting. Some reported deltas are old-HEAD, single-run, or use placeholder paths and therefore cannot be current headline evidence.

**Acceptance criteria**

- [ ] For every claimed novel mechanism, identify the baseline, competitor/reference distinction, affected workload, kill switch, correctness invariant, and exact test/benchmark.
- [ ] Run at least three serial A/B repetitions at current HEAD. Report median, band, and error parity; a delta inside noise is **SETARA**.
- [ ] The mechanism must improve a named outcome (latency, throughput, memory, recovery time, integrity, or completeness) without changing a frozen contract or silently reducing quality.
- [ ] Novelty is not credited for a renamed reference pattern, a source-only idea, or an unmeasured feature. If a proposed optimization is not worth implementing under the comparison bar, record that decision as an evidence-based non-claim.
- [ ] Creative features outside the hot path are scored separately from hot-path performance; no novelty point implies a system-wide speedup.

**Residual risk:** novelty comparisons can be false when competitor internals are only source-audited. Use “not observed in inspected reference” rather than “unique” unless the comparison scope is explicit.

### 3.5 Attention to detail

**Acceptance meaning:** boundaries, provenance, reproducibility, failure labels, and small operational contracts are correct and maintained.

**Measured facts already available:** existing artifacts cite typed errors, deterministic sort/tie-break rules, Decimal precision, contract pins, `nosec` rationale, license/dependency checks, and boundary tests. The audit also found stale interpreter commands, placeholder fixture paths, append-only ledger selection by `tail -1`, mixed-window tables, and stale hardware-tier status text.

**Acceptance criteria**

- [ ] Every published number has HEAD, host, corpus/dataset digest, repetitions, median/band, exact command, exit code, and raw ledger/artifact path.
- [ ] Canonical benchmark rows are selected by semantic identity (run ID, HEAD, harness digest, exit code, query count, and canonical marker), never by file position.
- [ ] A failed, partial, SIGKILLed, stale-store, or concurrently measured cell is rejected from the headline with a recorded reason.
- [ ] Boundary tests cover zero/one/max values, empty/invalid input, Unicode/non-ASCII, duplicate/idempotent retry, timeout/cancellation, ambiguity, and resource caps.
- [ ] Current docs agree on counts, status, HEAD, and verdict arithmetic. Generated score tables are regenerated from raw rows; no hand-edited total survives reconciliation.
- [ ] Repository gates required by the project playbook are run at the audited HEAD and their exit codes are saved. A docs-only audit must say “source gates unverified,” not imply green.

**Residual risk:** detail quality is a maintenance property. A clean current artifact does not make an older ledger current.

## 4. Algorithm and performance claims: disposition

### 4.1 Accepted as measured, within bounds

- Deterministic behavior and selected parity/correctness suites, where the command and fixture are named.
- Typed overload/backpressure, fairness, ack-after-commit, and crash-recovery behavior where the focused tests and stress run pass.
- Selected same-window L1–L4 comparative rows in `final-head-to-head.md`, **only** when the raw row is canonical, error-free, and from the same harness window. The document itself records L1 synchronization drift and therefore cannot make the entire matrix final without regeneration.
- The existence of mechanisms such as checkpoint verification, adaptive batching, and tier resolution when source and proof-test evidence are both named. Existence is not the same as a system-wide performance win.

### 4.2 Bounded estimates, useful for planning only

The cluster-B research measured approximately 930 bytes/symbol at a ~1.72 GB/1.85M-symbol store and projected roughly 5.4M symbols at 5 GB and 10.7M at 10 GB. It also projected cold-query times of roughly 17–19 s at 5 GB and 34–38 s at 10 GB from a three-point linear trend, and FTS rebuild times of roughly 63 s and 125 s. These are **EST**, not acceptance results: the source explicitly labels them inference, and the projection assumes the measured trend continues.

The same research projected sub-150 ms interactive cold queries after an event-driven freshness fix and large gains from indexed tails/batched synthesis. Those are engineering hypotheses until the fixes are run at the target scale. They must not appear as “10 GB performance.”

### 4.3 Unsupported or currently inadmissible claims

- “Professionalism is ≥200% vs CodeGraph” when based on the historical volume/instrument score. The recorded professional split is below that target and must not be closed by adding filler LOC, comments, or changelog volume.
- “KYC is above both competitors in every condition” while L1 is not regenerated, L4 RSS is unstable across recorded repetitions, rows are selected by `tail -1`, or any product/mode is measured in a different window.
- “Hit rate is accuracy/relevance” without labels and a ground-truth metric.
- “The 5–10 GB store is production-ready” from a working 5.17 GB store, theoretical SQLite limits, or extrapolated latency.
- “Higher hardware tiers improve quality” without a tier matrix recording depth/limit/candidates, entries returned, depth reached, wall, RSS, and errors. Code-intel disclosure is not proof for the knowledge/W2 surface.
- “Server/daemon performance” from process-per-query CLI measurements. Persistent KYC, Graphify MCP, and CodeGraph daemon mode require an apple-to-apple harness.
- Any before/after improvement assembled from different HEADs, stores, hosts, or stress ledgers. Label such numbers **indicative** or remove them.

## 5. 5 GB–10 GB acceptance gate

### 5.1 What is currently supported

A historical cluster-A artifact reports a real consolidated store of approximately **5.17 GB**, with 6.70M edges, 1.38M symbols, and 13.8k files; exact-name and adjacency lookups were measured with sub-millisecond-to-low-millisecond medians in that artifact. This is a bounded **MF** for that store, workload, and host—not a general 5 GB SLO. The same artifact reports build-block growth and a 3 GiB host cache constraint; those limitations are part of the result.

The 5–10 GB figures in cluster B are **EST** because the 5–10 GB points were projected from smaller measured stores. They do not establish that ingest, verification, cold retrieval, rebuild, RSS, or overload remain acceptable.

### 5.2 Required evidence to close the claim

- [ ] Build fresh 5 GB and 10 GB stores from pinned, disclosed corpora. Record store bytes, nodes, edges, files, schema/contract version, dataset digest, and current HEAD.
- [ ] Run exact-name, adjacency, cold FTS, miss/fuzzy, projection/read, and representative code-intel queries. Record p50/p95/max over at least three serial repetitions, with warm/cold state explicitly separated.
- [ ] Measure ingest wall/RSS, FTS rebuild, checkpoint/full chain verification, and recovery after interruption. Verification must be streaming or its memory cost must be explicitly accepted; the historical `fetchall()` extrapolation is not an acceptance plan.
- [ ] Run the overload matrix at each size: offered load, queue/backpressure, errors, acknowledged writes, fairness, p95, peak aggregate RSS, per-process RSS, SIGKILL, and data-integrity/read-back checks.
- [ ] State host limits and whether the result is a capacity demonstration, an interactive SLO, or both. A 10 GB test on a 3 GiB host that swaps is not a valid low-latency claim.
- [ ] Repeat KYC and every comparator in one serial window if making a comparative claim. Otherwise report KYC-only capacity and do not rank it.
- [ ] Publish raw rows and commands. A projection may remain in the document only under **EST** with its model and confidence interval/band.

**Closure language:** until these rows pass, the honest statement is: **“5 GB has bounded evidence in a specific store/path; 10 GB is not accepted. 5–10 GB latency figures are estimates where explicitly marked, not measured guarantees.”**

## 6. Closure checklist and final decision

A future verdict may close Finish #1 professional/algorithm/performance claims only when:

1. A fresh current-HEAD artifact scores all five dimensions using the criteria above, with a per-dimension command, result, and residual risk.
2. The historical `78.35% vs CodeGraph / 118.36% vs Graphify` professional instrument remains labelled historical, and any replacement explains its rubric and denominator rather than silently changing the metric.
3. All algorithm acceptance suites pass, real-corpus parity/complexity evidence is attached, and every unresolved hotspot is either fixed and remeasured or named as a bounded limitation.
4. The canonical L1–L4 matrix is regenerated from one immutable same-window ledger. Its arithmetic, query denominators, errors, hit counts, and RSS bands reconcile mechanically.
5. Overload claims include repeated RSS bands and per-process attribution. A favorable single sample cannot overturn a contradictory band.
6. 5 GB and 10 GB claims are split into measured capacity, interactive SLO, and estimate; no estimate is promoted to a fact.
7. Unsupported claims are removed or explicitly labelled **UC/BELUM TERUKUR**. A plan, learning score, source capability, or unit test cannot close a stress gap.

**Current closure:** **NOT CLOSED.** The repository has substantial measured bounded behavior and useful rubric learning, but the professional score is not current, the comparative ledger has reconciliation debt, and 10 GB/performance claims remain partly estimated or unsupported. This is a provenance verdict, not a judgment that the missing behavior is absent.

## 7. Evidence index

- `docs/research/finish1-gap-register.md` — evidence classes, current-HEAD gaps, old-ledger and professional-score limits.
- `docs/research/finish-acceptance-checklist.md` — existing commands and five-dimension acceptance inventory.
- `docs/research/finish-1-2-audit.md` — mixed-window/head-to-head reconciliation obligations and open gaps.
- `docs/research/task1-push200-verdict.md` — historical instrument ratios and mechanism results; HEAD is not current.
- `docs/research/cluster-a-verdict.md` — store/flow measurements, ~5.17 GB artifact, overload observations, and limitations.
- `docs/research/cluster-b-verdict.md` — algorithm hotspots, three-point scale measurements, 5–10 GB estimates, and bounded professional scores.
- `docs/research/final-head-to-head.md` — same-harness stress history, but also documents `tail -1` selection and L1 synchronization debt.
- `docs/research/hardware-tiers-spec.md` — tier intent and explicit `[estimasi]` labels; status text is stale relative to current implementation and must not be treated as proof.
