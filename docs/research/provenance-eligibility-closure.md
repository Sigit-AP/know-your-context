# Pinned-source provenance and eligibility closure

**Run:** `20261123-provenance-eligibility-closure`  
**Scope:** the seven pinned sources in `bench/competitive/corpus/canonical-inventory.json`.  
**Mode:** read-only independent review. No inventory, source checkout, corpus, benchmark,
or admission artifact was modified.

## Exact status

**Overall: BLOCKED / NOT ELIGIBLE FOR ADMISSION.**

The seven Git pins and their local trees validate, and each source has an independently
observed official remote and at least one committed license evidence path. The canonical
inventory still omits `url`, `license`, `rationale`, and `eligibility_policy` for every
source. Those missing fields are not backfilled here: this document is review evidence,
not an inventory amendment. Eligibility therefore remains `NOT_REVIEWED`/`BLOCKED` for
all seven until an independent reviewer accepts source-specific license scope, rationale,
and policy records and the canonical inventory is changed in a separate reviewed step.

## Source records

`remote_url` is the `origin` URL observed with Git; it is not inferred from the source
name. `license_evidence_path` is a path in the pinned checkout. A path proves that a
license file exists; it does not by itself prove that every file in the tree has the same
license. `license_status` is consequently conservative.

| Source | Official remote URL | Pinned commit | License evidence path(s) | Observed license evidence | Rationale record | Eligibility record |
|---|---|---|---|---|---|---|
| `graphify` | `https://github.com/Graphify-Labs/graphify` | `10130e79ed9caf8f60d998073e097531eaa1a395` | `/root/src/graphify/LICENSE`; `/root/src/graphify/LICENSE-MIT`; `/root/src/graphify/NOTICE` | Apache-2.0 text and MIT text are present; NOTICE is present. **Scope review required.** | **MISSING in canonical inventory.** Candidate rationale can only be proposed: pinned real Git tree, selected as a source pool member; owner approval/evidence is absent. | **BLOCKED / NOT_REVIEWED.** Must resolve license scope and approve the explicit exclusion policy below before admission. |
| `codegraph` | `https://github.com/colbymchenry/codegraph` | `c30696703dcc01814d2531e24481fcbdd33572f7` | `/root/src/codegraph/LICENSE` | MIT text is present. **Tree-wide scope review required**; no conclusion is made for vendored/generated files. | **MISSING in canonical inventory.** Only the observed fact that it is a pinned source-pool member is recorded here. | **BLOCKED / NOT_REVIEWED.** No admission until scope and exclusions are reviewed. |
| `headroom` | `https://github.com/headroomlabs-ai/headroom` | `df11f2749862a0090db11f7fca3e7dc42a75b612` | `/root/src/headroom/LICENSE`; `/root/src/headroom/NOTICE` | Apache-2.0 text and NOTICE are present. **Scope review required.** | **MISSING in canonical inventory.** No source-owner rationale record was found. | **BLOCKED / NOT_REVIEWED.** No admission until scope and exclusions are reviewed. |
| `pm-skills` | `https://github.com/phuryn/pm-skills` | `07b34f64ee828df08953f505b7f747aef85ae7c6` | `/root/src/pm-skills/LICENSE` | MIT text is present. **Tree-wide scope review required.** | **MISSING in canonical inventory.** No source-owner rationale record was found. | **BLOCKED / NOT_REVIEWED.** No admission until scope and exclusions are reviewed. |
| `rtk` | `https://github.com/rtk-ai/rtk` | `f16becacd2f40616839333b3e0e281e40a0bc823` | `/root/src/rtk/LICENSE`; `/root/src/rtk/engine/LICENSE`; `/root/src/rtk/proxy/LICENSE` | Root Apache-2.0 text; engine/proxy Business Source License 1.1 text. **Mixed-license scope review required.** | **MISSING in canonical inventory.** No source-owner rationale record was found. | **BLOCKED / NOT_REVIEWED.** Mixed licensing prevents an unqualified admission decision. |
| `skills` | `https://github.com/mattpocock/skills` | `49dd158d1076134a641b33efb035946536778336` | `/root/src/skills/LICENSE` | MIT text is present. **Tree-wide scope review required.** | **MISSING in canonical inventory.** No source-owner rationale record was found. | **BLOCKED / NOT_REVIEWED.** No admission until scope and exclusions are reviewed. |
| `superpowers` | `https://github.com/obra/superpowers` | `bb92a77741419a4ab5f06e711a283343f1ada0c3` | `/root/src/superpowers/LICENSE` | MIT text is present. **Tree-wide scope review required.** | **MISSING in canonical inventory.** No source-owner rationale record was found. | **BLOCKED / NOT_REVIEWED.** No admission until scope and exclusions are reviewed. |

### What is and is not established

- Established: each local checkout is clean, its `origin` URL is recorded above, its
  `HEAD` equals the canonical pinned commit, and the canonical pin verifier reports all
  seven source rows `PASS`.
- Established: the listed license files exist in the pinned trees and their opening text
  identifies the license families shown above.
- Not established: that a root license covers every tracked file, that third-party or
  vendored files are redistributable, or that a source owner approved this benchmark use.
- Not established: a source-specific rationale, eligibility decision, license reviewer,
  approval identity, ancestor manifest, or admission signature. These remain missing;
  no value is invented here.

## Exclusion policy for a future admission review

This is the proposed fail-closed policy to review and then record in the canonical
admission metadata; it is **not yet an accepted eligibility record**:

1. Admit only files reachable from the pinned commit and within the declared repository
   root. Use committed regular files; do not admit worktree additions.
2. Exclude empty files, generated/build outputs, caches, dependency/vendor trees, product
   artifacts, reports, ledgers, indexes, and files whose license/provenance cannot be
   established. Record every exclusion with source, relative path, reason, and hash.
3. Do not assume a root `LICENSE` covers nested material. For each selected file, resolve
   the nearest applicable license/NOTICE evidence or mark the file `INELIGIBLE_LICENSE_UNKNOWN`.
4. For mixed-license sources, review each selected subtree separately. In particular,
   RTK files under `engine/` and `proxy/` cannot be treated as Apache-2.0 merely because
   the repository root has an Apache license.
5. Reject duplicate content globally by SHA-256 plus byte comparison on collision; a
   renamed or copied file does not create eligible capacity.
6. Reject files with missing source path, pinned revision, file hash, license evidence,
   or exclusion decision. Do not use synthetic padding, truncation, concatenation, or
   duplication to satisfy a level.
7. Require a reviewed source record containing: `source_id`, official remote URL,
   pinned commit, tree hash, license evidence paths, license scope decision, rationale,
   exclusion policy/version, eligibility status, reviewer, and review timestamp. Require
   ancestor manifests and an admission signature before promotion.

Until this policy is reviewed and applied per file, the correct status is `BLOCKED`, not
`ELIGIBLE`.

## Reproduction commands and exact results

All commands below were run from `/root/know-your-context` on 2026-11-23 UTC. The source
repositories were read only. Exit codes are recorded explicitly.

```bash
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  bench/competitive/corpus/canonical-inventory.json --validate
# exit 0
# status PASS; source rows: graphify PASS, codegraph PASS, headroom PASS,
# pm-skills PASS, rtk PASS, skills PASS, superpowers PASS

for r in graphify codegraph headroom pm-skills rtk skills superpowers; do
  git -C /root/src/$r remote get-url origin
  git -C /root/src/$r rev-parse HEAD
  git -C /root/src/$r status --porcelain=v1
  git -C /root/src/$r cat-file -e HEAD:LICENSE
 done
# exit 0 for the loop; all seven worktrees clean; all seven root LICENSE paths exist

sha256sum bench/competitive/corpus/canonical-inventory.json
# 0fa06d9f7fe26425a83e2bf0b27fa6c93cfa7d3b8dd7d23ab4aa8ac619b1e18e
```

The field audit was also run against the canonical inventory and returned `MISSING` for
`url`, `license`, `rationale`, `eligibility_policy`, and `eligibility` on all seven
records. This worker did not alter the inventory. **Concurrent-work warning:** the final
read observed digest `7efa7d314501e6fe3db19bb89a5f08221cb00917ff0ca00def71d379f8599670`,
with L4–L6 requirements and `requirements_binding` newly present. The seven source rows
still omit these provenance/eligibility fields. The verifier result above applies to the
initial digest; it must not be represented as a verification of the later bytes. Coordinate
that concurrent metadata change and reverify before accepting any inventory generation.

## Closure decision

| Gate | Result | Evidence |
|---|---|---|
| Official remote URL | PASS, independently observed for 7/7 | `git remote get-url origin`; table above |
| Pinned commit/tree identity | PASS, 7/7 | canonical validator exit 0; inventory SHA above |
| License evidence path exists | PASS, at least one path for 7/7 | `git cat-file -e`; table above |
| License scope and redistributability | BLOCKED | mixed/unknown subtree scope; no file-level review |
| Rationale | BLOCKED | missing in canonical inventory for 7/7 |
| Exclusion policy | PROPOSED, NOT ACCEPTED | policy section above; no inventory change |
| Eligibility record | BLOCKED / NOT_REVIEWED | no reviewed status, reviewer, timestamp, ancestor, or signature |
| Admission | BLOCKED | fail closed; do not materialize or benchmark |

**Next permitted step:** an independent reviewer may review this report and separately
prepare a narrowly scoped inventory metadata change. Until that review is complete, do not
alter the canonical inventory, allocate L4, publish an admitted generation, or run the
benchmark.
