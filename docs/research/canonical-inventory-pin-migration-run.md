# Canonical inventory pin migration run

**Run date:** 2026-11-23 UTC  
**Repository:** `/root/know-your-context`  
**Scope:** six failing pins only; no source repository, benchmark, or admitted corpus was modified.

## Canonical rule

Algorithm: `git-blob-path-sha256-v1`. The migration enumerated each pinned commit with `git ls-tree -rz --full-tree`, accepted only blob modes `100644`, `100755`, and `120000`, decoded paths strictly as UTF-8, read committed bytes using `git cat-file blob`, sorted by unsigned raw UTF-8 path bytes, and hashed `path + NUL + SHA256(blob).digest()` with no trailing bytes.

## Before/after audit

The pre-migration inventory SHA-256 was `579251e78efb5822f7a1963618eef6678bcec9c5259582cbc1acdb4726071cd7`. Full machine-readable evidence, including commit and clean-checkout checks, is in `bench/competitive/corpus/canonical-pin-migration-evidence.json`.

| Source | Before | Recomputed canonical after |
|---|---|---|
| codegraph | `ea01726c3ced24d63bef810e5951e405caa33eeed6eff4202435a4c607171876` | `fe5f1c917e9bf4da6d5f620b36d43519a013cdb9e07770c42a6405c44cbbabe6` |
| headroom | `08d0bfcb59db06cc6b4a5acd5047203a6b4901003cb7497e64d31282735f8f93` | `ca626a2c9bc75293323e3a6cfaff4217c60fbf7d32a7e889da93b3d85c911686` |
| pm-skills | `37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247` | `37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247f` |
| rtk | `6dd36414ca75bcb65061e1cea88626e934366b0a91489863e5ac938874ac59cb` | `e9bc5cf7ac94840bb03acbff6fc4182ec26925d93dc719f8132e0c2a3b9da084` |
| skills | `ba52ef953d3612a0ea196fdd6ca20bea4471deca685077640f09bce12755d410` | `459b8bc8586552eae5b3a35be36d8d5f80be06ef805fc1a297f012916574af11` |
| superpowers | `263eec65c2a6625a5c336b466e3fc0c545d38b99be09a404f59c6a2469df156a` | `51ba2f3624dc2b71f31bbc58104daf2d413d3faf43dde9eaae7fd096fbf3e6b8` |

Every replacement is lowercase and exactly 64 hexadecimal characters. The updated inventory is `bench/competitive/corpus/canonical-inventory.json`; `source-selection.json` carries the same canonical algorithm and replacement records.

## Verifier runs

Command, run twice:

```text
.venv/bin/python -m bench.competitive.corpus.allocate_admitted bench/competitive/corpus/canonical-inventory.json --validate
```

- Run 1: exit `0`, top-level status `PASS`.
- Run 2: exit `0`, top-level status `PASS`.
- Reports were byte-identical: `yes`.

## Allocation decision

**Blocked.** Pin verification passes, but allocation remains blocked by the existing whole-tree admission policy: empty tracked files are explicit rejections (first blocker: `graphify/tests/__init__.py`; also headroom, rtk, and superpowers contain empty tracked files). No allocation was authorized or run after migration. Matching canonical pins do not constitute admission.
