# Owner decision packet: competitive benchmark sources

**Purpose:** provide the source-by-source evidence and questions an identified owner/legal reviewer must decide before any source is used in the internal competitive benchmark. This packet is evidence and a decision form; it is **not** an approval and does not decide for the owner.

**Current default:** `BLOCKED` / `REVIEW_REQUIRED` for every row. No source is eligible for copying, corpus allocation, redistribution, or benchmark execution until the owner completes the required fields for the exact selected files/subtrees. Internal-only intent does not waive license terms or attribution obligations.

## How to use this packet

1. Review the exact pinned revision and selected file/subtree scope, not a repository name or root license by assumption.
2. Complete one decision record per row. A decision applies only to the stated scope and intended use.
3. Record exclusions and all nested `LICENSE`, `NOTICE`, vendored, generated, and unknown-provenance material.
4. Treat a missing, ambiguous, contradictory, or unsigned field as incomplete. Incomplete records remain `BLOCKED`; they must not be inferred as approval.
5. After an affirmative decision, independently update the canonical inventory and admission manifest; this packet alone never promotes a source to `ELIGIBLE`.

## Source/subtree decision matrix

| ID / exact scope | Pinned source evidence | License evidence and scope question | Intended internal benchmark use (proposed, not approved) | Restrictions and risks to resolve | Default outcome |
|---|---|---|---|---|---|
| `graphify` — selected tracked files under `/root/src/graphify` | `https://github.com/Graphify-Labs/graphify`; commit `10130e79ed9caf8f60d998073e097531eaa1a395`; tree SHA-256 `fb80f2b6d33d8dc3657c6991db1b281b9ae426b93fee863df560b6509105095b` | `/root/src/graphify/LICENSE`, `LICENSE-MIT`, `NOTICE`; Apache-2.0 and MIT texts coexist. Map each selected file to the applicable text and NOTICE obligations. | Copy or materialize selected whole source files as a private, reproducible corpus; run deterministic, internal comparison queries. No publication or redistribution is presumed. | Dual-license choice may be file/component-specific; NOTICE and attribution may be required; repository identity does not establish permission for every subtree. | **BLOCKED / REVIEW_REQUIRED** |
| `codegraph` — selected tracked files under `/root/src/codegraph` | `https://github.com/colbymchenry/codegraph`; commit `c30696703dcc01814d2531e24481fcbdd33572f7`; tree SHA-256 `fe5f1c917e9bf4da6d5f620b36d43519a013cdb9e07770c42a6405c44cbbabe6` | Root `/root/src/codegraph/LICENSE`; nested grammar licenses at `codegraph-kernel/grammars/{dart,lua,scala,swift}/LICENSE`. Root MIT cannot be assumed to cover nested grammars, vendored, or generated files. | Use only owner-approved whole files for an internal code-intelligence benchmark and retain source/revision/hash provenance. | Mixed component licensing; grammar and generated/vendor provenance; attribution and redistribution boundaries; exclude anything not mapped. | **BLOCKED / REVIEW_REQUIRED** |
| `headroom` — selected tracked files under `/root/src/headroom` | `https://github.com/headroomlabs-ai/headroom`; commit `df11f2749862a0090db11f7fca3e7dc42a75b612`; tree SHA-256 `ca626a2c9bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247f` | `/root/src/headroom/LICENSE`, `NOTICE`, and `plugins/headroom-oauth2/LICENSE`. Resolve plugin scope and NOTICE obligations per selected subtree. | Materialize approved files for private, internal benchmark comparison only; preserve plugin boundaries and provenance. | Plugin may have separate terms; NOTICE attribution; third-party/generated content; no blanket root-license conclusion. | **BLOCKED / REVIEW_REQUIRED** |
| `pm-skills` — selected tracked files under `/root/src/pm-skills` | `https://github.com/phuryn/pm-skills`; commit `07b34f64ee828df08953f505b7f747aef85ae7c6`; tree SHA-256 `37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247f` | `/root/src/pm-skills/LICENSE` (MIT evidence). Confirm that the proposed selected files are within its scope and identify third-party or generated material. | Use approved whole files as internal benchmark inputs, with attribution and immutable provenance retained. | MIT notice/attribution obligations; scope of docs/assets and third-party content; no approval for files outside the reviewed selection. | **BLOCKED / REVIEW_REQUIRED** |
| `rtk` root — only files explicitly selected outside restricted subtrees | `https://github.com/rtk-ai/rtk`; commit `f16becacd2f40616839333b3e0e281e40a0bc823`; tree SHA-256 `e9bc5cf7ac94840bb03acbff6fc4182ec26925d93dc719f8132e0c2a3b9da084` | Root `/root/src/rtk/LICENSE` is Apache-2.0, but `/engine/LICENSE` and `/proxy/LICENSE` are separate evidence and must be excluded or decided separately. | If approved, use only the named root-scope files in a private internal benchmark; do not silently include engine/proxy. | Combined distribution risk; nested BSL components; root Apache-2.0 does not erase nested boundaries; attribution and NOTICE obligations require mapping. | **BLOCKED / REVIEW_REQUIRED** |
| `rtk/engine` subtree — exact selected files only | Same RTK commit and source identity above | `/root/src/rtk/engine/LICENSE`: Business Source License 1.1, licensed work `rtk-engine`, change date `2030-09-09`, with stated production-use and third-party service restrictions. | Proposed internal benchmark use is limited to the exact files the owner approves; copying, hosting, or offering the work/derivative is not presumed permitted. | BSL grant and prohibited paid/hosted third-party offering; change date does not remove current restrictions; separate notice and derivative-use analysis required. | **BLOCKED / REVIEW_REQUIRED** |
| `rtk/proxy` subtree — exact selected files only | Same RTK commit and source identity above | `/root/src/rtk/proxy/LICENSE`: Business Source License 1.1, licensed work `rtk-proxy`, change date `2030-09-09`, with stated production-use and third-party service restrictions. | Proposed internal benchmark use is limited to exact owner-approved files; no service, redistribution, or combined-use permission is presumed. | Same BSL boundary as engine; root Apache-2.0 cannot be inherited; assess hosted/paid service and derivative restrictions separately. | **BLOCKED / REVIEW_REQUIRED** |
| `skills` — selected tracked files under `/root/src/skills` | `https://github.com/mattpocock/skills`; commit `49dd158d1076134a641b33efb035946536778336`; tree SHA-256 `459b8bc8586552eae5b3a35be36d8d5f80be06ef805fc1a297f012916574af11` | `/root/src/skills/LICENSE`; confirm scope of selected files, category content, generated content, and third-party material. | Use approved files as private internal benchmark inputs, retaining source URL, revision, hashes, and required attribution. | MIT scope/notice obligations; selected-file and third-party boundaries unresolved. | **BLOCKED / REVIEW_REQUIRED** |
| `superpowers` — selected tracked files under `/root/src/superpowers` | `https://github.com/obra/superpowers`; commit `bb92a77741419a4ab5f06e711a283343f1ada0c3`; tree SHA-256 `51ba2f3624dc2b71f31bbc58104daf2d413d3faf43dde9eaae7fd096fbf3e6b8` | `/root/src/superpowers/LICENSE`; confirm scope of selected files, documentation/tests, generated content, and third-party material. | Use approved files as private internal benchmark inputs only, with provenance and attribution retained. | MIT scope/notice obligations; selected-file and third-party boundaries unresolved. | **BLOCKED / REVIEW_REQUIRED** |

The seven repositories and the two RTK restricted subtrees are separate decision scopes. An approval for an RTK root file does not approve `engine` or `proxy`; an approval for one file or subtree does not approve its siblings.

## Required owner decision record (one per row)

The owner/legal reviewer must complete every field below. `ELIGIBLE` is permitted only when all required fields are present, internally consistent, and tied to the exact scope and digest.

```yaml
source_id:                        # stable row ID above
source_url:                       # official URL or archive identity
pinned_revision:                  # commit/archive digest
source_tree_sha256:               # identity evidence
selected_scope:                   # exact files/subtrees; include exclusions
license_identifier:               # e.g. MIT, Apache-2.0, BSL-1.1, mixed
license_evidence_paths:           # every applicable LICENSE/NOTICE path
obligations_and_restrictions:     # attribution, notices, BSL/service limits, etc.
intended_use:                     # private internal benchmark purpose
redistribution_or_service:        # explicitly allowed, prohibited, or not applicable
third_party_and_generated_policy: # included/excluded and why
owner_reviewer:                   # named accountable owner/legal reviewer
decision:                         # APPROVE, REJECT, or REQUEST_CHANGES
decision_date:                    # durable date/time
approval_reference:               # ticket/signature/document ID
conditions:                       # operational limits and required notices
reviewed_manifest_sha256:         # exact selected-file manifest
eligibility:                      # ELIGIBLE only after all above are complete
```

## Fail-closed eligibility rule

A record is **incomplete** if any required field is absent, blank, `null`, ambiguous, or not applicable without an explicit justification. It is also incomplete when the selected scope, license evidence, revision, or manifest digest does not match. Incomplete means:

- `eligibility = BLOCKED` (never `ELIGIBLE` by default);
- do not copy, allocate, ingest, benchmark, redistribute, or expose the source as an internal service;
- preserve the evidence and return the exact missing fields to the owner;
- re-review after the owner records a complete decision for the exact scope.

The default outcome is therefore **fail closed** even when a root license text exists, the source is public, the intended use is internal, or the source identity validator passes. This packet records no owner approval and makes no legal determination.

## Closure evidence after owner decision

Only after the owner completes the record should the operator update the canonical inventory and admitted manifest with the reviewer, decision reference, selected-file hashes, license scope, exclusions, and conditions. Re-run the canonical validator and allocation verifier; require `PASS` with exit code 0. Until then, benchmark status remains `BELUM TERUKUR` and source allocation remains blocked.

**Evidence references:** `docs/research/provenance-license-closure-wave.md`, `docs/research/license-review-synthesis.md`, and `bench/competitive/corpus/canonical-inventory.json`.
