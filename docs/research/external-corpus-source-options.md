# External corpus source options for L4–L6

**Research date:** 2026-11-22 UTC
**Scope:** report-only discovery. No repository was cloned, downloaded into the project, materialized, admitted, deduplicated against the local pool, or benchmarked by this document.

## Decision

The local seven-repository pool remains insufficient: 6,791 tracked files / 6,484 unique content hashes. L4 needs 5,137 files after L1–L3 allocation and currently has only 384; L5 needs 10,274 files and L6 needs 20,548. The options below are **external candidates**, not available benchmark inputs.

`REQUIRES_APPROVAL` means the official upstream and immutable revision were inspected, but project authorization, license review, retrieval, per-file hashing, and overlap admission are still outstanding. `AVAILABLE` is reserved for a source already present locally and admitted; none of these external options qualifies. `BLOCKED` means it cannot be used under the current evidence.

## Candidate inventory

The file and byte figures below are GitHub API tree observations at the pinned commit, not a local inventory. `blob_count` is an upper-bound candidate file count before exclusions; it includes tests, docs, configuration, and other tracked blobs. API `size` is the sum of reported blob sizes. LOC is **not claimed** until a shallow checkout/archive is independently inventoried with the project newline-byte rule. Large repos may contain generated/vendor/build material that must be excluded. The API observations were read from each repository's official `repos/<owner>/<repo>` metadata, commit, and recursive-tree endpoints; the tree responses were not treated as downloaded corpus content.

| Candidate | Explicit project provenance | Pinned revision | License reported by official repository metadata | Observed candidate scale (files / LOC / bytes) | Status | Exact next action |
|---|---|---|---|---:|---|---|
| [Microsoft VS Code](https://github.com/microsoft/vscode) | Named by CodeGraph's benchmark documentation | `03cc76c085e3c09fe1a9e679f0abe41fa8abf8f9` (`main`) | MIT | **21,615 / pending / 366,667,761 B** | `REQUIRES_APPROVAL` | Approve this source and its exclusions; then shallow-fetch the commit, verify the commit, inventory tracked eligible files, and compare every SHA-256 against the global assigned-hash set. |
| [Excalidraw](https://github.com/excalidraw/excalidraw) | Named by CodeGraph's benchmark documentation | `9c2e462ec23e54c4cf0493328840d6a27191c674` (`master`) | MIT | **1,342 / pending / 57,317,919 B** | `REQUIRES_APPROVAL` | Approve; shallow-fetch the pinned commit; exclude generated/dependency trees; inventory and run global overlap audit. |
| [Django](https://github.com/django/django) | Named by CodeGraph's benchmark documentation | `0eae0b2584ed1e13d696ae1a5d8016a5c2dc7149` (`main`) | BSD-3-Clause | **7,104 / pending / 46,398,844 B** | `REQUIRES_APPROVAL` | Approve license and source boundary; fetch and inventory the pinned tree; verify `LICENSE`, exclusions, hashes, LOC, and overlap before allocation. |
| [Tokio](https://github.com/tokio-rs/tokio) | Named by CodeGraph's benchmark documentation | `675ba8164071a6eee3dd1f3cb4fbdc1d3664396e` (`master`) | MIT | **892 / pending / 6,512,259 B** | `REQUIRES_APPROVAL` | Approve; fetch the pinned tree; inventory only eligible source/test files and report its contribution after global deduplication. |
| [OkHttp](https://github.com/square/okhttp) | Named by CodeGraph's benchmark documentation | `b2af3182b8ccd40a64539f3fd466ce67e9c7c5fd` (`main`) | Apache-2.0 | **846 / pending / 7,963,135 B** | `REQUIRES_APPROVAL` | Approve Apache-2.0 source use; fetch and inventory the pinned commit, including NOTICE/license obligations, then deduplicate globally. |
| [Gin](https://github.com/gin-gonic/gin) | Named by CodeGraph's benchmark documentation | `0f09c3a9b4626d9fe9979cf4d0521d6ae32ab646` (`master`) | MIT | **130 / pending / 886,166 B** | `REQUIRES_APPROVAL` | Approve; fetch and inventory. This is a small supplement and cannot close L4–L6 alone. |
| [Alamofire](https://github.com/Alamofire/Alamofire) | Named by CodeGraph's benchmark documentation | `dea4bab91767a971d6e112bc955c6a82295589b7` (`master`) | MIT | **571 / pending / 22,791,417 B** | `REQUIRES_APPROVAL` | Approve; fetch and inventory the pinned tree, then run global hash overlap and license-file checks. |
| [ERPNext](https://github.com/frappe/erpnext) | Named by Graphify's benchmark documentation | `7f6060653f36c75f0c1823d97c3d487af4ed486a` (`develop`) | GPL-3.0 | **5,984 / pending / 190,394,877 B** | `REQUIRES_APPROVAL` | Obtain explicit approval for GPL-3.0 corpus use and the benchmark's redistribution/adapter policy; only then fetch, inspect license boundaries/dependencies, inventory, and deduplicate. |
| [FastAPI](https://github.com/fastapi/fastapi) | Named by Graphify's benchmark documentation | `05e6df7e906c3decba377c37548019973f40bf15` (`master`) | MIT | **3,279 / pending / 35,847,768 B** | `REQUIRES_APPROVAL` | Approve; fetch and inventory the pinned tree, exclude generated/dependency material, and run global overlap audit. |

### What the scale projection does and does not establish

The API observations suggest that VS Code alone could plausibly exceed the raw L5 file minimum and that VS Code plus other candidates could plausibly provide raw L6 scale. That is **not** a capacity claim: the figures include files that may be excluded, do not measure LOC under the project rule, do not remove cross-source duplicates, and do not account for files already assigned to L1–L4. No candidate is therefore `AVAILABLE` or `ADMITTED`.

The explicit provenance references are the checked-in project audit's statements that Graphify names ERPNext/FastAPI and CodeGraph names VS Code, Excalidraw, Django, Tokio, OkHttp, Gin, and Alamofire. Those names are intended inputs only until their URL, revision, license, source boundary, and manifest are captured. [See `docs/research/competitive-source-provenance.md`.]

## Recommended acquisition order

1. **VS Code first:** largest observed file pool and a CodeGraph-explicit source. It is the only single candidate here that appears large enough by raw file count to materially change L5/L6 feasibility.
2. **Django, ERPNext, and FastAPI next:** substantial independent pools, but ERPNext requires a separate GPL-3.0 policy decision before retrieval or redistribution.
3. **Excalidraw, Alamofire, Tokio, OkHttp, and Gin:** supplements that improve breadth only after their eligibility and overlap are measured.

This order is a retrieval priority, not a selection decision. The deterministic allocation rule must be frozen before looking at post-deduplication totals, and no source may be selected merely because its apparent size matches a target.

## Reproducible retrieval and measurement command

This is the proposed next command; it was **not run** and must not be represented as an availability result. It uses a temporary staging directory outside the canonical corpus and a full commit SHA, then inventories the Git tree without changing project files:

```bash
set -eu
repo='https://github.com/microsoft/vscode.git'
commit='03cc76c085e3c09fe1a9e679f0abe41fa8abf8f9'
stage="${TMPDIR:-/root/.hermes/cache/scratch}/kyc-corpus-stage/vscode-${commit}"
git clone --filter=blob:none --no-checkout --depth=1 "$repo" "$stage"
git -C "$stage" fetch --depth=1 origin "$commit"
git -C "$stage" checkout --detach "$commit"

# After the approved exclusion policy is frozen, inventory tracked files.
.venv/bin/python - "$stage" "$commit" <<'PY'
import hashlib, json, os, subprocess, sys
root, revision = sys.argv[1:]
names = subprocess.check_output(
    ["git", "-C", root, "ls-tree", "-r", "--name-only", revision], text=True
).splitlines()
rows = []
for rel in names:
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        continue
    data = open(path, "rb").read()
    rows.append({"path": rel, "sha256": hashlib.sha256(data).hexdigest(),
                 "bytes": len(data), "loc": data.count(b"\\n")})
print(json.dumps({"revision": revision, "files": len(rows),
  "loc": sum(x["loc"] for x in rows),
  "bytes": sum(x["bytes"] for x in rows), "entries": rows}, sort_keys=True))
PY
```

The inline command is a measurement specification for an approved staged checkout, not evidence that the source is available. Apply the frozen exclusions before treating its totals as eligible. A valid candidate ledger must additionally record URL, exact commit, declared subpath, license evidence, exclusion rules, canonical relative path, SHA-256, exact bytes, newline LOC, and a tree digest.

For every approved candidate, replace the repository and commit values, keep the same audit version and exclusion policy, and run a second fresh-process inventory. Do not fetch all candidates concurrently or download huge data before approval; use shallow/filter retrieval and stop when a candidate is demonstrably irrelevant or blocked.

## Global overlap and deduplication plan

1. Freeze the current source-selection baseline and accepted assigned-hash set for L1–L3. The current local audit found 307 duplicate occurrences and 6,484 unique hashes; those hashes remain reserved.
2. For each candidate, hash eligible whole files before allocation. SHA-256 is the identity key, with byte comparison on any collision.
3. Classify each candidate file as `new`, `duplicate-existing`, `duplicate-candidate`, or `collision-needs-byte-check`. Retain provenance aliases in the ledger, but count each byte identity once globally across L1–L6.
4. Exclude `.git`, dependency/vendor trees, build outputs, caches, generated artifacts, binaries/secrets, symlink escapes, and any other policy-excluded material. Do not truncate, rewrite, concatenate, rename, or generate files.
5. Freeze a deterministic order such as `(source_id, relative_path)` before allocation. Allocate in dependency order L1 → L6, never moving a file between levels after observing totals.
6. Require two fresh-process inventories with identical file hashes, counts, LOC, bytes, duplicate classifications, and threshold decisions. A candidate that passes aggregate bytes but fails file count or license/provenance is `SHORT` or `BLOCKED`, not a pass.
7. Publish a candidate ledger and per-level manifests only after review. Until then, L4–L6 remain `BELUM TERUKUR`; no competitor run may consume a staged tree.

## Status and next action

| Scope | Current status | Next action |
|---|---|---|
| External options generally | `REQUIRES_APPROVAL` | Operator approves specific repositories, revisions, licenses, and retrieval budget; record the approval in the recovery state. |
| L4 | `BLOCKED` / `BELUM TERUKUR` | Resolve the lower-bound admission contract, then acquire approved sources and prove 5,137 globally new files beyond accepted L1–L3. |
| L5 | `BLOCKED` / `BELUM TERUKUR` | Acquire and inventory approved sources; prove 10,274 globally new eligible files beyond accepted L1–L4 and an accepted L4 ancestor. |
| L6 | `BLOCKED` / `BELUM TERUKUR` | Acquire and inventory approved sources; prove 20,548 globally new eligible files beyond accepted L1–L5 and an accepted L5 ancestor. |
| Benchmark matrix | `BELUM TERUKUR` | Do not benchmark until manifests are admitted, fan-out is rehashed for all products, and clean repeated runs have a single run identity. |

**Exact immediate next action:** obtain explicit approval for a bounded candidate set—recommended first tranche `microsoft/vscode`, `django/django`, `fastapi/fastapi`, and (only after the GPL-3.0 decision) `frappe/erpnext`—then run the staged, two-pass inventory for those exact commits. If approval is not granted, leave every candidate `REQUIRES_APPROVAL` and the L4–L6 cells `BLOCKED`/`BELUM TERUKUR`.

## Sources

- Official repository metadata and commit/tree observations: the nine official GitHub repository URLs in the candidate table (retrieved 2026-11-22 UTC).
- Project constraints and named-source provenance: `docs/research/additional-corpus-source-audit.md`, `docs/research/corpus-shortfall-recovery-plan.md`, `docs/research/benchmark-readiness-status.md`, `docs/research/competitive-source-provenance.md`, and `bench/competitive/levels.py`.
