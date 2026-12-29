# Finish #1 — Architecture & Core Algorithm Plan

**Status:** research/planning only; no source or contract changes proposed in this document.
**Repository:** `/root/know-your-context`  
**Planning boundary:** hardware tiers, deterministic core algorithm, contracts, Rust/Python boundary, performance, rollback/recovery, and acceptance gates.  
**Explicit exclusions:** AI/model/provider/vector/embedding features; Graphify/CodeGraph implementation; frozen v1/v2 contract edits; source implementation; commits.

## 1. Executive decision

Finish #1 should be treated as a **deterministic execution architecture problem**, not a feature-volume problem. The product has a strong substrate: SQLite event sourcing, append-only audit/hash-chain evidence, deterministic extraction and routing, typed failures, bounded traversal, and a Rust/Python parity seam. The remaining architectural risk is not the existence of mechanisms; it is whether the mechanisms compose under tier changes, partial failure, cross-process concurrency, and frozen response contracts without silently changing meaning.

The implementation plan therefore uses five invariants:

1. **Same input + same extractor/version + same contract = same canonical output bytes**, except explicitly permitted invocation timestamps/audit identifiers.
2. **Tier changes affect declared resource/quality caps only**, never routing semantics, node identity, relation meaning, or contract shape.
3. **Python is the contract owner; Rust is an acceleration implementation**, selected only after parity and capability checks. Fallback is typed and observable, never silent semantic drift.
4. **Every write is recoverable by append-only compensation or byte-exact rollback**; no live SQLite handle is replaced without coordinated reopen.
5. **A gate is closed only by fresh command output at one stated HEAD**, with raw evidence, exit code, and a kill-switch test.

## 2. Evidence classification

### 2.1 Verified facts (source/contract inspection or recorded execution)

- `hardware/tiers.py` defines `Tier.MIN`, `STANDARD`, `HIGH`, and `EXTREME`; profiles are frozen dataclasses. Explicit `KNOW_YOUR_CONTEXT_TIER` overrides probing; malformed overrides and probe failures degrade to MIN.
- Tier profiles currently encode worker count, commit/resolve batch, mmap/cache, traversal depth, result limit, ambiguous-candidate cap, projection wait, and query parallelism. MIN is 2 cores / 2.5 GiB available RAM as a documented floor.
- `hardware/probe.py` is read-only for normal probing, fails open on absent/malformed host data, distinguishes virtual display from compute GPU, and has a bounded fsync probe for target-filesystem evidence.
- Ingestion is proposal-oriented at the contract/document level and deterministic: root-relative bytewise traversal, sorted collections, explicit extractor version, bounded reads, typed failures, unresolved references parked for a separate pass. The active write-mode addendum must be treated as the running authority where it supersedes v3/v4 write posture; v1/v2 remain byte-frozen.
- `retrieval.py` uses explicit primary-domain routing, deterministic lexical ranking, stable IDs/aliases/summaries/context tags, field weights, IDF, typed ambiguity/no-match outcomes, relation allowlists, and bounded traversal. Provenance/source paths do not contribute relevance.
- `store.py` owns SQLite connection setup, WAL/synchronous/cache/mmap tuning, migrations, transaction/savepoint nesting, append-only event storage, idempotency fingerprints, and live-store registration.
- `EventStore.verify_chain(incremental=True)` validates a sidecar checkpoint, re-derives the checkpoint row, verifies only the tail, and falls back to full verification when the checkpoint is absent/corrupt/stale. Full verification remains the forensic mode.
- Python extraction uses Tree-sitter language packs, a 1 MiB source bound, strict UTF-8, deterministic node/edge/reference ordering, stable IDs, and no clock/randomness/model/provider.
- Rust `kernel-rust` mirrors the Python extractor’s canonical walker, generated-file detection, registry, canonical JSON, error codes, and stable IDs. The optional PyO3 bridge exposes `extract_source`, `extract_file`, and `make_node_id`; parity tests are the authority for equivalence.
- The recorded Finish #1/#2 evidence explicitly distinguishes LE (learning), PP (product proof), and PS (same-harness product stress). Historical benchmark numbers are not current proof without a fresh ledger at the stated HEAD.
- Existing evidence reports strong historical algorithm/performance mechanisms, but professionalism versus CodeGraph is below 200%; volume inflation is explicitly disallowed. The current audit also identifies hardware-tier quality, current ledger currency, canonical row selection, multi-run RSS, server mode, relevance quality, and fresh gates as gaps unless rerun.

### 2.2 Gaps / hypotheses (must not be reported as facts)

- A higher tier improves **quality** (named entries/depth/candidate completeness) rather than only latency. The profile declares this intent, but a tier matrix with quality outputs and cost bands is required.
- MIN guarantees semantic preservation under constrained memory/disk. Existing host measurements are partial evidence, not a controlled degradation proof.
- Rust acceleration is available and faster in the deployed environment. The source and parity seam exist; build availability, dispatch policy, and performance are not established here.
- Incremental chain verification is faster on the current repository at a reproducible scale. The mechanism is present; a current pinned fixture and repeated timing band are required.
- Rollback is safe across every adapter and every live-process state. Core recovery evidence exists, but acceptance must exercise CLI, HTTP, MCP, process restart, crash points, WAL, and concurrent readers/writers.
- Current Finish #1 ratios, competitor comparisons, and quality scores are valid. They require one immutable run identity, harness/corpus digests, semantic row selection, and fresh gates.

## 3. Root-cause map

| Area | Root problem | Consequence | Planned control |
|---|---|---|---|
| Hardware tiers | Resource knobs and quality knobs coexist, but their semantic boundary is easy to violate; probe evidence is host-dependent | Tier can silently change answer completeness or overwhelm a floor host | Separate `resource_profile` from `quality_caps`; expose `truncated`/`depth_capped`; test monotonic quality and bounded cost |
| Core algorithm | Deterministic routing/ranking/traversal is distributed across ingestion, resolver, retrieval, projection, and service | A local change can alter routing, candidate ordering, or payload ceiling | Define one end-to-end trace and invariant ledger; preserve stable sort keys and typed outcomes |
| Deterministic contracts | Frozen v1/v2 shapes coexist with v3–v5 addenda and explicit supersession | Adapter or docs drift can look like a contract change | Digest-pin frozen docs; test response shape, byte identity, and explicit version/ruling mapping |
| Rust/Python boundary | Two implementations must agree on parsing, errors, canonical JSON, IDs, and supported languages | A fast path can produce semantically different graph rows | Python reference remains oracle; fixture matrix, error parity, seed parity, and explicit fallback telemetry gate dispatch |
| Performance | Historical measurements mix old HEADs, single samples, startup-heavy CLI mode, and sometimes non-semantic denominators | False wins, unrepeatable regressions, invalid competitor claims | Immutable ledger identity; ≥3 repetitions with median/band; separate ingest/query/steady-state/server metrics |
| Rollback | SQLite WAL/live handles, projection generations, backups, and append-only compensation have different failure surfaces | Chimera stores, stale projections, lost backup, or typed error gaps | Coordinated live-store reopen, two-phase backup activation, fsync ordering, crash-injection matrix, typed envelopes |
| Acceptance | “Capability exists” and “test passed once” are being conflated with current product stress | Finish can be declared while key evidence remains historical/partial | LE/PP/PS labels, fresh gate transcript, explicit release blockers, kill switch and rollback proof |

## 4. Target architecture

### 4.1 Layer boundaries

1. **Probe and policy layer**
   - Inputs: cores, available RAM, disk kind/queue, optional fsync sample, GPU classification.
   - Output: immutable `TierProfile` plus evidence notes.
   - Rule: probe recommends; explicit operator tier override is bounded/clamped; unknown data never upgrades.

2. **Storage and event layer**
   - SQLite is the source of truth for event log, node revisions, audit/journal records, schema ledgers, and idempotency.
   - Transactions are `BEGIN IMMEDIATE`; nested operations use savepoints. Event writes are append-only.
   - Sidecars (chain checkpoint, projection pointers, generation files) are acceleration/recovery metadata, never a replacement for the durable source of truth.

3. **Ingestion/extraction layer**
   - Bounded path/file reads → language detection → Python reference extractor or parity-certified Rust kernel → canonical nodes/edges/unresolved refs → deterministic resolver.
   - Extraction version is independent from storage schema version. No inference, provider, model, vector, or embedding path is allowed.

4. **Knowledge graph/projection layer**
   - Proposal/write lane applies only through the active contract posture and audit boundary.
   - Projection publishes a validated generation atomically; readers use a coherent generation and disclose truncation/caps.
   - A publish cap is a typed write-side failure, not a post-write wedge.

5. **Retrieval layer**
   - Route to the explicit primary root; tokenize/normalize deterministically; score only permitted searchable fields; sort by stable keys; traverse link rows with explicit budgets.
   - Retrieval response assembly must be contract-aware: list operations may truncate under declared budget; atomic metadata/path operations fail typed when the contract requires all-or-nothing output.

6. **Adapter layer**
   - CLI, HTTP, and MCP are projections of the same service operation. Closed schemas, identical validation, typed error mapping, correlation/audit parity, and auth boundary are required.

### 4.2 End-to-end call order

`probe → profile → open/tune store → migrate/check schema → ingest bounded bytes → extract (Python/Rust) → canonical sort → persist proposal/event in transaction → resolve bounded references → project validated generation → publish atomically → route query → score → bounded traverse → serialize contract response → final audit receipt`.

Every failure path must identify the last durable phase and whether recovery is retry, replay, rollback, or operator intervention.

## 5. Core algorithm plan

### 5.1 Canonical extraction

- Keep Python extractor as the normative specification.
- Make the Rust walker a mechanically checked implementation of the same five outputs: nodes, edges, unresolved refs, error code/context, and canonical JSON bytes.
- Pin the fixture corpus and extraction version. For every supported Rust language, compare Python/Rust output bytes, not merely parsed JSON equality.
- For unsupported/fallback languages, report `engine="python"` in diagnostic metadata; do not imply Rust coverage.
- Acceptance: same fixture, same bytes, same error class/code, same `PYTHONHASHSEED` matrix; any divergence blocks Rust dispatch for that language.

### 5.2 Ingestion and reference resolution

- Walk root-relative paths in bytewise order; apply size/path/symlink/hardlink/UTF-8 guards before parse.
- Persist unresolved references as explicit pending rows. Never guess a target.
- Resolve oldest-first in bounded `RESOLVE_BATCH` chunks. Aggregate counts deterministically; commit each chunk without changing final rows.
- On changed file: delete only owned nodes/edges/refs in one transaction; resurrect external references as pending; re-extract and re-resolve.
- Acceptance: two identical ingests produce byte-identical canonical dump modulo explicitly allowed audit identifiers; changed-file cascade leaves no orphan owned rows and preserves pending external refs.

### 5.3 Routing, ranking, and traversal

- Domain input first decides route; missing explicit root is typed, not globally guessed.
- `query_terms` is a closed deterministic normalizer (stopwords/aliases/plural folding only where contract-approved).
- Ranking score uses searchable fields and field weights; IDF corpus is defined and stable for a given graph snapshot.
- Candidate order is stable by score then node ID; ties are not graph-order wins.
- Traversal reads link rows, keeps parallel relations, enforces relation/node/edge/depth caps independently of render budget, and emits typed no-path/ambiguous outcomes.
- Quality gate must score the **contract-compliant output surface**. If the rubric asks for unavailable content, record a measured ceiling and label the case-design gap; do not tune against an unreachable target.

### 5.4 Projection and publication

- Build a new generation from a stable knowledge watermark.
- Validate schema, node IDs, edge endpoints, secret-free content, and size/capacity before activation.
- Fsync staged files and parent directories; activate with atomic rename and preserve the prior generation until the new one is verified.
- Readers observe old or new complete generation, never partial files. A future/lying watermark is rejected or healed via the documented recovery path.

## 6. Hardware-tier architecture

### 6.1 Profile contract

Keep current tier values as declared policy, but classify each field:

- **Resource/throughput:** workers, commit batch, resolve batch, mmap, cache, query parallelism.
- **Quality/completeness:** default depth, result limit, ambiguous candidates.
- **Stability/wait:** projection wait.

The profile must carry a `profile_version` and an evidence status (`measured`, `estimated`, `policy`) in diagnostics, without changing frozen response contracts.

### 6.2 Tier selection rules

- Explicit tier is an operator test override, bounded to known tiers.
- Automatic selection floors on insufficient cores/RAM, slow/unknown IO, probe failure, or busy host.
- Automatic promotion requires stable low load; no mid-operation tier change.
- A downgrade may reduce declared caps only. It must not alter node IDs, routing, score formula, relation semantics, or error meaning.
- Every response that hits a quality cap includes the existing contract-compatible disclosure fields; if a frozen operation has no field, expose the fact through the allowed audit/diagnostic surface rather than changing v1/v2.

### 6.3 Tier acceptance matrix

For each tier on one pinned corpus and at least three repetitions record: ingest wall/RSS/artifact, query p50/p95, errors/timeouts, entries returned, depth reached, ambiguous candidates, and truncation flags. A higher tier is a quality win only if a named quality output improves within an agreed cost/RSS band. Otherwise verdict is `SETARA`.

Minimum-floor probe must use cgroup/resource limits where available and verify: deterministic MIN selection, typed resource exhaustion, semantic parity of returned nodes/edges, and disclosed truncation. A single 2-vCPU host run cannot close this gate.

## 7. Deterministic contracts and version discipline

- v1/v2 documents and fixtures are immutable. No “small” field, default, ordering, or error change is permitted.
- Additive capabilities belong in a versioned addendum with explicit authority and supersession wording, as already done for later contract documents.
- Maintain a contract matrix: operation, version, owner, Python signature, CLI route, HTTP route, MCP schema, response digest, error mapping, audit event, rollback behavior.
- Generate adapter parity tests from the matrix or maintain a machine-checkable equivalent. Intentional divergences must be named and tested; all other divergences are defects.
- Determinism tests run across repeated processes and multiple `PYTHONHASHSEED` values. Compare canonical bytes plus normalized permitted volatile fields.

## 8. Rust/Python boundary

### 8.1 Ownership

- Python owns domain contracts, orchestration, store/projection/retrieval semantics, and the reference extractor.
- Rust owns only the parity-certified extraction kernel and canonical serialization helpers.
- PyO3 is an optional acceleration boundary. Packaging must work without a compiled kernel using the Python path.

### 8.2 Dispatch policy

1. Check language support and kernel import.
2. Run/consult the parity manifest for extractor version and grammar revision.
3. Dispatch Rust only for a certified `(language, grammar, extractor_version)` tuple.
4. On import/build/runtime kernel failure, fall back to Python with a typed diagnostic and identical contract output.
5. Never let Rust-specific errors leak as untyped wire exceptions.

### 8.3 Boundary gates

- Fixture byte parity and error parity.
- Stable IDs and canonical ordering under seed/process variation.
- Corpus-level count parity (nodes/edges/unresolved refs).
- Differential fuzzing for bounded source snippets; no panics, hangs, or nondeterminism.
- Build gate with the repository’s pinned Cargo lock and `.venv/bin/python`; if the kernel cannot build on a platform, fallback acceptance must remain green.
- Performance comparison only after parity: report parse wall/RSS separately from Python orchestration and SQLite persistence.

## 9. Performance evidence plan

### 9.1 Measurement rules

- Every ledger records commit HEAD, Python/tool versions, OS/CPU/RAM, corpus manifest digest, harness digest, command, exit code, repetition count, raw rows, and selected-row rule.
- Canonical rows are selected by semantic run identity (HEAD/harness/corpus/level/product/status/query count), never `tail -1`.
- Use ≥3 repetitions for latency/RSS; report median and observed band. A delta inside the band is `SETARA`, not a win.
- Separate cold process startup, warm persistent process, ingest, query, projection, and recovery metrics.
- Ratios against zero are `unbounded`, never numeric. Cross-host/cross-ledger deltas are `indicative` only.

### 9.2 Finish #1 benchmark sequence

1. Run the official verdict instrument at the current HEAD.
2. Recompute each percentage from raw rows; reject any arithmetic mismatch.
3. Re-run P1 adaptive batch, P2 incremental verification, P3 watchtower parallelism, and any claimed mechanism with repeated raw values.
4. Preserve the professionalism shortfall where volume metrics cannot honestly reach 200%.
5. Publish a per-opponent verdict and historical/current label.

### 9.3 Performance kill criteria

Stop optimization and escalate architecture if three isolated iterations fail to improve the named metric, or if an improvement changes byte output, error semantics, resource-floor behavior, or a frozen contract. A faster wrong answer is a regression.

### 9.4 Competitor-informed improvement feedback loop

Competitor observations are **discovery inputs, never implementation instructions**. For each observed shortcoming or advantage, record a hypothesis before changing KYC:

`observation → user-impact/risk → falsifiable KYC hypothesis → smallest architecture seam → RED test → implementation → independent audit → same-harness retest → accept/reject/rollback`.

- Observe behavior and evidence, not competitor source, names, or undocumented internals. Reproduce the observation with the same pinned corpus/workload where possible; label it `observed`, `inferred`, or `unverified`.
- Translate the observation into a KYC-specific invariant and measurable target. Do not copy APIs, schemas, wording, algorithms, thresholds, or UI. The design must be re-derived from KYC contracts, threat model, and deterministic architecture, and must add a KYC-owned capability rather than imitate a reference.
- Maintain a hypothesis ledger: observation, source/evidence digest, expected benefit, affected invariant/contract, metric, baseline, proposed kill switch, owner, and expiry. A competitor result without a reproducible causal explanation is a lead, not proof.
- Use holdout corpora, negative controls, seed/process variation, and at least one adversarial case absent from the tuning corpus. A change that wins only on the observed competitor-shaped workload is overfit and rejected. Never tune to a single metric while degrading correctness, RSS, error rate, fairness, or recovery.
- Freeze the baseline HEAD, contract digests, corpus/harness digests, environment, and row-selection rule before comparison. Re-run KYC before and after in the same window; report median and band, not a favorable sample. Keep competitor names and KYC results separate in the ledger.
- No competitor observation authorizes editing v1/v2, changing field meaning, weakening a typed failure, adding a forbidden dependency, or bypassing Python/Rust parity. Contract-safe improvements are additive new-version/addendum behavior, new internal implementation behind the same contract, or diagnostics outside frozen payloads.
- Every accepted change has: a real RED regression test first; GREEN implementation; adjacent and full-suite regression tests; an independent reviewer who did not design the change; and a post-change audit of intent versus implementation. The reviewer must be able to reject the hypothesis without relying on the implementer's narrative.
- Roll back on any frozen digest drift, byte/output or error-semantic change, holdout regression, untyped failure, security/recovery failure, or metric gain outside the declared cost band. Restore the last known-safe implementation using its kill switch or a coordinated byte-exact rollback, then rerun the RED regression and baseline ledger. Preserve the rejected experiment and reason in the run log; do not silently retune until green.

This loop turns competitor shortcomings into testable architecture improvements without copying or converting benchmark theater into product scope.

## 10. Rollback, recovery, and kill switch

### 10.1 Recovery state machine

`prepared → staged → fsynced → validated → activated → verified`; on failure: `staged cleanup`, `restore prior generation`, or `append compensation`, with a typed receipt. The prior generation remains until post-activation verification succeeds.

### 10.2 Required rollback cases

- Failed knowledge write: append compensation/rollback revision; never delete history.
- Failed extraction/ingest auto-review: remove only the bounded newly-owned rows; preserve audit evidence.
- Projection failure: old generation remains readable; publish failure is typed.
- Backup activation crash: old backup remains recoverable; orphan temps are swept only with PID/liveness safeguards.
- Live SQLite restore: coordinate the live store, lock readers/writers, reopen the shared connection in place, purge stale WAL/SHM safely, and verify chain/projection after reopen.
- Future watermark/schema mismatch: reject typed; do not “repair” by guessing.

### 10.3 Kill switch

Every optimization and adaptive path must have a documented switch that returns to the known-safe baseline: adaptive batching off, checkpoint acceleration off, parallel watchtower off, tier tuning off, Rust kernel off, and manual-gates mode where applicable. Kill switches must be tested in both directions and included in the incident runbook. A global operational pause (`loop-pause-all`) must stop unattended attempts before any automated change/retry.

## 11. Acceptance gates

### Gate A — static/contract

- Frozen v1/v2 digests unchanged.
- Contract matrix and adapter parity pass.
- No forbidden AI/model/provider/vector/embedding distribution or runtime path.
- Rust/Python parity manifest current.

### Gate B — deterministic behavior

- Full `.venv/bin/pytest tests/ -q` at one stated HEAD, exit 0.
- Repeated canonical ingest/query output byte-identical after volatile-field normalization.
- Multi-seed differential tests pass.
- Typed errors at every specified boundary; no raw exception text on wire.

### Gate C — hardware tiers

- Tier profile selection and override tests pass.
- Four-tier matrix reports quality, cost, RSS, errors, and caps.
- MIN constrained probe proves semantic preservation plus explicit truncation/depth disclosure.
- No tier changes frozen response shape.

### Gate D — performance

- Fresh official Finish #1 ledger; raw rows and arithmetic reproduce.
- Repeated mechanism A/B medians/bands.
- No mixed window or stale-store headline.
- Server/daemon claims excluded unless all products share an equivalent harness.

### Gate E — recovery/security

- Crash injection at staged write, fsync, activation, pointer rename, backup activation, and live restore.
- Byte-exact rollback and chain verification after each recovery.
- Auth/path/body limits, secret redaction/quarantine, and denial audit probes pass.

### Gate F — release decision

`GO` requires A–E exit 0 and no unlabelled gap. `GO WITH TRACKED GAP` is allowed only for explicitly non-goal evidence (for example relevance quality not yet measured), never for determinism, contract, rollback, security, or semantic-preservation failures. Any failed hard gate invokes the kill switch and returns to the last known-safe path.

### 11.1 L1–L6 architecture and core-algorithm acceptance gates

These are cumulative gates, not competitor score bands. Each level must have a command, raw artifact, exit code, reviewer, and rollback result. A later level cannot waive an earlier failure.

| Level | Core-algorithm acceptance | Architecture/evidence acceptance |
|---|---|---|
| **L1 — contract and determinism** | Same pinned input/extractor/version yields identical canonical nodes, edges, IDs, ranking ties, traversal bounds, error codes, and normalized response bytes across processes/seeds. | v1/v2 digests and field meanings unchanged; adapter matrix, forbidden-dependency guard, and contract tests pass. |
| **L2 — functional semantics** | Routing, extraction, unresolved-reference handling, resolution, ranking, traversal, caps, and typed no-match/ambiguous outcomes pass positive, negative, changed-file, and boundary fixtures. | End-to-end trace identifies the durable phase and recovery action for every injected failure; no raw exception or guessed target crosses an adapter. |
| **L3 — implementation parity** | Python oracle and certified Rust kernel agree byte-for-byte on fixtures, errors, IDs, ordering, counts, and differential-fuzz inputs; fallback is semantically identical. | Dispatch is limited to the parity manifest; build/import failure is observable and safely falls back; reviewer confirms no contract ownership leaked into Rust. |
| **L4 — tiered quality and performance** | MIN through EXTREME preserve semantics while declared quality caps (depth/limit/candidates) and traversal disclosures behave monotonically; no workload-specific tuning wins only the competitor-shaped corpus. | Same-window ≥3-run medians/bands cover ingest, query, RSS, errors, projection, and holdout/negative controls at L1–L4 workloads; cost-band and fairness criteria pass. |
| **L5 — failure, security, and rollback** | Crash, timeout, concurrent reader/writer, partial ingest, projection, stale/future watermark, and live-restore cases preserve canonical meaning or produce typed failure; compensation never mutates history. | Crash-injection, chain verification, secret/path/body limits, auth, kill switches, and byte-exact/coordinated rollback pass; independent auditor verifies intent versus implementation. |
| **L6 — competitor-informed release proof** | Every adopted observation links to a falsifiable hypothesis, RED→GREEN regression, holdout result, audit decision, and same-harness retest; rejected/rolled-back hypotheses remain recorded. | Frozen run identity, corpus/harness/environment digests, semantic row selection, arithmetic, review sign-off, run log, budget, and `loop-pause-all` evidence are complete. No claim is promoted from `inferred`/historical to current without fresh proof. |

A level is `PASS` only when both columns pass. `BELUM TERUKUR` is not `PASS`; `GO` requires L1–L6 plus Gates A–F. Any anti-copy or anti-overfitting violation is a hard L6 failure and, when it affects behavior, reopens the impacted lower level.

## 12. Loop engineering operating model

### Discovery

Signals: failing gates, stale benchmark ledger, contract digest drift, tier-cap violations, Rust/Python parity mismatch, recovery probe failure, RSS/latency band regression, and dependency/policy drift. A daily triage should be report-only first; it must not edit source automatically.

### Handoff

Each work item receives a bounded brief naming the invariant, files/contracts in scope, exact red probe, budget, owner, and kill switch. Coding attempts run in isolated worktrees. No agent commits. The coordinator integrates only after independent verification.

### Verification

A fresh verifier reruns the red probe pre-fix, the green probe post-fix, adjacent contract tests, full gates, and a rollback/kill-switch test. The verifier records claim class (LE/PP/PS), HEAD, command, exit code, raw artifacts, and residual gaps. “Source exists” is never accepted as product proof.

### State

Persist `STATE.md`/run log with: current HEAD, active loop, queue, worktree/attempt IDs, budget, gate results, ledger paths/digests, kill-switch state, rollback point, and unresolved gaps. Keep the plan and evidence under `docs/plans/`, `docs/research/`, and `docs/recovery/`; do not rely on scratch paths as the only record.

### Kill switch / stop conditions

- `loop-pause-all` stops unattended work immediately.
- Stop after three non-improving repair iterations.
- Stop on any frozen-contract diff, semantic output drift, untyped failure, security bypass, or unrecoverable rollback probe.
- Stop and escalate if a proposed improvement requires an AI/model/provider/vector/embedding dependency.
- Stop performance tuning when the measured delta is inside host-noise band.

## 13. Implementation sequence (source work deferred until approval)

1. **Baseline and ledger identity:** create the run/state record; capture HEAD, environment, contract digests, current tests, and benchmark command.
2. **Contract matrix:** machine-check v1/v2 immutability and adapter parity; no semantic edits.
3. **Core trace:** instrument/report an end-to-end deterministic trace without changing output contracts.
4. **Tier matrix:** run simulated tiers and constrained MIN probe; close quality/degradation evidence gaps.
5. **Rust boundary:** regenerate parity manifest; differential fixtures/fuzz; measure only after parity.
6. **Recovery matrix:** execute crash/restore/rollback probes across core and adapters; fix only root causes with RED→GREEN tests.
7. **Fresh Finish #1 verdict:** rerun official instrument, repeated microbenchmarks, and arithmetic audit.
8. **Independent release review:** verify all gates, classify remaining gaps, and publish a release decision. No commit is part of this planning deliverable.

## 14. Verification checklist for this plan

- [x] Handoff and requested research documents read.
- [x] Repository source and contract surfaces inspected.
- [x] Facts separated from gaps.
- [x] Hardware tiers, core algorithm, deterministic contracts, Rust/Python boundary, performance, rollback, and acceptance gates mapped.
- [x] Discovery, handoff, verification, state, and kill switch specified.
- [x] No source changes or commits made by this task.
- [ ] Fresh full test/benchmark execution: intentionally not run; this is a read-only planning task and current benchmark evidence is not to be invented.

**Plan conclusion:** Finish #1 is ready for an implementation/reverification loop only after the baseline ledger and tier/recovery acceptance probes are scheduled. The plan does not claim Finish #1 is currently closed.
