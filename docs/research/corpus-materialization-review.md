# Independent Corpus Materialization Review

**Review date:** 2026-11-22 UTC  
**Repository HEAD observed:** `4064f32e9e79abe3ca0e9195f4373511894faf60`  
**Scope:** materialization evidence and admission readiness only. No corpus was generated, no source was modified, and no benchmark was run.

## Decision

**Not admitted. L1–L6 remain `BELUM TERUKUR` / blocked.** The source inventory indicates that an honest L1–L4 selection may be possible from pinned `/root/src` repositories, subject to the checks below. L5/L6 are not supportable from the currently inventoried seven repositories: they are short by 3,483 and 13,757 files respectively before content deduplication. No level has a canonical `corpus/Lx/manifest.json` plus materialized `corpus/Lx/` tree in this checkout.

The existing `bench/corpus/` and `bench/codebase/` inputs are separate legacy fixtures, not proof that the L1–L6 contracts have been materialized. The builder's four unit tests pass, but they exercise tiny temporary inputs and do not constitute level admission.

## Contract thresholds

| Level | Files (minimum) | LOC (minimum) | Bytes (minimum) | Current status |
|---|---:|---:|---:|---|
| L1 | 100 | 5,843 | 400,000 | **BLOCKED** — manifest/tree absent |
| L2 | 1,000 | 58,295 | 4,000,000 | **BLOCKED** — manifest/tree absent |
| L3 | 5,000 | 294,082 | 20,000,000 | **BLOCKED** — manifest/tree absent |
| L4 | 5,137 | 2,117,598 | 76,800,000 | **BLOCKED** — manifest/tree absent |
| L5 | 10,274 | 4,235,196 | 153,600,000 | **BLOCKED** — absent and current inventory cannot supply file minimum |
| L6 | 20,548 | 8,470,392 | 307,200,000 | **BLOCKED** — absent and current inventory cannot supply file minimum |

## Independent checklist

Status meanings: **PASS** means directly evidenced by the current implementation/tests; **PARTIAL** means a narrow part is present but the admission proof is incomplete; **BLOCKED** means required artifacts or capability are absent; **NOT VERIFIED** means no independent evidence was found.

### 1. Source identity and provenance

- [ ] **BLOCKED — per-source identity is complete.** Record repository URL or immutable archive digest, exact commit/archive identity, declared subpath, license, retrieval metadata, and source-selection rationale. The builder records local path and Git HEAD for directories, and archive SHA-256 for archive inputs, but not URL/license/selection record; a non-Git directory is represented as `not-a-git-source`.
- [ ] **PARTIAL — source file inventory is constrained.** Git source enumeration is documented in the source-map review, but `materialize_corpus()` recursively includes every regular file in a directory; it does not itself enforce tracked-only files, generated/vendor/build/cache exclusions, symlink rejection, or license policy.
- [ ] **PASS at unit level; NOT VERIFIED for real levels — immutable source selection.** Builder tests prove deterministic ordering and duplicate source-path rejection. No frozen L1–L4 selection record has been materialized and independently reviewed.

### 2. Exact count, LOC, and bytes

- [ ] **PASS at builder unit level — exact totals.** The builder computes file count, `splitlines()` LOC, and byte sum, then requires equality with the supplied requirements; `tests/competitive/test_corpus_builder.py` passes 4/4.
- [ ] **BLOCKED — exact level totals.** No L1–L6 manifest/tree exists, so the contract thresholds cannot be reconciled against materialized bytes.
- [ ] **PARTIAL — LOC method.** The implementation uses `len(data.splitlines())`, while the admission plan requires the declared counting tool, version, command, and fail-closed behavior to be recorded in the manifest. The manifest currently records only per-file `loc`, with no counter identity or command.
- [ ] **NOT VERIFIED — independent inventory.** Admission requires a second fresh-process inventory whose totals match the manifest and tree. No such real-corpus run exists.

### 3. Per-file hashes and corpus digest

- [ ] **PASS at builder unit level — per-file SHA-256.** Each entry records SHA-256 and byte count, and the copied bytes are sourced from the entry data.
- [ ] **PARTIAL — source/archive identity hashes.** Archive inputs record an archive SHA-256; directory inputs do not receive a full source-tree digest. Manifest schema does not record a canonical manifest digest or corpus digest.
- [ ] **BLOCKED — accepted digest set.** No canonical L1–L6 manifest hash, corpus digest, or admission ledger entry exists.
- [ ] **NOT VERIFIED — rehash after publication.** There is no exercised proof that an independently reopened published tree rehashes to the manifest and digest.

### 4. Duplicate, empty, and padding rejection

- [ ] **PASS at unit level — empty files.** The builder rejects zero-byte files; the corresponding test passes.
- [ ] **PASS at unit level — duplicate content.** It rejects repeated SHA-256 content across selected inputs; the corresponding test passes.
- [ ] **PASS at unit level — simple padding.** It rejects a file containing three or more identical non-empty lines; the corresponding test passes.
- [ ] **PARTIAL — anti-padding policy.** The current heuristic is not the full admission policy: it does not independently reject comment-only files, generated/vendor/build/cache content, copied snapshots, arbitrary truncation, language mismatch, or unconsumed manifest entries. These require verifier evidence on the real staged corpus.
- [ ] **NOT VERIFIED — duplicate policy across all levels.** No global L1–L6 content-hash scan exists because no levels are materialized. If levels are required to be disjoint, hashes must be checked across levels, not only within one builder call.

### 5. One identical corpus delivered to all three products

- [ ] **PARTIAL — shared-input rule is documented.** Provenance review requires one manifest and byte-identical copies for KYC, Graphify, and CodeGraph; adapters must write outside the input tree.
- [ ] **BLOCKED — actual L1–L6 fan-out.** No accepted L1–L6 tree has been copied to all three product adapters and rehashed. Existing legacy ledgers/fixtures are not evidence for the missing level contracts.
- [ ] **NOT VERIFIED — adapter isolation.** No independent check proves that adapters did not alter input bytes or consume product-generated outputs.
- [ ] **Required proof:** freeze one corpus ID and manifest, copy to three clean adapter trees, compare every path and SHA-256 against the canonical manifest, and record product/input-tree digests before each run.

### 6. Atomic publication and rollback

- [ ] **PASS at narrow publication level — staging then rename.** The builder writes to a temporary sibling and uses `os.replace()` only after files and manifest are written.
- [ ] **BLOCKED — rollback safety.** If a destination exists, the builder calls `shutil.rmtree(destination)` before `os.replace()`. A publication failure after deletion cannot restore the prior accepted generation. The admission plan requires the prior generation to remain untouched on failure and a tested restore/quarantine path on post-publication drift.
- [ ] **NOT VERIFIED — crash/interruption behavior.** No injected failure test proves that a partial staging tree is quarantined and the prior accepted generation remains byte-identical.
- [ ] **Required proof:** publish immutable generation directories, atomically switch a pointer or directory name only after independent verification, inject failures before/after the switch, and verify old-generation restoration plus stale-result invalidation.

### 7. Separate competitor ledgers

- [ ] **PASS at manifest-schema level — separate opponent paths.** `bench/competitive/verifier.py` requires `graphify` and `codegraph` ledger keys, distinct non-empty paths, and rejects duplicate paths.
- [ ] **PARTIAL — KYC separation.** The verifier's `ledgers` object intentionally names only the two competitor ledgers; KYC is the root run identity/cell producer. The final run must still retain a separately identifiable KYC raw ledger and must not merge opponent denominators or figures.
- [ ] **BLOCKED — current materialization-bound ledgers.** No new L1–L6 run identity can be admitted because the corpus manifest/tree and fan-out proof are absent. Historical ledgers cannot cure that gap.
- [ ] **Required proof:** keep independent Graphify and CodeGraph raw ledgers, a distinct KYC ledger, run IDs, commands, exit codes, raw-output hashes, and corpus-manifest ID; compute pairwise verdicts without pooling or transferring figures.

## Required admission evidence before any benchmark

1. A reviewed source-selection ledger with URL, immutable revision/archive digest, subpath, license, exclusions, and rationale.
2. A staged manifest for each admitted level with sorted canonical paths, per-file SHA-256, bytes, LOC, language, source identity, counting-tool/version/command, canonical manifest hash, and corpus digest.
3. Fresh-process verifier output proving exact count/LOC/bytes, path/type safety, duplicate/empty/padding rejection, and no generated or artificial padding.
4. An independent second inventory with byte-identical results.
5. A real fan-out proof showing the same corpus digest and every per-file hash for KYC, Graphify, and CodeGraph.
6. Atomic publication and rollback/crash tests with the prior accepted generation preserved on every failed attempt.
7. Separate KYC, Graphify, and CodeGraph ledgers tied to the same run identity and corpus ID.
8. Only after items 1–7 pass: mark L1–L4 `ADMITTED` if thresholds pass. Keep L5/L6 `BELUM TERUKUR` until additional real, immutable sources satisfy their file minima; never duplicate or extrapolate L4.

## Verification performed for this review

| Check | Result |
|---|---|
| `.venv/bin/pytest tests/competitive/test_corpus_builder.py -q` | **PASS — 4 passed** |
| L1–L6 canonical manifests/materialized trees present | **FAIL — absent** |
| Current source inventory supports L1–L4 | **Potentially, subject to selection and full audit; not admission evidence** |
| Current source inventory supports L5/L6 | **FAIL — insufficient files before deduplication** |
| Benchmark run | **Not run** |
| Source/corpus modifications by this review | **None** |

**Reviewer conclusion:** the checklist is not a sign-off. The current implementation has useful unit-level guards, but the missing manifests, incomplete provenance fields, absent independent rehash/fan-out evidence, unsafe replacement rollback path, and unavailable L5/L6 source scale are blockers to materialization and to any benchmark claim.
