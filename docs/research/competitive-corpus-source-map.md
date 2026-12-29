# Competitive corpus source map (provenance-safe, read-only)

**Research date:** 2026-11-22 UTC  
**Repository observed:** `/root/know-your-context` at `4064f32e9e79abe3ca0e9195f4373511894faf60`  
**Purpose:** determine whether existing, real source trees can satisfy the frozen L1–L6 corpus contracts without generated files, row multiplication, or duplicate content.

## Constraints and interpretation

`bench/competitive/levels.py` is the admission authority. The required minima are:

| Level | Files | LOC | Bytes | Manifest |
|---|---:|---:|---:|---|
| L1 | 100 | 5,843 | 400,000 | `corpus/L1/manifest.json` |
| L2 | 1,000 | 58,295 | 4,000,000 | `corpus/L2/manifest.json` |
| L3 | 5,000 | 294,082 | 20,000,000 | `corpus/L3/manifest.json` |
| L4 | 5,137 | 2,117,598 | 76,800,000 | `corpus/L4/manifest.json` |
| L5 | 10,274 | 4,235,196 | 153,600,000 | `corpus/L5/manifest.json` |
| L6 | 20,548 | 8,470,392 | 307,200,000 | `corpus/L6/manifest.json` |

These are minimums, not permission to pad. A valid manifest must identify the original repository/archive, immutable revision or archive identity, relative path, byte hash, byte size, and the LOC counting method. A file may appear at most once in a level and must not be copied into another source tree under a new name. L5/L6 must be genuinely materialized and disjoint, not extrapolated from L4.

The plan in `docs/plans/finish-1-performance-hardware.md` independently confirms that L5/L6 are real workload contracts and explicitly forbids synthetic row multiplication or extrapolated timings.

## Measurement method

The following read-only commands were used from `/root/know-your-context`; all Python execution used `.venv/bin/python`.

```bash
cd /root/know-your-context
.venv/bin/python - <<'PY'
from pathlib import Path
import hashlib, subprocess

def files(root):
    p = Path(root)
    if (p/'.git').exists():
        names = subprocess.check_output(['git','-C',str(p),'ls-files','-z']).decode().split('\\0')
        return [p/n for n in names if n]
    return [x for x in p.rglob('*') if x.is_file() and '.git' not in x.parts and '__pycache__' not in x.parts]

def measure(root):
    fs = files(root)
    tree = hashlib.sha256()
    for f in sorted(fs):
        tree.update(f.relative_to(root).as_posix().encode())
        tree.update(b'\\0')
        tree.update(hashlib.sha256(f.read_bytes()).digest())
    return len(fs), sum(f.read_bytes().count(b'\\n') for f in fs), sum(f.stat().st_size for f in fs), tree.hexdigest()
PY
```

`LOC` below is reproducible newline count, deliberately reported as a conservative mechanical availability measure. It is not silently substituted for a later language-aware manifest count; the final manifest should also record the exact `pygount`/language rule if that is the benchmark's chosen LOC definition. Git trees use `git ls-files`, so ignored build products, dependency directories, and untracked material are excluded.

## Existing source trees and archives

| Source tree | Immutable identity | Files | newline LOC | Bytes | Content-tree SHA-256 |
|---|---|---:|---:|---:|---|
| `/root/know-your-context/bench/corpus` | repo HEAD `4064f32e…` | 29 (28 corpus documents + manifest) | 655 | 59,356 | `2967e0abf2ca9a13ef2fe7e3138f86f197cb2a6acbfdba89c363a08bac106e3c` |
| `/root/.cache/uv/archive-v0/nT1KSJFhg2YwFYTe/requests` | uv archive; no Git revision | 20 | 6,385 | 217,284 | `996d967b530d956c85438c2896f5b9bda6bdef1aab21a92a9db680dd9b21ea01` |
| `/root/.hermes/hermes-agent/node_modules/chalk` | Git HEAD `bf0203a…` (installed dependency tree) | 12 | 1,711 | 44,342 | `629b36769ad000d09621d7c78d4168c1bec031633ce7de6bfd018a4a91eebb8f` |
| `/root/.cargo/git/checkouts/tree-sitter-python-0f2b119300b8b01b/26855ea` | Git commit `26855eabccb19c6abf499fbc5b8dc7cc9ab8bc64` | 76 | 156,472 | 4,106,984 | `3d5e8a45a8dc2b92513b5c359c1f87e650ec54892343a2ef97c14d5f432d4340` |
| `/root/src/graphify` | Git HEAD `10130e7…` | 1,068 | 406,049 | 28,728,585 | `fb80f2b6d33d8dc3657c6991db1b281b9ae426b93fee863df560b6509105095b` |
| `/root/src/codegraph` | Git HEAD `c306967…` | 1,695 | 3,100,044 | 170,882,899 | `ea01726c3ced24d63bef810e5951e405caa33eeed6eff4202435a4c607171876` |
| `/root/src/headroom` | Git HEAD `df11f27…` | 2,641 | 1,020,215 | 72,947,813 | `08d0bfcb59db06cc6b4a5acd5047203a6b4901003cb7497e64d31282735f8f93` |
| `/root/src/pm-skills` | Git HEAD `07b34f6…` | 161 | 36,481 | 6,298,622 | `37fbe6a52bc92c9f2bb76cdafcde23a66d009a8b40b938ac042c0ced8c73247` |
| `/root/src/rtk` | Git HEAD `f16beca…` | 798 | 255,085 | 9,337,838 | `6dd36414ca75bcb65061e1cea88626e934366b0a91489863e5ac938874ac59cb` |
| `/root/src/skills` | Git HEAD `49dd158…` | 190 | 10,155 | 739,146 | `ba52ef953d3612a0ea196fdd6ca20bea4471deca685077640f09bce12755d410` |
| `/root/src/superpowers` | Git HEAD `bb92a77…` | 238 | 49,445 | 2,068,598 | `263eec65c2a6625a5c336b466e3fc0c545d38b99be09a404f59c6a2469df156a` |

The `chalk` tree under `/root/.hermes/tools/node-26.12.1-linux-x64/.../npm/node_modules/chalk` was also checked: 7 files, 797 newline LOC, 19,484 bytes, tree hash `56863f0c8f5915d6feaa9774c57e57dd472d00aa51a4eb50bb526c6a4b5e15e`; it is a second installed copy, not independent corpus provenance and should not be combined with the other chalk copy.

## Feasibility map

### Single-tree feasibility

- **L1:** `/root/src/graphify` alone exceeds all three minima. It is the smallest clearly identified real repository that can supply L1 without touching the local benchmark corpus. `/root/src/codegraph` also qualifies.
- **L2:** `/root/src/graphify` alone qualifies on files, LOC, and bytes; `/root/src/codegraph` qualifies as well.
- **L3:** `/root/src/codegraph` qualifies on all three minima. `/root/src/graphify` fails the 5,000-file and 20 MB minima. No smaller listed tree qualifies.
- **L4:** no single listed tree qualifies: codegraph has 1,695 files; headroom has 2,641; graphify has 1,068. The largest individual tree does meet the LOC/byte minima but not file count.
- **L5/L6:** no single listed tree qualifies, and no listed set supplies enough files for L5/L6 under the currently observed inventory.

### Disjoint-union feasibility

The seven `/root/src` Git repositories together contain **6,791 tracked files, 4,877,474 newline LOC, and 291,003,501 bytes** before cross-repository content deduplication. This is sufficient in aggregate for L4's 5,137 files / 2,117,598 LOC / 76,800,000 bytes, assuming a manifest-level duplicate-content audit removes any identical files. It is **not** sufficient for L5 (10,274 files) or L6 (20,548 files), regardless of their ample aggregate LOC/bytes.

A four-tree union of the local benchmark corpus, requests archive, chalk, and tree-sitter-python contains only **106 content-unique files, 164,552 newline LOC, and 4,368,364 bytes**. It cannot qualify for any level because the file-count minimum already fails at L1. These archives are useful provenance candidates only as supplementary material, not as the primary scale source.

## Recommended provenance-safe map

| Level | Recommended source map | Status | Reason |
|---|---|---|---|
| L1 | A deterministic, hash-selected subset of `/root/src/graphify` (100 files) | **Available** | One real revision exceeds every minimum; no artificial padding. Record why files were selected and retain the full-tree hash. |
| L2 | A disjoint deterministic subset of `/root/src/graphify` (1,000 files), or a full/subset `/root/src/codegraph` | **Available** | Both repositories exceed the contract. Prefer one repository per level only if cross-level non-duplication is required; otherwise use separate immutable manifests. |
| L3 | A deterministic 5,000-file union drawn from the seven `/root/src` repositories, with `/root/src/codegraph` as the primary tree | **Available from current inventory** | Codegraph supplies the LOC/bytes but not files; add only real files from other pinned repositories and deduplicate by content hash. |
| L4 | A deterministic 5,137-file union across pinned `/root/src` repositories, primarily codegraph/headroom/graphify | **Available from current inventory** | Aggregate inventory clears all minima; exact selection must be materialized and audited for duplicate bytes and license/provenance metadata. |
| L5 | No valid map from currently observed local sources | **Gap** | Current seven-repo inventory is 3,483 files short before deduplication. Obtain additional real repositories/archives with immutable identities; do not duplicate L4 or extrapolate. |
| L6 | No valid map from currently observed local sources | **Gap** | Current inventory is 13,757 files short before deduplication. This needs a substantially larger approved corpus pool, not a larger manifest over the same files. |

For L1/L2, selecting subsets from the same repository is technically provenance-safe but can create a non-neutral benchmark and can violate an eventual policy of cross-level disjointness. The preferred policy is: freeze one source revision per level, never reuse a file hash across levels, and publish the selection algorithm before materialization. If the benchmark instead permits the same immutable source tree for multiple levels, say so explicitly and treat levels as size-scaled workloads, not independent corpora.

## Exact manifest and duplicate-control procedure (proposal)

1. Freeze repository commit/archive identity and full-tree hash for every source.
2. Enumerate only tracked files (`git ls-files -z`) or archive members; reject symlinks, generated build output, vendored dependencies, and files outside the declared source root.
3. Compute each file's relative path, SHA-256, byte length, and newline count. Reject duplicate content globally across all L1–L6 manifests (`sha256` collision policy should still compare bytes).
4. Select files using a deterministic, documented order such as `(source_id, relative_path)` and stop only after all three minima are met. Do not truncate files, concatenate files, rename files, or add generated manifests to satisfy a minimum.
5. Preserve the original source path and revision in each manifest entry. A copied materialization directory is only a transport representation; provenance is the original source identity plus per-file hash.
6. Run the exact admission check and a second independent inventory pass. The manifest's computed totals must equal the materialized tree; otherwise mark the level `BELUM_TERUKUR`.

Suggested audit commands for a future materialization (not run here and intentionally not creating corpus files):

```bash
# source identities and tracked trees
git -C /root/src/codegraph rev-parse HEAD
git -C /root/src/graphify rev-parse HEAD
git -C /root/src/headroom rev-parse HEAD
sha256sum /path/to/approved-archive.tar.zst

# inspect a candidate materialization without changing it
.venv/bin/python tools/corpus_audit.py --manifest /path/to/manifest.json --no-write
.venv/bin/python -m bench.competitive.verifier --level L4 --manifest /path/to/manifest.json
```

The last two commands are proposed interfaces: they were not claimed as existing tools. The currently authoritative checks are `bench/competitive/levels.py` and `bench/run.py check`; do not treat a future audit command as evidence until it exists and is independently exercised.

## Gaps and recommendation

- `corpus/L1` through `corpus/L6` are absent in this checkout; this report does not create them.
- The observed local benchmark corpus is only 28 documents / 446 document LOC (29 files including its manifest), so it cannot be promoted to any level.
- Requests, chalk, and tree-sitter-python are real archives/trees but are individually far below the file minima and should not be repeated or used as filler.
- The current inventory can support a provenance-safe **L1–L4 materialization**, subject to deterministic selection, duplicate audit, license review, and final LOC-rule confirmation. It cannot support L5/L6.
- **Recommendation:** approve and hash the seven `/root/src` Git revisions as a pool, build only L1–L4 manifests from globally content-unique tracked files, and leave L5/L6 explicitly `BELUM_TERUKUR` until additional real repositories or archives are acquired. Do not alter `levels.py` minima, manufacture files, duplicate content, or report a benchmark result for an unmaterialized level.

No source files or corpus files were modified by this research. Only this report was created.
