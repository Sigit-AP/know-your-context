# External corpus acquisition plan: L4–L6

**Status:** `BELUM TERUKUR` — research and acquisition planning only. No external source is approved, downloaded, materialized, admitted, or benchmark-authorized by this document. This plan does not create a corpus or convert projections into results.

**Scope:** acquire real, externally sourced corpus material for L4, L5, and L6 while preserving the current admission contract: whole files, immutable provenance, per-file SHA-256, global content-hash uniqueness, deterministic allocation, reproducible verification, atomic publication, and honest benchmark status.

**Baseline:** the existing pinned source inventory has **6,484 unique content hashes** after 307 duplicate contents were removed from 6,791 listed files. That number is the overlap-audit baseline, not available new capacity. Existing content must be excluded globally before any new source contribution is counted.

## 1. Decision boundary

Acquisition is a gated process, not an autonomous download job. The default mode is report-only research. Download, extraction, copying into a staging area, license acceptance, and publication are separate actions.

| Action | Default authority | Required evidence before action | May change benchmark status? |
|---|---|---|---|
| Discover candidate URLs/repositories/archives | Researcher | Candidate record with source ID and rationale | No |
| Inspect public metadata and license text | Researcher | URL, revision/archive identity, license evidence | No |
| Download into quarantine | Named operator approval | Approved candidate ID, allowed URL/domain, size/security limits | No |
| Extract and hash in staging | Named operator approval | Download digest, safe extraction report, storage reservation | No |
| Mark source legally/security reviewed | Independent reviewer | License/security checklist and disposition | No |
| Allocate files to L4/L5/L6 | Two-person review or designated benchmark owner | Immutable candidate ledger, overlap report, frozen allocation rule | No |
| Publish an admitted level | Explicit benchmark owner approval | Two clean verifier runs, manifest/corpus digests, rollback point | Yes: `ADMISSION_PENDING` → `ADMITTED` |
| Start product benchmark | Explicit benchmark owner approval | Same-run identity, admitted manifest, fan-out verification | Yes: only then may a cell leave `BELUM TERUKUR` |

No downloader may publish directly to `corpus/L4`, `corpus/L5`, or `corpus/L6`. No benchmark process may consume a candidate, staging directory, or unreviewed manifest. A candidate that is merely found, downloaded, or hash-inventoried remains research evidence.

## 2. Current facts and objectives

The level minima are lower bounds unless a separately approved exact-total contract says otherwise:

| Level | Minimum files | Minimum LOC | Minimum bytes | Dependency |
|---|---:|---:|---:|---|
| L4 | 5,137 | 2,117,598 | 76,800,000 | Accepted L1–L3 allocation |
| L5 | 10,274 | 4,235,196 | 153,600,000 | Accepted L4 ancestor |
| L6 | 20,548 | 8,470,392 | 307,200,000 | Accepted L5 ancestor |

These are acceptance minima, not measured totals. L5 and L6 must add globally new eligible files; duplicating an earlier level, changing paths, or counting a second copy does not increase capacity. The immediate objective is to find enough honest, relevant, licensed, reproducible source material, not to force the table to pass.

A level remains `BELUM TERUKUR` until its own corpus is admitted and a complete benchmark run is executed. Acquisition success alone never produces a performance result.

## 3. Research phase (no execution authority)

Research may enumerate and assess candidates without downloading them into the canonical corpus. Each candidate receives a stable ID and records:

- canonical URL or repository URL and source family;
- immutable revision, release, commit, or archive identity if available;
- declared subpath/boundary and expected file types;
- upstream license URL and license text/version;
- relevance to the workload and why it is not merely a size source;
- expected natural file/LOC/byte contribution, explicitly marked `PROJECTED`;
- likely generated, vendor, build, cache, binary, secret, or embedded-archive content;
- expected overlap risk with the existing 6,484-hash baseline and other candidates;
- retrieval method, archive format, and estimated compressed/uncompressed size;
- security concerns: archive traversal, symlinks, hostile filenames, decompression bombs, executable content, secrets, or untrusted hooks;
- researcher, date, evidence links, and open questions.

Research must stop and classify a candidate as `KILLED` when provenance, license, source boundary, or natural content cannot be established. A projected contribution is never put into an allocation ledger or used to claim that L4–L6 are feasible.

### Candidate discovery targets

Prefer public, versioned repositories or documented multi-repository snapshots with clear redistribution terms. Search by relevant source families—knowledge systems, code intelligence, parsers, documentation/standards, tests, and auditable-memory systems—but do not select a source solely because its file count is large. A source may be retained as a research record with zero new hashes; it cannot be counted twice.

## 4. Approval, license, and security review

Before any download or extraction, the candidate must pass an approval record with these fields:

```text
candidate_id
requested_by / approved_by
source_url and allowed redirect domains
immutable revision or archive digest (or reason unavailable)
license identifier, license URL, and redistribution decision
subpath and exclusion policy
estimated compressed/uncompressed bytes and file count
security disposition and sandbox command
retention/deletion date
```

### License review

The reviewer must verify the license from the source itself or an authoritative distribution record, not from a README claim alone. Record whether redistribution, copying, modification, internal benchmarking, and publication of hashes/metadata are permitted. Record per-source obligations (notice, attribution, share-alike, export restrictions, or access terms). If license text is missing, contradictory, non-redistributable, or unclear for the planned use, mark the candidate `LICENSE_BLOCKED`; do not download it as benchmark material. Mixed-license sources require a per-file or per-subtree ledger and a reviewed decision about whether the resulting corpus can be stored and shared.

### Security review

Download only into an isolated quarantine directory with no repository hooks, no automatic build/install step, no credential access, and no execution of source files. The extractor must reject or quarantine absolute paths, `..` traversal, symlinks/hardlinks, device files, non-regular files, suspicious archive nesting, and archives whose declared or observed expansion exceeds the reservation. Scan for secrets and prohibited content; do not place discovered secrets in staging or logs. Treat executable files, scripts, embedded archives, and generated/vendor trees as excluded unless a reviewer records a specific reason and safe handling rule. Network redirects, checksum mismatches, decompression errors, and unexpected archive structure are fail-closed events.

## 5. Execution phase: pinned download and materialization

Execution begins only after explicit approval of a candidate ID. It must be resumable and produce append-only evidence under a run directory outside the canonical corpus:

```text
corpus-recovery/
  STATE.md
  candidates.jsonl
  runs/<run-id>/
    approval.json
    downloads.jsonl
    source-inventory.json
    overlap.json
    allocation.json
    verifier-report-1.json
    verifier-report-2.json
    run.log
```

For each source:

1. Freeze the run identity, repository HEAD, tool versions, exclusion policy, and candidate list.
2. Download the exact approved revision/archive using a recorded command and URL. Record HTTP metadata where available, downloaded byte count, exit code, and SHA-256 of the original archive or checkout export.
3. Verify the downloaded digest against the approved digest. A changed upstream object creates a new candidate and cannot silently replace the old one.
4. Extract into a fresh staging directory using safe path checks and the approved resource limits. Never extract over an accepted generation.
5. Enumerate only whole, regular, eligible files under the declared boundary. Copy bytes without rewriting, normalizing line endings, changing encoding, or truncating.
6. Compute for every candidate file: normalized relative path, exact byte count, LOC under the declared counting command/version, language/type classification, source ID, and lowercase SHA-256.
7. Generate canonical JSON with UTF-8 encoding, sorted keys, compact separators, sorted paths, and one final newline. Record the manifest hash and corpus digest (`path + NUL + file_sha256 + LF` in path order).
8. Run the independent inventory/verifier twice from fresh processes. Any disagreement leaves the candidate unadmitted and the staging area quarantined.

A transport tarball is not the corpus identity. The extracted bytes plus canonical manifest, source ledger, verifier revision, and digests are authoritative.

## 6. Global overlap audit against 6,484 existing hashes

Overlap is global and content-based. Before allocation, load the immutable baseline set of 6,484 existing hashes and any hashes assigned by an earlier accepted or provisionally frozen level. Compare every eligible candidate file by SHA-256, not by path or filename.

Classify each file exactly once as:

| Class | Meaning | Allocation effect |
|---|---|---|
| `NEW` | Hash absent from baseline and all other candidates | Eligible, subject to review and level rules |
| `DUPLICATE_EXISTING` | Hash in the 6,484 baseline or an accepted earlier level | Excluded from new capacity |
| `DUPLICATE_CANDIDATE` | Same hash appears in two new candidates | Count once; retain all provenance links |
| `HASH_COLLISION_RECHECK` | Digest match requiring byte comparison or tool anomaly | Hold until byte comparison resolves it |
| `REJECTED_CONTENT` | Generated/vendor/build/cache/binary/secret/empty/prohibited content | Excluded and reason recorded |

The audit must report source-by-source and candidate-by-candidate new counts, bytes, LOC, duplicate groups, rejected content, and largest contributions. A hash match is not resolved by renaming or relocating a file. If a candidate's useful scale depends on duplicates, copied snapshots, vendored dependencies, or generated output, kill or re-scope it rather than weakening the rule.

The overlap report is a prerequisite to allocation. It must be reproducible from the frozen baseline digest and candidate inventories; it cannot be hand-edited to meet a shortfall.

## 7. Deterministic allocation for L4, L5, and L6

Freeze the allocation rule before inspecting candidate totals. Allocation is dependency-ordered and disjoint by content hash:

1. Reproduce and lock the accepted L1–L3 hash set; do not reselect earlier levels to rescue a later level.
2. Allocate L4 from eligible `NEW` files in a predeclared stable order: source priority, source ID, then UTF-8 bytewise relative path. Include whole files until all L4 lower bounds pass.
3. Freeze the accepted L4 generation and its hash set before considering L5.
4. Allocate L5 from hashes not used by L1–L4, using the same frozen ordering and whole-file rule until all L5 lower bounds pass.
5. Freeze L5 before allocating L6.
6. Allocate L6 from hashes not used by L1–L5, using the same rule until all L6 lower bounds pass.

If source-family priority is needed, it must be declared before allocation and justified by relevance/licensing—not chosen after seeing which files fill the gap. The allocation report must record selected and unselected files, per-source contributions, observed totals, remaining unique hashes, and the rule/version that produced the result. Overshoot is recorded as observed totals; it is not trimmed arbitrarily to imitate exact requirements.

A lower-bound pass is `ADMISSION_PENDING`, not `ADMITTED`. L5 cannot open without an accepted L4 ancestor; L6 cannot open without accepted L5 evidence.

## 8. Verification and publication gates

A level may be admitted only when all of the following are true:

- source approval, license review, security review, and provenance are complete;
- all source and transport digests match the approved records;
- no eligible file overlaps the baseline or another assigned level;
- paths, file types, symlinks, UTF-8 policy, per-file hashes, bytes, and LOC checks pass;
- observed totals meet all three level minima without padding, duplication, arbitrary truncation, or transformed bytes;
- two fresh verifier runs produce identical substantive reports and digests;
- the host has enough reserved storage and the resource report is attached;
- a fan-out check proves KYC, Graphify, and CodeGraph would receive byte-identical input from the same manifest, without product output entering the corpus;
- the generation is published atomically and the rollback test passes;
- the benchmark owner signs the admission record.

Only after this gate may the status change from `BELUM TERUKUR`/`ADMISSION_PENDING` to `ADMITTED`. Even then, benchmark cells remain `BELUM TERUKUR` until the same-run benchmark evidence exists.

## 9. Storage budget and reservation

The byte minima alone are not a storage plan. Reserve for source downloads, extracted staging, canonical generations, verifier copies, manifests/logs, and rollback. At minimum, the three level minima sum to **537,600,000 bytes** (~512.7 MiB) of corpus payload if L4–L6 are disjoint and meet exactly the lower bounds; real whole-file selections may be larger. This figure is a floor, not an observed corpus size.

Before execution, compute a run-specific reservation:

```text
required_free_bytes =
  2 * estimated_source_download_bytes
+ 2 * estimated_extracted_unique_bytes
+ 2 * estimated_selected_corpus_bytes
+ rollback_generation_bytes
+ verifier_workspace_bytes
+ 20% safety margin
```

Use the larger of the formula and a contract floor of `2 * 537,600,000` bytes for selected generations plus staging overhead. Record free disk before and after each source. Refuse download/extraction when the reservation cannot be met, when compressed-to-expanded size is unknown for an archive, or when observed expansion exceeds its approved bound. Do not delete the last accepted generation to make room. Quarantine failed staging for controlled cleanup and record the deletion and recovered bytes.

## 10. Rollback, pause, and recovery

Accepted generations are immutable. Publish a candidate by atomically switching a versioned generation pointer or renaming a fully verified directory; never edit `corpus/Lx` in place. Preserve the previous accepted generation until the new generation has passed post-publication rehash and fan-out checks.

Rollback immediately when post-publication verification finds digest drift, overlap, missing files, license/security invalidation, or verifier disagreement:

1. stop acquisition and benchmark dispatch;
2. switch back to the last accepted generation atomically;
3. quarantine the bad generation and preserve its evidence;
4. invalidate every dependent level and benchmark ledger whose input digest changed;
5. mark affected results `BELUM TERUKUR`/stale rather than editing numbers;
6. append the reason, commands, exit codes, and artifact hashes to `run.log` and `STATE.md`.

Pause on `loop-pause-all`, explicit operator request, resource pressure, source outage, approval withdrawal, security alert, license uncertainty, digest mismatch, or any contract ambiguity. Resume only after rechecking HEAD, candidate digests, allocation-rule digest, verifier revision, and state-file integrity. Any change starts a new run identity.

## 11. Kill criteria

Kill a candidate and record `NO HONEST SOURCE FOUND` when any of these holds:

- the source URL, immutable revision/archive digest, boundary, or license cannot be independently verified;
- redistribution or benchmark use is prohibited or materially unclear;
- safe extraction, secret scanning, or file classification cannot be completed;
- the source is primarily generated, vendored, cached, built, copied, binary, or otherwise prohibited content;
- the candidate contributes too few globally new hashes after comparison with the 6,484 baseline and all candidates;
- it reaches a threshold only through duplication, renaming, padding, transformation, arbitrary truncation, or weakening the exclusion policy;
- two clean inventories or hash passes disagree without an explained tool/version difference;
- storage reservation, atomic publication, or tested rollback cannot be guaranteed;
- the source depends on a network endpoint or mutable branch that cannot be pinned;
- L5/L6 cannot meet their minimums from real disjoint sources after bounded discovery.

Kill the acquisition wave, not the contract. Never lower L4–L6 minima, reuse earlier hashes, duplicate L4 to make L5/L6, extrapolate benchmark timings, or replace missing evidence with estimates. Re-open only with a materially different candidate and a written review of why the prior candidate was killed.

## 12. State and reporting contract

Persist one append-only checkpoint per wave. Every report separates:

- **Measured:** downloaded digest, exact inventory, per-file hashes, overlap counts, observed totals, verifier exit codes, storage measurements, and commands;
- **Projected:** candidate capacity or source estimates not yet downloaded/verified;
- **Blocked:** missing approval, license/security evidence, capacity, ancestor, or verifier gate;
- **BELUM TERUKUR:** no authorized benchmark result for that level/run identity.

Current state remains **`BELUM TERUKUR` for L4, L5, and L6**. This document authorizes no acquisition by itself and contains no benchmark number. A future execution report must cite the candidate IDs, approval records, source/archive digests, baseline-hash digest, allocation digest, manifest/corpus digests, storage reservation, verifier results, rollback result, and final status before any level is called admitted or measured.

## References

- `docs/research/competitive-corpus-level-admission.md`
- `docs/research/corpus-shortfall-recovery-plan.md`
- `docs/research/corpus-exact-admission-audit.md`
- `docs/research/benchmark-readiness-status.md`
- `bench/competitive/levels.py`
