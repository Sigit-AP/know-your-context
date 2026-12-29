# T2 provenance and license closure review

**Run:** `20261123-t2-provenance-license-closure`  
**Scope:** the seven sources in `bench/competitive/corpus/canonical-inventory.json`.  
**Evidence rule:** official Git remotes, the pinned commits, and exact committed license paths
were inspected. A license file is evidence of text at that path; it is not approval that the
whole tree is redistributable. No source is admitted or approved by this review.

## Decision

**Overall: BLOCKED.** The canonical inventory has 28 missing review fields (seven sources ×
`url`, `license`, `rationale`, and `eligibility_policy`). No source has a reviewed eligibility
record, reviewer, timestamp, file/subtree scope decision, ancestor manifest, or admission
signature. Therefore no source is `ELIGIBLE` for allocation. `REVIEW_REQUIRED` below describes
an unresolved license-scope question; the allocation classification is `BLOCKED` until it is
closed.

| Source | Official remote observed from `origin` | Pinned commit | Exact committed license evidence | Scope finding | Allocation classification |
|---|---|---|---|---|---|
| `graphify` | `https://github.com/Graphify-Labs/graphify` | `10130e79ed9caf8f60d998073e097531eaa1a395` | `/root/src/graphify/LICENSE`; `/root/src/graphify/LICENSE-MIT`; `/root/src/graphify/NOTICE` | **REVIEW_REQUIRED:** Apache-2.0 and MIT texts coexist; applicable scope and NOTICE obligations are not mapped per selected file. | **BLOCKED** |
| `codegraph` | `https://github.com/colbymchenry/codegraph` | `c30696703dcc01814d2531e24481fcbdd33572f7` | `/root/src/codegraph/LICENSE`; nested `/root/src/codegraph/codegraph-kernel/grammars/dart/LICENSE`, `lua/LICENSE`, `scala/LICENSE`, `swift/LICENSE` | **REVIEW_REQUIRED:** nested grammar license files are separate evidence; root MIT cannot be assumed to cover them or other vendored/generated material. | **BLOCKED** |
| `headroom` | `https://github.com/headroomlabs-ai/headroom` | `df11f2749862a0090db11f7fca3e7dc42a75b612` | `/root/src/headroom/LICENSE`; `/root/src/headroom/NOTICE`; `/root/src/headroom/plugins/headroom-oauth2/LICENSE` | **REVIEW_REQUIRED:** plugin and NOTICE scope must be resolved per selected subtree; no blanket root-license conclusion. | **BLOCKED** |
| `pm-skills` | `https://github.com/phuryn/pm-skills` | `07b34f64ee828df08953f505b7f747aef85ae7c6` | `/root/src/pm-skills/LICENSE` | **REVIEW_REQUIRED:** root MIT evidence exists, but selected-file scope, third-party material, and exclusions are not independently reviewed. | **BLOCKED** |
| `rtk` | `https://github.com/rtk-ai/rtk` | `f16becacd2f40616839333b3e0e281e40a0bc823` | `/root/src/rtk/LICENSE`; `/root/src/rtk/engine/LICENSE`; `/root/src/rtk/proxy/LICENSE` | **REVIEW_REQUIRED / MIXED:** root is Apache-2.0. `engine/` is Business Source License 1.1 for `rtk-engine`; `proxy/` is Business Source License 1.1 for `rtk-proxy`. Their additional grants allow free production use in the stated binaries, prohibit paid/hosted third-party offerings, and change to Apache-2.0 on **2030-09-09**. These subtrees must not be treated as Apache-2.0 by inheritance. | **BLOCKED** |
| `skills` | `https://github.com/mattpocock/skills` | `49dd158d1076134a641b33efb035946536778336` | `/root/src/skills/LICENSE` | **REVIEW_REQUIRED:** root MIT evidence exists, but selected-file scope and exclusions are not independently reviewed. | **BLOCKED** |
| `superpowers` | `https://github.com/obra/superpowers` | `bb92a77741419a4ab5f06e711a283343f1ada0c3` | `/root/src/superpowers/LICENSE` | **REVIEW_REQUIRED:** root MIT evidence exists, but selected-file scope and exclusions are not independently reviewed. | **BLOCKED** |

`ELIGIBLE`: **none**. `REVIEW_REQUIRED`: all seven have unresolved scope review. `BLOCKED`:
all seven, because missing canonical review metadata and unresolved scope fail closed.

## RTK BSL 1.1 boundary

The exact committed files state different licensed works. `/root/src/rtk/engine/LICENSE`
names `rtk-engine`; `/root/src/rtk/proxy/LICENSE` names `rtk-proxy`. Both identify RTK AI
Labs as licensor, provide a production-use grant in the described binaries, prohibit making
the work or a derivative available to third parties as a paid or hosted product/service, and
name Apache-2.0 as the change license on 2030-09-09. This review does not decide whether a
benchmark corpus copy is permitted under those terms. Until a reviewer maps each selected
file to the applicable BSL grant and confirms the intended use, RTK engine/proxy files are
not allocatable. Root `/root/src/rtk/LICENSE` does not erase the nested BSL boundary.

## Mixed-license handling rule

For every source, allocation must use committed regular files only and record a per-file or
per-subtree license decision. Nested license/NOTICE files, vendored dependencies, generated
outputs, build products, caches, and files with unknown provenance are excluded or explicitly
reviewed. A root license alone never establishes eligibility. Duplicate-content exclusion is
global and independent of license review.

## Evidence and reproduction

The source identity check used the official `origin`, `git rev-parse HEAD`, and committed
license paths at the pinned revisions. The canonical inventory validator was run twice and
returned `PASS` with exit 0 for all seven pins; that proves identity only, not license approval.
The live inventory remains unchanged and still lacks the 28 review fields. The source-selection
record remains `status: admission_pending`, `executable: false`; it is not an allocation input.

Required closure evidence before any allocation:

1. Add reviewed `url`, license identifier/text paths, source rationale, and policy to each
   canonical source record in a separate reviewed inventory change.
2. Map the selected files/subtrees and exclusions, including Graphify's Apache/MIT split,
   CodeGraph grammar licenses, Headroom plugin license, and RTK engine/proxy BSL boundaries.
3. Record reviewer, timestamp, review decision, ancestor manifests, per-file hashes, and an
   admission signature. Re-run the canonical validator and allocation verifier afterward.

Until all three are present, missing review **blocks allocation** and benchmark execution.
