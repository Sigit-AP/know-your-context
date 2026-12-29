# Loop v2 allocation-wave state — canonical recovery → L4-first

**State:** `READY_FOR_DISPATCH`  
**Current wave:** `L4_FIRST_ALLOCATION`  
**Run ID:** `20261123-l4-first`  
**Repository:** `/root/know-your-context`  
**Observed HEAD:** `4064f32e9e79abe3ca0e9195f4373511894faf60`  
**State artifact:** `.cache/competitive-acquisition/20261123-l4-first/state.json`

## Transition

Canonical recovery is now green and authorizes the next allocation branch. The two
serial canonical verifier reports are `PASS`, process exit `0`, stderr empty, all
seven source rows `PASS`, and byte-identical (`sha256`
`6669fa1c6fa334f790414b52ae591acb6833be308bf51c03bb2636affb557483`). Contract
checks also passed: canonical gate `11 passed` and controller `6 passed`.

This transition authorizes **allocation only**; it does not admit a corpus, publish
a generation, authorize benchmarks, or establish L4 capacity. L4 remains
`STAGED_NOT_ADMITTED` until the allocation/admission evidence below is independently
verified.

## Durable controller state

The machine-readable state is the source of truth. It records the frozen inputs,
last verifier artifacts, exact next action, retry budget, blockers, and kill switch.
Every non-terminal transition must retain a non-empty `next_action`.

- **Current state:** `READY_FOR_DISPATCH`
- **Next action (no idle):** `dispatch:L4-first-allocation` — run the allocation task now,
  using the frozen inventory and the two canonical reports; do not wait, monitor, or
  defer to a benchmark wave.
- **Owner:** allocation operator
- **Independent verifier:** recovery coordinator
- **Write scope:** `/root/know-your-context/bench/competitive/corpus/` and
  `.cache/competitive-acquisition/20261123-l4-first/allocation/` only
- **Retry budget:** 1 allocation attempt; 3 admission/verifier retries. Each retry
  must preserve raw artifacts and add a reviewed fact or changed hypothesis; never
  repeat an identical failed attempt.
- **Kill switch:** `/root/.hermes/cache/scratch/loop-engineering-v2/loop-pause-all`
  If present, set `PAUSED_BY_OPERATOR`, stop dispatch/mutation/publication, and set
  `next_action=resume-after-open`.

## Allocation acceptance and blockers

Allocation must fail closed unless it proves all of the following in the run
artifact: requested minima and observed totals with declared `lower_bound`/`exact`
semantics; globally unique content hashes and no overlap with reserved ancestors;
no empty, generated, padded, or truncated files; provenance/license/security
review; lineage for L1–L3 (or an explicit blocked decision); free-space reservation;
and atomic publication with rollback evidence. Owner approval must bind to the
final manifest and corpus digest.

Current blockers are therefore explicit, not cleared by canonical recovery:

1. L1–L3 immutable admitted ancestors and global no-reuse capacity are not yet
   proven for this run.
2. L4 allocation/admission ledger, independent review, owner approval, and atomic
   publication evidence are absent.
3. Benchmark authorization remains false and benchmark status remains
   `BELUM TERUKUR` until those artifacts pass.

## Verifier commands

Run from `/root/know-your-context`, serially, in a clean window. The completed
canonical evidence is retained at
`.cache/competitive-acquisition/20261123-l4-first/`.

```bash
.venv/bin/python -m bench.competitive.corpus.allocate_admitted \
  .cache/competitive-acquisition/20261122-admission/inventory.json --validate \
  > .cache/competitive-acquisition/20261123-l4-first/verifier-<n>.json \
  2> .cache/competitive-acquisition/20261123-l4-first/verifier-<n>.stderr
printf '%s\n' "$?" > .cache/competitive-acquisition/20261123-l4-first/verifier-<n>.exit

.venv/bin/pytest tests/competitive/test_canonical_gate_contract.py -q
.venv/bin/pytest tests/competitive/test_controller.py -q
.venv/bin/ruff check bench/competitive/loop/controller.py \
  tests/competitive/test_controller.py \
  tests/competitive/test_canonical_gate_contract.py
.venv/bin/pyright bench/competitive/loop/controller.py \
  tests/competitive/test_controller.py \
  tests/competitive/test_canonical_gate_contract.py
```

The L4 allocation operator must add the exact reviewed allocator/materializer and
independent verifier commands to `allocation/commands.txt` before execution.
Require two exit-0, byte-identical verifier results, then independently verify the
ledger, manifest, digests, lineage, overlap, provenance, and rollback artifacts.
No benchmark command is permitted in this wave.

## Resume rule

After allocation completion or failure, append the event to the run log and update
`state.json` before any further action. `PASS` with complete admission evidence
transitions to the next explicitly recorded admission/benchmark gate; any missing,
contradictory, contaminated, or failed evidence transitions to
`BLOCKED` with `next_action=recover:<named-item>`. Never leave this wave in an
unrecorded idle or “benchmark later” state.
