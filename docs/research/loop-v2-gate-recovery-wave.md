# Loop v2 gate-recovery wave

**Run state:** `RECOVERY`, not admitted; no implementation wave is authorized yet.  
**Scope:** canonical inventory gate diagnosis and the exact continuation contract.  
**Repo:** `/root/know-your-context`  
**Kill switch:** `loop-pause-all`  
**Interpreter:** `.venv/bin/python`, `.venv/bin/pytest`

## Diagnosis: canonical exit mismatch

The canonical inventory verifier currently returns a diagnostic JSON result with
`status: FAIL` and process exit `0`. That is a `FAIL`/`0` mismatch, not a green
gate. The observed command is:

```bash
cd /root/know-your-context
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate
printf 'PROCESS_EXIT=%s\n' "$?"
```

Observed on the recovery run: `PROCESS_EXIT=0`, top-level `status: FAIL`,
`graphify=PASS`, and six failed pins: `codegraph`, `headroom`, `pm-skills`,
`rtk`, `skills`, and `superpowers`. The six failures are the already diagnosed
legacy ordering/symlink or truncated-pin defects; they are not evidence to
rewrite source repositories. Allocation eligibility is **none** until all seven
pins are explicitly reviewed and corrected. The raw evidence is preserved in
`docs/research/canonical-inventory-next-wave.md` and the cause analysis in
`docs/research/tree-hash-mismatch-root-cause.md`.

The authoritative acceptance predicate is:

```text
status == "PASS" AND process_exit_code == 0
```

Therefore `FAIL`/`0`, `PASS`/non-zero, `BLOCKED`/any, missing, and unknown
results all block allocation, materialization, controller advancement, and next
wave dispatch. Do not coerce diagnostic exit `0` into authority.

## Recovery action and required verifier commands

An authorized inventory owner must correct only the six recorded inventory pins
in `.cache/competitive-acquisition/20261122-admission/inventory.json`, using
`git-blob-path-sha256-v1` values from the root-cause report. Do not alter source
repositories, switch hash algorithms, dereference symlinks, allocate files, or
run a benchmark as part of this recovery.

After the reviewed pin correction, run the following **twice**, in a clean,
serial window. Save each complete stdout/stderr and exit code under the run
artifact directory; the two JSON reports must be byte-identical after the
run-specific wrapper fields are removed:

```bash
cd /root/know-your-context
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > /root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/canonical-1.json \
  2> /root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/canonical-1.stderr
printf 'exit=%s\n' "$?"

.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > /root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/canonical-2.json \
  2> /root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/canonical-2.stderr
printf 'exit=%s\n' "$?"
```

The gate is green only if both process exits are `0`, both top-level statuses
are `PASS`, all seven source rows are `PASS`, stderr is empty, and the two
canonical JSON payloads are identical. Verify the contract boundary before
accepting the result:

```bash
cd /root/know-your-context
.venv/bin/pytest tests/competitive/test_canonical_gate_contract.py -q
.venv/bin/pytest tests/competitive/test_controller.py -q
.venv/bin/ruff check bench/competitive/loop/controller.py \
  tests/competitive/test_controller.py \
  tests/competitive/test_canonical_gate_contract.py
.venv/bin/pyright bench/competitive/loop/controller.py \
  tests/competitive/test_controller.py \
  tests/competitive/test_canonical_gate_contract.py
```

A verifier that still emits `FAIL`/`0` remains diagnostic-only. If changing the
verifier's exit behavior is opened as implementation work, its required rule is
`PASS → 0` and every non-`PASS` status → non-zero, with the contract tests above
remaining green; never make the consumer trust exit code alone.

## Retry budget and kill criteria

The recovery controller has **3 retries total** for the canonical correction
(`retry_budget=3`), decremented after each failed canonical attempt. A retry is
allowed only after preserving the raw report and naming a new, reviewed cause;
do not repeat an identical failed correction. Start a new run ID if HEAD,
source commit, inventory, hash algorithm, or verifier command changes.

Kill the recovery wave and create/retain `loop-pause-all` when any of these
occurs:

- the reviewed correction would modify a source repository or use a legacy hash;
- a verifier run is contaminated, incomplete, mixed-window, or not reproducible;
- any source commit/tree changes unexpectedly, a pin is missing, or a digest is
  not exactly 64 lowercase hex characters;
- two normalized recovery attempts produce the same mismatch;
- retries reach zero, the verifier remains `FAIL`/`0`, or any source is not
  `PASS`; or
- an artifact, command, exit code, or independent verification result is lost.

A kill is not an idle state: log `PAUSED_BY_OPERATOR`, the blocker, the exact
unblock condition, and the next safe command in `STATE.md`/`run.log`.

## Exact continuation after the canonical gate is green

Do **not** dispatch implementation while the gate is red or mismatched. Once the
two-run canonical gate is `PASS`/`0`, dispatch exactly one next implementation
wave:

```text
Dispatch: L4 canonical allocation/admission implementation
Owner: allocation agent; independent verifier: recovery coordinator
Write scope: /root/know-your-context/bench/competitive/corpus/
             /root/know-your-context/tests/competitive/test_global_allocation.py
             /root/know-your-context/docs/research/l4-admission-next-wave.md
Read-only inputs: corrected inventory, canonical verifier reports, and the
                 existing L4 requirements/capacity manifests
Required commands: .venv/bin/python; .venv/bin/pytest
Acceptance: run the separate requirements/capacity, overlap/anti-padding,
            provenance/license, lineage, and atomic-publication checks; no
            benchmark or materialization claim until every check is PASS
Budget: one implementation attempt; three verifier retries
Kill: any source/pin drift, partial publication, missing raw evidence, or
      any non-zero verifier/failing admission check
Artifact: /root/.hermes/cache/scratch/finish-1-2-loop/runs/<run-id>/l4-allocation/
No commit; no background process; answer ≤20–30 lines and put detail in artifact.
```

The controller transition is atomic: record the green canonical reports and
independent verification, update the status ledger, then set
`next_action=dispatch:L4-canonical-allocation` and execute that dispatch before
ending the turn. If the gate is not green, set
`next_action=recover:canonical-pin-correction` and execute recovery; never leave
an empty or implicit next action.
