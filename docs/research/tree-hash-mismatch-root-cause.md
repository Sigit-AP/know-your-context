# Tree-hash mismatch root cause

**Audit:** 2026-11-22 UTC, `/root/know-your-context`, project HEAD
`4064f32e9e79abe3ca0e9195f4373511894faf60`.
**Scope:** source identity/hash diagnosis only. No benchmark, allocation,
publication, source-repository modification, inventory edit, or commit.

## Decision

The five reported mismatches are reproducible **hash algorithm drift**, not
observed source mutation. Four are caused solely by ordering `Path` objects
versus relative-path strings. `skills` additionally differs because the source
measurement follows a tracked symlink, whereas the allocator hashes its Git
blob (the link target text). Reproducing those two choices recovers all five
original expected hashes exactly.

There is also a **sixth mismatch omitted by the diagnostic**: `pm-skills` has a
63-character recorded digest; recomputation yields the same prefix plus a final
`f`. This is a report/inventory transcription defect, not algorithm drift.
Only `graphify` currently passes the allocator's exact recorded-hash gate.

All seven pinned Git sources are **usable as verified immutable source inputs**
under the canonical algorithm below. The six mismatching inventory pins are
**unusable for current admission until explicitly corrected and reviewed**.
This does not admit any corpus: independent allocation/capacity, selection,
license, duplicate, and materialization gates still apply. A symlink's target
text can belong to the complete source hash without being an admissible corpus
file; do not silently materialize it as dereferenced source content.

## Evidence and root-cause classification

Inputs read:

- `docs/research/competitive-corpus-source-map.md`, measurement method lines
  24–52 and source table lines 56–68.
- `.cache/competitive-acquisition/20261122-admission/inventory.json`.
- `bench/competitive/corpus/allocate_admitted.py`, `_tree_hash` and
  `_pinned_files`, lines 43–49 and 75–103. Observed file SHA-256:
  `a67e27aa1bc5ec2ab2f6446d6906dae2642dad12076ad54cb381adfd5bf7c2e9`.
- `docs/research/l1-l3-admission-diagnostic.md`, especially its five-mismatch
  claim, and `.cache/competitive-acquisition/20261122-admission/run.log`.

| Source | Recorded SHA-256 | Canonical / allocator SHA-256 | Proven cause | Current pin |
|---|---|---|---|---|
| graphify | `fb80f2b6d33d8dc3657c6991db1b281b9ae426b93fee863df560b6509105095b` | `fb80f2b6d33d8dc3657c6991db1b281b9ae426b93fee863df560b6509105095b` | No difference | Usable |
| codegraph | `ea01726c3ced24d63bef810e5951e405caa33eeed6eff4202435a4c607171876` | `fe5f1c917e9bf4da6d5f620b36d43519a013cdb9e07770c42a6405c44cbbabe6` | Path-component vs string ordering | Unusable |
| headroom | `08d0bfcb59db06cc6b4a5acd5047203a6b4901003cb7497e64d31282735f8f93` | `ca626a2c9bc75293323e3a6cfaff4217c60fbf7d32a7e889da93b3d85c911686` | Path-component vs string ordering | Unusable |
| pm-skills | `37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247` | `37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247f` | Recorded digest is 63 hex characters | Unusable |
| rtk | `6dd36414ca75bcb65061e1cea88626e934366b0a91489863e5ac938874ac59cb` | `e9bc5cf7ac94840bb03acbff6fc4182ec26925d93dc719f8132e0c2a3b9da084` | Path-component vs string ordering | Unusable |
| skills | `ba52ef953d3612a0ea196fdd6ca20bea4471deca685077640f09bce12755d410` | `459b8bc8586552eae5b3a35be36d8d5f80be06ef805fc1a297f012916574af11` | Ordering plus symlink dereference | Unusable |
| superpowers | `263eec65c2a6625a5c336b466e3fc0c545d38b99be09a404f59c6a2469df156a` | `51ba2f3624dc2b71f31bbc58104daf2d413d3faf43dde9eaae7fd096fbf3e6b8` | Path-component vs string ordering | Unusable |

### Ordering and byte-source experiments

The source-map method sorts filesystem `Path` objects; the allocator sorts
`(relative_string, bytes)` tuples. On this Linux host:

```text
sorted(['foo.md', 'foo/a'])             -> ['foo.md', 'foo/a']
sorted(map(Path, ['foo.md', 'foo/a']))  -> [Path('foo/a'), Path('foo.md')]
```

Real first-order differences include `docs/design/cg57-highlighting-parity.md`
versus `docs/design/cg57-highlighting-parity/csharp.png` (codegraph),
`docker-bake.hcl` versus `docker/differential-network-capture/Dockerfile.runner`
(headroom), `scripts/benchmark-sessions/lib/runner.py` versus
`scripts/benchmark/cleanup.ts` (rtk), and
`tests/codex-plugin-sync/test-sync-to-codex-plugin.sh` versus
`tests/codex/test-marketplace-manifest.sh` (superpowers).

Using **the same pinned blob bytes** but changing only to `Path` ordering
recovers the recorded codegraph, headroom, rtk and superpowers hashes. Graphify
and pm-skills have no ordering differences. For skills:

| Experiment | SHA-256 |
|---|---|
| Relative-string order, pinned blobs | `459b8bc8586552eae5b3a35be36d8d5f80be06ef805fc1a297f012916574af11` |
| Path order, pinned blobs | `4b20b1183add3f47a99073908c8639c15762f3cb3c55f8595aa794ea24abf997` |
| Path order, worktree `read_bytes()` | `ba52ef953d3612a0ea196fdd6ca20bea4471deca685077640f09bce12755d410` |

`skills/AGENTS.md` (relative to the repository root, `AGENTS.md`) is mode
`120000`, blob `681311eb9cf453d0faddf3aacaec7357e97ba8e9`. Its blob is exactly
`b'CLAUDE.md'` (9 bytes). The filesystem symlink points to `CLAUDE.md`;
`read_bytes()` returns 3,957 referent bytes. This accounts for the original
skills table's 739,146 bytes / 10,155 newlines versus pinned-blob totals
735,198 bytes / 10,124 newlines. No regular file differs from its pinned blob.

### Alternative causes checked

All seven HEADs match the full commits in the inventory. All seven
`git status --porcelain` outputs are empty. `git ls-files -z` and
`git ls-tree -rz --name-only COMMIT` have identical path sets for every source.
No Git tree has a submodule/gitlink (`160000`); the only non-regular entry is
the skills symlink above. Therefore no submodule expansion explains these
hashes. All regular worktree files were compared byte-for-byte to `git show
COMMIT:path`, not merely trusted because status was clean.

| Source | Tracked files | CRLF-bearing blobs | Empty blobs | Untracked, nonignored | Ignored entries from `ls-files --others --ignored` |
|---|---:|---:|---:|---:|---:|
| graphify | 1,068 | 6 | 3 | 0 | 13 |
| codegraph | 1,695 | 38 | 0 | 0 | 6,131 |
| headroom | 2,641 | 19 | 15 | 0 | 0 |
| pm-skills | 161 | 5 | 0 | 0 | 0 |
| rtk | 798 | 6 | 1 | 0 | 0 |
| skills | 190 | 0 | 0 | 0 | 0 |
| superpowers | 238 | 2 | 1 | 0 | 0 |

CRLF exists in committed bytes but no regular checkout differs from those
bytes: line-ending conversion is not the cause. No effective matching
`core.autocrlf`, `core.eol`, `core.safecrlf`, or `filter.*` setting was returned
by `git config --get-regexp` in any source. Ignored files exist but neither
tracked enumeration includes them. Empty blobs are included by both hash
experiments; skipping them is not the mismatch explanation.

### Recorded-report defects and limits

The source-map code block as literally printed cannot reproduce its table:
`.split('\\0')` splits on a backslash and digit zero, not NUL, so graphify's
NUL-delimited output remains one field. Likewise `b'\\0'` and `b'\\n'` are
literal backslash sequences, not NUL/newline. The reproduced legacy hashes
use actual `b'\0'` and Path sorting. Tested literal-backslash separator hashes
match none of the seven recorded digests. Thus the published command is
mis-escaped; no claim is made about the unavailable original command history.
The recovered choices are demonstrated by exact digest equality, not assumed
from the broken snippet.

The prior diagnostic's assertion that pm-skills matches is false against its
actual 63-character pin. Its commented Python blocks do not provide an
executable recomputation. Its prospective CLI invocation executes a module
that currently defines `main()` but has no `if __name__ == '__main__'` call.
The recorded run.log demonstrates the consequence: direct script execution
returned 0 without a manifest; importing and calling allocation then failed
on an empty file. Neither the historical exit 0 nor a stale expected-error
comment proves admission. The allocator observed in this audit already
records empty files as rejected and includes them in the full hash; direct
calls to `_pinned_files` now pass graphify and fail all six other pins with
`AllocationError: tree hash mismatch for SOURCE`.

These observations establish no current source mutation. They do not claim
that historical worktrees were never modified; no historical per-file ledger
was supplied to establish that stronger proposition.

## Single canonical hash algorithm

Name this algorithm **`git-blob-path-sha256-v1`** and record the algorithm ID
beside future digests. It is intentionally the allocator's current content
hash, not Git's own tree-object hash:

1. Resolve the declared immutable commit and enumerate its full recursive tree
   with NUL-delimited `git ls-tree -rz --full-tree COMMIT`.
2. Accept blob modes `100644`, `100755`, `120000`. Reject gitlinks and unknown
   modes/types rather than silently omit or recursively expand them. Require
   strict UTF-8 relative paths; reject unsupported paths rather than invent
   normalization. Preserve exact path spelling, case, and `/` separators.
3. Read each blob using `git cat-file blob OID`. Never read worktree bytes,
   follow symlinks, normalize line endings, or apply clean/smudge filters.
   Hash all blobs including empty files and files later excluded by admission.
4. Sort by unsigned lexicographic **UTF-8 path bytes** (equivalent to Python
   string ordering for these valid UTF-8 paths), not `Path` components, locale,
   or Git tree traversal order.
5. For each sorted path append `path_utf8 + b'\0' + SHA256(blob).digest()` to
   one SHA-256 stream. Return its 64-character lowercase hexadecimal digest.
   The per-blob digest is 32 raw bytes, not 64 ASCII hex bytes. No trailing
   record separator, absolute root, count, or final newline is included.
6. Modes are checked but not mixed into this content digest; pair it with the
   pinned Git commit/tree identity to retain mode identity. Source hashing and
   admission eligibility are separate gates. Reject symlinks as corpus
   candidates if that is the selected admission policy; never change the
   complete source hash by silently excluding them.

This requires an explicit reviewed pin correction, not a source rewrite or a
silent fallback accepting either algorithm. Only graphify's existing digest
can remain unchanged. The table above supplies the canonical corrections;
this investigation does not apply them.

## Exact recomputation command

The read-only probes were executed with `.venv/bin/python`; both
`git show COMMIT:path` + allocator `_tree_hash` and independently
`git cat-file blob OID` + byte-path ordering produced the canonical table
(exit 0). The following consolidated command repeats those checks, isolates
ordering and symlink behavior, and exercises the allocator's actual pin gate.
It writes no corpus or inventory and runs no benchmark.

```bash
cd /root/know-your-context
.venv/bin/python - <<'PY'
import hashlib, json, subprocess
from pathlib import Path
from bench.competitive.corpus.allocate_admitted import (
    AllocationError, _pinned_files, _tree_hash,
)
inv = json.loads(Path(
    '.cache/competitive-acquisition/20261122-admission/inventory.json'
).read_text())
for s in inv['sources']:
    root, commit = Path(s['path']), s['commit']
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args])
    assert git('rev-parse', 'HEAD').decode().strip() == commit
    assert not git('status', '--porcelain')
    names = [n.decode('utf-8') for n in git('ls-files', '-z').split(b'\0') if n]
    blobs = []
    for entry in git('ls-tree', '-rz', '--full-tree', commit).split(b'\0'):
        if not entry:
            continue
        meta, name = entry.split(b'\t', 1)
        mode, kind, oid = meta.split()
        assert kind == b'blob' and mode in (b'100644', b'100755', b'120000')
        name.decode('utf-8', errors='strict')
        blobs.append((name, git('cat-file', 'blob', oid.decode())))
    assert set(names) == {n.decode('utf-8') for n, _ in blobs}
    show = [(n, git('show', f'{commit}:{n}')) for n in names]
    assert dict(show) == {n.decode('utf-8'): b for n, b in blobs}
    digest = hashlib.sha256()
    for name, data in sorted(blobs):
        digest.update(name + b'\0' + hashlib.sha256(data).digest())
    canonical = digest.hexdigest()
    assert canonical == _tree_hash(show)
    def hash_in_order(rows):
        d = hashlib.sha256()
        for n, data in rows:
            d.update(n.encode('utf-8') + b'\0' + hashlib.sha256(data).digest())
        return d.hexdigest()
    legacy_blob = hash_in_order(sorted(show, key=lambda row: Path(row[0])))
    legacy_worktree = hash_in_order([
        (n, (root/n).read_bytes()) for n in sorted(names, key=Path)
    ])
    differences = [n for n, b in show if (root/n).read_bytes() != b]
    assert not [n for n in differences if not (root/n).is_symlink()]
    try:
        _pinned_files(s)
        gate = 'PASS'
    except AllocationError as exc:
        gate = str(exc)
    print(json.dumps(dict(source=s['source_id'], canonical=canonical,
        expected=s['tree_sha256'], expected_length=len(s['tree_sha256']),
        path_order_blobs=legacy_blob, path_order_worktree=legacy_worktree,
        worktree_differences=differences, gate=gate), sort_keys=True))
PY
```

Expected measured gate pattern: graphify `PASS`; codegraph, headroom,
pm-skills, rtk, skills, superpowers each `tree hash mismatch for SOURCE`.
The algorithm and pin defects are resolved diagnostically, not repaired in
place. No corpus readiness or performance claim follows from this report.
