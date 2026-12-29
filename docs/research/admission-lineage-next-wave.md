# Admission lineage and publication audit

**Observed:** 2026-11-23 UTC  
**Repository:** `/root/know-your-context`  
**HEAD:** `4064f32e9e79abe3ca0e9195f4373511894faf60`  
**Scope:** read-only audit; no source, corpus, benchmark, or test changes.

## Verdict

- **Admitted L1–L3 generation:** **none proven and none present.** The level directories and canonical manifests are absent. The recorded L1–L3 decision is `admission-pending / not materialized`; its measured candidates are allocation figures only, not generation evidence.
- **L4:** **staged but not admitted** (`STAGED_NOT_ADMITTED`), despite passing numeric thresholds. It has no accepted L1–L3 ancestor manifests, independent license/security review, full anti-padding review, or owner signature; `benchmark_authorized` is `false`.
- **Atomic L4 publication:** **implementation path is transaction-like, but no admitted publication occurred and crash/rollback behavior is not proven.** `materialize_levels()` builds all levels under a temporary sibling, moves an existing destination to a temporary backup, installs the staging tree with `os.replace()`, and restores the backup if that replace fails. There is no published generation/pointer or injected-failure evidence for this L4 candidate; the staged tree remains under `.cache/.../staging/L4`.
- **Rollback evidence:** **partial only.** The failed L1–L3 allocation log proves the pre-existing destination sentinel survived the failed allocation. It does not prove rollback of an admitted corpus or post-publication drift. No L4 admitted-generation rollback artifact exists.
- **Durable controller next action:** **no project run with a trustworthy persisted next action was found.** The only discovered controller state is a scratch smoke artifact with contradictory/incomplete history: `state=discovery`, while checkpoint data says `status=active`, `current_wave=L2`, `next_action=verify:L2`; its event log contains only `start` and two checkpoints. It is not evidence of an active repository admission loop. The controller design itself requires a non-empty `next_action` for active state and starts at `verify:<wave>`.

## Filesystem status and hashes

All paths below are relative to `/root/know-your-context` unless absolute.

| Artifact | Status | SHA-256 |
|---|---|---|
| `bench/competitive/corpus/source-selection.json` | present; current selection is not admitted | `591b903896249e66e2b852cef3c65166ac010fc560b9a630f60898a13856bdcb` |
| `.cache/competitive-acquisition/20261122-admission/inventory.json` | present; selection/audit input | `579251e78efb5822f7a1963618eef6678bcec9c5259582cbc1acdb4726071cd7` |
| `.cache/competitive-acquisition/20261122-admission/run.log` | present; allocation failed on empty `graphify/tests/__init__.py` | `0338951f7a9983e34f38e356f8f3f993ae7791ea0369787f558e413570653767` |
| `.cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json` | present; `STAGED_NOT_ADMITTED` | `759f4da73b204e882133527c45e4a87834fc320d4ea07816407ff14b8e46f3a4` |
| `.cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json` | present; staged manifest only | `b36b439794e51a398ca4834975f614747b4182fea681a980e26becbfd76c9777` |
| `.cache/competitive-acquisition/20261122-l4/artifacts/staging-summary.json` | present; `benchmark_authorized=false` | `39f9c7343f963ccaa23b9d96ae76505df4f8820717c0e643ab3da30bbd177739` |
| `.cache/competitive-acquisition/20261122-l4/artifacts/verifier-1.json` | present; blocked | `4800046002316ff5a8c2af3fe886844f8b34c912b4873df08fa1fbc49208258f` |
| `.cache/competitive-acquisition/20261122-l4/artifacts/verifier-2.json` | present; byte-identical to verifier 1 | `4800046002316ff5a8c2af3fe886844f8b34c912b4873df08fa1fbc49208258f` |
| `/root/.hermes/cache/scratch/tmp98eph5xm/x.state.json` | present; scratch-only controller state | `not recomputed in repository` |
| `/root/.hermes/cache/scratch/tmp98eph5xm/x.events.jsonl` | present; 3 events, no dispatch/gate event | `not recomputed in repository` |

The staged L4 corpus digest recorded by both verifier artifacts is `42ea401d462ff896a7ad56b29acfaeaeea855385e5f7394561dc4d4300c9263c`. Its observed totals are **12,939 files / 4,698,899 LOC / 219,223,954 bytes**, all above L4 minimums, but those totals do not constitute admission.

The repository has no `bench/competitive/corpus/L1`, `L2`, `L3`, or `L4` directories and no `bench/corpus/L1`–`L4` directories. The requested audit document did not exist before this write.

## Lineage findings

The L1–L3 admission decision records candidates of `(100, 72,096, 11,867,202)`, `(1,000, 1,128,056, 40,643,440)`, and `(5,000, 3,572,391, 233,315,763)` for L1–L3, respectively. These are deterministic whole-file allocation measurements, not materialized trees or admitted manifests. The combined allocation consumes 6,100 unique files and leaves only 384 for L4, versus L4's 5,137-file minimum. The current source pool therefore cannot honestly admit all four levels under the stated global no-reuse policy.

The failed allocation log records:

- `AllocationError: empty file in pinned source: graphify/tests/__init__.py`;
- independent verification failed because `admitted/manifest.json` was absent;
- the pre-existing `admitted/SENTINEL` survived, with recorded hash `2b7847b7b705781d7cf21a05e9c1bb37cbf078aea103bc3edcc6aca52ab65453`;
- `destination_preserved_after_failure=true`.

This is rollback/sentinel evidence for that failed pre-publication attempt only.

## Remaining blockers

1. Produce and independently verify immutable, accepted L1–L3 ancestor manifests; no such generation exists now.
2. Resolve the global L1–L4 allocation conflict without reuse, padding, truncation, or extrapolation.
3. Complete L4 license/security review, anti-padding/security review, and owner admission signature bound to the corpus digest.
4. Publish only after independent verification, then record a durable generation/pointer and an injected-failure rollback result proving the prior generation remains byte-identical.
5. Create a real durable controller run under the documented scratch state location, with matching state/event/checkpoint records, a non-idle next action, verifier command, budget, and run log. Do not treat the scratch smoke artifact as operational evidence.
6. Keep benchmark execution blocked until admission and fan-out proof for KYC, Graphify, and CodeGraph are complete.

**Audit status:** `BLOCKED / STAGED_NOT_ADMITTED / BELUM TERUKUR`; no benchmark claim follows from this review.
