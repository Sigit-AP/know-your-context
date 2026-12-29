# L1 corpus materialization run — 2026-11-25

**Status: MATERIALIZED + VERIFIED (two independent passes, both PASS, exit 0).**

## Destination

`/root/know-your-context/.cache/competitive-acquisition/admitted/L1/` — published atomically (tempdir stage + `os.replace`) by `bench/competitive/corpus/verify_materialized.py::build_level`. No prior `admitted/` content existed; nothing was overwritten.

## Exact totals (measured from disk, match planner L1 record exactly)

| Metric | Materialized | Planner L1 | Contract minimum | Verdict |
|---|---|---|---|---|
| files | **100** | 100 | 100 | meets, equal |
| loc (`data.count(b"\n")`) | **16,860** | 16,860 | 5,843 | 2.89× minimum |
| bytes | **1,307,413** | 1,307,413 | 400,000 | 3.27× minimum |

Fair share held: codegraph 15, graphify 15, headroom 14, pm-skills 14, rtk 14, skills 14, superpowers 14. Duplicate content inside L1: **0**.

## Digests

- **Corpus tree digest** (`git-blob-path-sha256-v1`: sha256 over `path_bytes + NUL + sha256(blob).digest()` for byte-sorted paths): `225a9f7a9b0a494f73c3fae795b70b97fb1b6d9cee4fb035129d96ea04719dc0` — identical in builder manifest, pass 1, and pass 2.
- **Manifest SHA-256**: `0383d3c698eeea08505a6da185058eba6bf130a0bc59e43a928008a0d1801d7c` (41,778 bytes, `L1/manifest.json`, per-file sha256/bytes/loc + pins + totals).
- Planner input: `.superpowers/finish-loop/wave5/level-plan-seven-source.json`; selection manifest `.superpowers/finish-loop/wave5/l1-selection.json` (schema v3, `admission.admitted_levels=["L1"]`).

## Verification — two independent passes

1. **Pass 1** (repo verifier `verify_materialized.py`, shares no trust with builder): re-read all 100 files from disk, re-computed sha256/bytes/loc, compared each byte-for-byte against `git cat-file blob <pin>:<path>` at all 7 canonical pins; set identity vs plan (0 missing / 0 extra / 0 mismatches / 0 duplicate content). Report: `admitted/verification-pass1.json`. **PASS.**
2. **Pass 2** (fully independent recheck, `/root/.hermes/cache/scratch/l1_independent_recheck2.py`, shares no code with repo verifier): re-walked disk, re-hashed all files, re-read all 100 pinned git blobs, re-verified all 7 pins clean at HEAD, recomputed tree digest and manifest hash from scratch. Report: `admitted/verification-pass2.json`. **PASS** (one self-correction during the run: the recheck initially hex-encoded the per-file digest in the tree hash; the canonical algorithm uses the raw 32-byte digest — fixed, then PASS).

## Admission status

- **L1: ADMITTED** (selection manifest v3, `admission.status=admitted`, executable) and now **MATERIALIZED**.
- L2: corpus-legal but host-inadmissible (RAM 4,101,312,512 B < 4 GiB floor) — recorded, not materialized.
- L3: capacity unblocked (5,000 files / 1,514,460 loc / 64,635,428 B planned, deficits zero) but host-inadmissible (2 cores < 4).
- L4: BLOCKED on eligible-pool capacity (−329,309 loc / −1,972,103 B beyond the entire 7-source pool); L5/L6 unreachable.

## Artifacts

- Corpus: `.cache/competitive-acquisition/admitted/L1/` (100 files + `manifest.json`)
- Verification reports: `.cache/competitive-acquisition/admitted/verification-pass1.json`, `verification-pass2.json`
- Plan/selection inputs: `.superpowers/finish-loop/wave5/level-plan-seven-source.json`, `l1-selection.json`
- Inventory/pins: `bench/competitive/corpus/canonical-inventory.json`

No commits, no benchmarks run. All 7 source repos confirmed clean at pins at build and at both verification passes.
