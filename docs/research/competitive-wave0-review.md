# Wave Build 0 — Independent Acceptance Review

**Review status: BLOCKED / not a benchmark result**  
**Scope:** acceptance oracle and audit checklist only. No product source, existing plan, or benchmark implementation was changed. No heavy benchmark, competitor command, network call, or corpus generation was run.

## Contract under review

The acceptance tests in `tests/competitive/test_acceptance_contract.py` are deliberately independent of benchmark numbers. Their fixture values are marked `unit-test-only`; they are not Graphify, CodeGraph, or KYC measurements.

- Graphify and CodeGraph remain separate ledgers and separate pairwise claims. No combined opponent, average opponent, or overall 500% claim is admissible.
- The required matrix is exactly 18 canonical cells: `L1`–`L6` × `kyc`, `graphify`, `codegraph`. Missing, duplicate, extra, incomplete, or non-canonical cells fail closed. Failed attempts may remain as non-canonical evidence but cannot fill a complete matrix.
- A metric claim requires a pre-registered metric, direction/formula, unit, denominator, exact command, stdout/stderr, exit code, timestamps, artifact digest, matching HEAD/harness/corpus/query/mode/host identity, fresh stores, zero errors/timeouts/kills, and a complete workload.
- Three or more repeated, distinct clean attempts and distinct artifacts are required for each side. The median is used; cherry-picking the fastest sample is rejected.
- `500%` is per metric only. For a higher-is-better gain, `ours / baseline - 1`; for lower-is-better speedup, `baseline / ours - 1`. A 6× result is 500%; 5× is 400%. Zero denominators produce `null`, never infinity or a fabricated percentage. Reduction is a different formula and is not silently substituted for speedup.
- Independent reviewer gate: reviewer and author must differ; review decision, review artifact, pre-registration, guardrails, and no open blockers are required.
- Dummy, smoke, placeholder, historical, synthetic-as-real, censored, stale-store, mixed-window, partial, or non-zero-exit evidence is rejected.
- Kill/recovery conditions: stop on contaminated or changing identity, missing provenance, incomplete workload, unconfirmed root cause, safety/correctness guardrail regression, two consecutive no-improvement iterations, arithmetic mismatch, unavailable comparable L5/L6 scale, or `loop-pause-all`. Preserve evidence and start a new run ID; do not repair a pairwise result by rerunning only KYC.

## Required reviewer checklist

- [ ] Freeze one clean HEAD, host, interpreter, harness digest, corpus digest, query-manifest digest, mode, timeout, and run ID.
- [ ] Verify separate Graphify and CodeGraph ledgers; never merge their denominators.
- [ ] Verify all 18 exact L1–L6 cells; every cell is canonical or explicitly `BELUM TERUKUR`/`N/A` with a reason. A `COMPLETE` status cannot contain either.
- [ ] Verify raw output per product/level, exact argv/env, stdout/stderr, exit status, timestamps, artifact and SHA-256, query count, errors, timeouts, kills, and truncation status.
- [ ] Verify same query IDs, corpus bytes, interface mode, timeout, and fresh current-HEAD stores for every pair.
- [ ] Verify at least three clean repeated runs per side; report median and observed band. Do not call one sample a win.
- [ ] Verify each metric's direction, formula, numerator/denominator, unit, threshold, and guardrails were registered before measurement.
- [ ] Recompute each metric independently. Do not average unlike metrics or opponents. Reconcile `wins + ties + losses + missing + invalid = scored metrics` per level and opponent.
- [ ] Reject any dummy/smoke/placeholder/historical claim or a latency improvement paired with increased errors.
- [ ] Confirm reviewer independence, review artifact, kill criteria, rollback pointer, and no open blocker.
- [ ] Confirm no source changes, no copied competitor source/tests, and no frozen-contract changes.

## Cheap verification actually run

Commands were run with the repository interpreter and no benchmark harness:

| Command | Result | Exit code |
|---|---:|---:|
| `.venv/bin/pytest tests/competitive/test_acceptance_contract.py -q` (initial) | 55 passed | 0 |
| `.venv/bin/ruff check tests/competitive/test_acceptance_contract.py` (initial) | clean | 0 |
| `.venv/bin/ruff format --check tests/competitive/test_acceptance_contract.py` (before formatting) | file needed formatting | 1 |
| `.venv/bin/ruff check --fix ...` + `.venv/bin/ruff format ...` | formatted/fixed test only | 0 |
| `.venv/bin/pytest tests/competitive/test_acceptance_contract.py -q` (after adding implementation-audit probes) | 55 passed, 3 failed | 1 |
| `.venv/bin/ruff check tests/competitive/test_acceptance_contract.py` (final) | clean | 0 |
| `.venv/bin/ruff format --check tests/competitive/test_acceptance_contract.py` (final) | formatted | 0 |
| `git diff --exit-code -- src/` | no product-source diff | 0 |

The three final failures are intentional audit findings against the existing `bench/competitive/verifier.py`: it currently accepts (1) two ledger keys pointing at the same path, (2) non-zero exit codes in an otherwise `OK` identity, and (3) `error_count > query_count`. These are not benchmark results and were not fixed because this task forbids benchmark implementation and product-source changes. They block acceptance until the owner addresses them in the appropriate implementation scope and reruns this oracle.

## Files

Created only:

- `tests/competitive/test_acceptance_contract.py`
- `docs/research/competitive-wave0-review.md`

No commit was made.
