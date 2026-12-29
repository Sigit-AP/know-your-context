# L4 admission next wave

**Scope:** fresh verification of the staged L4 acquisition artifact and the
smallest evidence-closure plan. This document does not admit the corpus,
authorize benchmarking, or supply missing review, ancestor, signature, or
authorization evidence.

## Fresh independent verifier runs

Target: `.cache/competitive-acquisition/20261122-l4/staging/L4/`

Command (run twice independently):

```text
.venv/bin/python bench/competitive/corpus/verify_acquisition.py \
  .cache/competitive-acquisition/20261122-l4/staging/L4
```

Both fresh runs returned the same compact JSON byte-for-byte and exit code
`2`:

```json
{"blocked_gates":["license_review","ancestor_manifests","admission_signature"],"corpus_sha256":"42ea401d462ff896a7ad56b29acfaeaeea855385e5f7394561dc4d4300c9263c","errors":["missing admission_signature","missing ancestor_manifests","missing declared totals","missing license_review"],"manifest_corpus_sha256":"42ea401d462ff896a7ad56b29acfaeaeea855385e5f7394561dc4d4300c9263c","observed":{"bytes":219223954,"file_count":12939,"loc":4698899},"schema":"l4-acquisition-verifier.v1","shortfall":{"bytes":0,"file_count":0,"loc":0},"status":"STAGED_NOT_ADMITTED"}
```

The re-derived staged totals are 12,939 files, 4,698,899 LOC, and
219,223,954 bytes; the corpus digest is
`42ea401d462ff896a7ad56b29acfaeaeea855385e5f7394561dc4d4300c9263c`. These
facts do not waive admission gates.

## Absent admission gates

The current audit evidence leaves all of the following gates open or absent:

1. **Complete pinned provenance:** the staged manifest has no complete
   provenance section bound to the artifact; source/revision evidence is only
   in sidecars.
2. **Independent license/security review:** retrieved license text is explicitly
   marked `not_independently_reviewed`. No review decision or obligations
   finding is asserted here.
3. **Accepted immutable L1–L3 ancestor manifests:** no accepted ancestor
   manifest section or equivalent accepted artifacts are present.
4. **Full anti-padding, global-overlap, and security review:** producer overlap
   and uniqueness evidence exists, but the independent review gate is absent.
5. **Owner admission signature:** no non-empty signature bound to the final
   manifest and corpus digest exists. A placeholder is not a signature.
6. **Atomic admitted publication and rollback evidence:** the artifact remains
   in staging; no admitted generation was published and no rollback evidence
   is recorded.

The verifier also reports **`missing declared totals`**. This is a separate
manifest/schema defect, not evidence that any admission gate has passed. The
manifest records `minimums`, `observed`, `status: STAGED_NOT_ADMITTED`, and
`benchmark_authorized: false`, but not the verifier-required `totals` object.

## Smallest closure plan

1. Create a new immutable candidate generation; do not edit the staged
   manifest in place. Bind complete provenance and explicit lower-bound versus
   exact requirements, including the verifier-required declared totals.
2. Attach accepted, immutable L1–L3 ancestor manifests and their digests.
3. Obtain the independent license/security and anti-padding/global-overlap/
   security reviews; record their decisions and evidence, without treating
   retrieved text or producer claims as review completion.
4. Rehash the new generation independently and verify manifest entries, totals,
   thresholds, uniqueness, and the final corpus digest twice with identical
   JSON and exit codes.
5. Only if every gate passes, obtain the owner admission signature over the
   final manifest and corpus digest, then atomically publish the admitted
   generation with rollback evidence.
6. Until then retain `STAGED_NOT_ADMITTED` and `BELUM TERUKUR`; do not run or
   publish benchmark results from this staging generation.
