# Finish #1/#2 Competitive Target — Pre-Mortem

**Failure assumed:** the target is declared finished, but the result is not reproducible, comparable, or materially better.

## Tigers (real risks)

| Risk / class | Mitigation; owner; verifier |
|---|---|
| **Launch-blocking — dummy/synthetic benchmarks masquerade as broad superiority.** | Pin corpus/query manifests; label L1–L3 fan-in limits and keep L4 separate. **Owner:** Evidence Librarian. **Verifier:** Independent Scorer rejects unpinned or extrapolated cells. |
| **Launch-blocking — competitor contamination** (artifacts, stores, processes, or binaries leak across products). | Pristine per-product trees, isolated artifacts, binary/version checks, serial execution, process scan. **Owner:** Benchmark Operator. **Verifier:** Reproducibility Auditor checks digests and exit logs. |
| **Launch-blocking — mixed HEAD/window rows or `tail -1` selection.** | Freeze HEAD, harness, corpus, host, and run ID; select semantic canonical rows only; invalidate stale cells. **Owner:** Canonical-Row Verifier. **Verifier:** Matrix Scorer asserts one complete same-window matrix. |
| **Launch-blocking — unjustified “500% improvement”** from wrong denominator, zero opponent, censored errors, or rounded ratios. | Preserve raw values/denominators; use `null` for zero/absent baselines; include errors, bands, commands, and per-opponent ratios. **Owner:** Arithmetic Adversary. **Verifier:** independent mechanical recomputation. |
| **Fast-follow — overfitting to a competitor weakness** (hub topology, missing mode, or one query shape). | Add adversarial and representative workloads; report capability gaps separately from performance; no combined competitor score. **Owner:** Workload Designer. **Verifier:** Red-Team Reviewer. |
| **Fast-follow — quality claim inferred from hit/no-hit or stress score.** | Require labelled relevance/accuracy evidence; keep `BELUM TERUKUR`/`N/A` explicit. **Owner:** Relevance Verifier. **Verifier:** Claim-Language Auditor. |

## Paper Tigers (document, do not over-invest)

- **Track:** minor formatting or CLI presentation differences cannot change a valid raw, same-window verdict; fix only if they impair reproduction.
- **Track:** a competitor having a faster isolated micro-case is not a blocker when the preregistered matrix and tie band remain valid.

## Elephants (unspoken risks)

- **Launch-blocking:** pressure to publish a clean headline while required modes, relevance labels, or canonical cells remain missing; kill publication and keep the claim `PARSIAL`/`BELUM TERUKUR`.
- **Fast-follow:** an endless optimization loop where every loss changes the workload or threshold; pre-register scope, cap two retries per root cause, and require a new decision to expand.
- **Track:** “Finish #1/#2” may mean different denominators; print separate KYC-vs-Graphify and KYC-vs-CodeGraph verdicts plus bounded scope.

## Evidence gates and kill criteria

A finish claim requires immutable manifest, complete 12-cell same-window matrix, raw stdout/stderr and exit codes, reproducible commands, no contamination, mechanical arithmetic reconciliation, and independent verifier sign-off. **Kill/pause** on any mixed window, missing digest/denominator, dummy or stale store, competitor setup failure presented as loss, unexplained arithmetic mismatch, zero-denominator percentage, or two repeated failures; activate `loop-pause-all`, checkpoint state, and escalate before rerunning. No source change or benchmark execution is authorized by this document.
