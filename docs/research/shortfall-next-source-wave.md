# Next source-capacity wave after the L4-first blocker

**Status:** planning / report-only. **No staged file is admitted and no benchmark is authorized by this document.**

**Baseline evidence:** the current local inventory has 6,484 unique content hashes. After the deterministic L1–L3 allocation, only 384 globally unused files remain for L4, leaving a measured L4 shortfall of 4,753 files. The external L4 staging artifact contains 12,939 files, 4,698,899 LOC, and 219,223,954 bytes with corpus digest `42ea401d462ff896a7ad56b29acfaeaeea855385e5f7394561dc4d4300c9263c`, but its independent verifier reports `STAGED_NOT_ADMITTED` (exit 2): license review, ancestor manifests, declared totals, and admission signature are missing. Its size is not usable capacity until the procedure below proves which hashes are new and admissible.

## 1. Capacity accounting: three disjoint sets

Every wave must publish three hash sets, never one aggregate total:

| Set | Meaning | May count toward the next wave? |
|---|---|---|
| `H_baseline` | Hashes in the frozen local source inventory (6,484 unique hashes), including all content already available to the prior allocation audit | No; these are not new capacity |
| `H_reserved` | Hashes reserved by accepted, immutable ancestor manifests and the deterministic L1–L3 allocation for this run | No; reservation prevents accidental reuse, even if a later path differs |
| `H_stage` | Hashes observed in the current external staging tree, after eligibility exclusions and byte-confirmed SHA-256 identity | Only `H_stage - (H_baseline ∪ H_reserved)` and only after all gates pass |

`H_reserved` must be represented by per-level manifests, not reconstructed from file counts. At present, accepted L1–L3 ancestor manifests are absent; therefore the 6,100-file L1–L3 allocation is a **reservation projection**, not admitted lineage. Until immutable ancestors exist, report both `reserved_projection` and `accepted_reserved` separately and do not silently promote one into the other.

For every staged row, classify it as exactly one of:

- `new_stage`: hash is absent from both baseline and accepted/reserved sets;
- `duplicate_baseline`: hash is in `H_baseline`;
- `duplicate_reserved`: hash is in `H_reserved` but not already labelled baseline;
- `duplicate_stage`: same hash appears more than once in this candidate set;
- `collision_needs_byte_check`: SHA-256 match requiring exact-byte comparison before identity is accepted;
- `ineligible`: empty, generated, vendor/dependency, build/cache, binary/secret, symlink escape, excluded boundary, or otherwise rejected.

A renamed path, a second checkout, a different repository, or a second source alias does not change a content hash. Count each hash once globally. Retain duplicate paths and source aliases as provenance, but never as capacity.

The usable-capacity formula is:

```text
usable_new_hashes = eligible_stage_hashes
                    - H_baseline
                    - accepted_reserved_hashes
                    - duplicate_stage_hashes
```

Also publish the conservative figure with the unresolved ancestor reservation applied:

```text
usable_after_projected_L1_L3 = eligible_stage_hashes
                               - H_baseline
                               - reserved_L1_L3_projection
                               - duplicate_stage_hashes
```

If accepted lineage later differs from the projection, invalidate the allocation and recalculate; do not choose the more favorable number retrospectively. Capacity must pass independently for files, LOC, and bytes, while file-count uniqueness remains decisive.

## 2. Candidate acquisition order

These are candidates, not available corpus inputs. Retrieval requires explicit operator approval and a bounded budget first.

| Wave tranche | Candidate | Pinned identity / license evidence already reported | Role |
|---|---|---|---|
| A | Microsoft VS Code | `03cc76c085e3c09fe1a9e679f0abe41fa8abf8f9`, MIT | First acquisition: largest projected pool and explicitly named by CodeGraph documentation |
| A | Django | `0eae0b2584ed1e13d696ae1a5d8016a5c2dc7149`, BSD-3-Clause | Independent large supplement |
| A | FastAPI | `05e6df7e906c3decba377c37548019973f40bf15`, MIT | Independent supplement |
| B (policy decision required) | ERPNext | `7f6060653f36c75f0c1823d97c3d487af4ed486a`, GPL-3.0 | Potentially large, but do not retrieve/count until GPL use and redistribution boundaries are approved |
| C supplements | Excalidraw, Alamofire, Tokio, OkHttp, Gin | Pinned revisions and reported licenses are recorded in `external-corpus-source-options.md` | Use only if tranche A leaves a measured deficit or its overlap/eligibility is poor |

The order is a retrieval priority, not a selection decision. Freeze source boundaries, exclusions, and allocation order before inspecting post-deduplication totals. Do not select files because they fit a target.

## 3. Required per-candidate evidence and gates

Each approved candidate gets a new immutable staging generation outside canonical corpus directories. The acquisition ledger must bind:

1. official URL, immutable commit/archive digest, declared subpath, retrieval timestamp, tool version, and source rationale;
2. source license identifier and full license/NOTICE evidence, obligations, redistribution boundary, and an attributable independent review decision;
3. exact exclusion policy and an inventory of eligible whole files with canonical path, source ID, SHA-256, bytes, newline LOC, and file type;
4. source tree digest and candidate manifest digest;
5. global overlap output against `H_baseline`, `H_reserved` (both accepted and projected, labelled), and all other candidate generations;
6. anti-padding/security results: no empty or synthetic/padded content, generated/vendor/build/cache trees, secrets, prohibited binaries, symlink escapes, or unexplained boundary changes;
7. two fresh-process inventory/verifier runs with byte-identical substantive JSON, exit codes, totals, classifications, and digests.

A candidate may be marked `MEASURED_SHORT` when reproducible but below the remaining minima. It is `BLOCKED` when any identity, license, overlap, security, or verifier evidence is absent. It is not `ADMISSION_PENDING` merely because its raw file count looks sufficient.

## 4. L4-first allocation and admission gate

1. Freeze baseline HEAD, source-selection digest, verifier revision, level minima, exclusion policy, and the run ID.
2. Establish accepted immutable L1–L3 manifests. If they cannot be produced, retain the projected reservation separately and keep L4 blocked.
3. Inventory approved candidates twice; compute `new_stage` against both baseline and reservations before allocation.
4. Allocate L4 from the globally new eligible set using a deterministic `(source_id, relative_path)` order. Require at least **5,137 unique files**, **2,117,598 LOC**, and **76,800,000 bytes** after exclusions and overlap. Lower-bound overshoot must be recorded as observed totals, never called exact.
5. Bind L4 to accepted ancestor digests, complete independent provenance/license/anti-padding/security review, and an owner signature over the final manifest and corpus digest.
6. Publish a fresh generation atomically, retain the previous generation, exercise rollback, and run the independent verifier twice. Only then can status become `ADMITTED`; otherwise retain `STAGED_NOT_ADMITTED` / `BLOCKED` / `BELUM TERUKUR` as applicable.

L5 and L6 are not fallback destinations for an L4 failure. After L4 admission, repeat the same accounting with accepted L4 in `H_reserved`: L5 needs 10,274 globally new eligible files and an accepted L4 ancestor; L6 needs 20,548 and an accepted L5 ancestor.

## 5. Retry, pause, and kill criteria

**Retry only** when the failure is transient and identity-preserving: network interruption, rate limit, resumable fetch failure, or a tool crash with no published artifact. Retry the same pinned revision with exponential backoff, at most three attempts per command and one bounded candidate-wave budget. Rehash from scratch after recovery; never reuse a partial inventory as evidence.

**Pause and preserve state** on operator `loop-pause-all`, resource pressure, source outage, verifier disagreement, changed HEAD/revision, contract ambiguity, or any digest change. Quarantine incomplete staging, leave accepted generations untouched, record command/exit code/artifact hashes and the next action, and resume only after rechecking all identities.

**Kill the candidate/wave** and record `NO HONEST SOURCE FOUND` when:

- the pinned URL, revision, source boundary, license, or obligations cannot be independently verified;
- overlap cannot be resolved, fresh inventories disagree without an explained tool/version difference, or the candidate's useful count depends on aliases/duplicates;
- meaningful capacity depends on generated, padded, transformed, truncated, vendored, cached, secret, empty, or prohibited content;
- it passes bytes/LOC but fails the globally unique file-count requirement;
- the only route to a pass weakens provenance, license, anti-padding, ancestor, signature, or no-reuse gates;
- the approved retrieval budget is exhausted without a reproducible candidate, or rollback/publication cannot preserve the last accepted generation.

A killed candidate does not relax minima or authorize the staged corpus. Re-open only with a materially different pinned source and a written reason.

## 6. Required wave ledger and honest status

Persist `candidate_id`, source/revision, baseline digest, accepted and projected reservation digests, eligible/new/duplicate/ineligible counts, LOC/bytes, per-gate decisions, verifier outputs and exit codes, retry count, kill/pause reason, next action, and all artifact hashes. Report separately:

- **Measured:** independently rehashed, eligible, globally new values;
- **Projected:** API/tree estimates or unverified staged totals;
- **Blocked:** missing gates or insufficient unique capacity;
- **Not measured:** benchmark cells with no admitted corpus.

The current conclusion remains: the 12,939-file artifact is staged evidence only, not admitted. No claim is made that it supplies 12,939 usable new hashes, closes the 4,753-file L4 shortfall, or authorizes benchmarking. Until the gates above pass, L4–L6 remain `BLOCKED` / `BELUM TERUKUR`.
