# Additional corpus-source audit (L4/L5/L6)

**Date:** 2026-11-22 UTC  
**Scope:** read-only discovery of additional real local repositories that could supply the L4/L5/L6 shortfall. No files were copied, normalized, generated, padded, duplicated, benchmarked, or committed.

## Decision

**Blocked: no additional usable local source repository was found.**

The only Git repositories under the permitted search roots are the seven repositories already in the pinned corpus inventory. They are therefore not additional sources and cannot be counted again. The other permitted roots do not exist. No source can honestly be added without violating the no-reuse/content-identity rule.

The existing inventory has 6,791 tracked files but only 6,484 unique content hashes. The contract requires 5,137 files for L4, 10,274 for L5, and 20,548 for L6; the already-recorded audit reports L4 short by 4,753 files after L1-L3 allocation. L5/L6 are blocked even earlier by total inventory capacity. No deficit was filled by reuse.

## Search commands and exact discovery result

Commands were run from `/root` and only inspected filesystem metadata and Git metadata:

```sh
python - <<'PY'
import os
for root in ['/root/src','/root/projects','/root/workspaces','/root/repos']:
    print(root, os.path.exists(root))
    if os.path.isdir(root):
        for name in sorted(os.listdir(root)):
            path = os.path.join(root, name)
            if os.path.isdir(os.path.join(path, '.git')) or os.path.isfile(os.path.join(path, '.git')):
                print(' ', name)
PY

python - <<'PY'
import os
for base in ['/root/src']:
    for directory, dirs, files in os.walk(base):
        if '.git' in dirs or '.git' in files:
            print(os.path.abspath(directory))
            dirs[:] = []
PY
```

Observed repositories:

```text
/root/src/codegraph
/root/src/graphify
/root/src/headroom
/root/src/pm-skills
/root/src/rtk
/root/src/skills
/root/src/superpowers
```

Observed root availability:

```text
/root/src True
/root/projects False
/root/workspaces False
/root/repos False
```

No nested Git repository other than the seven listed above was found under `/root/src`. `/root/know-your-context` was not treated as an additional source; it is the system under audit and is outside the permitted additional-source pool.

## Inventory and provenance

The following command was run for every discovered repository. `files` is `git ls-files`; `loc` is the exact newline-byte count; `bytes` is the exact sum of tracked-file byte lengths; `unique_hashes` is the number of distinct tracked-file SHA-256 values; `tree_sha256` is SHA-256 over sorted `relative_path || NUL || raw_file_sha256_digest` records.

```sh
python - <<'PY'
import hashlib, subprocess, os, json
paths = ['/root/src/codegraph','/root/src/graphify','/root/src/headroom',
         '/root/src/pm-skills','/root/src/rtk','/root/src/skills',
         '/root/src/superpowers']
for path in paths:
    head = subprocess.check_output(['git','-C',path,'rev-parse','HEAD'], text=True).strip()
    remote = subprocess.check_output(['git','-C',path,'remote','get-url','origin'], text=True).strip()
    names = subprocess.check_output(['git','-C',path,'ls-files','-z']).split(b'\0')
    names = sorted(x.decode() for x in names if x)
    hashes = set(); loc = total = 0; tree = hashlib.sha256()
    for rel in names:
        data = open(os.path.join(path,rel),'rb').read()
        digest = hashlib.sha256(data).digest()
        hashes.add(digest); loc += data.count(b'\n'); total += len(data)
        tree.update(rel.encode() + b'\0' + digest)
    print(json.dumps({'path':path,'remote':remote,'head':head,
      'files':len(names),'unique_hashes':len(hashes),'loc':loc,'bytes':total,
      'tree_sha256':tree.hexdigest()}, sort_keys=True))
PY
```

Observed output (one JSON object per repository):

| Repository / remote | HEAD | tracked files | unique hashes | LOC | bytes | tree SHA-256 | additional usable? |
|---|---|---:|---:|---:|---:|---|---|
| `/root/src/codegraph` — `https://github.com/colbymchenry/codegraph` | `c30696703dcc01814d2531e24481fcbdd33572f7` | 1,695 | 1,686 | 3,100,044 | 170,882,899 | `fe5f1c917e9bf4da6d5f620b36d43519a013cdb9e07770c42a6405c44cbbabe6` | **No — already pinned** |
| `/root/src/graphify` — `https://github.com/Graphify-Labs/graphify` | `10130e79ed9caf8f60d998073e097531eaa1a395` | 1,068 | 806 | 406,049 | 28,728,585 | `fb80f2b6d33d8dc3657c6991db1b281b9ae426b93fee863df560b6509105095b` | **No — already pinned** |
| `/root/src/headroom` — `https://github.com/headroomlabs-ai/headroom` | `df11f2749862a0090db11f7fca3e7dc42a75b612` | 2,641 | 2,625 | 1,020,215 | 72,947,813 | `ca626a2c9bc75293323e3a6cfaff4217c60fbf7d32a7e889da93b3d85c911686` | **No — already pinned** |
| `/root/src/pm-skills` — `https://github.com/phuryn/pm-skills` | `07b34f64ee828df08953f505b7f747aef85ae7c6` | 161 | 161 | 36,481 | 6,298,622 | `37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247f` | **No — already pinned** |
| `/root/src/rtk` — `https://github.com/rtk-ai/rtk` | `f16becacd2f40616839333b3e0e281e40a0bc823` | 798 | 782 | 255,085 | 9,337,838 | `e9bc5cf7ac94840bb03acbff6fc4182ec26925d93dc719f8132e0c2a3b9da084` | **No — already pinned** |
| `/root/src/skills` — `https://github.com/mattpocock/skills` | `49dd158d1076134a641b33efb035946536778336` | 190 | 189 | 10,155 | 739,146 | `c3c7ac8c40159046ec96ed8ba4c6cf3576939f5bc43c9c68641e7149924c6847` | **No — already pinned** |
| `/root/src/superpowers` — `https://github.com/obra/superpowers` | `bb92a77741419a4ab5f06e711a283343f1ada0c3` | 238 | 238 | 49,445 | 2,068,598 | `51ba2f3624dc2b71f31bbc58104daf2d413d3faf43dde9eaae7fd096fbf3e6b8` | **No — already pinned** |

The pinned source-selection manifest records the same paths, commits, tracked-file counts, LOC, bytes, and (for most entries) its previously recorded tree digests at `bench/competitive/corpus/source-selection.json`. This audit deliberately does not treat a changed checkout, alternate branch, untracked file, ignored dependency tree, build output, or a second path to the same repository as a new source.

## Cross-source overlap check

The following command checks exact byte identity across all tracked files in the seven repositories. A hash collision is additionally safe here because hashes are used only as the identity key for this audit and the policy requires exact bytes on collision before admission.

```sh
python - <<'PY'
import hashlib, subprocess, os
from collections import Counter
paths = ['/root/src/codegraph','/root/src/graphify','/root/src/headroom',
         '/root/src/pm-skills','/root/src/rtk','/root/src/skills',
         '/root/src/superpowers']
seen = {}
for root in paths:
    for raw in subprocess.check_output(['git','-C',root,'ls-files','-z']).split(b'\0'):
        if not raw: continue
        rel = raw.decode(); data = open(os.path.join(root,rel),'rb').read()
        seen.setdefault(hashlib.sha256(data).hexdigest(), []).append((root,rel))
print('listed_files', sum(map(len,seen.values())))
print('unique_content_hashes', len(seen))
print('duplicate_occurrences', sum(len(v)-1 for v in seen.values()))
print('duplicate_hash_groups', sum(len(v)>1 for v in seen.values()))
print('max_multiplicity', max(map(len,seen.values())))
PY
```

Observed output:

```text
listed_files 6791
unique_content_hashes 6484
duplicate_occurrences 307
duplicate_hash_groups 49
max_multiplicity 29
```

Thus every file in the only discovered repositories is either already part of the pinned inventory or byte-identical to another already listed file. Counting any of it as an additional L4/L5/L6 source would be reuse, not new corpus capacity.

## Usability verdict

| Candidate class | Result | Reason |
|---|---|---|
| Any repository under `/root/projects`, `/root/workspaces`, or `/root/repos` | Not found | Permitted roots do not exist. |
| Any other repository under `/root/src` | Not found | Discovery found only the seven pinned repositories. |
| A second checkout, branch, or path of one of the seven | Not usable | Repository identity or changed path does not defeat exact content-hash deduplication; it is not additional source. |
| Untracked/ignored files, `node_modules`, build products, caches, scratch, reports, or generated artifacts | Not usable | Not tracked source provenance and/or explicitly excluded by corpus policy. |
| The seven pinned repositories themselves | Not additional | Already accounted for in the 6,791-file / 6,484-unique-hash inventory. |

**Final status: BLOCKED.** There is no honest additional local source available within the requested search scope. Closing the L4/L5/L6 shortfall requires the user to provide or authorize new real repositories (with immutable URL/commit and per-file manifest), or to change the corpus requirements/policy; this audit does neither.
