# Canonical hash migration record

**Audit date:** 2026-11-22 UTC  
**Repository:** `/root/know-your-context`  
**Observed project HEAD:** `4064f32e9e79abe3ca0e9195f4373511894faf60`  
**Decision:** diagnose and stage a reviewed pin migration; **no pins were corrected by this document**.

## Scope and decision rule

The source inventory currently mixes a legacy tree-hash calculation with the allocator's canonical calculation. A clean checkout and matching Git commit are not sufficient evidence for a tree pin. Until a replacement value is independently recomputed, reviewed, approved, and recorded in the inventory, the old pin remains the authoritative (but failing) value and the source is **unusable for admission**. Never accept either hash algorithm opportunistically.

The canonical algorithm is named `git-blob-path-sha256-v1`:

1. Enumerate the declared commit with `git ls-tree -rz --full-tree COMMIT`.
2. Accept only blob modes `100644`, `100755`, and `120000`; reject gitlinks and unknown types. Decode paths as strict UTF-8 and preserve exact spelling.
3. Read bytes with `git cat-file blob OID`, not from the worktree; do not follow symlinks, normalize line endings, or apply filters. Include empty blobs and files later rejected by corpus policy.
4. Sort records by unsigned UTF-8 relative-path bytes, not `Path` components or Git traversal order.
5. Hash the stream `path_utf8 + NUL + SHA256(blob_bytes).digest()` for each sorted record, with no trailing record, root, count, or newline. Return lowercase 64-hex SHA-256.
6. Keep mode and pinned commit/tree identity as separate provenance. Hash identity does not itself make a file eligible for a corpus.

## Classification of the seven pins

| Source | Old recorded pin | Recomputed canonical pin | Classification | Admission state |
|---|---|---|---|---|
| graphify | `fb80f2b6d33d8dc3657c6991db1b281b9ae426b93fee863df560b6509105095b` | `fb80f2b6d33d8dc3657c6991db1b281b9ae426b93fee863df560b6509105095b` | canonical match | usable for this hash gate only |
| codegraph | `ea01726c3ced24d63bef810e5951e405caa33eeed6eff4202435a4c607171876` | `fe5f1c917e9bf4da6d5f620b36d43519a013cdb9e07770c42a6405c44cbbabe6` | legacy `Path` ordering | invalid pin |
| headroom | `08d0bfcb59db06cc6b4a5acd5047203a6b4901003cb7497e64d31282735f8f93` | `ca626a2c9bc75293323e3a6cfaff4217c60fbf7d32a7e889da93b3d85c911686` | legacy `Path` ordering | invalid pin |
| pm-skills | `37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247` | `37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247f` | 63-character transcription; canonical recomputation is 64 hex characters | invalid pin |
| rtk | `6dd36414ca75bcb65061e1cea88626e934366b0a91489863e5ac938874ac59cb` | `e9bc5cf7ac94840bb03acbff6fc4182ec26925d93dc719f8132e0c2a3b9da084` | legacy `Path` ordering | invalid pin |
| skills | `ba52ef953d3612a0ea196fdd6ca20bea4471deca685077640f09bce12755d410` | `459b8bc8586552eae5b3a35be36d8d5f80be06ef805fc1a297f012916574af11` | legacy ordering plus worktree symlink dereference | invalid pin |
| superpowers | `263eec65c2a6625a5c336b466e3fc0c545d38b99be09a404f59c6a2469df156a` | `51ba2f3624dc2b71f31bbc58104daf2d413d3faf43dde9eaae7fd096fbf3e6b8` | legacy `Path` ordering | invalid pin |

The six invalid pins are **codegraph, headroom, pm-skills, rtk, skills, and superpowers**. The table is recomputation evidence, not an inventory update. `skills/AGENTS.md` is a tracked symlink whose Git blob is `CLAUDE.md` (9 bytes); canonical hashing uses the link blob and does not dereference it. This does not decide whether symlinks are admissible corpus files.

## Exact read-only recomputation

Run from `/root/know-your-context`. This command checks commit identity, clean status, the complete Git tree, blob/worktree parity, canonical bytes, legacy explanations, and the allocator's current pin gate. It writes no corpus, inventory, or benchmark output.

```bash
cd /root/know-your-context
.venv/bin/python - <<'PY'
import hashlib, json, subprocess
from pathlib import Path
from bench.competitive.corpus.allocate_admitted import AllocationError, _pinned_files, _tree_hash
inv = json.loads(Path('.cache/competitive-acquisition/20261122-admission/inventory.json').read_text())
for s in inv['sources']:
    root, commit = Path(s['path']), s['commit']
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args])
    assert git('rev-parse', 'HEAD').decode().strip() == commit
    assert not git('status', '--porcelain')
    rows = []
    for entry in git('ls-tree', '-rz', '--full-tree', commit).split(b'\0'):
        if not entry: continue
        meta, name = entry.split(b'\t', 1)
        mode, kind, oid = meta.split()
        assert kind == b'blob' and mode in (b'100644', b'100755', b'120000')
        name.decode('utf-8', errors='strict')
        rows.append((name, git('cat-file', 'blob', oid.decode())))
    digest = hashlib.sha256()
    for name, data in sorted(rows):
        digest.update(name + b'\0' + hashlib.sha256(data).digest())
    canonical = digest.hexdigest()
    assert canonical == _tree_hash([(n.decode(), b) for n, b in rows])
    try:
        _pinned_files(s); gate = 'PASS'
    except AllocationError as exc:
        gate = str(exc)
    print(json.dumps({'source': s['source_id'], 'canonical': canonical,
        'expected': s['tree_sha256'], 'gate': gate}, sort_keys=True))
PY
```

Expected output from the recorded audit is `PASS` only for graphify and `tree hash mismatch for SOURCE` for the six invalid pins. Re-run this command before any approval; do not treat this expected pattern as a new verification.

## Approval, migration, and rollback

A migration is a controlled provenance change, not a source repair:

1. Freeze the source ID, remote, commit, tree algorithm ID, old pin, recomputation output, operator, and timestamp in an append-only review record.
2. Independently repeat the command above from a fresh checkout or independently inspected Git object database. Require identical canonical digests and a clean status.
3. Review the six classifications, including the symlink policy and the pm-skills length defect. Approve each replacement explicitly; an approval may reject a source instead of changing its pin.
4. Apply only the approved `tree_sha256` values and `hash_algorithm: git-blob-path-sha256-v1` to the inventory in a separate change. Do not rewrite source trees, remove empty files, dereference symlinks, or broaden allocator acceptance.
5. Re-run the exact command, then run source eligibility, duplicate, license/security, global allocation, and manifest verification. A matching pin is not admission.
6. Publish a new inventory generation atomically, retaining the old generation and its digest. Bind any downstream manifest to the new inventory digest and source commits.

**Rollback:** stop allocation and benchmarks, preserve logs, restore the last accepted inventory generation atomically, and re-run its pin gate. Never delete the last accepted generation to make room. If a replacement digest differs on recheck, the checkout is dirty, the commit moves, a mode/type is unexpected, or review evidence is incomplete, roll back the candidate inventory and classify the source as blocked. No rollback may silently restore a legacy algorithm as accepted canonical evidence.

## What this record does not establish

No pin is corrected here. No source is admitted. Empty tracked files, global duplicate exclusion, license/security, exact-versus-lower-bound semantics, ancestor lineage, storage reservation, and atomic publication remain separate gates. The six sources remain invalid for current admission until the approved migration is actually applied and independently verified.
