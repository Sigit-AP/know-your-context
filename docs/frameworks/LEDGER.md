# Ledger — what this repository learned the hard way

Append-only. Each entry records a real failure with its evidence, the rule that
came out of it, and where the rule now lives. A rule without an entry here is an
opinion; this file is why the four framework documents say what they say.

**Admission rule:** an entry needs (a) a concrete symptom, (b) evidence that
exists on disk or in a transcript, (c) a rule general enough to apply to the next
task, (d) the file where the rule was applied. Entries are never deleted — if a
rule turns out wrong, a later entry supersedes it and says so.

---

## L-001 — A verifier dispatched in parallel with its producer writes a stale verdict

**Wave:** L1 runs 5–9. **Symptom:** five verification documents
(`l1-run5` … `l1-run9-verification.md`) each asserting "INVALID — evidence
absent" while the run they described completed minutes later.
**Evidence:** `docs/research/l1-run9-verification.md` was written at 06:05:53Z;
the run9 window opened at 06:42:26Z.
**Cause:** the orchestrator fanned out producer and verifier in the same call.
The verifier correctly applied fail-closed logic to an artifact that did not yet
exist.
**Rule:** verification is sequenced after production, never parallel with it.
A verifier that cannot see the artifact must say so — and the orchestrator must
not then treat that "absent" verdict as the final word.
**Applied:** `docs/frameworks/superpowers.md`; orchestration practice since.

---

## L-002 — Large schema rewrites trigger repetition loops in agents

**Wave:** W-A phase 2 (first attempt), v9 full diet (first attempt).
**Symptom:** two sub-agents hit iteration caps after 176 and 75 API calls,
emitting degenerate repeated text; partial work left in the tree with no tests
and no migrations.
**Evidence:** `deleg_ab29aa46/task-0.log`, `deleg_586cef81/task-0.log`.
**Cause:** a single brief covering five independent levers, each with its own
migration, test, and measurement — no intermediate stopping point.
**Rule:** one lever per task, with a measurement between levers. If a lever does
not move the metric, revert it and say so in one line rather than justifying it.
**Applied:** v9 shipped as lever A then lever B; the follow-up wave split
determinism from the three remaining levers.

---

## L-003 — MB vs MiB almost produced a false win

**Wave:** v9 byte diet. **Symptom:** `artifact_mb` was quoted as 0.7375 for
graphify while the store was measured in bytes; the conversion was assumed, not
checked, and one draft treated the new build as ahead when it was behind.
**Evidence:** 0.7375364 × 1,048,576 = 773,363 B, not 737,536 B.
**Rule:** state the unit and the conversion in the same sentence as the number.
Bytes are the ground truth; every derived unit is arithmetic on them.
**Applied:** `docs/frameworks/pm.md` (DoD must name the command and unit).

---

## L-004 — Comparing builds over different inputs is not a comparison

**Wave:** v9 first probe. **Symptom:** a hand-rolled probe reported 827,392 B
and the draft concluded v9 was *larger* than v8 — but the probe had ingested 45
of 100 files (56 rejected as unsupported media).
**Evidence:** probe output `stats.proposed=45, failed=55` versus the bench
corpus total of 100 files (45 + 55 = 100; the earlier `failed=56` summed to 101 on a
100-file corpus and is corrected — every L1 ledger and the run10 ingest stdout record
`scanned 100 / proposed 45 / failed 55`).
**Rule:** before comparing two measurements, prove the inputs are identical
(file count and digest). A size comparison across different corpora measures the
corpora, not the code.
**Applied:** the v9 brief now mandates the bench ingest cell and quotes the
reference byte counts.

---

## L-005 — A gate that ran zero times looks like a pass

**Wave:** L1 calibration. **Symptom:** a normalised metric was reported as
passing while the calibration sample count was 3 of the required 9.
**Evidence:** `protected_gate` returned PASS at n=3 before the rule was pinned.
**Rule:** the sample size is part of the DoD. A verdict below the minimum sample
count is INDETERMINATE, never PASS. Absence of failure is not success.
**Applied:** `CALIB_MIN_SAMPLES=9` in `bench/competitive/runners/l1_baseline.py`,
pinned by `tests/competitive/test_l1_calibration.py`.

---

## L-006 — A check that cannot discriminate is not a check

**Wave:** run9 contamination audit. **Symptom:** `contamination.clean=true` was
reported for two attempts that were later archived as contaminated.
**Evidence:** the flag was a three-string blocklist (`pytest`, `graphify watch`,
`codegraph daemon`); both contaminated attempts passed it.
**Rule:** before trusting a boolean gate, ask what input would make it false.
If no realistic input does, the gate is decoration.
**Applied:** the host-throughput gate now records per-probe values and refuses
the window on measured spread, not on a substring scan.

---

## L-007 — A window that is "gated" but never checks the gate

**Wave:** run9. **Symptom:** the launcher ran a pre-window probe, ignored
`in_band=false`, and opened the window anyway.
**Evidence:** `host-throughput-gate.jsonl` 24/24 rows `in_band=false`; window
opened 06:42:26Z.
**Rule:** a precondition must be an executable refusal that leaves zero
artifacts, not a logged observation.
**Applied:** `cmd_run` now exits 1 with `window refused: …` and writes nothing.

---

## L-008 — Pinning the launcher does not pin the code

**Wave:** run9 integrity audit. **Symptom:** `executable_sha256` recorded a
327-byte entry-point script while describing itself as the executable.
**Evidence:** launcher `033e3eee…` (327 B) versus module tree `fb998c93…`
(162 files).
**Rule:** pin what actually executes. If the pin covers less than the claim,
label the limitation in the same artifact.
**Applied:** `code_identity()` in `bench/competitive/verifier.py`; the launcher
is recorded beside it with `pins: "entry point bytes only"`.

---

## L-009 — Absolute wall-clock thresholds on a noisy host manufacture failures

**Wave:** L1 run9. **Symptom:** three products including two pinned third-party
binaries slowed by ×1.62–1.70 CPU-seconds in the same window while artifact
bytes were ×1.000 — yet the gate called it a KYC failure.
**Evidence:** `l1-run9-verification.md` §inflation symmetry; pre-v8 HEAD ingest
also measured 2.79–3.32 s against a 3.29 s threshold.
**Rule:** CPU-bound gates are normalised against an in-window pinned control, or
refused. Thresholds derived from a previous run's worst rep have zero headroom
and must not be treated as certification.
**Applied:** `docs/research/l1-throughput-calibration.md`,
`CALIB_REF_CPU_S`/`f_lo` gating, `CrossWindowComparison`.

---

## L-010 — Sub-agent self-reports are claims, not findings

**Wave:** run9 verification. **Symptom:** the verifier recomputed every claimed
number from raw rows and found twelve discrepancies, including "every
deterministic metric is ×1.000" (false for codegraph artifact ×1.0045) and "24
probes bracket the swing" (true only for one product).
**Rule:** recompute from raw data; never copy a number from prose into a
verdict. Report both values when they disagree — do not reconcile silently.
**Applied:** every verification brief now says "recompute, do not trust".

---

## L-011 — Unrelated cleanup bundled into a fix destroys auditability

**Wave:** v8 read-path repair. **Symptom:** one agent fixed 22 pre-existing lint
violations across files outside its brief while landing the actual fix.
**Rule:** note pre-existing problems; do not fix them in an unrelated diff. If a
cleanup is required for the change, declare it in scope first.
**Applied:** `docs/frameworks/mattpocock.md`.

---

## L-012 — Build size was hash-seed dependent, and byte-identity is impossible when the artifact carries an audit ledger

**Wave:** v9 determinism audit. **Symptom:** the same corpus produced 765,952 B
under one `PYTHONHASHSEED` and 774,144 B under another (±8 KB, ~1%) — enough to
flip the verdict against graphify without a byte of code changing.
**Evidence:** `dbstat` diff between seeds showed `graph_edges` −1 page and both
edge indexes −1 page; root cause was `_intern_batch` inserting new
`nodes`/`kinds`/`paths` values straight out of a `set`, so seed decided
`node_pk`/`path_id`/`kind_id` assignment, which decided varint widths and key
order.
**Fix:** three `sorted()` calls. Result: 729,088 B identical across five builds
and seeds `0,1,12345,0,7`.
**Second finding, admitted:** a fully byte-identical file is **impossible** here
because the artifact embeds a tamper-evident audit ledger whose content is
literally "when this ran" plus a random invocation id. Nine of 178 pages differ
between seeds and every one belongs to that ledger. Forcing them constant would
falsify provenance.
**Rule:** a size metric is only trustworthy once proven stable across hash seeds.
Where provenance makes byte-identity impossible, publish a deterministic
substitute (size, page count, per-object `dbstat`, ordered knowledge digest) and
say explicitly what remains non-deterministic and why.
**Applied:** `src/know_your_context/ingest/pipeline.py` (sorted interning),
`tests/test_store_v9.py` (three-seed identity test).

---

## L-013 — A real 1-page win was rejected because its cost was a schema round

**Wave:** v9 lever (b). **Symptom:** interning `files.path` measurably saved
exactly 4,096 B (`sqlite_autoindex_files_1` disappears), and was still not
shipped.
**Reason:** it would require schema v10, a SQL-parity migration, and ~15 read
sites across 7 modules — for one page, when the preceding lever had already put
the artifact 44 KB under the reference.
**Rule:** a lever is accepted on measured benefit *relative to its total cost*,
not on benefit alone. Record the rejected lever's recipe so the decision is
reversible rather than forgotten.
**Applied:** recorded in the v9 wave report; artifact stands at 729,088 B.

---

## L-014 — The freeze pinned the product but not the instrument

**Wave:** run10 verification. **Symptom:** the harness binary that actually ran
(`21798cbd…`, 71,772 B) was rewritten minutes later and no copy survived. The
per-run freeze recorded 0 `bench/` entries — it covers `src/` only.
**Consequence:** run10 is auditable but **not re-executable**. A future reader can
confirm what the product did; they cannot rerun the measurement with the same
instrument.
**Rule:** a measurement artifact must freeze its own instrument. If the harness
is not pinned alongside the product, the run is evidence of an outcome, not a
reproducible result — and that limitation must be stated in the manifest rather
than discovered by an auditor.
**Applied:** `verifier.instrument_identity()` pins every `.py` under
`bench/competitive` plus the declared entry points as a **second identity** beside
the product; `write_run_freeze()` records `identities.product`,
`identities.instrument` and `same_result_rests_on` (both, named), and copies the
executed harness into `<run_dir>/wave6/instrument/` so the run is re-executable, not
merely auditable. A manifest without the instrument identity is classified
`UNPINNED_INSTRUMENT`. Archive cost at run11's freeze: 30 modules / **538,568 B**
(525.9 KiB) copied into the run dir, freeze JSON +29,383 B. (Corrected 2026-11-28:
the earlier 536,624 B understated the archive by 1,944 B; `run11/wave6/run-freeze.json`
`instrument_archive` and the 30 files on disk both give 538,568 B, sha `1ca409cf…`,
and `l1-run11-report.md` L12 already quoted it.)

---

## L-015 — Each product ingested a different subset of the corpus, and the split was declared nowhere

**Wave:** run10 verification. **Symptom:** on a 100-file corpus, KYC ingested 45
files, graphify 82, codegraph 26. Every cross-product number in the report
implicitly compares different inputs.
**Verified from raw stdout:** `raw/kyc/rep1/ingest.stdout` →
`scanned 100, proposed 45, failed 55`; `raw/graphify/rep1/ingest.stdout` →
`18 file(s) not classified (no supported extension or shebang)` ⇒ 82;
`raw/codegraph/rep1/ingest.stdout` → `Indexed 26 files`.
**Second-order lesson:** the orchestrator's first brief repeated these numbers
from a verification document's prose and had graphify/codegraph inverted. The
sub-agent refused the brief's ordering and recomputed from raw stdout (L-010
applied by the child against its own parent). A number copied from prose is a
rumour even when the prose is an audit.
**Why it matters:** this is L-004's hazard at the product level rather than the
build level. It is inherent — each tool accepts different media — but an
undeclared split makes a "same corpus" claim untrue as written.
**Rule:** a cross-product comparison declares each product's accepted-file count
in the same table as the metric. Where the split is material, the metric is
labelled with the coverage, not just the result.
**Applied:** `bench/competitive/coverage.py` parses each product's own ingest
stdout into `accepted/corpus/rejected/reject_reason` (a product that prints no
count yields `BELUM TERUKUR`, never 100 %). The declaration lands in the ledger
row (`ingest.coverage`), in `run-manifest.json` (`coverage`, `validate_run_coverage`
refuses an undeclared split) and in `PARSIAL-verdict-L1.md` — a per-product coverage
table plus a coverage cell on every metric row.

---

## L-016 — A sorted list presented as a time series invents a trend

**Wave:** run10 report. **Symptom:** the calibration samples were printed sorted
and described as "drifted monotonically upward by 16% over four minutes". In
execution order the series runs 7.493 → 6.463, block medians are flat
(1.0116), and the first sample of each block is the slow one.
**Consequence:** a diagnosis of host drift was published where the data showed a
per-block cold-start artefact — different cause, different remedy.
**Rule:** publish the series in execution order with its block boundaries. Any
claim about a trend names the statistic that supports it (slope, block ratio),
not just the extremes. Sorting is a presentation choice that destroys the
evidence for exactly the claims it is used to support.
**Applied:** `docs/research/l1-run10-report.md` §2 was corrected on 2026-11-28 to print
`calibration.samples[]` order with block boundaries — the 2026-11-26 revision had replaced
one sorted list with a descending one still labelled "execution order", and §5.6 still
asserted the retracted drift until that date. Both are now fixed and the §5.6 finding rests
on the `max/min` arithmetic.

---

## L-017 — A measured lever was rejected because its gain was inside the noise and its cost was a cell we win

**Wave:** L1 institutional cycle 1. **Symptom:** MRR@10 on RepoBench was a three-way tie
(KYC 0.3535, graphify 0.3532, codegraph 0.3626, `p_holm` 1.0). The obvious explanation was
"no body-text channel", so a body index was prototyped against the published sample.
**Measured:** docstring+signature variant → MRR 0.3600 for +32,768 B (artifact cell flips
MENANG→SETARA); symbol-body variant → MRR 0.3722 for +65,536 B (cell flips to KALAH, +2.75%);
every-file variant → +417,792 B. The MRR gain was Cliff's d +0.039, `p_holm` 0.408 — not
significant — while **Recall@10 fell**, which was the only Holm-significant win the product held.
KYC's MENANG headroom on the artifact cell is +28,808 B; KALAH begins at 789,146 B.
**Rule:** before building a capability, price it in the currency it competes in. A retrieval
gain that is inside the measure's minimum detectable effect, paid for with the cell the product
currently wins, is a net loss even when the number moves upward.
**Applied:** `docs/institutional/body-index-tradeoff.md`; decision = do not build.

---

## L-018 — High recall with low MRR means the ranking is broken, not the retrieval

**Wave:** L1 institutional cycle 1. **Observation:** KYC retrieved the gold document in the
top 10 for 83.5% of queries but ranked it first for only 35.4% — and every product in this
comparison is a filename-matching engine, proven by a body-swap experiment that left the
ranking identical.
**Rule:** when recall is high and MRR is low, the defect is ordering, and the fix costs
nothing in storage. Check `MRR ≤ Recall` first: the gap between them is the maximum available
gain from reranking alone, before any new index is considered.
**Applied:** became the hypothesis for the next cycle (zero-byte reranker over the existing
candidate set, evaluated with grouped cross-validation).

---

## L-019 — Changing the segment did not change the outcome, and that is the honest result

**Wave:** L1 cycle 1 (SWE-bench-Lite localization). **Expectation declared before
measuring:** 77.0% of the issue texts name neither the gold basename nor its path, so a
graph/edge-aware system should win with a large effect (target |Cliff| ≥ 0.5).
**Measured (pre-registered, N=36, paired n=35):** KYC ranked **third**.
MRR@10 KYC 0.2004 · codegraph 0.3158 · graphify 0.3765. Recall@10 KYC 0.4286 vs
graphify 0.6857. Vs graphify: Cliff −0.3143, Holm p 0.0209, power ADEQUATE → the opponent
wins significantly. Vs codegraph: Cliff −0.1078, effect below the pre-registered MDE
(0.2587) → INDETERMINATE, not a loss claim. The no-name subset (n=29) shows the same
ordering, so the loss is not a name-match artefact.
**Rule:** moving to a segment that *should* favour your architecture does not make it
favour you. A segment switch is a hypothesis, and it must be able to lose. Record the loss
with the same rigour as a win — the temptation after a metric change is to explain away the
new result, which is the goalpost move the plan forbids in the other direction.
**Applied:** `.superpowers/finish-loop/LOOP-V4-STATE.json`; L1 stays OPEN with blocker
class A (my own defect), not E.

---

## L-020 — Three instrument defects were found by running at real scale, not by tests

**Wave:** SWE-bench-Lite run. **Symptom:** during the 108-cell run, three defects surfaced
that no unit test caught: (1) `KycAdapter.query` never passed `--output-root`, so every
query rebuilt the whole projection; (2) a 300 s timeout aborted legitimate whole-tree
ingests; (3) gold was passed as a bare `str`, so it was iterated character-wise and **every
score came out 0.0000**.
**Rule:** an adapter is part of the instrument. A scoring path that can silently emit 0.0000
for every row must fail loudly instead — compare a known non-zero instance before a full
run, and treat an all-zero column as a bug signal, never as a result.
**Applied:** re-scored from intact raw rows; `bench/institutional/swebench.py` now carries
13 tests including the all-zero guard.

---

## L-021 — A constant smaller than ordinary input is a defect wearing a guard's clothes

**Wave:** L1 cycle 2 (defect sweep). **Symptom:** the frozen `ingest-directory` verb
refused a 910-file django tree with `nodes 65576 > 65536 (fail-closed)`. Forty nodes.
**Diagnosis:** the refs cap had already been made size-derived after the L2 corpus hit it;
`max_nodes` and `max_edges` were left as fixed constants, so the same defect survived in
two of the three gates. A constant that ordinary input exceeds does not protect anything —
it decides which real repositories the product can read.
**Fix:** `nodes_budget_for` / `edges_budget_for`, derived from the bytes actually walked,
floored at the historical constant (no regression on small inputs) and capped at
`MAX_NODES_CEILING` so a pathological input still fails closed. Explicit caps still win
verbatim.
**Second defect found while fixing the first:** caps were only resolved inside the
`if max_refs == 0` branch, so a caller passing an explicit refs cap silently kept the fixed
node constant. Resolution is now unconditional, and the gate compares against the resolved
allowance rather than the raw field.
**Rule:** when you fix one instance of a class of bug, grep the other members of the class
before you call it fixed. And resolve derived limits once per run, outside any conditional,
or the derivation becomes a branch that only some callers take.
**Applied:** `ingest/pipeline.py`; `tests/test_ingest_nodes_budget.py` (9 tests).

---

## L-022 — A truncated result list cannot testify about what is missing

**Wave:** L1 cycle 2. **My claim:** "KYC's median ranked length is 10 and `gold anywhere` equals
`gold in top-10`, therefore the gold file never becomes a candidate." **The measurement never
supported that:** the adapter stores `ranked[:k]`, so the stored lists can only be length
0, 3 or 10 — "gold anywhere" was equal to "gold in top-10" **by construction**. On the full
collapsed list the gold was present at rank **12** and **28** in two of the five misses.
**Rule:** before concluding "absent", prove the observation window was not the thing that
ended. A list cut at k can only ever say "not in the top k". Distinguish *not retrieved* from
*not displayed* explicitly, and never let a truncation artefact become a diagnosis — a wrong
diagnosis sends the whole next cycle at the wrong defect, which is exactly what happened here.
**Applied:** diagnosis corrected; `docs/institutional/candidate-generation-cycle2.md`.

---

## L-023 — Two named constraints were inert; the real one was an edge budget nobody suspected

**Wave:** same cycle. **Suspected:** the primary-root gate and the 128-node window.
**Measured:** the gate blocked **0** hits and disabling it reproduced the shipped list 5/5.
The "128-node window" was really **1–15 nodes**, because BFS depth-2 exhausts `max_edges=256`
first (`guards_hit=['max_edges']` on every instance). Raising `max_nodes` to 1024 moved the
window by zero and the gold by zero positions, then failed typed on large trees
(`MetadataExceedsBudget`: 8,458 / 12,070 / 11,911 tokens of mandatory metadata).
**Rule:** name the constraint only after you have made it move. Prove a bound is binding by
releasing it and observing change; if releasing it changes nothing, the bound is decoration
and the real gate is upstream.
**Applied:** `docs/institutional/candidate-generation-cycle2.md`; the next lever targets per-file
aggregation, not window size.

---

## L-024 — The fix is proven at repo scale, and it exposes the next blocker

**Proof (not a projection):** the tree that was refused with `nodes 65576 > 65536` now
ingests to completion in the real CLI — **3,404 files / 107,539 nodes / 146,853 edges /
171,030 unresolved refs, exit 0**. Every one of those three counts is above the constant that
used to reject the tree, so nothing was silently clipped.

**What it exposed:** wall clock **5,417 s for 6,539 walked files / 37.9 MB**, i.e. 0.83 s per
walked file and 1.59 s per ingested file. At 100-file scale the same product runs at
~0.025 s/file. That is roughly **30x** the per-file cost at repo scale — ingest is
superlinear in tree size, and it now dominates the cost of every repo-scale benchmark cell
(run-1 kyc cells were 1,803–3,780 s against graphify at seconds).
**Rule:** admitting a tree is not the same as being able to afford it. When you lift a cap,
measure the cost curve in the same breath — otherwise the next benchmark reports a
correctness win and a throughput loss and nobody sees the connection.
**Applied:** `ingest/pipeline.py`; cost curve recorded here; performance-at-scale is now its
own workstream, not a footnote to correctness.

---

## L-025 — A retry sweep that commits per item turns one step into thousands of transactions

**Wave:** L1 cycle 2, ingest cost. **Measured:** `retry_failed_refs` on 2,000 refs —
**1,284 ms** with one transaction per ref (the shipped loop) vs **73 ms** batched into
chunked `IN` statements: **17.5×**, same rows back, same status, same order.
**Diagnosis:** the sweep called `retry_failed_ref` once per ref, so the logical step "retry
these refs" cost one `BEGIN`/`COMMIT` per ref. On a repo-scale tree that is thousands of
commits for a handful of milliseconds of actual work — a cost that grows with the corpus
while the work does not.
**A correctness detail the batch had to preserve:** the single-ref form returned the row
*after* the update, so callers assert `status == 'pending'`. Reading before the update broke
`test_retry_failed_ref_preserves_the_last_reason` — the batch re-reads after updating, which
is the reason the test exists.
**Rule:** batch the transaction, not just the loop. And when replacing a per-item method with
a batch form, keep the *observation point* identical (before/after the write), or you will
change behaviour that tests correctly pin.
**Applied:** `store.retry_failed_refs` + `pipeline._retry_failed_refs`; 487 focused tests pass.

---

## L-026 — The missing index: one word in a CREATE TABLE made ingest superlinear

**Wave:** L1 cycle 2, root cause of repo-scale cost. **Found by profiling, then by
reading the plan, not by guessing:** on a 107,539-node store (django tree)

```
probe before : 15.5207 ms      EXPLAIN: SCAN nodes
probe after  :  0.0172 ms      EXPLAIN: SEARCH nodes USING COVERING INDEX (node_id=?)
speedup      : 902x
```

**Cause:** v8 declared `paths.path TEXT NOT NULL UNIQUE` and `kinds.kind TEXT NOT NULL UNIQUE`,
but `nodes.node_id TEXT NOT NULL` — no `UNIQUE`, no index. Every intern (`_intern_node`,
`_intern_nodes_bulk`, and therefore every edge insertion) was a full table scan. That is what
turned ingest from ~0.025 s/file at 100 files into ~0.83 s/file at 6,539 files: the scan cost
grows with the node count, so total cost grows with the square of the tree.
**Why an index and not an inline constraint:** `symbols`, `graph_edges` and `unresolved_refs`
reference `nodes(node_pk)` by FK, so SQLite refuses to rebuild the table. A named UNIQUE index
gives the identical guarantee and the identical plan without touching a row — the first attempt
(`node_id ... UNIQUE` in the CREATE) failed with `FOREIGN KEY constraint failed`, and the fix
was to stop rebuilding the table at all.
**Rule:** three sibling tables, one of them missing the constraint the other two have, is a
defect worth grepping for by symmetry. And when a rebuild is refused by a foreign key, the
answer is usually an index, not a migration dance.
**Proof at repo scale (measured, same tree, same corpus):**

| | before (v9, no index) | after (v10, index) |
|---|---|---|
| wall clock | **5,417 s** | **1,453.68 s** → **3.73×** |
| files | 3,404 | 3,404 |
| nodes | 107,539 | 107,539 |
| graph_edges | 146,853 | 146,853 |
| unresolved_refs | 171,030 | 171,030 |
| symbols | 104,721 | 104,721 |
| ref status split | failed 111,258 / resolved 59,772 | failed 111,258 / resolved 59,772 |

Every count is identical, so the speed came from the plan, not from doing less work.
Resolution throughput moved from **334 refs/min to ~273/s** (~49×), and extraction finished
3,404 files in ~80 s. Per-file cost fell from 1.59 s to **0.43 s**.

**What this does NOT fix:** ingest is still superlinear in tree size (0.43 s/file at 3,404
files vs ~0.025 s/file at 100 files), because re-reading `nodes` at load and the O(corpus)
`symbols_named`/`symbols_named_count` lookups remain. The index removed the dominant term,
not every term — stated here so nobody reads 3.73× as "solved".

---

## L-027 — Candidate recovery is possible with zero bytes; cost gates kill it anyway

**Wave:** L1 cycle 3 (K-1). **Measured:** on 4 small-tree run-2 misses, 2 were genuine
candidate misses (class c, with direct call/import witnesses) and 2 were ranking misses
(gold present at full-response rank 14 and 83). Adding **existing call/import neighbours**
recovered 2/2 absent candidates, entering at ranks 5 and 6, with **0 artifact bytes**:
recall@10 0/4 → 2/4, MRR@10 0 → 0.0917.
**Why it was still rejected:** pre-registered gates. Response tokens 5,349 → 7,444.25
(**+39.1709 %** against a 25 % ceiling), pooled median warm latency 62.927 → 84.889 ms
(**+34.9015 %**), and xarray-5131 truncated **3/3 reps**. Recovery is not a win if the answer
arrives truncated and more expensive.
**Rule:** candidate generation must be priced in tokens and truncation, not just in recall.
An edge-only expansion that costs nothing in storage can still cost the answer itself.
**Applied:** `docs/institutional/k1-candidate-research.md`; `scratch/l1-candidates/`.

---

## L-028 — The cheapest text channel made ranking worse; the useful signal was already in the store

**Wave:** L1 cycle 3 (K-2). **Measured:** on the 7 small-tree instances where KYC finds gold,
all 7 gold files carry issue terms in their first docstring line that are absent from KYC's
name/path tokens — so the literal evidence gap is real. But causally it does not explain the
ranking: all 4 below-rank-1 golds have an outranker with **at least as much** docstring
evidence.
**Levers:** `doc1` costs **+16,384 B** (729,088 → 745,472 B, still MENANG against both) yet
lowers MRR@10 **0.308532 → 0.250000** and MRR|found **0.528912 → 0.428571**. Signature and
name-stem channels also lower MRR (0.220238 / 0.209127) and signature misses the 5 ms cost
gate at 7.581240 ms.
**The control is the interesting result:** reusing **existing path tokens** costs **0 new
source bytes**, 0 model tokens, 0.244899 ms median, and raises MRR@10 to **0.375000**
(+0.066468) and MRR|found to **0.642857** (+0.113946) — but demotes three former rank-1 golds
and regresses the name-hint subset. It is evidence about where the signal lives, not a change
to ship.
**Rule:** "the opponent has text I do not" is not a mechanism until it explains the ranking;
here it did not. And a control that beats every paid channel is a pointer to the free evidence
already in the store, not a licence to ship the control.
**Applied:** `docs/institutional/k2-ranking-research.md`; `scratch/l1-ranking/`.

---

## L-029 — The query already names the file, through a symbol; ordering, not indexing, was the gap

**Wave:** L1 cycle 4 (K-2, lever H). **Measured:** of the 30 queries that do **not** name
the gold file, **26 (86.7%) name a symbol that lives inside it** (django-11049 names
`DurationField`, which is lexical hit #6) — yet the file ranks 12, because
`_aggregate_candidates` **sums** node scores per file and a 649-node test file with many
weak hits outranks the 345-node file holding the exactly-named symbol.
**What failed on the way there (four levers, all pre-registered, all killed by their own
gates):** indexing `source_file` gained MRR 0.2133→0.3281 but **diluted global IDF** and
lost recall on 4 cells; query-time basename boost helped only when the query names a file;
length-normalised and max aggregation were too noisy; promoting every exact label match
gained +20.6% MRR while losing one recall. The two recall losses were both a label that
identifies nothing (`_plot` exists in **9 files**; `_base` likewise), and both sat on a
baseline rank **10** boundary.
**The rule that held:** promote **at most one** node whose label is written verbatim in the
query, is specific (CamelCase or underscore), exists in **exactly one file** in this
snapshot, and is not a test path (gold is never a test file: 0/300). Query-time only —
index untouched, candidate set untouched, **0 artifact bytes**.
**Measured:** 24 fresh cells MRR@10 **0.2309→0.3424**, recall 0.6250→0.6667, **0 recall
lost**, determinism pass; 91-cell replay 0.1895→0.3140, **0 recall lost**; 12 unit tests.
**It does not close L1:** on the 59 paired cells with opponents KYC+H is 0.3118 vs graphify
0.3592 (Cliff −0.094, p 0.39) — ahead only on the 24-cell sample, where the gap (+0.008)
is inside noise. Effect size |Cliff| ≤ 0.14 vs the 0.5 floor.
**Rule:** when a query names nothing but its own symbols, the signal is a name anchor, not
more index text. And a gate that fails on a boundary your sample does not contain has not
been tested — check the boundary count before believing the pass.
**Applied:** `src/know_your_context/name_anchor.py`, `service._ordered_candidates`;
`tests/test_name_anchor.py` (12); `docs/institutional/lever-h-{results,comparison}.md`,
`prereg-lever-h-label-unique.md`.

---

## What is still unmeasured

Listed so the gaps stay visible rather than becoming confidence:

- **Framework adherence is not instrumented.** Percentages quoted in review are
  manual audits of briefs and transcripts. `tools/framework_gate.py` can check
  mechanical preconditions (DoD present, evidence per item, scope match, no
  deleted tests) but not judgement quality.
- **Decision quality** — whether the chosen fix was the best of the available
  options — is not measurable from artifacts at all.
- **Token and time cost per framework** is unmeasured.
- **Review independence**: the same orchestrator that commissioned the work also
  accepts it, which is a structural bias no gate here removes.

---

## Corrections applied (2026-11-28)

Two numbers in this ledger were wrong and are corrected in place (the entries are not
deleted — L-001's admission rule). Both corrections name the artifact that decides them.

| entry | original | corrected | evidence |
|---|---|---|---|
| L-014 | instrument archive "30 modules / 536,624 B (524 KiB)" | **538,568 B (525.9 KiB)**, sha `1ca409cf…` | `run11/wave6/run-freeze.json` → `code_identity.instrument.instrument_bytes`; the 30 files on disk sum to 538,568 B |
| L-004 | probe "`stats.proposed=45, failed=56`" | **`proposed=45, failed=55`** | every L1 ledger and `run10/raw/kyc/rep1/ingest.stdout` record `scanned 100 / proposed 45 / failed 55`; 45+56 = 101 on a 100-file corpus |
| L-016 | "§2 corrected" (claimed applied) | correction completed 2026-11-28 — §2 printed a descending sort labelled execution order, §5.6 still carried the retracted drift | `docs/research/l1-run10-report.md` §2 and §5 |
