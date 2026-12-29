# Finish execution — next-wave runbook

**Purpose:** coordinator runbook after `finish-execution-state.md`.  
**Default mode:** report-only, fail-closed, serial measurements only. No source edits or commits are authorized by this runbook.  
**Repo:** `/root/know-your-context`; interpreter: `.venv/bin/python`; kill switch: `loop-pause-all`.

## Entry gate: do not start a heavy wave until this is true

```bash
cd /root/know-your-context
mkdir -p /root/.hermes/cache/scratch/finish-1-2-loop/runs
printf '%s\n' "PAUSED unless explicitly opened" > /root/.hermes/cache/scratch/finish-1-2-loop/loop-pause-all
.venv/bin/python - <<'PY'
import os, subprocess
print('cwd=', os.getcwd())
print('head=', subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip())
print('python=', subprocess.check_output(['.venv/bin/python','--version'], stderr=subprocess.STDOUT, text=True).strip())
PY
git status --short
git diff --stat
```

Remove the flag only after the coordinator records a run ID, frozen HEAD, scopes, budget, and the explicit wave gate. If any input digest changes, restore the flag, fork a new run ID, and invalidate dependent results.

## Wave 0 — freeze, inventory, and red-team intake

**Owner set:** five read-only subagents with disjoint report files: evidence, arithmetic, reproducibility, claim language, and loop operations. They must not run stress or modify source. The coordinator reads all reports and verifies each finding.

**Commands:**

```bash
cd /root/know-your-context
HEAD=$(.venv/bin/python -c 'import subprocess; print(subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip())')
mkdir -p /root/.hermes/cache/scratch/finish-1-2-loop/runs/$(date -u +%Y%m%dT%H%M%SZ)
.venv/bin/python -m compileall -q src/
.venv/bin/pytest --collect-only -q
.venv/bin/python - <<'PY'
from pathlib import Path
for p in [Path('docs/research/finish-execution-state.md'), Path('docs/research/finish-execution-next-wave.md')]:
    print(p, p.stat().st_size, 'bytes')
PY
```

**Verifier:** confirm the report files cite exact paths/lines, distinguish `DONE/OPEN/BLOCKED`, and produce one blocker list. Stop if the working tree contains unexpected source changes. Wave 0 is done only when the run manifest and checkpoint exist; it does not make a benchmark ready.

## Wave 1 — corpus decision and admission (blocking dependency)

**Decision first:** choose and record `lower_bound` versus exact totals. Current evidence supports lower-bound semantics for observed dimensions but does not solve global file capacity. Do not independently materialize L1–L3: their measured 6,100-file allocation leaves 384 files for L4, whose minimum is 5,137.

**Owners:**

1. source/provenance: pinned URL, revision, subpath, license, exclusions;
2. license/security: independent disposition, quarantine and archive safety;
3. global allocator: one no-reuse L1–L6 allocation;
4. independent rehash: fresh process, per-file hashes, totals, duplicate/anti-padding checks;
5. publication checker: atomic generation, fan-out, rollback, signature.

**Required commands (read-only audit before any publication):**

```bash
cd /root/know-your-context
.venv/bin/pytest tests/competitive/test_corpus_builder.py -q
.venv/bin/pytest tests/competitive/test_acceptance_contract.py -q
.venv/bin/python -m bench.competitive.corpus.materialize_levels --help
sha256sum bench/competitive/corpus/source-selection.json
```

If the command/module path differs, record the actual help/error and stop; do not invent a replacement. A staged manifest with producer exit 0 is still `STAGED_NOT_ADMITTED` until independent provenance/license, accepted ancestors, anti-padding, signature, atomic publication, and rollback all pass twice. If L4/L5/L6 cannot meet minima from real disjoint sources, kill acquisition and retain the shortfall; never lower minima or pad.

**Wave 1 exit:** either an immutable admitted generation with digest and two verifier reports, or an explicit blocked admission record. In both cases benchmark cells remain `BELUM TERUKUR` until the full run gate passes.

## Wave 2 — Finish #1 current-instrument closure

**Dependency:** Wave 0; a frozen current HEAD; a valid current instrument and raw ledger. This wave may be report-only if no current instrument is available.

**Owners:** instrument schema, algorithm evidence, performance provenance, professionalism rubric, independent scorer. Each writes only its assigned report. The scorer must derive totals from semantic rows, not append position.

**Cheap verifier commands:**

```bash
cd /root/know-your-context
.venv/bin/pytest tests/test_measurement_contracts.py tests/test_power_of_ten.py -q
.venv/bin/python tools/power_of_ten.py
.venv/bin/python bench/run.py check
.venv/bin/python bench/codebase/run.py check
```

**Acceptance:** every score has HEAD, run ID, denominator, evidence class, exact command, exit code, and raw row. Historical Finish #1 evidence remains `HISTORICAL` unless rerun at the frozen HEAD. A bounded rubric score may be reported only with its numerator, denominator, exclusions, and rubric name.

## Wave 3 — admitted-corpus CLI matrix

**Dependency:** admitted shared corpus, all three verified binaries, frozen harness digest, and a clean serial host. Never run with pytest, another agent, or another harness active. Run all products/levels in one measurement window; never patch new KYC rows into an old competitor ledger.

**Preflight:**

```bash
cd /root/know-your-context
/root/.hermes/cache/scratch/install/graphify/bin/graphify --version
/root/.hermes/cache/scratch/install/codegraph/bin/codegraph --version
.venv/bin/python --version
sha256sum /root/.hermes/cache/scratch/stress3/harness_final.py
```

**Execution (only after explicit operator opening):**

```bash
# One cell for a controlled probe; capture stdout, stderr, and exit code.
.venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py L1 kyc
# Complete matrix, serial and potentially hours long.
.venv/bin/python /root/.hermes/cache/scratch/stress3/harness_final.py
# Generate, do not hand-edit, the verdict.
.venv/bin/python /root/.hermes/cache/scratch/stress3/compare_final.py
```

**Canonical row rule:** require run ID, HEAD, corpus/harness digest, explicit canonical marker, complete query count, `err=0`/allowed semantics, no SIGKILL, and matching product/mode/window. `tail -1` alone is invalid. Latency/RSS requires at least three clean repetitions; report median and observed band. Any contaminated/incomplete cell is `BELUM TERUKUR`, and the complete affected product window must be rerun.

## Wave 4 — residual modes and quality boundaries

Run only after Wave 3 is stable and only where a common harness exists:

- **Non-ASCII:** isolated real corpus, SQL and fallback parity, all products if comparable; otherwise `BELUM TERUKUR`.
- **Ambiguous symbols:** isolated caller/traversal workload; preserve strict endpoint semantics; require candidate/ambiguous payload evidence.
- **Daemon/server:** common persistent-process harness with startup/steady-state/error/RSS; CLI results do not substitute.
- **Relevance:** labelled queries, relevance ground truth, metric and denominator; without these, report hit/no-hit only, never quality/accuracy.
- **Hardware tier:** codeintel disclosure is current only where tests pass; W2 knowledge cap disclosure remains open. Do not claim HIGH/EXTREME quality benefit from monotonic defaults without measurements.

**Verifier commands:**

```bash
cd /root/know-your-context
.venv/bin/pytest tests/test_code_intel.py tests/test_codeintel_sql_graph.py tests/test_query_code_index_fallback.py -q
.venv/bin/pytest tests/test_hardware_tiers.py tests/test_cli_tier_defaults.py -q
.venv/bin/pytest tests/test_dependency_policy.py tests/test_no_ai_runtime.py tests/test_runtime_guard_parser_extension.py -q
```

## Wave 5 — release-readiness and closure

Five independent checkers review state, corpus, raw ledger, arithmetic, and claim language. They must verify the same frozen run, not merely read generated prose.

**Full gates:**

```bash
cd /root/know-your-context
.venv/bin/pytest tests/ -q
.venv/bin/ruff check src tests bench tools scripts kernel-rust
.venv/bin/ruff format --check .
.venv/bin/pyright
/root/.local/bin/uv lock --check
.venv/bin/python scripts/license_guard.py
.venv/bin/bandit -ll -r src
```

Run the full pytest in a background job with notification if needed; do not mistake a foreground timeout for a test result. Any red gate blocks closure. A clean suite does not repair an absent corpus, mixed ledger, missing mode, or unreconciled verdict.

## Recovery and next safe action

1. If the kill flag exists, do not dispatch or measure. Preserve evidence and append `PAUSED_BY_OPERATOR`.
2. Read the latest `STATE.md` and `run.log`; verify git status, HEAD, and all digests.
3. Keep completed sibling artifacts; rerun only missing read-only scope after child/provider failure.
4. On a partial mutation, inspect every touched file and quarantine/restore before continuing. This documentation task must not touch `src/`, `bench/`, or tests.
5. On a failed verifier, record root cause and a new hypothesis; circuit-break after two identical failures.
6. On corpus or ledger drift, mark dependent cells `BELUM TERUKUR`, create a new run ID, and rerun the complete affected matrix.
7. On arithmetic mismatch, stop publication and regenerate from raw rows; never hand-edit totals.
8. On missing competitor/mode or relevance labels, narrow the claim or retain `N/A`/`BELUM TERUKUR`.
9. Only the operator can remove `loop-pause-all` and authorize the next wave.

**Immediate handoff:** Wave 0 only. The coordinator must first freeze a run manifest and reconcile corpus feasibility. Current evidence does not support an admitted all-level corpus or a current final head-to-head verdict.
