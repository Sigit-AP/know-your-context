# Competitor benchmark execution gate

**Status:** `BLOCKED UNTIL CORPUS ADMISSION`  
**Scope:** KYC / Know Your Context, Graphify, and CodeGraph; levels L1–L6.  
**Purpose:** prevent a real benchmark run from starting until all three products can be compared on the same externally sourced, independently verified materialized corpus.

This is an execution gate, not a result. Product availability, a working binary, a green harness, a smoke test, or a historical stress ledger does **not** satisfy it. Until every required gate below is closed, every affected cell remains `BELUM TERUKUR` and no win, loss, percentage, or headline score may be published.

## 1. Release decision

A benchmark window may start only when the reviewer can answer **YES** to every item in this document. One `NO`, `UNKNOWN`, missing artifact, non-zero setup exit, or unverified claim stops the window.

The gate applies per level. A level may be measured only after that level's corpus is admitted and the same immutable corpus is successfully fanned out to KYC, Graphify, and CodeGraph. L5/L6 do not inherit admission from L1–L4; each has its own evidence.

## 2. Corpus admission checklist

### 2.1 External source eligibility

- [ ] Each source is external, real, and identified by URL or immutable archive location.
- [ ] Each source has a pinned revision, tag, commit, archive digest, or equivalent immutable identity.
- [ ] The admission record names license, subpath, file-type rules, exclusions, and selection rationale.
- [ ] The source was actually fetched or is independently present at the pinned identity; README claims, a package name, a catalog entry, or a missing local checkout is not source evidence.
- [ ] Source inventory is recorded before selection: canonical path, source ID, byte size, LOC under the declared rule, and SHA-256.
- [ ] Source revisions and all downloaded archives are hashed and independently rechecked.
- [ ] The selected source pool can satisfy the level's requirements **after** global duplicate exclusion. Aggregate repository size is not capacity proof.

### 2.2 Materialization and manifest

- [ ] A level manifest is frozen before any product is run.
- [ ] The manifest records level, source ID, source revision, canonical relative path, SHA-256, byte count, LOC, and file type for every file.
- [ ] The manifest records exact observed totals: file count, LOC, bytes, unique-content count, and corpus SHA-256.
- [ ] The contract explicitly states whether file/LOC/byte requirements are exact totals or lower bounds. If lower-bound admission is used, requested minima **and** exact observed totals are both recorded and `exact: false` is explicit.
- [ ] Whole files are used. No truncation, concatenation, rewriting, generated padding, row multiplication, or synthetic replacement is allowed.
- [ ] Empty files, placeholder files, generated padding, and files that exist only to hit a quota are rejected.
- [ ] Duplicate content is excluded globally according to the admission rule; the same content hash is not silently reused across levels or sources.
- [ ] The materialized tree contains only admitted inputs. Product databases, indexes, logs, caches, prior outputs, and benchmark artifacts are outside the input tree.
- [ ] Materialization is atomic: publish only after manifest totals, per-file hashes, and corpus digest pass verification. A partial tree is not an admitted corpus.
- [ ] A second, independent inventory/rehash reproduces the manifest and corpus digest without trusting the builder's in-memory totals.

### 2.3 L1–L6 admission record

Record the contract and the observed totals for every level. The values below are the current minimum contract; a changed contract requires an explicit reviewed amendment, not a silent adjustment.

| Level | Minimum files | Minimum LOC | Minimum bytes | Admission evidence required |
|---|---:|---:|---:|---|
| L1 | 100 | 5,843 | 400,000 | Frozen manifest, materialized tree, independent rehash, fan-out proof |
| L2 | 1,000 | 58,295 | 4,000,000 | Same, independently for L2 |
| L3 | 5,000 | 294,082 | 20,000,000 | Same, independently for L3 |
| L4 | 5,137 | 2,117,598 | 76,800,000 | Same; global no-reuse capacity must be proven |
| L5 | 10,274 | 4,235,196 | 153,600,000 | Same; additional real sources required if the pool is short |
| L6 | 20,548 | 8,470,392 | 307,200,000 | Same; no extrapolation from L4/L5 permitted |

For each row, the admission reviewer must sign off: `source_pool_sufficient`, `materialized`, `manifest_verified`, `duplicates_rejected`, `empty_padding_rejected`, `exact_or_lower_bound_declared`, and `corpus_digest_pinned`. If any field is false or absent, the level is `BELUM TERUKUR`.

## 3. Same-corpus fan-out gate

The three products must consume the **same materialized bytes**, not three independently reconstructed approximations.

- [ ] Freeze one `corpus_id` and corpus SHA-256 for the level.
- [ ] Make read-only product-specific staging inputs from that materialization, or otherwise prove byte identity before ingestion.
- [ ] Rehash the KYC, Graphify, and CodeGraph input trees independently. Each must match the canonical manifest file-for-file and hash-for-hash.
- [ ] Record a fan-out report containing canonical path, SHA-256, byte count, product input path, and match result for every file.
- [ ] Confirm no product-specific file filtering, generated fixture, duplicate copy, truncation, normalization, or hidden default source changed the workload.
- [ ] Confirm product outputs are written outside every product's input tree.
- [ ] Record the exact input path, mode, file-selection arguments, environment, and command for each product.
- [ ] If any product cannot ingest the admitted corpus, record that product-level cell as `BELUM TERUKUR`/blocked. Do not substitute another corpus or score the other two as a complete three-product comparison.

A successful fan-out is a prerequisite for each product-level cell, not merely a property of the corpus directory.

## 4. Run-window and repetition gate

Run serially in one clean measurement window. Do not run a second harness, test suite, agent, build, indexer, or unrelated workload concurrently on the measurement host.

For **each level × product**, perform **three clean repetitions** of every scored latency, throughput, RSS, artifact-size, workload, and error metric:

- [ ] Repetition 1, 2, and 3 each starts from the same admitted corpus and the same frozen query/workload manifest.
- [ ] Each repetition has a fresh product output/store as required by the product contract; stale stores are never reused.
- [ ] Each repetition records start/end time, host state, exact command/argv, environment, tool/binary identity, exit code, timeout, error count, SIGKILL count, query count, hit counts, raw stdout/stderr, and artifact hashes.
- [ ] No repetition is contaminated by another workload. A contaminated repetition is discarded and rerun; it is not averaged or annotated into validity.
- [ ] All three repetitions have the required exit and error semantics. A fast run with failed queries is not a latency win.
- [ ] The ledger retains all three raw rows. The reported value is the declared statistic (normally median) plus the observed min–max band; do not select a favorable sample by append order or `tail -1`.
- [ ] If the three repetitions disagree beyond the declared stability rule, the metric is not publishable until the instability is investigated and the clean repetition set is regenerated.

A missing repetition, missing raw output, non-zero setup exit, or unresolved mismatch leaves that metric and dependent verdict `BELUM TERUKUR`.

## 5. Separate ledgers and run identity

Maintain three separate append-only ledgers, one per product:

- `kyc` ledger
- `graphify` ledger
- `codegraph` ledger

Never merge product rows into one ledger, overwrite one product's evidence with another's, pool denominators, or infer a missing competitor value. A comparison report may join rows only by the immutable key:

`run_id + level + corpus_id + corpus_sha256 + workload_id + product + repetition`

Every ledger row must include:

- product name and verified version/binary digest;
- repository HEAD or package/archive identity;
- level, `corpus_id`, corpus digest, and manifest digest;
- workload/query manifest digest and exact command;
- host and measurement-window identity;
- repetition number (`1`, `2`, or `3`);
- raw metrics, units, query/error/hit counts, timeout and SIGKILL fields;
- exit code and paths/hashes for stdout, stderr, store, and artifacts;
- parser/scorer version and admission status.

A verdict generator must mechanically read the raw rows, assert exactly three clean repetitions per required metric, assert all products use the same corpus/workload/run window, and refuse to emit a scored result otherwise.

## 6. Per-metric arithmetic and the 500% rule

“500% better” is never a product-level or blended claim. It is a **per-metric calculation from raw values**, with direction and denominator shown.

For a metric where **higher is better** (for example hit rate or throughput):

```text
improvement_pct = ((KYC_value - opponent_value) / opponent_value) * 100
```

For a metric where **lower is better** (for example wall time, latency, RSS, errors, or artifact size):

```text
improvement_pct = ((opponent_value - KYC_value) / opponent_value) * 100
```

A positive `500%` therefore means KYC is six times as good under the selected direction (for example, `60` versus `10` for a higher-is-better metric, or `10` versus `60` for a lower-is-better metric). It does **not** mean “five times the opponent” for every metric, and it must never be calculated from rounded display values.

For every claimed percentage:

- [ ] Show KYC raw value, opponent raw value, units, direction, repetition median, and observed band.
- [ ] Show the formula and denominator; calculate against Graphify and CodeGraph separately.
- [ ] Calculate each metric separately. Never average percentages across metrics or products and call the result `500%`.
- [ ] If the opponent value is zero or absent, emit `null` plus `unbounded: true`; never print infinity or invent a denominator.
- [ ] If both values are zero, classify the metric as `SETARA` under the declared rule, not as an unbounded win.
- [ ] Do not claim improvement when errors, timeouts, or censored queries differ. A falling p50 with rising errors is invalid.
- [ ] Keep exact arithmetic in the ledger; round only in presentation, after the verdict is computed.

The 500% figure is an aspiration/threshold check per metric, not permission to inflate workload volume, select a favorable repetition, change the denominator, or combine incomparable ledgers.

## 7. Review and audit gate

Before publishing any result or moving a cell out of `BELUM TERUKUR`, an independent reviewer who did not run the measurement must complete this checklist:

- [ ] Recompute corpus totals and all file hashes from the materialized tree.
- [ ] Recompute the canonical and all three product fan-out digests.
- [ ] Verify source revisions, licenses, exclusions, duplicate policy, and no-padding evidence.
- [ ] Verify all 18 matrix cells (`L1–L6 × 3 products`) have the required admission and run status; missing cells remain explicitly blocked.
- [ ] Recompute every metric, median, band, error rate, hit rate, verdict, and percentage from raw ledger rows.
- [ ] Confirm KYC, Graphify, and CodeGraph ledgers are separate and joined only on the immutable run key.
- [ ] Confirm no stale store, mixed HEAD, mixed binary, mixed corpus, mixed host window, or historical row entered the score.
- [ ] Confirm commands are reproducible and every scored value has exit code plus raw stdout/stderr.
- [ ] Confirm no relevance/accuracy claim is made from mere hit/no-hit counts without ground truth.
- [ ] Sign an audit record naming reviewer, date, commit/binary identities, corpus digest, harness/scorer digest, and decision.

The reviewer may approve a cell, reject it, or mark it `BELUM TERUKUR`; the reviewer may not repair missing evidence by inference.

## 8. No-source and no-dummy rules

The following are hard stops:

- No source checkout, archive, revision, or independently verified source hash: **no corpus admission**.
- No materialized tree and manifest: **no benchmark**.
- Source pool short of a level's globally unique requirement: **that level is blocked**; do not duplicate repositories or reuse content hashes.
- Missing files are not replaced with empty files, generated files, copied examples, repeated rows, truncated files, or synthetic fixtures.
- Repository size, README examples, package metadata, capability claims, or a successful `--version` probe cannot stand in for corpus evidence.
- Historical numbers from another corpus, HEAD, host window, harness, or ledger cannot be promoted into the current matrix.
- A failed competitor run cannot be converted to zero latency, zero RSS, zero errors, or a KYC win.
- A missing metric is `null`/`BELUM TERUKUR`, never zero.
- No “dummy” repetition is made by copying a prior row or rerunning only the parser/scorer.
- No result is called real until the raw command actually ran against the admitted bytes and exited under the declared contract.

## 9. Stop condition and required status language

Until all applicable checks pass, use exactly this meaning:

> `BELUM TERUKUR` — no admissible result is claimable because corpus admission, same-byte fan-out, clean repetition, ledger evidence, or independent audit is incomplete.

`BELUM TERUKUR` does not mean zero, failure, or an estimate. Once a level is admitted but one product cell fails, keep that product cell blocked and do not present the level as a complete three-product comparison. Only after admission, three clean repetitions, separate ledgers, arithmetic recomputation, and independent review may the execution gate be marked `OPEN` for that level.

## References

- `docs/research/benchmark-readiness-status.md`
- `docs/research/corpus-exact-admission-audit.md`
- `docs/research/competitive-corpus-level-admission.md`
- `docs/research/competitive-corpus-source-map.md`
- `docs/research/final-head-to-head.md`
- `references/benchmarks.md` in the project playbook
