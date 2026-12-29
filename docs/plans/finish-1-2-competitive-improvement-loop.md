# Finish #1/#2 — Competitive Improvement Loop Plan

**Status:** planning artifact only. This document defines an iterative operating loop; it does not authorize source edits, repository merges, competitor-repository copying, or heavy benchmarks during planning.

**Goal:** turn independently verified competitor weaknesses into KYC improvements, while preserving separate evidence, reproducibility, rollback, and honest closure for Graphify and CodeGraph.

## 1. Invariants and boundaries

- Treat Graphify and CodeGraph as separate products, ledgers, root causes, plans, fixes, audits, retests, and verdicts. Never merge repos, copy source, copy tests, transplant code, or average competitors into one score.
- Extract only observable behavior, interface contracts, limitations, and reproducible evidence. Re-derive an original KYC design from the problem and add a capability that is not present in either reference product.
- A competitor observation is a **reference input**, never proof that KYC is correct. KYC claims require KYC evidence from the same frozen run/window and a named verifier.
- Report `TERBUKTI`, `PARSIAL`, `HISTORICAL`, `BELUM TERUKUR`, `INVALID`, or `N/A`; never turn missing evidence into zero, a tie, or a win.
- Finish #1/#2 remains bounded by the declared rubric and matrix. A competitive improvement can close a local gap without changing the global denominator or silently changing thresholds.

## 2. Discovery signals and intake

Run a cheap discovery pass before each cycle. Signals include: new/changed source or contract; changed competitor version or capability; new benchmark/query/corpus; CI or gate failure; regression in a prior KYC metric; repeated typed error/timeout/SIGKILL; stale or mixed-window evidence; arithmetic mismatch; missing product/level cell; new security, privacy, licensing, or provenance concern; resource-budget pressure; and `loop-pause-all`.

For each signal, create one intake record with `signal_id`, UTC time, detector, scope (`product`, `level`, `surface`, `metric`), observed artifact/digest, severity, reproducibility status, and next gate. P0 integrity, safety, arithmetic, or kill-switch signals stop publication and mutation. Repeated identical failures trip a circuit breaker; change the experiment or request a decision instead of retrying blindly.

## 3. L1–L6 evidence gates

A level is closed only when its product cells, raw artifacts, verifier decision, and retest are complete. Levels are cumulative; L5/L6 never replace L1–L4.

| Gate | Purpose and minimum evidence | Advance condition |
|---|---|---|
| **L1 — Intake/contract** | Reproduce the observed weakness on a pinned query, fixture, interface, or capability contract; record competitor separately and state the KYC baseline. | Evidence is observable, scoped, reproducible, and not copied. |
| **L2 — Diagnosis** | Isolate KYC behavior from harness/data/setup faults; compare raw outputs, errors, traces, and controls; name a falsifiable root cause. | Independent diagnosis review accepts the cause and rejects confounders. |
| **L3 — Plan** | Define an original, smallest viable fix; acceptance metric, regression probe, budget, dependencies, risk, rollback trigger, and owner. | Plan review finds no unowned requirement or unverifiable claim. |
| **L4 — Build/review** | Implement only in an isolated worktree; run focused tests plus relevant gates; preserve contracts and competitor separation. | Independent reviewer verifies diff, tests, provenance, and no source/test copying. |
| **L5 — Audit/retest** | Re-run the same frozen competitor/KYC matrix, plus regression and adversarial checks; compare repeated measurements with denominators and bands. | Fresh verifier confirms improvement, no material regression, and valid artifacts. |
| **L6 — Closure/learning** | Update verdict and durable state, record residual limitations, promote the pattern to the next discovery rubric, and retain rollback evidence. | Closure checklist passes and the improvement is reproducible from the run manifest. |

A failed gate returns to the smallest earlier gate that explains the failure; it does not advance by editing the verdict.

## 4. Required artifacts and schemas

Every artifact carries `schema`, `artifact_id`, `cycle_id`, UTC timestamps, owner, status, parent IDs, git/product/version identity, and SHA-256 digests where applicable.

### Finding / weakness record

```json
{"schema":"competitive-finding.v1","finding_id":"F-…","competitor":"graphify|codegraph","level":"L1","surface":"cli|daemon|ingest|query|quality","claim":"observable limitation","repro":{"command":[],"corpus_sha256":"","query_ids":[],"exit_code":0,"raw_paths":[]},"kyc_baseline":{"run_id":"","metric":"","value":null},"evidence_class":"reference-input","status":"OPEN","copy_boundary":"behavior only; no source copied"}
```

### Root-cause record

```json
{"schema":"competitive-root-cause.v1","root_cause_id":"RC-…","finding_id":"F-…","hypothesis":"falsifiable cause","controls":["setup-control","data-control"],"observations":[],"excluded_causes":[],"confidence":"low|medium|high","diagnostic_commands":[],"verifier":"agent/artifact","status":"PROPOSED|ACCEPTED|REJECTED"}
```

### Plan / fix / audit / retest records

```json
{"schema":"competitive-cycle.v1","plan_id":"P-…","root_cause_id":"RC-…","owner":"","scope_files":[],"design_summary":"original KYC change","acceptance":[{"metric":"","direction":"","threshold":"","denominator":"","probe":""}],"rollback":{"trigger":"","artifact":"","command":""},"review":{"reviewer":"","decision":"","findings":[]},"build":{"worktree":"","commit":"","tests":[],"exit_codes":[]},"audit":{"auditor":"","manifest_sha256":"","copy_scan":"PASS|FAIL","gate":"PASS|FAIL"},"retest":{"run_id":"","same_window":true,"raw_cells":[],"delta":{},"regressions":[],"decision":"IMPROVED|NO_CHANGE|REGRESSED|INVALID"},"closure":"OPEN|CLOSED|ROLLED_BACK"}
```

The raw cell schema must retain product, level, mode, metric, query ID, exact argv/env (secrets redacted), corpus/harness/tool digests, start/end, exit status, timeout/error, raw value, denominator, stdout/stderr paths, and canonical-selection reason. Reports are generated from raw cells; they are never hand-edited.

## 5. Operating cycle: discover → hand off → verify → state

1. **Discover:** freeze the signal, baseline, scope, and claim vocabulary; reject stale, mixed-window, contaminated, or non-reproducible inputs.
2. **Hand off:** coordinator assigns one owner per artifact and disjoint worktree/file scope. Each brief names exact paths, command budgets, L-gate, acceptance test, rollback, and a maximum 20-line report. Agents do not commit or alter competitor repositories.
3. **Diagnose and plan:** reproduce first; write root cause and smallest original plan before build. An independent reviewer checks the plan against the finding and global closure criteria.
4. **Build:** implement in an isolated worktree, preserving frozen contracts. Run focused RED/GREEN/regression checks and the relevant repository gates; record every exit code.
5. **Review and audit:** a fresh reviewer inspects the diff, provenance, license/copy boundary, raw artifacts, arithmetic, and failure handling. Any blocker returns to plan/build.
6. **Retest:** rerun KYC and each competitor separately from one immutable manifest and identical workload. Use repeated samples/medians and bands where timing or RSS is noisy. Do not claim improvement when errors are merely censored.
7. **Reconcile and learn:** mechanically regenerate verdicts, compare against the pre-fix baseline, update finding/root-cause/cycle records, and add residuals to the next discovery queue.

## 6. Rollback and failure handling

Rollback is mandatory when a retest regresses any protected metric, violates a frozen contract, introduces a security/provenance/license issue, fails independent audit, or exceeds the declared resource budget. Preserve the failed worktree, raw outputs, and reason; restore the last verified artifact/commit atomically; rerun the regression probe; mark the cycle `ROLLED_BACK`; and open a new diagnosis rather than weakening the threshold. If the verifier or harness is invalid, mark the cell `INVALID` and rerun the whole affected window—not just the favorable product.

## 7. Durable state, run logs, and kill switch

Persist a small checkpoint at `STATE.md` (repo-visible only when initialized) or `/root/.hermes/cache/scratch/finish-1-2-loop/STATE.md`, plus per-run `manifest.json`, append-only `run.log`, raw `ledger.jsonl`, generated `verdict.json`, and verifier reports. State records frozen HEAD/worktree, cycle and gate, last verified artifact, pending semantic cells (`product`, `level`, `mode`, `metric`), owners, budgets, invalidations, rollback pointer, and next safe command. Each log event records run/cycle IDs, actor, action, scope, input digests, command, exit code, status, reason, and next action; child prose is not evidence.

`loop-pause-all` is a mandatory kill switch (file/flag and operator instruction). On detection: stop dispatch, builds, and publication; allow only safe cleanup/read-only verification; append the pause event; checkpoint state; terminate active mutations safely; and require explicit resume after checking the manifest and worktrees. The switch must be tested in a dry run and remain available at every gate.

## 8. Closure criteria

Close a cycle only when L1–L6 pass; both competitors have separate raw evidence; the original weakness and KYC baseline are reproducible; root cause and original design are accepted; focused, regression, security, and repository gates pass; audit finds no copied source/tests or merged repositories; retest uses the same frozen manifest and complete denominators; no protected metric regresses; rollback is documented; arithmetic reconciles mechanically; state/run logs are durable; and residual limitations are explicit. Close Finish #1/#2 only when every required matrix cell and rubric item independently satisfies its declared evidence class—otherwise publish `PARSIAL`/`BELUM TERUKUR`, never a final win.
