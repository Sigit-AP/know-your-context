# Competitive corpus source-selection review

**Review date:** 2026-11-22 UTC  
**Decision:** prepare an auditable, non-executable, admission-pending selection record for L1-L4; leave L5/L6 blocked.  
**Selection record:** `bench/competitive/corpus/source-selection.json`

The record uses schema `competitive-corpus-source-selection.v2` and carries both top-level `status: admission_pending` and `executable: false`, plus the same explicit admission state. This is a proposal contract, not an executable materialization input. The existing materializer rejects any level whose `requirements` is missing, `null`, or not exactly the non-null integer object `{file_count, loc, bytes}`; it therefore refuses this proposal with `selection for <level> must declare exact requirements` before invoking corpus materialization.

## Scope and outcome

The selection record contains separate provenance entries for the seven measured Git trees, including absolute source path, full commit, file count, newline LOC, byte total, and measured content-tree SHA-256. It also records the L1-L4 selection rules and the frozen contract minima:

| Level | Files | LOC | Bytes | Selection status |
|---|---:|---:|---:|---|
| L1 | 100 | 5,843 | 400,000 | selected proposal; not materialized |
| L2 | 1,000 | 58,295 | 4,000,000 | selected proposal; not materialized |
| L3 | 5,000 | 294,082 | 20,000,000 | selected proposal; not materialized |
| L4 | 5,137 | 2,117,598 | 76,800,000 | selected proposal; not materialized |
| L5 | 10,274 | 4,235,196 | 153,600,000 | **blocked** |
| L6 | 20,548 | 8,470,392 | 307,200,000 | **blocked** |

No corpus files or benchmark manifests were generated. `exact_selected_totals` is intentionally null until whole files are selected, hashed, and independently measured. A null value is not an executable wildcard or permission to infer totals: proposal levels remain `admission_pending`, and materialization requires exact per-level `requirements` with all three integer fields present and non-null.

## Provenance and measured inventory

The measured source pool is the seven pinned repositories under `/root/src`:

- `graphify` — `10130e79ed9caf8f60d998073e097531eaa1a395`; 1,068 files / 406,049 newline LOC / 28,728,585 bytes.
- `codegraph` — `c30696703dcc01814d2531e24481fcbdd33572f7`; 1,695 / 3,100,044 / 170,882,899.
- `headroom` — `df11f2749862a0090db11f7fca3e7dc42a75b612`; 2,641 / 1,020,215 / 72,947,813.
- `pm-skills` — `07b34f64ee828df08953f505b7f747aef85ae7c6`; 161 / 36,481 / 6,298,622.
- `rtk` — `f16becacd2f40616839333b3e0e281e40a0bc823`; 798 / 255,085 / 9,337,838.
- `skills` — `49dd158d1076134a641b33efb035946536778336`; 190 / 10,155 / 739,146.
- `superpowers` — `bb92a77741419a4ab5f06e711a283343f1ada0c3`; 238 / 49,445 / 2,068,598.

The aggregate reported inventory is 6,791 files, 4,877,474 newline LOC, and 291,003,501 bytes before cross-repository duplicate removal. The source map reports this clears L4's aggregate thresholds but does not establish a valid manifest; exact file selection and duplicate audit remain required.

## Selection and duplicate policy

- Select whole tracked files only, ordered by `(source_id, relative_path)`.
- Use globally unused content hashes across L1-L6; compare bytes if a SHA-256 collision is encountered.
- Never copy, rename, concatenate, truncate, rewrite, re-encode, multiply rows, or generate padding.
- Exclude untracked files, `.git`, dependencies/vendor trees, build output, caches, generated code, binaries, secrets, and files outside the declared source root.
- Preserve source ID, commit, relative path, SHA-256, exact bytes, and LOC in the eventual per-file manifest.
- A source selection that fails a threshold is blocked; it is not padded or duplicated.

L1 proposes a 100-file selection from `graphify`; L2 proposes a disjoint 1,000-file selection from `codegraph`; L3 and L4 draw from the remaining globally unused files in the seven-repository pool. Because selection has not been materialized, these are auditable rules and source identities, not claims that the levels are admitted.

## L5/L6 blocked status

L5 and L6 have no honest selection from the observed inventory. Before any duplicate removal, the pool is short by at least 3,483 files for L5 and 13,757 files for L6. The shortage is decisive even though aggregate LOC and bytes are large enough in some combinations. Do not duplicate L4, extrapolate, or generate data. Re-open only after adding independently approved real repositories or archives with immutable identities and repeating the complete measurement and duplicate audit.

## Exact commands

All commands below are read-only except the JSON validation command, which only parses the file. They are the commands used or required to reproduce the recorded facts:

```bash
cd /root/know-your-context

# Validate the machine-readable selection record.
.venv/bin/python -m json.tool bench/competitive/corpus/source-selection.json >/dev/null

# Verify each recorded Git source commit.
for d in graphify codegraph headroom pm-skills rtk skills superpowers; do
  git -C "/root/src/$d" rev-parse HEAD
 done

# Read-only inventory method used by the source-map report.
.venv/bin/python - <<'PY'
from pathlib import Path
import hashlib, subprocess

def files(root):
    p = Path(root)
    names = subprocess.check_output(["git", "-C", str(p), "ls-files", "-z"]).decode().split("\0")
    return [p/n for n in names if n]

def measure(root):
    p = Path(root); fs = files(root); tree = hashlib.sha256()
    for f in sorted(fs):
        tree.update(f.relative_to(p).as_posix().encode()); tree.update(b"\0")
        data = f.read_bytes(); tree.update(hashlib.sha256(data).digest())
    return len(fs), sum(f.read_bytes().count(b"\n") for f in fs), sum(f.stat().st_size for f in fs), tree.hexdigest()

for root in ("/root/src/graphify", "/root/src/codegraph", "/root/src/headroom", "/root/src/pm-skills", "/root/src/rtk", "/root/src/skills", "/root/src/superpowers"):
    print(root, measure(root))
PY
```

The `source-selection.json` validation command must exit 0 before review. It does not materialize corpora and does not change the blocked/admission status.
