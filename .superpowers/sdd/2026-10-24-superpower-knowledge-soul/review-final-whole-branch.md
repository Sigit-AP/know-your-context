# Final Whole-Branch Adversarial Review — SUB-27 (release gate)

- **Date**: 2026-10-25 ~20:46 UTC — **Reviewer**: SUB-27 (final, read-only)
- **Package**: `git diff 70004f4..HEAD` (branch `feature/superpower-knowledge-soul`, HEAD `e140d0a`, 154 files, +44,420/−1)
- **Method**: independent re-execution of every release claim in a clean worktree
  (`git worktree add /tmp/final-review-worktree HEAD`, fresh `uv sync --frozen` venv),
  contract-freeze diffs, bench-gate code attack, live runtime-guard probes, track-item sweep.
  Main tree untouched throughout (`git status --short` clean at end).

## Verdict: **RELEASE-GO** (0 blockers; 3 minor findings, all documentation-level)

Every number the release record publishes reproduced under independent re-execution.
All launch-blocking claims verified fresh; the frozen-contract surface is byte-identical
since the freeze commit; the bench gate correction is honestly annotated and
anti-Goodhart-verified; runtime guards bite under live probes.

---

## 1. Independent gate re-execution (worktree `/tmp/final-review-worktree`, clean HEAD `e140d0a`)

| Gate | Command (fresh) | Claimed | Measured | Verdict |
|------|-----------------|---------|----------|---------|
| Full suite | `.venv/bin/pytest tests/ -q` | 632 passed, 1 skipped, exit 0 | **632 passed, 1 skipped, 1 warning in 97.95s, exit 0** (skip = external Hermes-install check, same one) | MATCH |
| Acceptance e2e | `pytest tests/test_acceptance_e2e.py -q` | 48 passed, 1 skipped | **48 passed, 1 skipped in 33.55s** | MATCH |
| Lint | `ruff check .` | exit 0 | **exit 0, "All checks passed!"** | MATCH |
| Format | `ruff format --check .` | exit 1, single offender `docs/mathematics/scoring.md`, pre-existing | **exit 1; offender = `docs/mathematics/scoring.md` only, reproduced at clean HEAD** (see F-2 for a one-digit count drift) | MATCH |
| Types | `pyright` | 0 errors, exit 0 | **0 errors, 0 warnings, 0 informations, exit 0** | MATCH |
| Deps | `uv lock --check` | exit 0, 73 packages | **exit 0, "Resolved 73 packages"** | MATCH |
| Bench check | `python bench/run.py check` | exit 0 | **exit 0, "check: OK (cases schema, frozen corpus integrity, estimator parity)"** | MATCH |
| Bench run | `python bench/run.py run` | exit 0, 24/24, gate 2.1.0 | **exit 0, ledger `ledger-20261025T203826Z.json`, status ok, 24/24 accepted, gate 2.1.0**; both annotations printed (q03 vacuous, q07 routing-note) | MATCH |

Fresh-ledger metrics (my run) vs published (`ledger-20261025T202627Z.json`): quality mean
**0.4451 = 0.4451**; ceiling mean **0.4042 = 0.4042**; gap mean **0.5549 = 0.5549**; token
saving mean **0.9426 = 0.9426** (min 0.9245 = 0.9245); `ceiling_below_floor` **18/24 = 18/24**;
system tokens 412–993 vs 13,151 baseline — all identical. Latency is host/timing-dependent
(p50 median 8.72 ms vs published 6.43 ms) — disclosed in `audit-release.md` §5 "Unmeasured
claims (2)"; not a discrepancy.

Graphify coverage: gate tests `TestGraphifyCoverageGate` (3 tests) passed fresh inside the
suite; the gate itself re-runs all 40 matrix-named tests via a fresh junit subprocess and
counts only passing rows. Matrix row 23 prose verified: "residual open with Task 9", row
not counted → **39/40 = 97.5% ≥ 90%** claim verified against `graphify-feature-matrix.md`
rows 22/23/38 and the Task 3/Task 9 verification notes.

## 2. Frozen-contract audit (diffed against history)

- Freeze commit `5f27976` ("docs: freeze mathematical and measurement contracts") added:
  `docs/mathematics/{evidence-schema,scoring-contract,token-budget-contract}.md`,
  `docs/contracts/{access-policy,recommendation-contract,relearn-contract}.md`,
  `tests/fixtures/{scoring_cases,token_budget_cases,access_recommendation_relearn_cases}.json`,
  `tests/test_measurement_contracts.py`.
- `git log` per path: **no commit after `5f27976` touched any of these files** (fixtures and
  `test_measurement_contracts.py`: only `5f27976`; `docs/contracts/`: only `5f27976`). The only
  post-freeze path under `docs/mathematics/` is `scoring.md` — a **new** "implementation notes"
  doc added at `724843c` that explicitly changes no formula; the frozen contract docs themselves
  are untouched. **Frozen surface byte-identical since freeze. VERIFIED.**
- Task 3A contract tests: `grep -c "def test_" tests/test_measurement_contracts.py` = **23** —
  matches the "23 contract tests" claim.
- Token-budget contract: `MINIMUM_TOKEN_BUDGET = 128` unchanged (`contracts.py:84`);
  `ACCESS_ONLY_TOKEN_CAP = 160`; estimator `ceil(utf8/4)` over the canonical payload matches
  `token-budget-contract.md` verbatim; `ACCESS_POLICY_SHA256` in `contracts.py` equals the live
  `sha256sum src/soul_knowledge/access_policy.json` (`300e094d…`). Frozen baselines 52,604
  bytes / 13,151 tokens match `bench/corpus/manifest.json` (28 files) exactly.
- `e140d0a` (gate 2.1.0 commit) touched **only** `bench/run.py`, `bench/README.md`,
  `docs/audit-release.md`, `docs/verification.md`, and its recovery doc — no `src/`,
  `bench/corpus/`, or `bench/cases.json` content, as its recovery doc claims. VERIFIED via
  `git show --stat`.
- Live budget probes (fresh bench service): budget 127 → `BudgetTooSmall` ✓; budget 1024 →
  success within budget ✓; budget 128 → **succeeded with a complete 120-token canonical
  response** — see finding F-1 (K1 floor documentation, not a contract violation).

## 3. Bench gate integrity (Opsi A / Opsi C / Ruling Q03 attacked)

Code read of `bench/run.py` (`compliant_ceiling`, `routing_feasible_ceiling`,
`_root_subtree_node_ids`, `run_benchmark`) plus independent ledger recomputation:

- **Ceiling cannot be gamed by the response.** The feasibility set is
  `{expected root subtree} ∪ {actually-routed root subtrees}`; routing metadata only, never
  quality, feeds the ceiling. Enlarging routing can only keep-or-raise the feasible ceiling
  (superset ⇒ max monotone), so a response cannot lower its own bar. The minimum bar
  (expected-root-only) is unreachable by any response action. Sound.
- **Anti-Goodhart byte-identity claim VERIFIED independently**: comparing committed ledgers
  `…200345Z` (gate 2.0.0, 23/24) vs `…202627Z` (gate 2.1.0, 24/24) over `quality_ceiling`,
  `ceiling_method`, `ceiling_node_ids`, `ceiling_estimated_tokens`, `quality_system`,
  `gap_vs_raw_read`, `quality_floor_applied`, `token_saving_ratio`, `verdict`: **23/23 non-q03
  cases identical in every field**; only q03 changed (0.3333→0.0, method `+single-root`,
  verdict rejected→accepted).
- **Vacuous q03 annotation is honest**: q03 ledger record carries `ceiling_routing_note:
  "vacuous: rubric unreachable under expected routing (case-design debt)"`,
  `ceiling_unrestricted_2.0.0: 0.333333` preserved, and `quality_system: 0.0` /
  `gap_vs_raw_read: 1.0` **not** inflated. q07 carries its own explicit note ("ceiling feasible
  only via the router's actual domain choice outside the expected primary domain") — the two
  structurally identical cases are discriminated only by the deterministic router's actual
  decision, which the recovery doc discloses. q07's acceptance is at a *real* measured quality
  (0.3333 = ceiling), not vacuous. Honest.
- **Legacy rules preserved verbatim**: `gate.legacy_rule_1.0.0` and
  `gate.ceiling_definition_2.0.0` present in the 2.1.0 ledger gate block. Reversible as claimed.
- Ceiling methods in the final ledger: only `exact-full` / `exact-full+single-root` — the
  documented greedy fallback is never hit, as claimed ("never hit at 24 cases").
- Residual gate-gaming surface (disclosed, accepted): q03 measures nothing (ceiling 0 ⇒ any
  response accepted). Documented as case-design debt in ledger + recovery + release record;
  cost-if-wrong analysis present in `progress.md` Ruling Q03. Acceptable.
- Opsi A (enriched summaries, `2cd51ea`): ceiling derives from the live projection artifact
  (`latest_graph_path` over `generations/*/graph.json`), no hardcoded numbers; enrichment
  raises ceilings automatically. The gate therefore still bites the enrichment line (18/24
  `ceiling_below_floor` flagged, not hidden).

## 4. Security sweep (fresh, worktree)

- Forbidden imports: `grep` over `src/` — `openai/anthropic/graphify.llm/transformers` appear
  **only** inside `runtime_guard.py` blocklists. No provider SDK usage anywhere.
- Secrets: no hardcoded credentials in `src/`, `tests/`, `bench/`, `deploy/` (only redaction
  regex patterns in `security.py`).
- Outbound network: the only `socket` usage in `src/` is the **unix** listener in
  `http_api.py:735-744`. No urllib/requests/httpx anywhere in `src/`.
- Live guard probes (fresh venv, worktree):
  - `assert_no_provider_credentials` with `ANTHROPIC_API_KEY` injected → **refused**
    (`ProviderCredentialError`).
  - `install_import_guard()` then `import graphify.llm` (graphifyy **is** installed) →
    **blocked** (`ForbiddenImportError`).
  - `install_socket_guard()` then `create_connection(("8.8.8.8", 53))` → **denied**
    (`OutboundSocketDenied`).
  - `blocking_forbidden_entry_points()` on the live env → `[]`.
- Sampling/elicitation: MCP handler registry and capability surface pinned by
  `test_no_sampling_prompts_logging_or_completion_handlers` et al. (passed fresh in suite).
- Deferred Task-1 minor sweep (deferred *to this review* per `progress.md:33`): no
  `os.system`/`popen`/`subprocess`/`exec(` in `src/`; `sendmsg` is wrapped by the socket guard
  (`runtime_guard.py:738-808`) but still has **no dedicated test** — stands as recorded;
  `repair_if_stale` retains two `assert generation is not None` internal invariants
  (`projection.py:919,924`, benign under normal interpreter, would degrade to `AttributeError`
  under `-O`) and a check-then-rebuild lock window that is idempotent-safe (rebuild re-locks).
  Disposition: remain minor/non-blocking as classified; none falsify a release claim.

## 5. Findings

### F-1 (MINOR — documentation precision) K1 "metadata floor 134 / always fail-closed" is a point measurement, not a floor
`docs/recovery`-era claim, repeated in `tests/test_service.py:340-343` comment and
`progress.md:50` (Ruling K1): "budget 128-133 diterima tapi fail-closed METADATA_EXCEEDS_BUDGET
(lantai metadata terukur 134)". Fresh probe (worktree, bench corpus):
`service.query(QueryRequest(purpose="zebra unicorn nonexistent topic xyz", token_budget=128))`
**succeeded** with a complete canonical payload of **120** est. tokens (`routing: "no_match"`,
`results: []`, all mandatory fields present). Behavior is **contract-legal**
(`token-budget-contract.md`: <128 rejected — verified 127→`BUDGET_TOO_SMALL`; success only when
the payload fits; error when metadata cannot fit). The pinned test
`test_complete_canonical_payload_satisfies_the_budget` passes because its seeded fixture
response measures 134. The ruling's operative decision (frozen minimum stays 128; no contract
change) is intact and honored — only the "selalu/always fail-closed below 134" phrasing is
falsified. Recommend one-line doc/comment correction post-release; not release-blocking.

### F-2 (MINOR — documentation drift) two stale numbers/comments
- `docs/verification.md:27` claims "`138 files already formatted`"; fresh run at clean HEAD
  reports "**139** files already formatted" (offender `docs/mathematics/scoring.md` confirmed
  identical). One-digit drift, gate outcome unchanged (exit 1, pre-existing).
- `deploy/Dockerfile` header claims deps resolve "from pyproject.toml/uv.lock" but runs
  `pip install .` (pip does not read `uv.lock`), and the footer comment says the `soul-knowledge`
  console script is pending ("until that lands") though Task 7 landed it. Deploy convenience
  file, outside every gate. Non-blocking.

### F-3 (MINOR — traceability) wave-2 TRACK findings F7/F8/F9 not propagated to the release record
`audit-wave2-adapters-security.md` classifies F7 (secret-shaped write ⇒ whole-read outage +
8-char secret prefix in validator message), F8 (HTTP pydantic errors echo input values; MCP
already strips them), F9 (401/403 boundary rejections invisible to audit; disconnect noise) as
**TRACK**. `docs/audit-release.md` §2/§5 track items list only T10-2, T10-3, the external
Hermes check, and q03/q07 case-design debt — F7/F8/F9 appear **nowhere** in the release record,
while its header claims to record "every finding". Verified still-open at HEAD and honestly
classified in the source audit (F9's disconnect half is structurally mitigated at HEAD by the
streaming middleware's explicit `http.disconnect` handling, `http_api.py:633-634`; F7/F8
unchanged). Release record should carry them as track items before or at the evidence commit.
Non-blocking: no claim is falsified; the omissions are findable in the audit doc.

## 6. Items verified honest (no finding)

- **Row 23 durability** (T10-2): matrix row 23 "Partial … residual open with Task 9", excluded
  from the count; coverage math 39/40 = 97.5% verified; gate ≥90% passes. Honest.
- **K1 ruling**: contract unchanged (min 128), fail-closed `METADATA_EXCEEDS_BUDGET` path exists
  and is tested; see F-1 for the floor-wording precision issue only.
- **Task 1/Task 3 deferred minors**: recorded in `progress.md:29,33,43` with correct dispositions;
  my sweep found no promotion-worthy issue (see §4).
- **q03/q07 case-design debt**: annotated in the ledger, both recovery docs, `audit-release.md` §5
  "Unmeasured claims (1)" explicitly states q03 is "vacuous-accepted as case-design debt, not
  delivered quality". Honest.
- **Relearn manifest staging** (wave-2 minor): staged-before-activation fix at `613a6b2`;
  harmonization note in `docs/recovery/wave2-relearn-manifest-staged-before-activation.md`
  matches code (`relearn.py` staged manifest flow); suite green.
- **F2–F6 wave closures**: recovery docs exist per finding; fix commits `87d6fdf`, `beca29c`,
  `5e8990c`, `4b4286c`, `c5792f9`, `613a6b2` match their claimed scopes via `git show --stat`.
- **Skip accounting**: the single skip is the external Hermes-install check, corpus-side pin runs
  for real (`TestFrozenCorpus` passed fresh).
- **Recovery-loop stop rule**: T10-1 closed in 4 iterations each with verified improvement
  (4/24 → 21/24 → 23/24 → 24/24) — ledger chain `190544Z/192059Z/200345Z/202627Z` exists and
  corroborates.
- **Unmeasured-claims section** (`audit-release.md` §5): all four disclosures match measured
  reality (gap mean 0.5549, 5-repeat latency caveat, corpus-side-only Hermes check, token
  savings ≠ raw-read parity).

## 7. Bottom line for the coordinator

All six release-gate checkboxes in `docs/audit-release.md` §4 are backed by fresh, independent
evidence reproduced in a clean worktree. Zero falsified claims; zero launch-blocking findings.
The `docs: publish verified release evidence` commit may proceed. Recommended (non-blocking)
follow-ups: F-3's three-line track-item addition can ride the same commit; F-1/F-2 wording
fixes are post-release hygiene.
