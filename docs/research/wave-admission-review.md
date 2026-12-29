# Admission wave review

**Review date:** 2026-11-22 UTC  
**Scope:** current L1–L4 admission artifacts and `WaveRunner` admission behavior.  
**Benchmark status:** no benchmark was run and no synthetic fixture is benchmark data.

## Decision

The current wave is **not admitted**. `bench/competitive/corpus/source-selection.json` is an `admission_pending` proposal with `executable: false`; its L1–L4 entries are `selected_not_materialized`, not admitted levels. There is no canonical `corpus/L1`–`corpus/L4` materialized tree and no accepted level manifest in this checkout.

The unit tests now exercise the only safe positive path with a temporary, tiny, fully admitted fixture created under `tmp_path`. That fixture exists solely to prove the runner's control flow and is explicitly not benchmark data. The same tests load the current admission artifact and prove that an incomplete L4 is refused.

## Actual L1–L4 status

| Level | Current artifact status | Admission status | Exact blocker |
|---|---|---|---|
| L1 | `selected_not_materialized` | **BLOCKED / not admitted** | No materialized `corpus/L1/` tree or accepted manifest; selection proposal has `exact_selected_totals: null`; independent verifier and fan-out evidence are absent. Whole-file candidate meets lower bounds but overshoots the current exact materializer totals: `(100, 72,096 LOC, 11,867,202 B)` vs `(100, 5,843, 400,000)`. |
| L2 | `selected_not_materialized` | **BLOCKED / not admitted** | No materialized tree or accepted manifest; `exact_selected_totals: null`; independent verifier and fan-out evidence are absent. Candidate `(1,000, 1,128,056 LOC, 40,643,440 B)` overshoots `(1,000, 58,295, 4,000,000)` under exact materialization. |
| L3 | `selected_not_materialized` | **BLOCKED / not admitted** | No materialized tree or accepted manifest; `exact_selected_totals: null`; independent verifier and fan-out evidence are absent. Candidate `(5,000, 3,572,391 LOC, 233,315,763 B)` overshoots `(5,000, 294,082, 20,000,000)` under exact materialization. |
| L4 | `selected_not_materialized` | **BLOCKED / not admitted** | No materialized tree or accepted manifest; `exact_selected_totals: null`; independent verifier and fan-out evidence are absent. Under global no-reuse after L1–L3, only **384 files** remain, versus the required **5,137**: short by **4,753 files**, **2,058,897 LOC**, and **74,055,574 B**. |

The proposal's top-level admission record is `{"status":"admission_pending","executable":false,"admitted_levels":[],"materialized_levels":[]}`. It must not be translated into `admitted: true` for a real wave. Historical stress ledgers and legacy fixtures do not repair these blockers.

## WaveRunner checks

`WaveRunner._check_admission()` requires `admitted is True` plus valid 64-character `corpus_sha256` and `manifest_sha256`; otherwise it raises `AdmissionError` before product execution. The new tests cover:

- current `source-selection.json` L4 admission: raises `AdmissionError`;
- a temporary fully admitted fixture: L4 runs through the existing three repetitions for each product and remains `AWAITING_REVIEW`;
- no `corpus/L4` is created by the unit test, so the fixture cannot become benchmark input.

## Next verifier commands

Run from `/root/know-your-context` after a real corpus and admission record exist:

```bash
# Current proposal must remain non-executable; this is an expected refusal.
python -m bench.competitive.corpus.materialize_levels \
  bench/competitive/corpus/source-selection.json /tmp/kyc-corpus

# Verify a staged acquisition artifact; exit 0 is required for ADMITTED.
python -m bench.competitive.corpus.verify_acquisition /path/to/staged-l4

# Validate a complete wave manifest; exit 0 is required for 18 canonical cells.
python -m bench.competitive.verifier /path/to/wave0-manifest.json

# Exercise the admission/unit boundary without benchmark data.
pytest -q tests/competitive/test_wave_runner.py
```

Before any benchmark command, also run a fresh independent inventory/rehash, verify byte-identical fan-out to KYC/Graphify/CodeGraph, and record separate ledgers and run identity. A nonzero verifier exit, missing manifest/tree, `admission_pending`, or incomplete cell set keeps the level blocked.
