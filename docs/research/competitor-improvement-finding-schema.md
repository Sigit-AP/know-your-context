# Competitor Improvement Finding Schema and Review Protocol

**Status:** planning/research contract. This document defines how one competitor observation becomes a reviewable KYC improvement finding after an admissible, same-level benchmark. It does not admit a corpus, authorize a benchmark, or authorize product changes.

## 1. Scope and invariants

A finding is created only from one completed comparison:

- one frozen run window, corpus manifest, workload/query manifest, host window, harness/scorer, and product identities;
- one benchmark level (`L1`–`L6`) and one metric at a time;
- separate Graphify and CodeGraph evidence and denominators;
- raw artifacts with exact commands, exit codes, timestamps, and digests;
- a corpus that has passed admission. `admission_pending`, estimated, padded, duplicated, stale, or partial corpora produce `BELUM TERUKUR`, not a finding that can drive a build.

A competitor observation is a reference input, not proof that KYC is wrong or that a competitor is correct. The finding must identify the observable weakness, reproduce it, and distinguish product behavior from setup, corpus, interface, and harness faults. Reports are generated from the record; prose must not replace raw evidence.

The immutable comparison key is:

```text
run_id + level + corpus_id + corpus_sha256 + workload_id + product + repetition
```

Graphify and CodeGraph remain separate pairwise comparisons. Never merge their rows, average their values, pool their denominators, or create an overall competitor score.

## 2. Per-finding record

Store one record per `competitor × level × metric × observed weakness`. Use JSON, YAML, or an equivalent typed store, but preserve these names and meanings. Empty required values are explicit `null` plus a reason; they are never inferred.

```yaml
schema: competitor-improvement-finding.v1
finding_id: F-2026-0001
status: OPEN # OPEN | IN_REVIEW | BUILT | RETESTED | ACCEPTED | REJECTED | ROLLED_BACK | BELUM_TERUKUR
created_at_utc: "2026-11-22T00:00:00Z"

comparison:
  run_id: run-...
  product: kyc # the product being improved
  competitor: graphify # graphify | codegraph; exactly one
  level: L3
  surface: ingest | query | codeintel | daemon | quality | recovery
  metric: p50_latency_ms
  direction: lower_is_better
  unit: ms
  workload_id: workload-...
  corpus_id: corpus-...
  corpus_sha256: sha256:...
  corpus_admission: ADMITTED
  query_manifest_sha256: sha256:...
  harness_sha256: sha256:...
  scorer_version: competitive-scorer.v1
  host_window_id: host-window-...
  product_identity:
    kyc_head_or_artifact: "git:..."
    competitor_version_or_binary_digest: "sha256:..."
  repetitions_required: 3
  repetitions_present: 3

metric_registration:
  registered_before_run: true
  formula: "((competitor_value - kyc_value) / competitor_value) * 100"
  denominator: competitor_raw_value
  threshold: 500
  threshold_kind: aspiration_per_metric
  guardrails:
    - error_count_equal_or_lower
    - no_timeout_or_sigkill
    - correctness_and_contracts_unchanged
    - holdout_non_regression

raw_evidence:
  competitor:
    value: 0.0
    repetitions: []
    median: null
    observed_band: {min: null, max: null}
    denominator: null
    query_count: null
    hit_count: null
    error_count: null
    timeout_count: null
    sigkill_count: null
    exit_codes: []
    stdout_paths: []
    stderr_paths: []
    artifact_paths: []
    artifact_sha256: []
    exact_argv: []
    exact_env_redacted: []
  kyc_baseline:
    value: 0.0
    repetitions: []
    median: null
    observed_band: {min: null, max: null}
    denominator: null
    query_count: null
    hit_count: null
    error_count: null
    timeout_count: null
    sigkill_count: null
    exit_codes: []
    stdout_paths: []
    stderr_paths: []
    artifact_paths: []
    artifact_sha256: []
    exact_argv: []
    exact_env_redacted: []
  evidence_status: VALID | INVALID | BELUM_TERUKUR
  invalidation_reason: null

observed_competitor_weakness:
  statement: "Short, observable statement of the limitation."
  scope: "The exact level, workload, mode, and query shape affected."
  evidence_refs: [raw-artifact-id-...]
  reproduction_command: "..."
  reproduction_exit_code: 0
  confidence: low | medium | high
  capability_or_metric: capability | correctness | performance | resource | recovery | interface

root_cause:
  hypothesis: "Falsifiable explanation of the KYC behavior or gap."
  controls:
    - setup_control: "same corpus and interface"
    - data_control: "fresh current-HEAD store"
    - negative_control: "case expected not to change"
  diagnostic_commands: ["..."]
  observations: ["..."]
  excluded_causes: ["..."]
  root_cause_status: PROPOSED | ACCEPTED | REJECTED
  diagnosis_reviewer: reviewer-id

hypothesis_and_plan:
  hypothesis_id: H-...
  expected_change: "Specific observable behavior that should improve."
  smallest_original_design: "KYC design derived from the problem, not copied implementation."
  scope_files: ["exact/path/to/file"]
  build_budget: "time, memory, and permitted iteration count"
  protected_metrics: [error_rate, correctness, rss, recovery]

red_test:
  test_id: test-...
  test_kind: regression | contract | property | adversarial
  failing_before_fix: true
  command: ".venv/bin/pytest ..."
  expected_failure: "The pre-fix assertion and exit code."
  fixture_or_manifest_sha256: sha256:...
  green_after_fix: null
  regression_tests: ["..."]

ownership:
  build_owner: agent-or-person-id
  audit_reviewer: independent-reviewer-id
  reviewer_independent_from_builder: true
  retest_operator: operator-id

build:
  worktree: "/absolute/isolated/worktree"
  commit_or_artifact: null
  changed_files: []
  tests_and_exit_codes: []
  implementation_status: NOT_STARTED | IN_PROGRESS | COMPLETE
  copy_boundary: "Behavior and public observations only; no competitor source or tests."

retest:
  run_id: null
  same_level: true
  same_manifest: true
  fresh_current_head_store: true
  repetitions: []
  raw_cell_refs: []
  result: IMPROVED | NO_CHANGE | REGRESSED | INVALID | BELUM_TERUKUR
  delta_by_metric: {}
  regressions: []
  holdout_result: PASS | FAIL | BELUM_TERUKUR
  negative_control_result: PASS | FAIL | BELUM_TERUKUR

rollback:
  trigger: "Any declared guardrail, audit, contract, holdout, or retest failure."
  last_known_good: "commit/artifact and digest"
  command_or_procedure: "atomic restore procedure"
  executed: false
  rollback_artifacts: []

acceptance:
  decision: ACCEPT | REJECT | ROLLBACK | BELUM_TERUKUR
  required_checks: []
  unresolved_findings: []
  residual_limitations: []
  accepted_at_utc: null
  acceptance_reviewer: null
```

### Required field meanings

- **Product / level / metric:** identify the KYC surface, canonical benchmark level, and one direction-aware metric. A finding cannot span levels or silently change metric definitions.
- **Raw evidence:** retain raw values per product and repetition, not only medians or screenshots. Include denominator, errors, timeouts, kills, exact argv/environment (secrets redacted), stdout/stderr, artifact paths and hashes, and exit codes.
- **Observed competitor weakness:** describe what was observed, where, and how to reproduce it. Do not infer repository-wide capability from one fixture.
- **Root cause:** name a falsifiable cause and the controls that rule out setup/data/harness confounders. “Competitor is faster” is an observation, not a root cause.
- **Hypothesis:** state the smallest original KYC change and the predicted behavior. It must be testable on representative, adversarial, and holdout inputs.
- **RED test:** prove the KYC defect or missing behavior fails before the fix. A test written after the implementation, or a test that passes against the pre-fix revision, is not RED.
- **Build owner / audit reviewer:** the builder owns implementation and evidence collection; an independent reviewer owns audit and acceptance. They must be different people/agents.
- **Retest result:** use a fresh clean run at the same level, same manifest, same interface, same repetitions, and a current-HEAD store. Missing, stale, mixed-window, censored, or non-zero-exit evidence is `BELUM_TERUKUR` or `INVALID`, never a win.
- **Rollback:** name a concrete trigger, last-known-good digest, and reproducible restore procedure before building.
- **Acceptance:** close only after independent audit, retest, holdout, negative controls, arithmetic, and guardrails pass.

## 3. Review protocol: discover → diagnose → build → audit → retest

### Gate A — admissibility and intake

1. Freeze the run identity: HEAD/binary, corpus and query manifests, harness/scorer, host window, level, mode, and run ID.
2. Verify corpus admission and per-file hashes, exact observed totals, duplicate exclusion, no padding/truncation, and atomic publication.
3. Verify separate product ledgers, complete denominators, raw artifacts, exact commands, and zero unexplained errors/timeouts/kills.
4. Register metric direction, formula, unit, denominator, repetitions, target, and guardrails **before** any repair run.
5. If any proof is absent, mark the cell `BELUM TERUKUR`; do not create a build-driving finding.

### Gate B — diagnosis

1. Reproduce the observation on the same level and a minimal real case.
2. Add setup, data, interface, and negative controls. Check for stale stores, mixed HEADs, differing modes, censored latency, and unequal successful-work counts.
3. Record the root-cause hypothesis, observations, excluded causes, and confidence.
4. An independent diagnosis reviewer accepts or rejects the hypothesis. Rejected hypotheses remain recorded; they are not deleted or rewritten.

### Gate C — RED and build

1. Write the RED test against the pre-fix KYC revision and record its failing exit code.
2. Design the smallest original fix. Competitor behavior may motivate the problem; competitor source, tests, fixtures, names, or code structure may not be copied.
3. Build in an isolated worktree with the declared budget. Run the RED test to GREEN, focused regression tests, and relevant repository gates.
4. Stop and return to diagnosis if the change cannot explain the observed failure, changes a frozen contract, or requires a workload-specific exception.

### Gate D — independent audit

The audit reviewer, who did not build or run the repair, verifies:

- the finding is tied to an admissible same-level run and immutable raw artifacts;
- the root cause is supported by controls rather than a scoreboard inference;
- the RED test genuinely fails before the fix and passes after it;
- the design is original and contains no copied competitor source/tests;
- the change does not tune to one fixture, query, topology, or opponent version;
- correctness, errors, timeouts, RSS, recovery, security, licensing, and frozen contracts have no material regression;
- holdout and negative-control tests exist and are not used as tuning feedback;
- raw arithmetic, denominators, repetitions, bands, and commands reconcile mechanically;
- rollback is executable and the acceptance decision has no open blocker.

The reviewer may approve, reject, or mark the finding `BELUM TERUKUR`; the reviewer may not repair missing evidence by inference.

### Gate E — same-level retest and acceptance

1. Re-run KYC and the relevant competitor pair from one fresh immutable manifest. Do not rerun only the favorable product.
2. Use at least three distinct clean repetitions for noisy timing/RSS metrics; report median and min/max band. Do not select the fastest repetition.
3. Run representative, adversarial, holdout, and negative-control workloads. The holdout must be excluded from implementation tuning and must use a distinct artifact or source slice.
4. Recompute deltas from raw values and compare every protected metric. A falling latency with rising errors is not an improvement.
5. Accept only when the targeted weakness improves, all guardrails pass, holdout and negative controls pass, and the audit is signed. Otherwise mark `NO_CHANGE`, `REGRESSED`, or `INVALID`; rollback when required and open a new diagnosis.

## 4. Anti-copy and anti-overfit rules

### Anti-copy

Allowed: observing public behavior, limitations, documented interfaces, reproducible outputs, and independently verified failure modes. Required: re-derive the KYC design from the problem and preserve a written copy boundary.

Forbidden: copying competitor source, tests, fixtures, prompts, corpus construction, internal names, code structure, patches, or repository history; transplanting an implementation and renaming it; using competitor artifacts as KYC test oracles without an independent contract. Audit must inspect the diff and run a source/test similarity or provenance scan appropriate to the change.

### Anti-overfit

A repair is rejected as overfit if it wins only on the observed competitor fixture, query shape, topology, version, corpus slice, repetition, or metric while general behavior is unchanged or worse. Before acceptance, require:

- at least one representative workload not used to diagnose the weakness;
- at least one adversarial case designed to break the proposed shortcut;
- at least one holdout corpus/query slice withheld from tuning;
- a negative control expected to remain unchanged;
- stable or improved protected metrics and error semantics;
- remeasurement across the declared repetition set, not a cherry-picked run.

If the change needs a fixture-specific branch, opponent-specific condition, or scorer exception, reject it or reframe it as an explicitly scoped capability rather than a general improvement.

## 5. Holdout protocol

At intake, partition the admitted material into `tuning`, `validation`, and `holdout` identities and record their hashes. The holdout partition is not visible to the builder's iterative measurements and is not used to choose thresholds, parameters, or stopping points. The audit reviewer receives the holdout manifest only after the build artifact is frozen.

The holdout must exercise the same declared level and metric, include at least one distinct data/query shape, and preserve the same interface and denominator rules. A holdout regression, missing holdout artifact, or revealed holdout contamination blocks acceptance and requires rollback or a new finding. Never move a failing holdout case into tuning without opening a new cycle and preserving the old result.

## 6. The 500% per-metric rule

`500%` is an aspiration/threshold checked independently for each `competitor × level × metric`; it is never a product claim, composite score, average across metrics, average across Graphify and CodeGraph, or average across levels.

For higher-is-better metrics:

```text
improvement_pct = ((kyc_value - competitor_value) / competitor_value) * 100
```

For lower-is-better metrics:

```text
improvement_pct = ((competitor_value - kyc_value) / competitor_value) * 100
```

A positive `500%` means a sixfold result under the selected direction. Calculate from exact raw values (use the registered median where the metric requires repeated runs), show units, direction, numerator, denominator, and observed band, and round only for display. Every required clean repetition must satisfy the registered target; one favorable sample is insufficient.

The metric passes the 500% aspiration only when:

- both operands are finite and non-absent;
- the denominator is non-zero and belongs to the same pairwise, same-level, same-window comparison;
- successful-work counts and error semantics are comparable;
- all required repetitions, holdout checks, and guardrails pass;
- no stale, censored, mixed, partial, or non-zero-exit cell entered the calculation.

If the opponent value is zero or absent, emit `null` with `unbounded: true` where the metric semantics permit it; never emit infinity or fabricate a denominator. If both values are zero, classify the metric as `SETARA` under the registered rule. A missing or invalid operand is `BELUM TERUKUR`, not zero.

## 7. Closure and rollback

Close a finding only when the complete record, raw artifacts, RED/GREEN evidence, independent audit, same-level retest, holdout and negative-control results, rollback pointer, and mechanically reconciled acceptance decision are present. Retain rejected and rolled-back findings with their evidence and reason; they are learning state, not noise to remove.

Rollback is mandatory for any protected-metric regression, contract or correctness drift, security/provenance/license issue, holdout failure, failed audit, invalid arithmetic, or budget violation. Restore the last known-good artifact atomically, rerun the RED/regression probe, mark `ROLLED_BACK`, and start a new diagnosis. Never weaken the denominator, scorer, holdout, or acceptance threshold to preserve a favorable result.

A finding remains `BELUM TERUKUR` whenever the corpus, same-level cell, denominator, repetition proof, or audit evidence is absent. No finding record can promote an inadmissible benchmark into a result.
