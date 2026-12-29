# Benchmark Readiness Status

**Status:** `BLOCKED` for an admissible L1–L6 benchmark. This document separates product availability from benchmark readiness and does not convert historical stress output into a current benchmark claim.

**Evidence basis:** corpus/materialization reviews dated 2026-11-22, source-selection review, provenance audit, install report, and the canonical-matrix report. No corpus was generated, materialized, or benchmarked for this status artifact.

## 1. Product availability is not benchmark readiness

| Product | Availability (verified) | Benchmark readiness |
|---|---|---|
| KYC / Know Your Context 0.3.0 | **AVAILABLE.** `/root/know-your-context`; `uv sync --frozen` exit 0; CLI write/read-back/health exercise succeeded. HEAD used by provenance audit: `4064f32e…`; 2,041 tracked files. | **NOT READY.** No admitted L1–L6 manifest/tree, independent rehash/fan-out proof, or admission-bound run identity. |
| Graphify 0.9.111 | **AVAILABLE.** Official PyPI install `graphifyy[mcp]`; `--version`, graph build/query, and MCP initialize/tools-list handshake exited 0. | **NOT READY as a benchmark arm.** Binary is available, but no current admitted L1–L6 corpus and no complete current readiness evidence. Keep its ledger separate from KYC and CodeGraph. |
| CodeGraph 1.6.2 | **AVAILABLE.** Official self-contained installer; `--version`, `--help`, init/status/query exercises exited 0. | **NOT READY as a benchmark arm.** Binary is available, but no current admitted L1–L6 corpus and no complete current readiness evidence. Keep its ledger separate from KYC and Graphify. |

Availability proves that a product can run a smoke/work exercise. It does **not** prove that a level is admitted, comparable, repeated, or publishable.

## 2. Readiness matrix

The matrix has 18 canonical cells: `L1–L6 × KYC/Graphify/CodeGraph`. A historical L1–L4 stress ledger exists, but its input was not an admitted L1–L6 corpus under the current provenance contract. Therefore every cell below remains `BELUM TERUKUR` for the current benchmark; no historical number is promoted into readiness.

| Level | Contract minimum | KYC | Graphify | CodeGraph | Current blocker |
|---|---:|---|---|---|---|
| L1 | 100 files / 5,843 LOC / 400,000 B | **BELUM TERUKUR** | **BELUM TERUKUR** | **BELUM TERUKUR** | Canonical manifest/tree absent; exact whole-file materialization and independent verification absent. |
| L2 | 1,000 / 58,295 / 4,000,000 B | **BELUM TERUKUR** | **BELUM TERUKUR** | **BELUM TERUKUR** | Same admission and fan-out gaps. |
| L3 | 5,000 / 294,082 / 20,000,000 B | **BELUM TERUKUR** | **BELUM TERUKUR** | **BELUM TERUKUR** | Same admission and fan-out gaps. |
| L4 | 5,137 / 2,117,598 / 76,800,000 B | **BELUM TERUKUR** | **BELUM TERUKUR** | **BELUM TERUKUR** | Same gaps; the proposed whole-file selection leaves only 384 files after L1–L3 under global content-hash no-reuse. |
| L5 | 10,274 / 4,235,196 / 153,600,000 B | **BELUM TERUKUR — BLOCKED** | **BELUM TERUKUR — BLOCKED** | **BELUM TERUKUR — BLOCKED** | Current seven-repository inventory is short by at least 3,483 files before deduplication. |
| L6 | 20,548 / 8,470,392 / 307,200,000 B | **BELUM TERUKUR — BLOCKED** | **BELUM TERUKUR — BLOCKED** | **BELUM TERUKUR — BLOCKED** | Current inventory is short by at least 13,757 files before deduplication. |

`BELUM TERUKUR` means no admissible result is claimable. It does not mean zero, failure, or an estimate.

## 3. Graphify and CodeGraph are separate readiness tracks

### Graphify

- Product availability: verified at version `0.9.111`; CLI graph extraction/query and MCP handshake succeeded.
- Benchmark status: `BELUM TERUKUR` for every L1–L6 cell in the current readiness matrix.
- Required before scoring: separate Graphify raw ledger, exact command/mode/timeout, current binary identity, fresh artifact digest, complete workload/error/timeout/SIGKILL accounting, and at least three clean repetitions for each scored latency/RSS metric.
- Do not use Graphify's named LOCOMO, LongMemEval, ERPNext, or FastAPI inputs as the shared corpus: the provenance audit found those source snapshots unavailable locally.

### CodeGraph

- Product availability: verified at version `1.6.2`; official bundle init/status/query succeeded.
- Benchmark status: `BELUM TERUKUR` for every L1–L6 cell in the current readiness matrix.
- Required before scoring: separate CodeGraph raw ledger, explicit CLI-versus-daemon mode, exact binary/bundle identity, fresh artifact digest, complete workload/error/timeout/SIGKILL accounting, and at least three clean repetitions for each scored latency/RSS metric.
- Do not use README claims for VS Code, Excalidraw, Django, Tokio, OkHttp, Gin, or Alamofire as measured inputs: those checkouts were not locally captured and manifested.

A missing or failed competitor cell cannot establish a KYC win. Graphify and CodeGraph must remain separate pairwise comparisons; never pool their denominators or average them into one result.

## 4. Verified gates and corpus facts

### Gates actually evidenced

- `tests/competitive/test_corpus_builder.py`: **4 passed**, exit 0. This verifies narrow builder behavior only; it is not level admission.
- `tests/competitive/test_acceptance_contract.py`: **55 passed** initially, exit 0; after implementation-audit probes, **55 passed / 3 failed**, exit 1. The three failures expose verifier gaps: duplicate ledger paths accepted, non-zero exit accepted as `OK`, and `error_count > query_count` accepted. They remain blockers.
- Historical product/feature evidence includes `34/34` targeted tests for the Task 1 P1–P3 mechanisms and a `bench/codebase` run with hit@10 `15/15`, top-1 `15/15`, hierarchy `7/7`, and determinism `4/4`; these are capability/regression evidence, not admission of L1–L6.
- Product installation exercises: all three products had successful real smoke/work exercises and exit-0 commands. This is availability evidence only.

### Corpus and source facts

- No canonical `corpus/L1` through `corpus/L6` materialized tree or accepted manifest exists in this checkout.
- The observed seven pinned `/root/src` repositories contain **6,791 listed/tracked files**, **4,877,474 newline LOC**, and **291,003,501 bytes** before cross-source duplicate removal; the exact-admission audit found **6,484 unique content hashes** after 307 duplicates.
- The contract requires **11,237 files for L1–L4 combined**, already exceeding the globally unique pool under no-reuse. Deterministic whole-file selection can meet L1–L3 minima but overshoots exact totals; after those assignments, L4 has only **384 files** and fails its minimum.
- L5/L6 are not extrapolatable: the current inventory is short by **3,483** and **13,757** files respectively before deduplication.
- Existing `bench/corpus` and `bench/codebase` fixtures are legacy/separate inputs, not proof that the L1–L6 contracts are materialized.

Historical L1–L4 stress tables may be retained as legacy evidence, but they are not current readiness cells until tied to an admitted manifest, current run identity, independent verification, and the required competitor-separated evidence.

## 5. Gates required to move a cell out of `BELUM TERUKUR`

1. Freeze an immutable source-selection record: URL, revision/archive digest, subpath, license, exclusions, rationale, and source-tree identity.
2. Materialize a level manifest/tree with canonical paths, per-file SHA-256, bytes, LOC rule, corpus digest, and exact observed totals; reject duplicates, empty/padded/generated files.
3. Run a fresh independent inventory and rehash; prove byte-identical fan-out to KYC, Graphify, and CodeGraph without product outputs in the input tree.
4. Record one run identity, HEAD/binary/harness/query/mode/host manifest, exact argv/environment, raw stdout/stderr, exit code, artifact hashes, and complete workload/error semantics per product-level cell.
5. Use separate KYC, Graphify, and CodeGraph ledgers. For scored latency/RSS metrics, retain at least three clean repetitions and report median plus observed band.
6. Have an independent reviewer recompute the verdict and confirm no stale, mixed-window, censored, synthetic-as-real, or non-zero-exit evidence was scored.
7. Keep L5/L6 blocked until additional immutable real sources satisfy their file minima. Never duplicate L4 or extrapolate its timings.

## 6. Honest next actions

- **First:** resolve the admission contract: choose lower-bound versus exact-total semantics, then materialize and independently verify L1–L4 or keep them `BELUM TERUKUR`.
- **Second:** acquire and pin additional real repositories/archives for L5/L6; do not pad or reuse content.
- **Third:** close the acceptance-verifier failures, then run a fresh serial window with separate Graphify and CodeGraph ledgers and current KYC identity.
- **Fourth:** measure server/daemon mode separately from CLI mode, isolate non-ASCII corpus stress, and add relevance ground truth; until then, hit/no-hit is not retrieval quality.

**Conclusion:** all products are available to run, but no L1–L6 benchmark cell is currently ready to claim. L5 and L6 are explicitly blocked by source scale; L1–L4 are blocked by corpus admission and verification, not by product unavailability.

## Sources

- `docs/research/corpus-materialization-review.md`
- `docs/research/corpus-exact-admission-audit.md`
- `docs/research/competitive-corpus-source-map.md`
- `docs/research/competitive-corpus-level-admission.md`
- `docs/research/competitive-source-provenance.md`
- `docs/research/install-3-products.md`
- `docs/research/canonical-matrix-2026-11-20.md`
- `docs/research/competitive-wave0-review.md`
- `docs/research/wave1-preflight-review.md`
