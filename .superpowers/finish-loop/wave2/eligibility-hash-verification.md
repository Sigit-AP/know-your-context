# Wave-2 independent hash verification of wave-1 eligibility artifacts

**Verdict: PASS for both sources** — graphify 1068/1068 files, codegraph 1695/1695 files.
Every claimed per-file SHA-256, byte count and Git blob OID matches the real bytes of the
pinned commit, recomputed with a method independent of the artifacts' own generation code.

- Verifier repo: `/root/know-your-context` at HEAD `4064f32e9e79abe3ca0e9195f4373511894faf60` (read-only for `/root/src`; no git writes anywhere).
- Machine-readable result: `eligibility-hash-verification.json` (same directory).
- Verifier script: `/root/.hermes/cache/scratch/verify_eligibility_hashes.py` (scratch, not a repo artifact).
- Run with `/root/know-your-context/.venv/bin/python`; interpreter exit code `0` on the final run.

## Per-source result

| | graphify | codegraph |
|---|---|---|
| Artifact | `wave1/graphify-eligibility.json` | `wave1/codegraph-eligibility.json` |
| Claimed HEAD (read from artifact) | `10130e79ed9caf8f60d998073e097531eaa1a395` | `c30696703dcc01814d2531e24481fcbdd33572f7` |
| `git rev-parse HEAD` (observed) | identical | identical |
| `git status --porcelain` | empty (0 lines) | empty (0 lines) |
| Claimed file records | 1068 (all unique) | 1695 (all unique) |
| Tracked files at pin (`ls-tree -r`) | 1068 | 1695 |
| Files byte-verified | **1068** | **1695** |
| SHA-256 mismatches | **0** | **0** |
| Byte-length mismatches | **0** | **0** |
| LOC (raw newline) mismatches | **0** | **0** |
| Claimed paths absent at pin | **0** | **0** |
| Tracked paths **unclaimed** | **0** | **0** |
| Blob-OID mismatches | **0** | **0** |
| git mode mismatches | **0** | **0** |
| License-evidence hash mismatches | **0** | **0** |
| Classification/rule tallies vs observed bytes | match | match |
| Tree OID | matches `2401e67d…` | matches `5a5f04f9…` |
| Header manifest digest | self-referential, see caveat | reproduces exactly |
| **Verdict** | **PASS** | **PASS** |

Classification totals re-derived from real bytes (not copied from the artifacts):
graphify 748 eligible / 320 excluded, 11 514 898 + 17 213 687 bytes; codegraph
1567 eligible / 128 excluded, 22 697 770 + 148 185 129 bytes. All match the claims.

## Commands used and exit codes

```bash
# 1. Pin and cleanliness (exit 0 for all)
git -C /root/src/graphify  rev-parse HEAD                       # 10130e79… exit 0
git -C /root/src/graphify  --no-optional-locks status --porcelain | wc -l   # 0 exit 0
git -C /root/src/graphify  ls-tree -r --full-tree HEAD | wc -l  # 1068 exit 0
git -C /root/src/graphify  rev-parse HEAD^{tree}                 # 2401e67d… exit 0
git -C /root/src/codegraph rev-parse HEAD                       # c3069670… exit 0
git -C /root/src/codegraph --no-optional-locks status --porcelain | wc -l  # 0 exit 0
git -C /root/src/codegraph ls-tree -r --full-tree HEAD | wc -l   # 1695 exit 0
git -C /root/src/codegraph rev-parse HEAD^{tree}                 # 5a5f04f9… exit 0

# 2. Full independent verification (sha256 / bytes / newline-LOC / blob OID / mode)
cd /root/know-your-context && .venv/bin/python \
  /root/.hermes/cache/scratch/verify_eligibility_hashes.py       # exit 0

# 3. Cross-tool spot checks, independent of the Python verifier (exit 0 each)
git -C /root/src/graphify show <pin>:LICENSE | sha256sum | wc -c
git -C /root/src/graphify show <pin>:CHANGELOG.md | sha256sum | wc -c
git -C /root/src/graphify show <pin>:graphify/extractors/resolution.py | sha256sum | wc -c
git -C /root/src/graphify show <pin>:docs/discord-banner.png | sha256sum | wc -c
git -C /root/src/codegraph show <pin>:LICENSE | sha256sum | wc -c
git -C /root/src/codegraph show <pin>:.claude/skills/add-lang/SKILL.md | sha256sum | wc -c

# 4. Independent shell byte-manifest for graphify (1068 lines, LC_ALL=C sort -k2)
git -C /root/src/graphify ls-tree -r --full-tree HEAD | \
  while IFS=$'\t' read -r meta p; do
    printf '%s  %s\n' "$(git cat-file blob "${meta##* }" | sha256sum | cut -d' ' -f1)" "$p"
  done | LC_ALL=C sort -k2 > graphify_manifest.txt && sha256sum graphify_manifest.txt
# -> fcc51a70554e9c6fddb1472ed8ae50216f08faf1c34a63e04ea3dd648d443926
```

Method: `git ls-tree -r -z --full-tree <claimed pin>` enumerates the tracked set at the
claimed commit; all blobs are fetched in one `git cat-file --batch` process; SHA-256, byte
length and newline count are computed from those bytes. The verifier never reads a hash out
of the artifacts except to compare it. The claimed HEAD is read from the artifact itself and
separately checked against the pin in the task brief, so a tampered header cannot pass.

### Why the method is independent

The verifier does not import, reuse or replay the artifacts' code path. It derives the file
set from Git (not from `files[]`), computes digests from blob bytes (not from a stored
manifest), and re-derives the aggregates (`counts`, `bytes_by_classification`, `counts_by_rule`)
from those recomputed bytes. The two cross-checks in step 3/4 use `git show`, `sha256sum` and
`wc`, i.e. entirely different tooling, and agree with the Python result to the byte.

### Verifier self-test (fail-closed proof, 13 negative controls)

Tampered copies of the artifacts were fed to the same verifier. Every one must FAIL — a
verifier that cannot fail proves nothing:

| Mutated copy | Result | Caught by |
|---|---|---|
| one `sha256` changed | FAIL | `sha256_mismatches=1` |
| one `bytes` off by 1 | FAIL | `bytes_mismatches=1` |
| one record deleted | FAIL | `tracked_paths_unclaimed=1` |
| one record's `git_blob` changed | FAIL | blob-OID mismatch |
| one `git_mode` changed | FAIL | mode mismatch |
| artifact `head` changed | FAIL | `head_matches_brief_pin=false` |
| ghost path appended | FAIL | `claimed_paths_absent=1` |
| license-evidence hash changed | FAIL | license-evidence mismatch |
| one `classification` flipped | FAIL | rule/class tally mismatch |
| codegraph `inventory_sha256` changed | FAIL | header digest mismatch |
| codegraph record deleted / `head` changed / `sha256` changed | FAIL | unclaimed / head / sha |

## Caveat (reported, does not change the verdict)

`graphify-eligibility.json` — the field `tracked_manifest_sha256`
(`431e1990b4494b43fc8c32f5da2149b7d449bfa1f7a7f02db498782e532285f0`) is **not a manifest of
real bytes**. It is `sha256(json.dumps(files, sort_keys=True, separators=(",",":")))`, i.e. a
digest of the artifact's own `files` array. It reproduces exactly (verified), so no per-file
claim is contradicted, but it carries no independent integrity value: anyone editing the JSON
can recompute it, and it cannot detect a coordinated edit to hashes and digest alike.

- Severity: **non-blocking metadata defect**, not a data error. Per-file claims verified 1068/1068.
- The sibling codegraph artifact documents and satisfies the correct convention
  (`inventory_sha256` = `"<sha256>  <path>\n"`, path-sorted) and recomputes exactly.
- The natural equivalent for graphify, recomputed from real bytes, is
  `fcc51a70554e9c6fddb1472ed8ae50216f08faf1c34a63e04ea3dd648d443926`
  (`<sha256>  <path>\n`, 1068 lines, path-sorted; confirmed twice — Python and `sha256sum`).
  Downstream admission should use this digest, not the self-referential field.

## Interpretation — read before quoting this PASS

**PASS means exactly one thing:** the eligibility metadata matches real pinned bytes. The
pins resolve, the worktrees are clean, every claimed path exists at that commit with the
claimed content, and no tracked file at that commit is missing from the claim set.

PASS does **not** mean:

- that the license/exclusion judgement is correct — whether `graphify/extractors/resolution.py`,
  the `worked/**` corpus, or codegraph's vendored grammars *should* be excluded is a
  licensing/methodology call this verification does not audit;
- that the `eligible` set is suitable for ingestion — eligibility is not admission;
- that any benchmark, ingest or product run happened — **none did**. No product ingested
  anything, no timing or quality number here is a benchmark result, and none of these
  numbers may be reported as performance;
- that the artifact's reasoning, rule ordering or report prose is right — only the
  hash/byte/path facts were re-derived.

What it does establish: the wave-1 artifacts are a faithful, complete description of the
tracked bytes at the two pinned commits, so downstream corpus materialization keyed on
these hashes will be building on real bytes rather than on stale or fabricated ones.

## Constraints honoured

Read-only against `/root/src` (`rev-parse`, `status`, `ls-tree`, `cat-file`, `show` only).
No `git add/commit/reset/stash/clean` anywhere. No benchmark run. No product ingestion.
No edits to any wave-1 artifact; the two files written are only
`wave2/eligibility-hash-verification.json` and this file.
