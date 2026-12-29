# L4-first allocation runbook

**Run date:** 2026-11-22 UTC  
**Repository HEAD observed:** `4064f32e9e79abe3ca0e9195f4373511894faf60`  
**Decision:** execution procedure only; current L4 is `STAGED_NOT_ADMITTED` and `BELUM TERUKUR`.

## Objective and ordering

Allocate one globally disjoint corpus generation with L4 first, while preserving reservation lineage for any later L1–L3 allocation. L4-first is an execution priority, not permission to bypass admission, source-pin, provenance, license, anti-padding, or owner-approval gates. Every selected content SHA-256 is consumed globally once; a hash used by L4 cannot later appear in L1–L3.

The current pool cannot support the published global minima honestly: the L1–L3 diagnostic found **6,484 unique content hashes**, while L1–L4 require **11,237 files** (`100 + 1,000 + 5,000 + 5,137`). The prior sequential L1–L3 selection leaves **384 files** for L4, short of 5,137 by **4,753 files**, **2,058,897 LOC**, and **74,055,574 bytes**. Therefore no current L1–L3 or L4 admission claim is valid.

## State and reservation lineage

Use an immutable run directory outside the canonical corpus, for example:

```text
.cache/competitive-acquisition/<run-id>/
  inputs/              # source inventory and pinned commits
  reservations/        # disk reservation and free-space observations
  staging/L4/          # quarantine only; never benchmark input
  allocation/          # append-only candidate ledger and overlap reports
  manifests/           # generated candidate manifests, never edited in place
  artifacts/           # provenance, licenses, verifier output, approvals
  logs/                # commands, exit codes, stdout/stderr
  admitted/            # published only after approval; generation named
```

Before downloading or extracting, record `run_id`, HEAD, inventory digest, source/tree digests, requested minima, mode (`lower_bound` or `exact`), and free disk. Reserve the larger of the calculated requirement and the policy floor of **two times 537,600,000 bytes** (the L4–L6 payload floor) plus source-download, extraction, verifier, manifest, log, and rollback overhead. Recheck free space before and after every source; reject unknown archive expansion and never delete the last accepted generation.

Each ledger row carries: source ID/commit, relative path, file SHA-256, bytes, LOC, eligibility decision, L4 allocation generation, and reason for rejection. The L4 manifest records the immutable accepted ancestor references for every prior level (or an explicit `null` plus blocked status), the inventory digest, allocation digest, manifest digest, corpus digest, reservation record, verifier digest, approval record, and rollback pointer. A later L1–L3 run must cite the exact L4 generation and exclude its hashes; it may not select by append order, a mutable directory, or `tail -1`.

## Preflight and exact commands

Run from `/root/know-your-context` with `.venv/bin/python`. First verify the six invalid source pins with the read-only command in `docs/research/canonical-hash-migration.md`; do not proceed as though pins were corrected. Then inspect the current blockers:

```bash
cd /root/know-your-context
.venv/bin/python bench/competitive/corpus/allocate_admitted.py \
  .cache/competitive-acquisition/20261122-admission/inventory.json \
  .cache/competitive-acquisition/20261122-admission/admitted
```

This must fail closed on the current inputs; it must not publish a manifest. The recorded residual diagnostic expects empty-file and source-pin blockers, followed by the global-capacity shortfall. Do not remove or rewrite empty tracked files to force progress.

For a future approved L4-first run, the operator must execute and log the real allocator/materializer commands selected by the reviewed run manifest, then independently verify the result twice. The verification command is the staged artifact verifier pattern:

```bash
.venv/bin/python .cache/competitive-acquisition/<run-id>/verify.py \
  .cache/competitive-acquisition/<run-id>/staging/L4 \
  --manifest .cache/competitive-acquisition/<run-id>/staging/L4/manifest.json
```

Require two exit-0 runs with byte-identical JSON output, no errors, populated observed totals, unique hashes, and a corpus digest. A verifier pass is evidence only; it does not admit L4. Record exact commands and exit codes in `logs/`.

## Approval gate and atomic publication

Approval requires all of the following, bound to the candidate manifest and corpus digest:

- canonical source pins and algorithm IDs independently reverified;
- pinned commits, per-file hashes, source provenance, and license/security decisions;
- complete anti-padding, generated-content, symlink, empty-file, and global-overlap review;
- immutable L1–L3 ancestor manifests, or a signed decision that the run is explicitly blocked because they do not exist;
- requested minima plus observed totals and explicit `lower_bound`/`exact` semantics;
- reservation and free-space evidence, verifier-1/verifier-2 identical output;
- named owner approval/signature and a rollback pointer.

Publish by writing a new generation into a temporary sibling, fsyncing required files, verifying the manifest/corpus digests, and atomically renaming the generation pointer. Never edit a staged or admitted manifest in place. Benchmark authorization remains false until the signed admission record and all ancestor lineage are present.

**Rollback procedure:** set authorization false, stop readers and benchmark workers, retain the failed generation and logs, restore the prior generation pointer atomically, verify its manifest/corpus digest and reservation record, and record the reason, operator, timestamp, and recovered bytes. If there is no previously accepted generation, leave the destination absent/blocked; do not create a synthetic fallback. Re-run admission diagnostics after rollback.

## Residual L1–L3 status

| Item | Current status | Required interpretation |
|---|---|---|
| L1–L3 source inventory | blocked by six invalid pins plus empty tracked files | no canonical allocation may consume it |
| Global unique capacity | 6,484 observed unique hashes vs 11,237 L1–L4 minimum files | current pool cannot satisfy global no-reuse |
| L1–L3-only sequential selection | 6,100 files selected historically, 384 remain | not a valid L4 ancestor or global admission |
| L1–L3 manifests | absent as accepted immutable ancestors | L4 cannot be admitted on research notes alone |
| L4 staged artifact | 12,939 files / 4,698,899 LOC / 219,223,954 bytes; two verifier outputs identical | useful candidate evidence, still `STAGED_NOT_ADMITTED` |
| Benchmark status | `BELUM TERUKUR` | do not run or publish product results from staging |

The staged L4 totals do not repair the missing ancestors, invalid pins, independent license/security review, anti-padding review, or owner signature. Lower-bound overshoot is not exact sizing.

## Kill criteria

Kill the run and retain evidence if any condition occurs:

1. Any canonical pin differs on repeat, a pinned commit moves, a checkout is dirty, or a source tree contains an unsupported mode/type.
2. Any empty/short/generated/padded file, symlink-policy violation, duplicate content hash, unexplained overlap, provenance gap, or license/security failure is found.
3. Global no-reuse capacity cannot satisfy L4 and the reserved ancestor levels, or observed totals fail the declared contract.
4. Free disk falls below the run reservation, archive expansion is unknown/exceeds reservation, or rollback storage cannot be retained.
5. The two independent verifier outputs differ, a digest is missing, manifest lineage is absent, or atomic publication cannot be proven.
6. Approval/signature is absent, binds a different digest, or benchmark authorization would need to be inferred from a producer exit code.
7. Any benchmark starts before an admitted, signed, immutable generation exists.

On kill: mark the run `KILLED`/`STAGED_NOT_ADMITTED`, stop acquisition and benchmarks, preserve logs and candidate artifacts, quarantine failed staging for controlled cleanup, and do not lower minima, reuse hashes, duplicate repositories, truncate files, generate padding, or extrapolate benchmark numbers. Re-open only with new evidence and a written review of the kill reason.

**Current conclusion:** L4-first execution is not authorized. The six invalid pins remain uncorrected, L1–L3 lineage is not admitted, the current L4 artifact remains staged only, and all L1–L4 benchmark status remains `BELUM TERUKUR`.
