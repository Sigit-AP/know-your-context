# Corpus Shortfall Recovery Plan

**Status:** planning and recovery control document; no corpus is admitted, materialized, or benchmark-authorized by this document.  
**Baseline:** exact whole-file admission audit at repository HEAD `4064f32e9e79abe3ca0e9195f4373511894faf60` (2026-11-22 UTC).  
**Scope:** recover an honest, reproducible source pool for competitive levels L1–L6 without weakening provenance, overlap, or admission rules.

## 1. Decision and measured blocker

The current seven-source inventory cannot satisfy the level family under global content-hash uniqueness:

| Measurement | Observed value |
|---|---:|
| Listed source files before content deduplication | 6,791 |
| Unique SHA-256 content hashes | **6,484** |
| Cross-source/content duplicates removed | 307 |
| L1–L4 minimum file-count sum | **11,237** |
| Files assigned by deterministic L1–L3 allocation | 6,100 |
| Globally unused files remaining for L4 | **384** |
| L4 minimum file count | 5,137 |
| L4 file shortfall after L1–L3 | **4,753** |

The audit measured the deterministic candidates as follows:

| Level | Required minimum `(files, LOC, bytes)` | Candidate `(files, LOC, bytes)` | Result |
|---|---:|---:|---|
| L1 | `(100, 5,843, 400,000)` | `(100, 72,096, 11,867,202)` | Meets lower bounds; overshoots exact tuple |
| L2 | `(1,000, 58,295, 4,000,000)` | `(1,000, 1,128,056, 40,643,440)` | Meets lower bounds; overshoots exact tuple |
| L3 | `(5,000, 294,082, 20,000,000)` | `(5,000, 3,572,391, 233,315,763)` | Meets lower bounds; overshoots exact tuple |
| L4 | `(5,137, 2,117,598, 76,800,000)` | `(384, 58,701, 2,744,426)` | **Fails lower bounds** |

This is a capacity and contract blocker, not a benchmark result. No L1–L6 level is admitted: canonical manifests and materialized level trees are absent, and the current materializer treats supplied dimensions as exact totals while the level/admission contract treats them as lower bounds. The recovery path must resolve that contract mismatch explicitly; it must not silently trim whole files or call an overshooting candidate exact.

For the current inventory, the higher-level file-count gaps are already decisive before content deduplication:

- L5 requires 10,274 files; 6,791 listed files are available, a shortfall of **3,483**.
- L6 requires 20,548 files; 6,791 listed files are available, a shortfall of **13,757**.
- After deduplication and allocation, the honest available pool is smaller still.

## 2. Non-negotiable recovery principles

1. **Whole files only.** Preserve exact bytes. No truncation, concatenation, rewriting, re-encoding, whitespace inflation, or line selection.
2. **Global uniqueness.** A content SHA-256 may be assigned to at most one level across L1–L6. A different path does not make duplicate content new evidence.
3. **Pinned provenance.** Every admitted file must resolve to a public source URL or immutable archive identity, revision, declared subpath, license, retrieval metadata, source ID, relative path, SHA-256, byte count, and LOC count.
4. **Natural source selection.** Select repositories or predeclared source subtrees for relevance and reproducibility, not by tuning arbitrary files to a target.
5. **Lower bounds remain lower bounds.** Overshoot is acceptable for admission only after the materializer and manifest schema record observed totals. Exact-total language must not be used for a lower-bound candidate.
6. **Fail closed.** Missing manifests, stale hashes, unexplained overlap, unverifiable licenses, failed independent rechecks, or incomplete level dependencies leave the level `BLOCKED`/`BELUM TERUKUR`.
7. **One corpus identity per run.** KYC, Graphify, and CodeGraph consume the same accepted manifest and byte-identical files. Product output never becomes input corpus material.

## 3. Recovery waves

Each wave produces an auditable candidate ledger. A later wave may start only after the previous wave's overlap and provenance report is complete. Discovery is report-only until a candidate passes review.

### Wave 0 — Freeze and reconcile the contract

**Objective:** prevent recovery work from targeting an ambiguous contract.

- Freeze the baseline HEAD, level definitions, verifier revision, counting command/version, and source-selection schema.
- Record the distinction between `CorpusRequirement` lower bounds and `materialize_corpus()` exact-total behavior.
- Decide, in a reviewed contract change, that materialization records observed `(file_count, LOC, bytes)` and checks `>=` minima, or provide a proven whole-file exact subset. The latter is impossible for L4 in the current pool by file-count capacity.
- Preserve the current audit as the blocker baseline; do not overwrite it with a favorable candidate.

**Exit evidence:** a versioned contract decision, immutable baseline manifest of the seven-source inventory, and a verifier command that can reject exact/lower-bound ambiguity.

### Wave 1 — Re-audit existing sources

**Objective:** ensure the measured shortage is not an inventory or filtering error.

- Re-enumerate tracked regular files at the seven pinned commits using `git ls-files`.
- Recompute per-file SHA-256, exact bytes, newline LOC, source-tree digest, and duplicate groups in a fresh process.
- Apply the declared exclusions: `.git`, dependencies/vendor trees, build output, caches, generated artifacts, binaries, secrets, and files outside the source root.
- Produce a source-by-source contribution table and a global duplicate table. A hash collision requires byte comparison.

**Exit evidence:** two byte-identical inventories (apart from excluded timestamps), with the same 6,791 listed-file and 6,484 unique-hash measurements or a cited correction.

### Wave 2 — Discovery of additional real sources

**Objective:** find independently meaningful, legally usable sources that close the file-count and byte/LOC gaps.

Run bounded discovery in parallel by source family, keeping candidate IDs distinct:

| Track | Candidate family | Required evidence |
|---|---|---|
| A | Public code repositories related to knowledge systems, code intelligence, parsers, or auditable memory | canonical URL, immutable commit/archive digest, license, natural tracked-file inventory |
| B | Public standards, documentation, and test repositories relevant to the workload | stable revision, license/redistribution terms, source rationale, file-type distribution |
| C | Multi-repository snapshots or archives | archive digest, embedded source identities, extraction rules, license ledger, reproducible retrieval |
| D | Previously unmeasured approved source roots | exact path boundary, revision identity, exclusion policy, independent inventory |

Prioritize candidates by expected unique files, natural source relevance, licensing clarity, and low overlap with existing hashes. Never accept a source merely because its aggregate byte total is large: the file-count minimum and meaningful-file distribution must also pass.

Each candidate is staged outside `corpus/` and receives a ledger entry before any allocation. Discovery stops for a candidate when its provenance cannot be verified, its license is incompatible/unclear, or its content is predominantly generated/vendor/build/cache material.

### Wave 3 — Provenance and overlap admission

For every candidate source:

1. Verify the URL/archive and immutable revision independently.
2. Enumerate only the declared source boundary and record exclusions.
3. Hash every eligible file before allocation.
4. Compare hashes against the global assigned-hash set and every other candidate.
5. Classify overlap as `new`, `duplicate-existing`, `duplicate-candidate`, or `collision-needs-byte-check`.
6. Reject a candidate whose apparent scale depends materially on duplicate copies, renamed snapshots, vendored dependencies, generated output, or unverifiable files.
7. Record the remaining unique contribution by file count, LOC, bytes, language, file type, and source.

Overlap is checked globally, not only within each repository. A candidate may be retained as a provenance record even when it contributes zero new files, but it cannot improve capacity or be counted twice.

**Exit evidence:** an immutable candidate ledger, global overlap report, license/provenance review, and a recomputed unique-pool projection.

### Wave 4 — Allocate levels from the unique pool

Allocate in dependency order, using a deterministic rule frozen before inspection of results:

1. L1: 100 eligible unique files from the declared L1 source family.
2. L2: 1,000 eligible unique files disjoint from L1.
3. L3: 5,000 eligible unique files disjoint from L1/L2, until all three lower bounds pass.
4. L4: 5,137 eligible unique files disjoint from L1–L3, until all three lower bounds pass.
5. L5: 10,274 eligible unique files disjoint from L1–L4 and containing an accepted L4 ancestor.
6. L6: 20,548 eligible unique files disjoint from L1–L5 and containing an accepted L5 ancestor.

The allocation report must show both the per-level observed totals and the remaining global pool. It must not silently move files between levels to rescue a shortfall. If a source-family monotonicity rule is used, freeze the rule and its subpaths before materialization; do not hand-pick a target-shaped subset after seeing totals.

### Wave 5 — Stage, verify, and publish one level at a time

For each candidate level:

- Stage into a new generation outside the canonical level directory.
- Copy exact bytes and emit sorted canonical manifest entries.
- Compute manifest hash and corpus digest.
- Run the independent verifier twice from fresh processes.
- Require identical file hashes, counts, LOC, bytes, duplicate results, and threshold decisions.
- Verify the same manifest/tree fan-out for KYC, Graphify, and CodeGraph without allowing adapters to write into the input tree.
- Publish by atomic generation switch only after verification; preserve the prior accepted generation and a tested rollback path.
- Record admission only after all evidence is attached.

L5 cannot be admitted merely because L4 is selected; it requires an accepted L4 ancestor and its own doubled minimum. L6 likewise requires accepted L5 evidence.

## 4. Lower-bound contract and status rules

The canonical level contract should be expressed as:

```text
observed_file_count >= required_file_count
observed_loc         >= required_loc
observed_bytes       >= required_bytes
```

The manifest must record the observed totals, not pretend that the requirement tuple is exact. If an exact-total consumer remains, it must receive an explicit, separately reviewed exact-subset contract; it must never coerce a lower-bound candidate into exactness.

Use these statuses mechanically:

| Status | Meaning |
|---|---|
| `DISCOVERY` | Candidate source is being investigated; no capacity claim. |
| `OVERLAP_REVIEW` | Identity, hash overlap, and exclusions are incomplete. |
| `SHORT` | Candidate is reproducible but misses at least one lower bound. |
| `ADMISSION_PENDING` | Candidate meets projected bounds but lacks final manifests/verifier evidence. |
| `ADMITTED` | All provenance, lower-bound, digest, fan-out, resource, and rollback gates pass. |
| `BLOCKED` | A required source, ancestor, artifact, or contract gate is absent/failed. |
| `KILLED` | Candidate is permanently rejected under the documented kill criteria. |
| `BELUM TERUKUR` | No valid benchmark result exists for this level/run identity. |

A lower-bound pass is not an admission, and an admitted corpus is not a benchmark result. Historical rows, aggregate source totals, or a source-selection proposal with `exact_selected_totals: null` cannot upgrade a level's status.

## 5. L4–L6 escalation policy

- **L4:** remain blocked until the post-L1–L3 globally unique remainder reaches 5,137 files and all L4 minima. If new sources close L4, admit and verify L4 before any L5 discovery claim.
- **L5:** require at least 10,274 globally new eligible files beyond accepted L1–L4. Do not count the 3,483-file pre-dedup gap as the whole recovery need; overlap can increase it.
- **L6:** require at least 20,548 globally new eligible files beyond accepted L1–L5. Do not infer feasibility from aggregate LOC/bytes when the file-count denominator fails.
- Escalate discovery breadth before relaxing any quality rule: add independently pinned repositories/archives, then repeat the full inventory and overlap audit.
- If a wave finds enough bytes but not enough meaningful unique files, report `SHORT`; do not compensate with larger files, duplication, or synthetic content.

## 6. Kill criteria

Kill the candidate and record **`NO HONEST SOURCE FOUND`** for that wave when any of the following is true:

- bounded discovery finds no pinned whole-file source that meets the level's minimums;
- the candidate depends on padding, duplication, synthetic generation, arbitrary truncation, or transformed bytes;
- source URL, immutable revision, license, or declared boundary cannot be independently verified;
- overlap or hash identity cannot be resolved reproducibly;
- fresh-process inventories disagree without an explained tool/version difference;
- the only way to pass is to weaken duplicate, anti-padding, provenance, or lower-bound checks;
- the source is primarily generated/vendor/build/cache content or contains prohibited secrets/binaries;
- publication or rollback cannot preserve the last accepted generation.

Killing a candidate does not lower the level contract and does not authorize extrapolation. Re-open only with a new source candidate and a written explanation of why it is materially different.

## 7. Pause, resume, and kill-switch state

The recovery loop is resumable and report-only by default. Persist state outside the corpus tree:

```text
corpus-recovery/
  STATE.md                    # human checkpoint and next action
  candidates.jsonl            # append-only source candidates
  waves/<wave-id>/manifest.json
  waves/<wave-id>/inventory.json
  waves/<wave-id>/overlap.json
  waves/<wave-id>/verifier-report.json
  runs/<run-id>/run.log       # append-only events and exit codes
```

Every checkpoint records: baseline HEAD, source-selection digest, verifier revision, current wave/status, candidate IDs, completed commands and exit codes, input/output artifact hashes, assigned and remaining unique counts, blockers, next safe action, and whether any result was invalidated.

Pause on explicit operator request, `loop-pause-all`, resource pressure, source outage, verifier disagreement, or contract ambiguity. On pause:

1. stop new discovery/materialization/benchmark dispatch;
2. let a read-only verifier finish or terminate safely;
3. write the checkpoint and append the reason to `run.log`;
4. leave accepted generations untouched and quarantine incomplete staging;
5. mark dependent projections stale if an input digest changed.

Resume only from the last verified artifact. Recheck HEAD, source digests, and state-file integrity before continuing. A changed source, verifier, counting tool, allocation rule, or contract starts a new run identity; it does not resume the old claim.

## 8. Honest reporting rules

Every report must separate:

- **Measured:** exact inventory, hashes, observed totals, verifier exit codes, and reproducible commands.
- **Projected:** expected contribution from unverified candidates, clearly labelled and excluded from admission.
- **Blocked:** missing evidence or failed lower bound.
- **Not measured:** no authorized benchmark run or incomplete matrix.

Never report “corpus complete,” “L4 recovered,” or “L5/L6 supported” from aggregate totals, a proposal manifest, or a successful unit test. Never fill a missing cell with zero, a copied historical row, an estimate, or a synthetic value. If the corpus digest changes, invalidate all dependent benchmark rows and rerun the affected matrix from a clean run identity.

The current honest status is: **L1–L6 `BELUM TERUKUR`/blocked; current unique pool 6,484; L4 is short by 4,753 files after deterministic L1–L3 allocation; L5/L6 require additional real, independently pinned sources.**

## 9. Alternatives explicitly rejected

| Alternative | Why rejected |
|---|---|
| **Padding** (comments, whitespace, repeated lines, filler files, or generated content) | It inflates LOC/bytes without independently meaningful source evidence, breaks the whole-file provenance contract, and is explicitly rejected by anti-padding gates. |
| **Duplication** (reuse L1–L4 files, renamed copies, cross-source duplicates, or row multiplication) | Global SHA-256 uniqueness measures evidence, not path count. The audit found 307 existing cross-source duplicates; counting them again would falsify capacity and overlap. |
| **Synthetic generation** (invented repositories, generated source, fabricated archives, or extrapolated L5/L6 data) | It has no authentic upstream provenance and cannot support an honest competitive corpus or reproducible benchmark. Generated/synthetic numbers are not results. |
| **Arbitrary truncation or rewriting** | It changes source bytes and makes the selected file no longer the pinned upstream artifact; it also attempts to hide the exact-total/lower-bound mismatch rather than resolving it. |
| **Relaxing the level minima or duplicate rules** | This changes the benchmark contract to make the current inventory fit and destroys comparability. A short candidate must remain `SHORT`/`BLOCKED`. |
| **Treating aggregate pool totals as proof** | Aggregate totals ignore allocation order, cross-source overlap, exclusions, and per-level file-count capacity. The measured L4 remainder demonstrates why aggregate capacity is insufficient. |
