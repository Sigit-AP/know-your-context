# G10 FREEZE — L1 verdict path (wave 12, 2026-11-25)

Frozen at: 2026-11-25 ~15:20 UTC (coordinator tick, zero live children, no concurrent heavy work).
Freeze method: content digest (tree is dirty; procedure forbids committing shared tree mid-loop — dirty state recorded explicitly per finish-2 line 143).

## 1. Repository state
- HEAD commit: `4064f32e9e79abe3ca0e9195f4373511894faf60` ("docs: canonical single-window 12-cell matrix and fail-closed finish evidence")
- Tree state: DIRTY — 15 tracked files modified (610 insertions, 165 deletions), 125 porcelain entries, 976 untracked files under bench/.
- Dirty-state content digest (git diff + untracked file list): `4a62efb902bf01bdc52f80185eb37b05b82491712ef503acb23db90b3e0e3b03`
- Freeze pins HEAD + this dirty-content digest. Any later change to tracked working tree or untracked set invalidates comparison vs this freeze.

## 2. Corpus (G6 fan-out, wave8)
- corpus_id: `corpus-L1`
- Canonical tree SHA-256 (method: SHA-256 of concatenated per-file SHA-256 hex strings, files sorted by canonical relative path, 100 files, manifest.json excluded): `2c6702d01e1dd1b04ccedbc8eb738e7adbc71fee7cd87b4fd7266a20d92ba81e`
- Independently RE-VERIFIED this tick (wave12) by recomputation on all three staging trees:
  - kyc:       100 files, 677,295 B, tree hash `2c6702d0…ba81e` ✓
  - graphify:  100 files, 677,295 B, tree hash `2c6702d0…ba81e` ✓
  - codegraph: 100 files, 677,295 B, tree hash `2c6702d0…ba81e` ✓
- Staging root: /root/know-your-context/.superpowers/finish-loop/wave8/fanout/{kyc,graphify,codegraph}
- Note: an alternative hash method (sha256sum of `sha256sum` output lines incl. filenames, 300 files) yields c0050ac0… — NOT the pinned value. The pinned value uses the wave8 documented method above. Method is part of the freeze.

## 2b. Corpus digest — SECOND method (harness-side, G11 reconciliation, added wave12)
The G8 harness (`harness_final.py::tree_sha256`) digests the corpus with a DIFFERENT but equally deterministic method: SHA-256 over per-file records of `(relative_path + \0 + file_sha256_hex + \n)`, files sorted. Under this method the same frozen bytes yield:
- `8a31fb71c6de8dff58cdd89b4912d97bb98e1a41d4d01e2d75236e7e51964b5a` — independently REPRODUCED wave12 on all three staging trees (kyc/graphify/codegraph), matching the value every G11 row records in its `corpus_sha256` field.
Both digests describe the SAME 100 files / 677,295 B per product (byte-identical across products, reverified wave12). G11 rows carry both fields: `corpus_sha256` (harness method, 8a31fb71…) and `corpus_expected_sha256` (wave8 pin method, 2c6702d0…). A difference between these two fields is EXPECTED (method difference), not data corruption. G14 review must compare like-for-like: pin-to-pin (2c6702d0) or harness-to-harness (8a31fb71), never cross-method.

## 3. Harness (G8, wave11, Option B from-spec rebuild — openly recorded)
- Location: /root/.hermes/cache/scratch/stress3/
- harness_final.py sha256: `c890c3610911fe92491ae99157b8a246526575028f6ef87949af234e787f9371`
- gen_corpus.py sha256:    `d78a6ae56e93ddd74f49ed2bf2f94f5ddad716925b974f91dfb6d4854cf557a7`
- build_l4.py sha256:      `63b3b44ee45f4d590f5ca8f6bda01ae58e86253517e9bade0d65343b34d5cec1`
- measure.py sha256:       `a7895c37f768752d61d12aaa7083a2f646af5e4f6a8444482aeac5c8f981e7ab`
- Provenance: REBUILD-NOTICE.md (Option B). All L1 numbers carry `"rebuild": true` until/unless user supplies Option A original artifact, in which case rebuild is discarded and re-pinned.

## 4. Query manifest (G7, wave6/7)
- Path: .superpowers/finish-loop/wave6/l1-query-manifest-draft.json
- SHA-256: `ec5c7b00bab5a35b5cda265f4d38c725197f4098c21f6e01b5e5fc593f358f3b`

## 5. Hardware manifest (G1 host admission, L1 only)
- CPU cores: 2
- Memory: 3,911 MB (~3.82 GiB)
- Kernel: 5.15.0-204-generic
- Host gate: L1 admissible only. L2 impossible-by-construction on 4 GB; L3/L4 require 4 cores / 8 GB.

## 6. Product identities (G9, wave9)
- Graphify canonical CLI: /root/know-your-context/.venv/bin/graphify (0.9.95)
- KYC: repo source at HEAD digest above; CodeGraph: per wave5 admission artifacts.

## Freeze scope statement
This freeze covers exactly: HEAD commit, dirty-tree content digest, corpus tree hash + method, harness hash set, query manifest hash, hardware manifest. G11 (three clean reps) is now ELIGIBLE: serial L1 matrix, 3 products × L1, predeclared order, fresh stores per cell, no siblings/tests contaminating measurement, raw stdout/stderr + exit codes + timestamps captured per run.
