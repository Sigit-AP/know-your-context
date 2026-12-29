# Competitive corpus admission plan: L1–L6

**Status:** plan only. No corpus is admitted and no benchmark is authorized by this document.

## Decision and current blockers

The competitive level contract is already defined in `bench/competitive/levels.py`. Its
`CorpusRequirement` values are **minimums**, while concurrency and query count are exact.
A level is not runnable merely because the contract exists: its manifest must exist, be
verified, and point at a materialized corpus.

| Level | Required files (minimum) | Required LOC (minimum) | Required UTF-8 bytes (minimum) | Required manifest | Current status/blocker |
|---|---:|---:|---:|---|---|
| L1 | 100 | 5,843 | 400,000 | `corpus/L1/manifest.json` | **BLOCKED:** manifest and materialized level directory are absent |
| L2 | 1,000 | 58,295 | 4,000,000 | `corpus/L2/manifest.json` | **BLOCKED:** manifest and materialized level directory are absent |
| L3 | 5,000 | 294,082 | 20,000,000 | `corpus/L3/manifest.json` | **BLOCKED:** manifest and materialized level directory are absent |
| L4 | 5,137 | 2,117,598 | 76,800,000 | `corpus/L4/manifest.json` | **BLOCKED:** manifest and materialized level directory are absent |
| L5 | 10,274 | 4,235,196 | 153,600,000 | `corpus/L5/manifest.json` | **BLOCKED:** manifest and materialized level directory are absent; no honest candidate has been verified |
| L6 | 20,548 | 8,470,392 | 307,200,000 | `corpus/L6/manifest.json` | **BLOCKED:** manifest and materialized level directory are absent; no honest candidate has been verified |

The checked-in `bench/corpus/` is a different 28-file corpus: measured locally at 446
newline-delimited lines and 52,604 bytes. It is not an L1–L6 corpus and must not be
repeated or padded to satisfy a competitive level. Historical L1–L4 benchmark rows are
not admission evidence because they do not provide the missing canonical manifests and
current materialization proof. Therefore every competitive level is currently
`BELUM TERUKUR`.

## Source selection

1. **Prefer one real, public, reproducible source family per level.** Candidates are
   versioned source repositories or a documented multi-repository snapshot with public
   immutable revision identifiers. Select by source relevance and natural size, not by
   ease of filling a target.
2. **Use a monotonic family.** L2–L6 should be formed by adding whole repositories or
   whole source subtrees to the preceding level, preserving all L1 files byte-for-byte.
   If a source is too large, select a documented repository subdirectory at a pinned
   revision; do not truncate files or select arbitrary lines.
3. **Admit source types explicitly.** Include tracked source, tests, configuration, and
   documentation only when they are part of the repository's real project. Exclude
   `.git`, dependency/vendor trees, build outputs, caches, generated code, downloaded
   artifacts, binaries, and secrets. Record each exclusion rule and the source's
   license/provenance.
4. **Do not use synthetic or transformed padding.** Generated repetitions, copied files,
   whitespace/comment inflation, renamed duplicates, concatenation, or artificial filler
   disqualify the candidate. A source that naturally falls below a level is a failed
   candidate, not an invitation to manufacture bytes.
5. **Freeze selection before measuring.** Record source URL, revision/tag, subpath,
   license, selection rationale, and retrieval timestamp in a candidate record. A
   reviewer who did not select the source must be able to reproduce the file set from
   that record.

## Deterministic manifest and hashing

Each level has a checked-in `corpus/Lx/manifest.json` and materialized files beneath
`corpus/Lx/files/`. JSON is UTF-8, sorted by path, emitted with sorted keys and compact
separators, and ends with one newline. Each file entry records:

```json
{"path":"src/a.py","sha256":"<64 lowercase hex>","bytes":1234,"loc":56,"language":"Python","source":"repo@revision"}
```

The verifier must reject absolute paths, `..` components, duplicate paths, symlinks,
non-regular files, invalid UTF-8, hash/size/LOC mismatches, and files outside the
manifest. Paths use `/` and are sorted by their UTF-8 byte sequence. File SHA-256 is
computed over the exact materialized bytes; no newline or encoding repair is performed
at admission time.

The corpus digest is the SHA-256 of the canonical sequence
`path + NUL + file_sha256 + LF`, in sorted path order. This matches the repository's
existing manifest-hash convention and avoids archive metadata, filesystem ordering,
mtime, and compression differences. Also record SHA-256 of the canonical manifest bytes,
the source-selection record, and the verifier/harness revision. A tarball may be supplied
for transport, but it is not the identity; the extracted files plus canonical manifest
are authoritative.

LOC is the declared tool's count over the exact materialized files, with its version and
command recorded. Re-running the same manifest must produce identical file count, byte
sum, and LOC sum. If a language counter cannot parse a file, the verifier fails closed;
it does not silently change counters or omit the file.

## Materialization procedure

1. Stage a candidate outside the live corpus directory.
2. Retrieve only the pinned revisions and verify the expected upstream archive/revision
   before extraction. Preserve a source ledger with URL, revision, license, and retrieval
   metadata.
3. Apply the documented path/type exclusions, copy bytes without rewriting them, and
   compute per-file size, LOC, language, and SHA-256.
4. Generate the sorted manifest and corpus digest; run the anti-padding and threshold
   checks against the staged tree.
5. Run the independent preflight verifier twice from fresh processes. Both reports must
   be byte-identical apart from timestamps explicitly excluded from the report digest.
6. Publish only with an atomic rename of the fully verified staging directory to
   `corpus/Lx/`. Never let a partially materialized level appear at the canonical path.
7. Record the accepted manifest hash in the level admission ledger. A changed source,
   exclusion policy, counting tool, or verifier revision creates a new candidate and
   requires re-admission.

## Anti-padding gates

A candidate is rejected if any of these hold:

- a manifest entry is missing, orphaned, empty, comment-only when the source type claims
  code, or not consumed by the workload;
- two distinct paths have identical content without an explicit, reviewed reason;
- generated/vendor/build/cache content, copied snapshots, or artificial filler supplies
  the threshold;
- a file's extension, declared language, and detected language disagree without a
  recorded exception;
- the source cannot be traced to a pinned upstream revision and license;
- the level reaches bytes or LOC but not through independently meaningful source files;
- the corpus is assembled by truncating, duplicating, re-encoding, or rewriting source
  solely to meet a number;
- the level's natural source selection exceeds the target but the excess is removed by
  arbitrary file/line selection rather than a predeclared whole-subtree rule.

The verifier should report the contribution by source, language, file type, and largest
files. These distributions are evidence for review, not permission to tune a candidate
until it passes.

## Preflight verifier

The verifier is fail-closed and produces a signed/hash-pinned report containing:

- level contract loaded from `bench/competitive/levels.py` and its canonical JSON;
- source-selection record, manifest bytes/hash, corpus digest, verifier revision, and
  exact commands;
- exact file count, LOC, bytes, per-file hashes, duplicate scan, path/type checks, and
  anti-padding results;
- host physical cores, RAM, and free disk compared with the level's resource minimum;
- exact concurrency and query workload, including W1/W2 counts, query-manifest hash,
  timeout, and product adapters;
- an explicit clean/dirty state and a list of every failed check.

Admission requires `corpus_real=true`, `materialized=true`, all threshold minima, exact
query count and concurrency, and sufficient resources. Missing values, stale hashes,
non-zero verifier exit, or an unrecognized status means **REJECTED**, never zero-filled.
The verifier must run before any product process starts. A benchmark harness may consume
only a manifest that the verifier has accepted for that same run identity.

## Rollback and recovery

Keep the last accepted generation immutable. Publish a new generation by staging and
atomic rename; never edit an accepted generation in place. On any verification failure,
remove or quarantine the staging directory and leave the prior accepted generation
untouched. If a post-publication audit detects drift, disable the level, quarantine the
bad generation, restore the previous manifest/generation, and mark all dependent results
stale. A changed corpus digest invalidates every product result for that level; do not
repair a ledger by editing its numbers.

## Acceptance gates

A level is **ADMITTED** only when all gates pass:

1. Natural, licensed, pinned source selection is independently reviewed.
2. Materialized files meet the table's file/LOC/byte minima without padding.
3. Manifest, per-file hashes, corpus digest, and canonical JSON are reproducible twice.
4. Preflight passes on the actual host and records sufficient disk/RAM/cores.
5. Exact query/concurrency contract is present and its workload manifest is pinned.
6. The accepted generation is atomically published, rollback-tested, and unchanged after
   verification.
7. Only then may the competitive matrix run; missing or failed cells remain
   `BELUM TERUKUR` and cannot contribute to a verdict.

L5 requires an accepted L4 ancestor and a real doubling step; L6 requires accepted L5
and its second doubling step. Higher levels do not open while the prior level's
manifest, verifier, or acceptance record is missing.

## Kill criteria

Stop work on a candidate and record **NO HONEST SOURCE FOUND** when, after a bounded
search of documented public sources, no pinned whole-repository/subtree selection can
meet the level's thresholds without padding, arbitrary truncation, prohibited content,
or unverifiable provenance. Do not lower the contract, duplicate L4, or publish an
extrapolation to keep the matrix full.

Also kill the admission attempt immediately if source licensing cannot be verified,
materialization is not reproducible, hashes differ across clean runs, or the only way to
pass is to weaken an anti-padding or preflight rule. The level remains blocked and no
benchmark runs. Re-open it only with a new honest source candidate and a written review
of why the prior candidate was killed.
