# Loop Engineering v2 — Framework Map

**Status:** planning/design artifact; no source or benchmark claim is implied.
**Purpose:** define how four complementary frameworks become one operating loop for auditable agentic engineering.
**Grounding:** this map is derived from the repository's existing loop operating plan, current evidence/claim rules, and the installed PM, Matt Pocock, Superpowers, and measure-first guidance. It does not claim that any framework proves a product result by itself.

## 1. The synthesis in one sentence

Loop Engineering v2 is a **measured outcome loop**: choose the highest-value falsifiable problem, design a deep and testable seam, plan the smallest executable increment, implement through red-green verification, and close only with fresh deterministic evidence and an independent review.

The four frameworks are not four competing workflows:

| Framework | Primary question | Loop responsibility | Failure it prevents |
|---|---|---|---|
| PM: outcomes, prioritization, pre-mortem | **Why this work, now, and what could make it fail?** | Selects the outcome, rank, risk class, owner, and kill criterion | Busywork, unexamined assumptions, surprise failure |
| Matt Pocock: design, review, code quality | **Where should the change live, and is the design earning its interface?** | Chooses a deep module/seam and protects locality, testability, and maintainability | Shallow pass-through abstractions, scattered fixes, self-review bias |
| Superpowers: plan → TDD → execute → verify → review | **What exact sequence turns the decision into a trustworthy change?** | Converts intent into bite-sized tasks and independent gates | Coding before decisions, unverified completion, review theater |
| Karpathy-style measure-first, simple deterministic evidence | **What observation would prove or falsify the claim?** | Freezes baselines, makes probes repeatable, reports raw evidence before interpretation | Vibes, metric inflation, benchmark drift, false 100%/500% |

No layer can substitute for another. A green test on the wrong outcome is waste; a valuable outcome implemented behind a shallow seam is fragile; a well-designed change without measurement is an assertion; a measurement without prioritization is an unbounded experiment.

## 2. The v2 operating model

```text
discovery signal
    ↓
PM frame: outcome, user, priority, assumptions, pre-mortem, kill criterion
    ↓
measure-first contract: baseline, numerator/denominator, fixture, command, evidence class
    ↓
Matt design: module, interface, seam, adapters, invariants, review risks
    ↓
Superpowers plan: tasks, RED tests, GREEN steps, verifier, reviewer
    ↓
execute in isolated scope
    ↓
measure + verify: deterministic checks, regression, budget, provenance
    ↓
independent review: intent vs implementation vs evidence
    ↓
accept / recover / pause / rollback
    ↺ update state and select the next signal
```

### 2.1 The loop contract

Every non-trivial wave records these fields before execution:

- **Outcome:** the user or system result that should improve, not merely the artifact to produce.
- **Scope:** exact files, corpus, product/mode, frozen HEAD, and exclusions.
- **Hypothesis:** change X should affect metric Y because mechanism Z.
- **Baseline:** raw value, command, environment, input digest, and repetition policy.
- **Acceptance:** exact pass/fail condition, including correctness, cost, safety, and recovery behavior.
- **Kill criterion:** what stops the wave or rejects the hypothesis.
- **Owner and checker:** maker and independent verifier; no self-closure.
- **State:** run ID, checkpoint, artifacts, budget consumed, blockers, and next safe command.

A claim is not upgraded by prose. It moves from `BELUM TERUKUR`/`HISTORICAL`/`PARSIAL` to `TERBUKTI` only when the required artifact exists, the command exited successfully, and an independent check reproduces or validates it. `FINAL` is reserved for a complete, reconciled evidence set.

## 3. Framework responsibilities by loop phase

### Phase A — Discover and frame (PM leads)

**Inputs:** changed files/docs, CI failures, dependency drift, user pain, benchmark regression, open risk, or an explicit operator request.

**PM decisions:**

1. State the outcome in observable terms: who benefits, what changes, and by when.
2. Separate an outcome from an output. “Lower cold-query latency without changing result semantics” is an outcome; “add an index” is an output.
3. Rank with impact, confidence, effort, urgency, and reversibility. A dramatic but weakly evidenced metric does not outrank a smaller risk that blocks correctness or recovery.
4. Write the pre-mortem before implementation: Tigers, Paper Tigers, Elephants; classify Tigers as launch-blocking, fast-follow, or track.
5. Name the smallest decision the wave must make. If no decision changes when the measurement is complete, do not start the wave.

**Exit gate:** one bounded problem, one owner, one measurable decision, one kill criterion, and no hidden dependency that has been mistaken for implementation work.

### Phase B — Define evidence (measure-first leads)

Evidence is designed before the solution. Use the simplest probe that can go red on the exact claim:

1. deterministic unit/integration test at the real seam;
2. CLI or HTTP fixture with exact output comparison;
3. replayed trace or captured payload;
4. benchmark harness with pinned corpus and environment;
5. only then a broader stress or exploratory probe.

For each metric define:

- exact input and selection rule;
- formula, units, rounding, and threshold;
- numerator and denominator;
- repetitions and summary (for unstable performance: median and observed band);
- expected output or invariant;
- exit-code interpretation;
- provenance and digest;
- contamination rules;
- rollback/kill behavior.

Measure correctness and cost together. A speed win that changes ordering, error semantics, memory safety, recovery, or frozen contracts is not a win. Competitor measurements are separate evidence rows, not a license to change the denominator.

**Exit gate:** a red-capable, deterministic or explicitly probabilistic probe has run once; the baseline is frozen; missing evidence is labelled rather than inferred.

### Phase C — Design the change (Matt leads)

Design a **deep module**: a small interface hiding substantial behavior, with complexity concentrated behind a clean seam. Depth is leverage and locality, not implementation-line count.

Design questions:

- What module owns the invariant?
- What must callers know, including ordering, errors, configuration, and performance characteristics?
- Can the interface be smaller while retaining the outcome?
- What is the external seam and which seams remain internal?
- Are dependencies accepted rather than created, and are results returned rather than hidden in side effects?
- Is there a real variation requiring an adapter? One adapter is a hypothetical seam; two adapters make it real.
- Does deleting the module make complexity disappear or merely scatter it across callers?

The design must preserve repository-specific boundaries: deterministic core behavior, typed failures, frozen contract versions, Python/Rust parity where applicable, no model/provider/vector dependency inside the product, and explicit kill switches for risky optimizations.

**Exit gate:** interface, invariants, affected contracts, adapters, test seam, rollback path, and review risks are written down. A design that cannot state its test seam is not ready.

### Phase D — Plan and execute (Superpowers leads)

The plan freezes decisions, not implementation trivia. Each task is independently reviewable and ends with a checkable result:

1. write the failing test at the correct seam;
2. run it and observe RED;
3. implement the minimum change;
4. run the focused test and observe GREEN;
5. run adjacent and full gates;
6. inspect the diff and artifacts;
7. pass to an independent reviewer.

Use isolated worktrees for unattended mutation. Keep report-only work report-only. Do not let a child’s success summary stand in for its diff, command output, or verifier result. Keep global acceptance criteria stable while local recovery plans change.

**Exit gate:** the intended behavior is green at the correct seam, regressions are checked, scope is clean, and the exact evidence artifact is available to a checker.

### Phase E — Verify and review (measure-first + Matt + Superpowers)

Verification has three distinct questions:

- **Implementation:** does the code satisfy the test and preserve invariants?
- **Outcome:** did the target metric or user-facing result change under the declared denominator?
- **Intent:** did the implementation solve the selected problem without gaming the metric or widening scope?

The reviewer reads the spec/plan, diff, tests, raw measurement, and failure/recovery paths. They may reject the hypothesis, not only style. Review findings include root cause, smallest fix, regression probe, rollback, and an independent closure check.

**Close only if:** scope, provenance, completeness, determinism, arithmetic, comparability, safety, and independent closure gates pass. Otherwise record `PARSIAL`, `BLOCKED`, or `INVALIDATED`, preserve the artifacts, and enter recovery.

## 4. Cross-framework translation matrix

| Decision | PM lens | Matt lens | Superpowers lens | Measure-first lens |
|---|---|---|---|---|
| What to do | Highest-value outcome under constraints | Change at the seam with maximum locality | Smallest independently testable task | Baseline proves the problem exists |
| What not to do | Low impact, low confidence, or no decision effect | Pass-through layer or premature seam | Vague task without exact test/command | Unbounded exploration or unpinned comparison |
| What counts as progress | Risk retired or outcome moved | Interface/invariant simplified or protected | RED→GREEN→verified task | Reproducible delta against frozen baseline |
| What blocks release | Critical pre-mortem Tiger unresolved | Contract, error, security, recovery, or seam failure | Failed verifier or missing review | Missing denominator, drift, contamination, or non-determinism |
| What recovery means | Re-rank, narrow scope, or escalate dependency | Move/fix the seam, reduce interface, preserve rollback | Reproduce, patch minimally, rerun gates | Invalidate row, rerun clean window, retain raw evidence |

## 5. Minimal artifacts and durable state

A v2 run should produce, at minimum:

- a problem/outcome brief and priority rationale;
- pre-mortem with named mitigations;
- hypothesis/evidence ledger;
- design note naming module/interface/seam/invariants;
- task plan with RED/GREEN/verifier commands;
- immutable run manifest (HEAD, corpus/harness digests, host, tools);
- raw results and generated verdict;
- independent review record;
- append-only run log and resumable `STATE.md` checkpoint;
- recovery or rollback record for every failed gate.

Large raw ledgers may remain in scratch storage, but the claim must point to them by digest/path. Chat summaries are never the source of truth.

## 6. Anti-patterns v2 explicitly rejects

- **Metric-first shipping:** selecting a change because it improves a convenient number without an outcome or mechanism.
- **Interface inflation:** adding methods, flags, or adapters to make a shallow module appear complete.
- **Test theater:** a green test that bypasses the real seam or asserts only that nothing crashed.
- **Benchmark mythology:** one favorable sample, stale HEAD, mixed product windows, or a competitor-shaped corpus presented as general proof.
- **Completion by volume:** planned capabilities, read source, or generated rows counted as implemented evidence.
- **Self-certification:** maker, metric generator, and reviewer being the same unchecked actor.
- **Retry without learning:** repeating a failed provider, benchmark, or repair attempt without a new hypothesis or changed conditions.
- **Loop without exit:** no budget, kill switch, pause state, or explicit stop condition.

## 7. Definition of done for a v2 loop

A loop is operationally complete only when:

1. the outcome, scope, baseline, denominator, and kill criterion were explicit;
2. the change has a deliberate module/interface/seam design;
3. plan, RED/GREEN execution, and verifier commands are recorded;
4. fresh evidence passes the relevant correctness, cost, safety, arithmetic, and recovery gates;
5. an independent reviewer checks intent against implementation and raw evidence;
6. state, run log, budget, and any blocker/recovery path are durable;
7. unresolved gaps remain visible and the next safe action is unambiguous.

A percentage may be 100% only of a named, bounded rubric whose numerator, denominator, exclusions, and fresh evidence are printed. It never means “the system is fully understood” or “all possible cases pass.”
