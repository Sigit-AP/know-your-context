# Provenance revalidation wave

**Purpose:** independent revalidation contract for the requirements-bound canonical
inventory generation. This document does not amend the inventory, admit a corpus, or
approve a license scope.

## Contract

The executable contract is the JSON block below. The test runs the canonical validator
twice, requires `PASS` and exit `0` on both runs, requires byte stability and the same
inventory digest, and checks all seven source pins in each validator response.

```json
{
  "inventory": "bench/competitive/corpus/canonical-inventory.json",
  "inventory_sha256": "7efa7d314501e6fe3db19bb89a5f08221cb00917ff0ca00def71d379f8599670",
  "canonical_runs_required": 2,
  "canonical_status": "PASS",
  "canonical_exit": 0,
  "source_ids": ["graphify", "codegraph", "headroom", "pm-skills", "rtk", "skills", "superpowers"],
  "required_inventory_fields": ["url", "license", "rationale", "eligibility_policy"],
  "missing_inventory_fields": 28,
  "rationale": "MISSING",
  "eligibility": "NOT_REVIEWED",
  "license_scope": "REVIEW_REQUIRED",
  "rtk_bsl_scope": "REVIEW_REQUIRED",
  "admission": "BLOCKED"
}
```

### Seven-pin requirements

For each of `graphify`, `codegraph`, `headroom`, `pm-skills`, `rtk`, `skills`, and
`superpowers`, both canonical runs must report `status: PASS`, matching pinned commit,
matching expected and computed tree digest, and no change to the inventory bytes between
runs. A single status/exit mismatch is a failed revalidation, not a partial pass.

## Provenance and license classification

The current generation contains seven source records but none contains the required
`url`, `license`, `rationale`, or `eligibility_policy` fields: 7 × 4 = 28 missing
fields. This is a classification of missing evidence, not permission to fill values in.

| Evidence item | Status | Meaning |
|---|---|---|
| Canonical pin validation | **PASS, exit 0 twice required** | Identity and tree pins are mechanically valid only when both fresh runs pass. |
| Official URL field | **MISSING** | The field must be recorded from independently observed remote evidence; do not infer it from `source_id`. |
| License field | **MISSING** | A root license file is evidence, not a tree-wide scope decision. |
| Source rationale | **MISSING** | No source-specific selection rationale or owner approval is invented. |
| Eligibility policy | **MISSING** | The proposed exclusion rules are not an accepted policy until reviewed and recorded. |
| Eligibility decision | **NOT_REVIEWED / BLOCKED** | No reviewer, timestamp, ancestor manifest, or admission signature is present. |
| License scope | **REVIEW_REQUIRED** | Per-file/subtree scope and redistributability remain unresolved. |
| RTK BSL scope | **REVIEW_REQUIRED** | `engine/` and `proxy/` contain Business Source License 1.1 evidence; do not treat them as Apache-2.0 by inheritance. |
| Admission | **BLOCKED** | Missing rationale, eligibility metadata, and scope review fail closed. |

The only permitted interpretation of a passing pin run is “the seven declared Git
identities match.” It is not approval for benchmark use, redistribution, or corpus
admission. In particular, no approval identity, license conclusion, rationale, or
eligibility status is fabricated by this revalidation.

## Verification command

```bash
.venv/bin/pytest tests/competitive/test_provenance_revalidation.py -q
```

The test derives the digest from the live inventory and refuses to validate a changed
generation. It invokes the canonical validator through the repository virtualenv and
checks its JSON status and process exit code independently on each run.

## Closure rule

Revalidation may report the pin gate as passing only after the two identical PASS/exit-0
runs. The overall provenance result remains **BLOCKED** until the 28 missing fields,
source-specific rationale, file/subtree license scope (including RTK BSL), eligibility
policy, reviewer record, ancestor manifests, and admission signature are separately
reviewed and recorded. This document makes no approval claim.
