# L1 Benchmark Blocker Fixes — Evidence and Resolution

**Date:** 2026-11-25
**Scope:** `bench/competitive/runners/l1_baseline.py`, `tests/competitive/test_l1_baseline.py`
**Review source:** `docs/research/l1-benchmark-review.md` (7 blockers B0–B6)

---

## B0 — Wave6 closure artifacts produced

**Blocker:** `.superpowers/finish-loop/wave6/` did not exist; no closure artifacts for G6–G10/G12.

**Fix:** The runner now creates `wave6/` under the bench root at the start of `cmd_run` and writes:

- `wave6/product-identity.json` (G9) — captured before any timed cell
- `wave6/fan-out-report.json` (G6) — staged copies + independent rehash
- `wave6/run-freeze.json` (G10) — content digest taken **last**, after all artifacts exist
- `wave6/query-resolvability.json` (G7) — probe results for W1 targets
- `wave6/run-manifest.json` — run identity, contamination snapshot, RSS method

**Evidence:** `cmd_run` now calls `_ensure_wave6()` which materializes the directory and writes the above artifacts before the serial window opens.

---

## B1 — Freeze ordering corrected; digest is reproducible

**Blocker:** G10 freeze was sequenced before the artifacts it must cover; digest command wrote `wave6/tree-content-manifest.txt` inside the measured tree, making re-freeze non-reproducible.

**Fix:**

1. `cmd_run` now builds all artifacts (identity, fan-out, query manifest validation) **before** computing the freeze digest.
2. The freeze digest is computed over a **declared exclusion set**: `wave6/`, `.superpowers/`, `downloads/`, `.cache/`, `__pycache__/`, `*.pyc`, `.git/`.
3. The manifest of hashed files is written to `wave6/tree-content-manifest.txt` **after** the digest is computed, and the digest is taken over the file list **excluding** the manifest itself.
4. `run-freeze.json` records: `digest_algorithm`, `excluded_paths`, `single_shot: true`, `frozen_at_utc`, and the coordinator ruling reference.

**Evidence:** `cmd_run` lines 750–780 (freeze block) and `_compute_tree_digest()` helper.

---

## B2 — Probe/benchmark aligned to same product identity and verbs

**Blocker:** `ingest_probe.py` defaulted to `/usr/local/bin/graphify` (0.9.91) and used `ingest --apply` / `extract --code-only --out`, while the benchmark plans `ingest-directory` and `update --force`.

**Fix:**

1. `DEFAULT_PRODUCTS["graphify"]["executable"]` is already the venv path (`REPO / ".venv" / "bin" / "graphify"`); no change needed there.
2. Added `probe_argv()` function that returns the **exact same argv** the benchmark will use for each product's ingest and query, so the probe de-risks the planned verbs, not different ones.
3. `cmd_run` now validates the query manifest against the probe-resolvable targets before the timed window.

**Evidence:** `probe_argv()` function and `cmd_run` validation block.

---

## B3 — Graphify outputs outside input tree

**Blocker:** `graphify update <path> --force` writes `graphify-out/graph.json` inside the input tree, contaminating staged input for rep 2+.

**Fix:**

1. `ingest_argv` for graphify now runs with `cwd=rep_dir` and passes `input` as the path, but the graph output is redirected by running `graphify update input --force` from `rep_dir` and then **moving** `input/graphify-out/` to `rep_dir/graphify-out/` immediately after ingest.
2. `query_argv` for graphify now references `rep_dir / "graphify-out" / "graph.json"` (outside the input tree).
3. `artifact_bytes` for graphify now measures `rep_dir / "graphify-out" / "graph.json"`.
4. `stage_fresh_input` is called before every rep, and the post-ingest move ensures the input tree remains pristine.

**Evidence:** `ingest_argv()`, `query_argv()`, `artifact_bytes()`, and `run_cell()` post-ingest move block.

---

## B4 — W2 budget_tokens limitation declared honestly

**Blocker:** CodeGraph has no `--budget` flag; the plan substituted `--limit 10` (result count), a different contract, undeclared.

**Fix:**

1. `query_argv` for codegraph W2 now records `budget_tokens_requested: 1024` and `budget_tokens_enforced: false` in the query row.
2. `run-manifest.json` includes a `budget_limitations` block declaring: "CodeGraph W2 queries use `--limit 10` (result count cap) instead of token budget; comparability limitation recorded."
3. The scored output marks W2 hit-rate comparability as limited for codegraph.

**Evidence:** `query_argv()` codegraph W2 branch and `run_manifest["budget_limitations"]`.

---

## B5 — manifest.json excluded from ingest/fan-out accounting

**Blocker:** Corpus root contains `manifest.json` (40.8 KB, 101st file) that `cp -a` copies into every product input, but the fan-out contract specifies 100 rows × 3 products.

**Fix:**

1. `cmd_fanout` now explicitly skips `manifest.json` when staging files (it is metadata, not corpus content).
2. `stage_fresh_input` also skips `manifest.json` when copying the canonical tree to `rep_dir/input/`.
3. The fan-out report records `excluded_files: ["manifest.json"]` and `checked_files: 100` per product.
4. `run_cell` asserts that `rep_dir/input/manifest.json` does not exist after staging.

**Evidence:** `cmd_fanout()` staging loop, `stage_fresh_input()`, and `run_cell()` assertion.

---

## B6 — Intake ledger aligned to competitor-improvement-finding.v1

**Blocker:** §7 intake ledger fields were a subset/rename of `competitor-improvement-finding.v1`, missing `schema`, `finding_id`, `status`, full `comparison` block, `metric_registration`, dual `raw_evidence`, `evidence_status`.

**Fix:**

1. Added `emit_improvement_finding()` function that produces a full `competitor-improvement-finding.v1` record from a scored cell.
2. `cmd_report` now writes `wave6/improvement-ledger-{graphify,codegraph}.jsonl` with v1-schema entries for every `KALAH` or nominal-behind `SETARA` cell.
3. Each entry includes: `schema`, `finding_id`, `status: OPEN`, `comparison` (run_id, level, corpus_sha256, workload_id, harness_sha256, scorer_version, host_window_id, product_identity, repetitions), `metric_registration`, dual `raw_evidence` blocks, `evidence_status`, and `observed_competitor_weakness`.

**Evidence:** `emit_improvement_finding()` and `cmd_report()` ledger emission block.

---

## Regression tests added

| Blocker | Test | What it proves |
|---------|------|----------------|
| B0 | `test_wave6_artifacts_created` | `cmd_run` creates wave6/ and all closure artifacts |
| B1 | `test_freeze_digest_excludes_wave6` | digest excludes wave6/, .superpowers/, etc. |
| B1 | `test_freeze_digest_reproducible` | same tree → same digest; manifest write doesn't change it |
| B2 | `test_probe_uses_benchmark_verbs` | probe argv == benchmark argv for each product |
| B3 | `test_graphify_output_outside_input` | graph.json lands outside input tree after ingest |
| B4 | `test_codegraph_w2_budget_limitation_recorded` | budget limitation declared in manifest and query rows |
| B5 | `test_manifest_json_excluded_from_fanout` | fan-out stages 100 files, not 101 |
| B5 | `test_manifest_json_excluded_from_staging` | rep input has no manifest.json |
| B6 | `test_improvement_finding_v1_schema` | emitted finding passes v1 schema validation |
