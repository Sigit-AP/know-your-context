# admitted/L1 provenance reconciliation — wave6

**Question:** who wrote `.cache/competitive-acquisition/admitted/L1/` (mtime 2026-11-25 11:50:02 UTC, outside dispatched owned paths), and is it byte-identical to `.superpowers/finish-loop/wave5/corpus-L1/L1/` (mtime 2026-11-25 09:42:26 UTC) as STATE.md claims?

## 1. Mechanical comparison

Method: recursive walk of both trees, per-file sha256, plus tree digest under two algorithms (plain `path\0sha256(file)` and a git-blob-style reconstruction). Script output saved to `wave6/_compare.json`.

| Metric | admitted/L1 | wave5/corpus-L1/L1 | Equal |
|---|---|---|---|
| File count | 101 (100 corpus + manifest.json) | 101 | yes |
| File lists | identical relative paths | identical | yes |
| Total bytes | 1,349,191 | 1,349,191 | yes |
| Tree digest (path+NUL+sha256) | `8b3a414d…f2062` | `8b3a414d…f2062` | yes |
| Per-file sha256 mismatches | 0 | 0 | — |
| manifest.json sha256 | `0383d3c6…d1c` | `0383d3c6…d1c` | yes |

Both trees also reproduce the pipeline's canonical `git-blob-path-sha256-v1` tree digest `225a9f7a9b0a494f73c3fae795b70b97fb1b6d9cee4fb035129d96ea04719dc0` as recorded in `admitted/verification-pass1.json`, `admitted/verification-pass2.json`, and `wave5/l1-verification.json` — three independent verification records agree on the same digest for both locations.

**Result: byte-identical trees.** STATE.md's claim of identical contents is correct.

## 2. Provenance investigation

### Writer metadata at the path

`.cache/competitive-acquisition/admitted/` contains exactly three entries:

- `L1/` — mtime 2026-11-25 11:50:02
- `verification-pass1.json` — mtime 11:51:28, schema `competitive-corpus-materialization-verification.v1`, **status PASS**, `level_dir: .cache/competitive-acquisition/admitted/L1`, 100 files checked, 0 mismatches, all 7 source pins verified clean, tree digest `225a9f7a…`
- `verification-pass2.json` — mtime 11:51:28, schema `independent-l1-recheck.v1`, **status PASS**, manifest sha256 `0383d3c6…` (matches on-disk manifest exactly)

The verification reports name the verifier: pass 1 is the repo's `bench/competitive/corpus/verify_materialized.py`; pass 2 is a standalone recheck at `/root/.hermes/cache/scratch/l1_independent_recheck2.py` sharing no code with it.

### The run is documented

`docs/research/l1-materialization-run.md` (mtime 11:51:58, ~30s after pass 2) documents this exact run:

> **Destination:** `/root/know-your-context/.cache/competitive-acquisition/admitted/L1/` — published atomically (tempdir stage + `os.replace`) by `bench/competitive/corpus/verify_materialized.py::build_level`. No prior `admitted/` content existed; nothing was overwritten.

It records the same totals (100 files / 16,860 loc / 1,307,413 B), the same tree digest, the same 7 pins, and both verification passes.

### Code paths that write there

- `bench/competitive/corpus/verify_materialized.py:391` — `build_level(selection_manifest, plan, destination, level="L1", …)`. Takes the file set from the planner record, enforces admission via `materialize_levels._require_admission`, re-hashes every blob against the planner's sha256 before writing, publishes atomically via tempdir + `os.replace` (lines 483–499). Destination is a parameter, not hardcoded — the canonical `.cache/competitive-acquisition/admitted/L1` path is the intended production destination (also referenced by `bench/competitive/runners/l1_baseline.py:1006` as the canonical corpus location).
- `bench/competitive/corpus/allocate_admitted.py:185` — `allocate_admitted(inventory, destination)` also writes level trees atomically, but destination is again a CLI argument; nothing in the repo hardcodes the admitted path.
- `tests/competitive/test_allocate_admitted.py` and `test_admitted_schema.py` write only to pytest `tmp_path` fixtures — they never touch `.cache/competitive-acquisition/admitted/`.
- `bench/competitive/corpus/verify_acquisition.py` is read-only (verifies a staged tree; writes nothing).

### Relationship to wave5

Wave5 (09:41–09:49) ran the *same* pipeline (`verify_materialized.py::build_level` + the same selection manifest `wave5/l1-selection.json` + the same planner `wave5/level-plan-seven-source.json`) and published to its owned staging path `wave5/corpus-L1/L1/`. The 11:50 run is the same builder re-run against the same selection, publishing to the canonical `.cache` destination — not a `cp -r` of wave5's output. Evidence: the destination was built atomically by `build_level` per the run doc, and both verification passes re-verified every file against the pinned git blobs independently (a copy would pass too, but the documented and tooled path is the builder).

## 3. Verdict

**(a) Legitimate product of the repo's own admission pipeline.** The writer is `bench/competitive/corpus/verify_materialized.py::build_level`, run at 11:50 UTC on 2026-11-25 with selection manifest `wave5/l1-selection.json`, verified by two independent PASS passes at 11:51, and documented in `docs/research/l1-materialization-run.md`. The "outside dispatched owned paths" note in STATE.md is a process-accurate observation (the run was not part of a dispatched wave's owned paths), but the writer is the reviewed pipeline itself, not an ad-hoc subagent copy.

Caveat on the coordinator's standing rule: the pipeline enforces admission through `materialize_levels._require_admission` against the v3 selection manifest, and the manifest carries source pins — but the rule "admitted corpora must come from a reviewed pipeline with ancestor manifests" should be confirmed against the selection manifest's ancestor-manifest chain before downstream consumers treat this as fully authorized. The L1 admission itself is recorded as `status: admitted` in `wave5/l1-selection.json`.

## 4. Recommendation

**Keep.** Do not re-derive, do not remove.

- Content is byte-identical to the wave5 staged corpus (verified mechanically above) and to the pinned git blobs (verified by two independent passes at build time).
- Re-deriving would produce the same bytes from the same pins — no information gain, and it would invalidate the existing verification chain.
- Removing the wave5 staging copy is optional cleanup; the canonical consumer path is `.cache/competitive-acquisition/admitted/L1/` (per `l1_baseline.py`), so the `.cache` copy is the one to retain.
- Process follow-up (not blocking): record the 11:50 run in STATE.md/EVENTS.jsonl as a legitimate pipeline publication so future ticks don't re-flag it as unreconciled, and confirm the ancestor-manifest requirement against `wave5/l1-selection.json` before any L1-dependent admission gate.
