# External acquisition verifier checklist

This is an independent, cheap contract check for external acquisition artifacts. It does not download sources, alter corpus gates, or produce benchmark results. A failed item is fail-closed.

## Required evidence per source

- [ ] **Pinned commit:** immutable 40-character Git commit, or immutable archive SHA256; mutable branches/tags are not evidence.
- [ ] **Official remote:** canonical upstream repository URL is recorded and independently matches the source identity.
- [ ] **License record:** SPDX/license identifier, authoritative license URL or text, review decision, and obligations are recorded. Unknown or non-redistributable means blocked.
- [ ] **Per-file SHA256:** every admitted regular file records normalized relative path, lowercase SHA256, exact bytes, and LOC/counting rule. Rehash materialized bytes.
- [ ] **Overlap exclusion:** compare hashes globally against the existing corpus and every earlier level; exclude existing, candidate-duplicate, generated, vendor, cache, empty, secret, and prohibited content. Renaming does not make overlap new.
- [ ] **Exact observed totals:** record computed file count, LOC, and bytes separately from requested minima. `exact: true` is permitted only when totals equal an exact contract; lower-bound overshoot must remain explicit.
- [ ] **No padding/duplication:** reject repeated content, copied snapshots, synthetic files, row multiplication, arbitrary truncation, concatenation, or transformed bytes. Whole real files only.

## Publication and recovery

- [ ] **Atomic staging:** enumerate, hash, verify, and write a fresh staging generation; publish only with one atomic directory/pointer switch. Never edit an accepted generation in place.
- [ ] **Rollback:** retain the previous accepted generation, inject/observe a publication failure, restore it atomically, quarantine the failed generation, and preserve the evidence/log.
- [ ] Run two fresh verifier passes and require identical substantive manifests, totals, and corpus digest before admission.

## L4/L5/L6 status semantics

- `BELUM TERUKUR` means no valid same-run benchmark result exists. Acquisition or a preflight probe never changes it.
- `ADMISSION_PENDING` means artifacts may meet lower bounds but provenance, overlap, verifier, publication, or owner approval is incomplete. It is not admitted and cannot feed a benchmark.
- `ADMITTED` means the level has passed the complete artifact gate; it still is not measured until a benchmark run produces raw output and exit evidence.
- L5 requires a frozen accepted L4 ancestor and globally new content; L6 requires frozen accepted L5 evidence and globally new content. A missing ancestor or shortfall remains blocked/BELUM TERUKUR.
- Never replace a shortfall with duplicate repositories, generated padding, estimated totals, or copied benchmark numbers. Do not weaken existing gates to make a status advance.

## Minimum artifact record

```text
source_id, official_remote, pinned_commit_or_archive_sha256
license_record, boundary, exclusion_policy
file path, file sha256, bytes, LOC rule (for every file)
overlap report, exact observed totals, corpus digest
staging generation, atomic publication result, rollback result
verifier revision, verifier run 1 + run 2, owner decision, status
```

This checklist is evidence-only. It authorizes no download and does not claim that L4, L5, or L6 is admitted or measured.
