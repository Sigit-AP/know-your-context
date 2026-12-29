# Next admission-wave review

**Review date:** 2026-11-22 UTC  
**Repository:** `/root/know-your-context`  
**Observed HEAD:** `4064f32e9e79abe3ca0e9195f4373511894faf60`  
**Scope:** independent audit of the dependency graph after the canonical tree-hash correction; no benchmark, source edit, corpus edit, or commit is authorized here.

## Decision

**Do not benchmark.** The next smallest valid wave is an **admission-closure wave for one frozen L4 candidate**, with three disjoint read-only owners and one coordinator. It may produce a new candidate-generation review record, but it may not change `STAGED_NOT_ADMITTED`, publish an admitted generation, or create benchmark input until every gate below passes.

The wave is valid only **after** the canonical hash fix has been applied to a new inventory generation and independently reverified. The current checkout has not applied that migration: `bench/competitive/corpus/source-selection.json` still carries six invalid legacy pins (codegraph, headroom, pm-skills, rtk, skills, superpowers), while `docs/research/canonical-hash-migration.md` records their replacement digests as proposed evidence only.

## Critical path

| Path | Current evidence | Blocking dependency | Critical-path judgment |
|---|---|---|---|
| Acquisition | L4 staging exists: 12,939 files, 4,698,899 LOC, 219,223,954 bytes; two staged verifier outputs agree. The seven-source inventory has 6,484 unique hashes and cannot satisfy L1–L4 global minima. | Canonical pins and source/provenance policy must be frozen; no new acquisition is needed for this staged L4 candidate unless review rejects a source. | **Not the immediate bottleneck**, but any rejected source reopens acquisition. |
| Allocation | Existing L1–L3 sequential candidate consumes 6,100 files and leaves 384 for L4, versus 5,137 required. The current seven-source pool cannot satisfy global no-reuse L1–L4. | Accepted immutable L1–L3 ancestor manifests and a single L4-first reservation/allocation ledger are absent. | **Upstream feasibility constraint**, not closable by rearranging the current pool. |
| Admission | L4 is `STAGED_NOT_ADMITTED`; `benchmark_authorized=false`; ancestor manifests, independent license/security review, anti-padding review, atomic publication/rollback evidence, and owner signature are absent. | Canonical inventory generation plus the five admission artifacts listed below. | **Critical path: admission.** It is the first path that can advance a candidate without inventing capacity or running a benchmark. |

A canonical hash match alone is not admission. If the corrected inventory still proves that the selected levels cannot be globally disjoint, stop with `INSUFFICIENT_UNIQUE_CAPACITY`; do not materialize L1–L3 independently and do not backfill L4 from them.

## Smallest valid sub-agent wave

Dispatch exactly these three scopes after the hash migration is independently confirmed. Each agent is read-only, uses `.venv/bin/python`, writes only its named report, and returns at most 20–30 lines with the report path. No agent runs a benchmark or backgrounds a process.

1. **Canonical inventory verifier** — report only: `scratch/<run-id>/canonical-inventory-verifier.md`. Recompute every source commit/tree digest from Git objects using `git-blob-path-sha256-v1`; compare against the new inventory generation; report dirty trees, unsupported modes, empty files, and digest drift. It must not edit `source-selection.json`.
2. **Independent admission reviewer** — report only: `scratch/<run-id>/l4-admission-review.md`. Review the frozen L4 candidate's per-source provenance, licenses, exclusions, global overlap, empty/generated/vendor/secret/padding policy, and digest-bound totals. It must classify each gate `PASS`, `FAIL`, or `UNVERIFIED`; it must not sign or publish.
3. **Lineage/publication verifier** — report only: `scratch/<run-id>/lineage-publication-review.md`. Verify whether accepted immutable L1–L3 ancestor manifests exist, whether L4 references them and excludes their hashes, and whether a fresh-generation atomic publication plus rollback proof exists. It must not create ancestors or alter the staged tree.

The coordinator then reconciles the three reports against raw artifacts. If any report is `FAIL` or `UNVERIFIED`, the result remains `STAGED_NOT_ADMITTED` and the affected benchmark cells remain `BELUM TERUKUR`. A fourth allocation-planning agent is **not** justified in this wave: current arithmetic already proves the seven-source global pool is infeasible, and planning cannot create missing unique content.

## Exact command sequence

Run from `/root/know-your-context`; preserve the operator kill switch and use a new run ID. The sequence is intentionally fail-closed and contains no benchmark command.

```bash
cd /root/know-your-context
RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)-admission-wave"
OUT="/root/.hermes/cache/scratch/admission-wave/$RUN_ID"
mkdir -p "$OUT"
printf '%s\n' 'PAUSED unless explicitly opened' > /root/.hermes/cache/scratch/admission-wave/loop-pause-all

git rev-parse HEAD | tee "$OUT/head.txt"
git status --short | tee "$OUT/status.txt"
.venv/bin/python --version | tee "$OUT/python.txt"
sha256sum bench/competitive/corpus/source-selection.json | tee "$OUT/source-selection.sha256"
sha256sum .cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json | tee "$OUT/l4-manifest.sha256"

# 1. Canonical hash migration: read-only recomputation and independent repeat.
# This script reads Git objects only; it does not edit the inventory.
cat > "$OUT/canonical_check.py" <<'PY'
import hashlib, json, subprocess
from pathlib import Path
from bench.competitive.corpus.allocate_admitted import AllocationError, _pinned_files, _tree_hash
inv = json.loads(Path('.cache/competitive-acquisition/20261122-admission/inventory.json').read_text())
for source in inv['sources']:
    root, commit = Path(source['path']), source['commit']
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args])
    assert git('rev-parse', 'HEAD').decode().strip() == commit
    assert not git('status', '--porcelain')
    rows = []
    for entry in git('ls-tree', '-rz', '--full-tree', commit).split(b'\\0'):
        if not entry: continue
        meta, name = entry.split(b'\\t', 1)
        mode, kind, oid = meta.split()
        assert kind == b'blob' and mode in (b'100644', b'100755', b'120000')
        name.decode('utf-8', errors='strict')
        rows.append((name, git('cat-file', 'blob', oid.decode())))
    digest = hashlib.sha256()
    for name, data in sorted(rows):
        digest.update(name + b'\\0' + hashlib.sha256(data).digest())
    canonical = digest.hexdigest()
    assert canonical == _tree_hash([(name.decode(), data) for name, data in rows])
    try:
        _pinned_files(source); gate = 'PASS'
    except AllocationError as exc:
        gate = str(exc)
    print(json.dumps({'source': source['source_id'], 'canonical': canonical,
        'expected': source['tree_sha256'], 'gate': gate}, sort_keys=True))
PY
.venv/bin/python "$OUT/canonical_check.py" > "$OUT/canonical-pass-1.jsonl"
.venv/bin/python "$OUT/canonical_check.py" > "$OUT/canonical-pass-2.jsonl"
cmp "$OUT/canonical-pass-1.jsonl" "$OUT/canonical-pass-2.jsonl"

# 2. Confirm the current staged candidate is still only a candidate.
.venv/bin/python -m bench.competitive.corpus.verify_acquisition \
  .cache/competitive-acquisition/20261122-l4/manifest-admission/manifest.json \
  > "$OUT/l4-verifier.json"

# 3. Independently re-run the staged tree verifier twice.
.venv/bin/python .cache/competitive-acquisition/20261122-l4/verify.py \
  .cache/competitive-acquisition/20261122-l4/staging/L4 \
  --manifest .cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json \
  > "$OUT/tree-pass-1.json"
.venv/bin/python .cache/competitive-acquisition/20261122-l4/verify.py \
  .cache/competitive-acquisition/20261122-l4/staging/L4 \
  --manifest .cache/competitive-acquisition/20261122-l4/staging/L4/manifest.json \
  > "$OUT/tree-pass-2.json"
cmp "$OUT/tree-pass-1.json" "$OUT/tree-pass-2.json"

# 4. The current proposal must remain non-executable; expected refusal.
.venv/bin/python -m bench.competitive.corpus.materialize_levels \
  bench/competitive/corpus/source-selection.json "$OUT/should-not-materialize"
# Expected: non-zero refusal because status=admission_pending and requirements
# are null. Any zero exit is a fail-closedness defect.

# 5. Run the admission-contract tests only; still no benchmark.
.venv/bin/pytest tests/competitive/test_corpus_builder.py \
  tests/competitive/test_admission_diagnostics.py -q
```

The two `python - <<'PY'` blocks above are placeholders for the **already recorded, exact read-only command**; the operator must paste that command from `canonical-hash-migration.md`, not execute a comment-only stub. A migration is not accepted until both real outputs are retained and byte-identical.

## Acceptance gates

All gates are required; there is no partial `ADMITTED` state.

1. **Hash gate:** new inventory records `hash_algorithm: git-blob-path-sha256-v1`; every declared commit matches; two fresh canonical recomputations are identical; no unsupported Git object/mode/path appears; empty files remain explicit rejections.
2. **Candidate gate:** L4 manifest is immutable/frozen by digest; observed totals are recomputed from bytes; `lower_bound` semantics are explicit; per-file hashes and corpus digest agree; no manifest is edited after hashing.
3. **Provenance/license gate:** every selected file maps to an immutable source revision/path; an independent reviewer records license identity, obligations, redistribution boundary, and security disposition for every source. Retrieved license text alone is **UNVERIFIED**.
4. **Overlap/anti-padding gate:** independent review proves global content-hash uniqueness against accepted ancestors and candidate sources, and rejects empty, generated, vendor, cache, secret, copied, padded, truncated, concatenated, or transformed content. Producer uniqueness output alone is **UNVERIFIED**.
5. **Lineage gate:** accepted immutable L1, L2, and L3 manifests exist and are digest-linked, or the candidate is explicitly blocked. Research notes and `selected_not_materialized` records are not ancestors.
6. **Publication gate:** a fresh generation is materialized outside the live path, verified twice with identical substantive output, atomically published, and rollback-tested while retaining the prior generation. A staging directory is not publication.
7. **Authorization gate:** an authorized owner signs the final manifest and corpus digests. `null`, placeholder, self-asserted, or mismatched signatures fail.
8. **Benchmark gate:** only after 1–7 pass may a benchmark preflight run. Before that, all cells remain `BELUM TERUKUR`; no product adapter or stress harness may be invoked.

## Unverified register

| Item | State | Required evidence |
|---|---|---|
| Canonical pin migration applied to inventory | **UNVERIFIED / currently false** | New inventory generation plus two independent matching recomputations |
| Global L1–L4 feasible allocation | **UNVERIFIED / current seven-source evidence says no** | One L4-first, globally deduplicated allocation ledger; otherwise `INSUFFICIENT_UNIQUE_CAPACITY` |
| L1–L3 accepted ancestor manifests | **UNVERIFIED / absent in reviewed artifacts** | Immutable manifests and digests |
| L4 independent license/security review | **UNVERIFIED** | Attributable per-source decision |
| L4 anti-padding/overlap review | **UNVERIFIED** | Independent file-set review and global duplicate report |
| L4 manifest completeness under admission schema | **UNVERIFIED / current candidate incomplete** | Non-null totals, files, requirements, lineage, and digest-bound record |
| Atomic publication and rollback | **UNVERIFIED / staging only** | Fresh generation, atomic switch, rollback evidence |
| Owner admission signature | **UNVERIFIED / null** | Real signature over final manifest and corpus digests |
| Byte-identical fan-out to all products | **UNVERIFIED** | Independent hashes of KYC, Graphify, and CodeGraph inputs |
| Any current benchmark cell | **BELUM TERUKUR** | Admitted corpus, same-window raw output, exit evidence, and complete run identity |

## Stop conditions

Stop and preserve artifacts if a canonical digest differs, a source is dirty, an ancestor is missing, any license/security or overlap check fails, the global allocator cannot satisfy the declared minima, verifier passes disagree, publication is non-atomic, or authorization is absent. Do not lower minima, reuse content, pad/truncate files, repair a digest by hand, or infer benchmark readiness from a successful acquisition/preflight command.

**Audit conclusion:** after canonical hash correction, admission—not acquisition—is the critical path. The smallest defensible next wave is the three-owner admission-closure review above; it can either produce independently verified closure evidence or a precise blocked record, but it cannot honestly produce a benchmark result on the current artifacts.
