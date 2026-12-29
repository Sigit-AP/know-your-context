# Finish #2 — Reference Coverage & Knowledge Ingestion Plan

> **Status:** planning only. No product source, test source, reference checkout, or commit is changed by this document.
>
> **Product boundary:** deterministic standalone; no AI, model, provider, vector, or embedding runtime.
>
> **Goal:** produce reproducible, per-reference evidence that the five requested repositories are acquired, counted, ingested, retrievable, deterministic on reingestion, and protected by negative controls—without converting study or installed-skill evidence into invented coverage.

## 1. Decision and current verdict

Finish #2 is **not accepted today**. The available evidence proves study of all five references, and local source checkouts for three, but does not prove five reference-specific `ingest → reconcile → retrieve → deterministic rerun → negative-control` acceptance records.

Current evidence distinguishes four claims:

1. **Studied:** patterns were read or inspected and cited in `docs/research/skill-repos-study.md`.
2. **Acquired:** an exact, locally reproducible snapshot exists.
3. **Ingested:** the product accepted a selected file set without silent truncation.
4. **Accepted:** required content checks, deterministic rerun, and negative controls passed.

A study score of 10/10 per repository is a score over ten selected questions, not full-repository ingestion or line-by-line coverage. An installed Hermes skill is a partial distribution, not proof of upstream repository coverage. A broad stress corpus is not five identified reference runs.

### Current five-reference status

| Reference | Exact local snapshot observed | Current evidence | Finish #2 status |
|---|---|---|---|
| TokenEconomizer (`microsoft/TokenEconomizer`) | `/root/.hermes/cache/scratch/learn-repos/TokenEconomizer` is absent | Historical study reports 17,777 LOC, 282 files, 48 test files | **BLOCKED / not proven** |
| superpowers (`obra`) | `/root/src/superpowers`, commit `bb92a77741419a4ab5f06e711a283343f1ada0c3`, clean at audit | 238 files; 120 Markdown / 33,884 lines; 2 TypeScript / 279 lines | **ACQUIRED; acceptance not run** |
| mattpocock/skills | `/root/src/skills`, commit `49dd158d1076134a641b33efb035946536778336`, clean at audit | 190 files; 132 Markdown / 7,795 lines; native TypeScript count 0 | **ACQUIRED; acceptance not run** |
| pm-skills (`phuryn/pm-skills`) | `/root/src/pm-skills`, commit `07b34f64ee828df08953f505b7f747aef85ae7c6`, clean at audit | 161 files; 128 Markdown / 12,417 lines; TypeScript count 0 | **ACQUIRED; acceptance not run** |
| karpathy-skills (`multica-ai/andrej-karpathy-skills`) | `/root/.hermes/cache/scratch/learn-repos/karpathy-skills` is absent | Historical study reports 36 files and one `SKILL.md` | **BLOCKED / not proven** |

The two missing snapshots must be reacquired from an operator-approved URL and pinned ref. Do not use a moving branch, an installed copy, the historical counts, or an unverified fork as a substitute.

## 2. Research rubric and evidence discipline

The research rubric is finite and must be reported separately from adoption and implementation. Score each area **full = 1**, **partial = 0.5**, **not deep = 0**; partial counts half. The rubric score is a depth measure, never a percentage of repository lines.

| Area | Evidence required | Existing state |
|---|---|---|
| Identity and snapshot | URL/ref, resolved commit or archive identity, clean tree | Three source checkouts identified; two missing |
| Structure and dominant formats | Source inspection plus generated file/type counts | Existing audit counts; regenerate in manifest |
| Core patterns | File:line citations in study | Present in `skill-repos-study.md` |
| Product adoption distinction | Explicit used / not used / candidate split | Present in study; preserve in this plan |
| Ingestion surface | Actual command, version, selected root and exclusions | CLI help inspected; per-reference run absent |
| Markdown preservation | Real heading and phrase retrieved or stored | Not proven per reference |
| TypeScript behavior | Native symbol check or explicit native absence | Not proven per reference |
| Reingestion determinism | Two isolated stores, canonical equal output | Not run per reference |
| Negative controls | Absent phrase/symbol and empty-store checks | Not run per reference |
| Acceptance artifact | Commands, output, exit codes, hashes, timestamps | Missing for all five |

Publish the score with denominator and exclusions. Report three separate numbers:

- **Research depth:** rubric points / rubric points available.
- **Capabilities adopted into this plan:** named capability rows assigned to tasks/tests.
- **Capabilities implemented and tested:** zero until fresh implementation evidence exists.

No score in the earlier study should be relabeled as ingestion coverage.

## 3. Learned patterns versus product adoption

### 3.1 Learned patterns (reference knowledge)

These are observations from the study, with source citations. They are inputs to planning, not claims that the product already implements them.

| Reference | Learned pattern | Evidence | Product adoption decision for Finish #2 |
|---|---|---|---|
| TokenEconomizer | Evidence-driven lifecycle `CANDIDATE → ACTIVE → RETIRED`, replay confirmation, recency decay, hard backstop, fail-open hook behavior, amortized mechanism cost, leakage-safe judge input, reversible actions | `docs/research/skill-repos-study.md:64-97`, `:99-116` | **Study only for this coverage task.** Do not add model/provider/plugin behavior; product remains deterministic standalone. |
| superpowers | Skill-before-action discipline, RED/GREEN/REFACTOR, fresh verification before claims, root-cause-first debugging, isolated subagents, review gates | `docs/research/skill-repos-study.md:142-177`, `:179-196` | **Process adoption only.** Use evidence gates and independent review style in the plan; do not claim every superpower skill is product functionality. |
| mattpocock/skills | Router from idea to ship, seam-first tests, tracer-bullet tickets, feedback-loop-first debugging, two-axis review, retro → deterministic check | `docs/research/skill-repos-study.md:223-263`, `:265-281` | **Planning/process adoption only.** No tracker, router, or workflow runtime is added by this plan. |
| pm-skills | Lean decision documents, `Don't invent`, explicit assumptions, risk classification, intended-vs-implemented, “say what you left out” | `docs/research/skill-repos-study.md:308-343`, `:345-362` | **Documentation adoption.** This plan uses explicit assumptions, omissions, and acceptance contracts; no PM skill library is added to the product. |
| karpathy-skills | Think before coding, simplicity first, surgical changes, goal-driven `step → verify`, observable signals | `docs/research/skill-repos-study.md:381-410`, `:412-429` | **Review heuristic only.** Apply “no invented coverage” and surgical scope; do not add a guideline runtime. |

### 3.2 Product facts already observed

The product has deterministic ingestion contracts and language tables:

- `docs/contracts/ingestion-contract-v3.md:19-52` requires deterministic, model-free extraction, typed failures, path discipline, and no silent unsupported-file skipping.
- `docs/contracts/ingestion-contract-v3.md:77-95` defines sorted traversal, bounded `max_files`, per-file failures, and explicit `guards_hit`.
- `docs/contracts/ingestion-contract-v3.md:73-75` requires atomic, non-truncated single-file proposals; directory responses disclose truncation under budget pressure.
- `docs/contracts/retrieval-verbs-v2.md:19-39` requires deterministic read behavior and typed missing-node results.
- `src/know_your_context/ingest/languages.py:8-13, 182-186, 863-868` identifies TypeScript as a supported language and maps `.ts`, `.mts`, and `.cts` to it.
- CLI inspection confirms both legacy/product path `ingest` and contract-v3 `ingest-file` / `ingest-directory` commands exist. Their semantics must not be conflated: the acceptance path must state which surface is being tested.

The earlier stress evidence found that ordinary `ingest` populates the code index but does not by itself establish knowledge-node semantic query coverage (`reference-repo-coverage-audit.md:87-95`). Therefore a code-symbol count is insufficient for Markdown acceptance.

## 4. Scope and non-goals

### In scope

- Five individually named, hash-pinned reference snapshots.
- A common selection policy and reproducible manifest.
- Markdown document retention/retrieval.
- Python or dominant-language symbol retention/retrieval.
- Native TypeScript symbol retention/retrieval where present; explicit absence where not present.
- Cross-file relation evidence only when native source evidence and product support exist.
- Two isolated deterministic ingests from identical bytes.
- Positive and negative controls.
- Fresh evidence artifacts with command, stdout, stderr, exit code, product version, timestamp, manifest hash, and outcome.

### Out of scope

- Modifying product source or tests during this planning task.
- Installing reference repositories as Hermes skills.
- Claiming full semantic understanding of any upstream repository.
- Adding AI/model/provider/vector/embedding dependencies or behavior.
- Treating LOC, installed-file counts, broad stress corpora, or study notes as acceptance.
- Inventing a TypeScript fixture inside a reference and labeling it native coverage.
- Claiming cross-file resolution where the source lacks a real relation or the product does not advertise it.

## 5. Snapshot acquisition and manifest contract

### 5.1 Acquisition gate

For each existing checkout:

1. Verify repository root with `git rev-parse --show-toplevel`.
2. Record `git rev-parse HEAD`.
3. Require clean status; if dirty, make a frozen clean copy or mark blocked.
4. Do not silently pull, update, or resolve a moving branch.

For TokenEconomizer and karpathy-skills:

1. Operator supplies the approved upstream URL and commit/ref.
2. Acquire outside `/root/know-your-context`.
3. Record the exact resolved commit (or archive identity).
4. Re-run the same manifest procedure.
5. If acquisition fails, retain status **BLOCKED** and stop that row; do not create a zero or synthetic manifest.

### 5.2 Manifest fields

Every row gets a machine-generated `manifest.json` with:

- schema version and reference id;
- upstream URL, requested ref, resolved commit/archive identity;
- absolute snapshot root and UTC capture time;
- credential-free acquisition command description;
- clean-tree result;
- recursive selection policy and excluded directory names;
- total files, selected files, bytes, and deterministic newline counts;
- per-extension file/byte/line counts;
- sorted file records: POSIX relative path, extension, bytes, newline count, SHA-256;
- manifest SHA-256, calculated over canonical JSON with the hash field set to `null` before writing it back.

Use the manifest algorithm already specified in `docs/research/reference-repo-closure-plan.md:47-108`: standard-library Python, no symlink following, sorted POSIX paths, raw-byte SHA-256, and `bytes.count(b"\\n")`. Regenerate counts; do not transcribe the historical study counts.

The selection policy must exclude `.git`, `node_modules`, `dist`, `build`, `.venv`, `venv`, `__pycache__`, `.next`, and `target`, unless a reference-specific reason is recorded and reviewed. Report excluded files separately from selected files.

## 6. File-type coverage and blind spots

### Markdown

Markdown is the dominant material in the three available skill repositories. A code LOC tool may classify Markdown as comments or omit its semantic structure. Therefore acceptance must verify a real Markdown path, a real heading, and a distinctive phrase in stored document data or documented retrieval output. “The parser ran” or a code-symbol count is not a Markdown pass.

For each reference, select stable values from the snapshot itself:

- relative `.md` path;
- exact heading text;
- distinctive phrase that is not invented by the test;
- observed canonical retrieval/document payload.

### TypeScript

TypeScript is an explicit blind spot because the product’s supported language table does not imply that every reference contains native TypeScript. The available source observations show:

- superpowers: 2 `.ts` files / 279 lines;
- mattpocock/skills: 0 native `.ts` files;
- pm-skills: 0 native `.ts` files;
- TokenEconomizer and karpathy-skills: unknown until their exact snapshots are reacquired and manifested.

For a reference with native `.ts`/`.tsx`, select an exported function/class and assert symbol + exact relative path. For a reference with no native TypeScript, record `native_typescript: false`; an optional separate sidecar may test the parser but cannot upgrade native reference coverage.

### Other formats and generated files

Record all extensions, not just Markdown/Python/TypeScript. Do not treat generated/vendor/build artifacts as source coverage. Do not infer source completeness from the product repository’s own mixed assets or extensionless files. Every count is conditional on the named root and selection policy.

## 7. Per-reference acceptance procedure

Run each reference in a fresh run directory and fresh SQLite store. The acceptance record must be independently readable without relying on terminal history.

### Step A — manifest

- Generate the manifest from a frozen snapshot.
- Select real fixtures from the manifest.
- Save the selection file containing path, heading/symbol/phrase, native TypeScript status, and whether cross-file evidence is applicable.
- Fail if `file_count_selected == 0`, a path escapes the root, or the snapshot identity is missing.

### Step B — ingest

Use the documented product command selected for the contract under test. For legacy full indexing, the baseline form is:

```bash
.venv/bin/know-your-context --store "$STORE" ingest "$ROOT" \
  --recursive --no-incremental --max-files "$((SELECTED+1))" \
  --json --apply > "$RUN/ingest.json"
```

The exact command, version, environment, timestamp, stdout, stderr, and exit code must be saved. `max_files` must exceed selected manifest count. `guards_hit` must not include `max_files`. No skipped, failed, or truncated input may remain unexplained.

If testing contract-v3 `ingest-directory`, use its explicit `--max-files` and `--token-budget`, record the selected command surface, and inspect `stats`, `files`, `guards_hit`, and any typed per-file failures. Do not use a proposal-only success as proof that an applied graph/query is populated; if semantic retrieval is claimed, execute the documented apply/rebuild path too.

### Step C — count reconciliation

Capture product status/health/database counts and compare them with the manifest:

- selected file count equals the product’s accepted file set;
- every selected Markdown fixture is present;
- every selected native TypeScript fixture is present when applicable;
- dominant-language fixture is present;
- skipped/failed/deleted/guard counts are explained;
- no default cap or silent truncation occurred.

Counts must state whether they are files, document nodes, symbols, edges, or proposals. Do not compare unlike denominators.

### Step D — positive retrieval

For every reference:

1. **Markdown:** retrieve or directly assert the selected heading and distinctive phrase, plus source path.
2. **Dominant language:** retrieve a unique function/class/symbol and exact relative path.
3. **TypeScript:** retrieve the native exported symbol/path, or record the explicit `native_typescript: false` outcome.
4. **Cross-file relation:** only assert a relation when a real import/call exists and the product advertises resolution; otherwise record `not_present` or `not_supported`.

Each assertion stores expected value, observed canonical JSON, command, exit code, and pass/fail. “Ingest exited 0” is not a retrieval pass.

### Step E — deterministic reingestion

Delete both stores and run two isolated ingests from identical bytes. Prefer two frozen copies or verify every input hash against the first manifest. Use non-incremental mode so mtime cannot affect the result.

Canonicalize only explicitly documented volatile fields (for example timestamps or temporary paths); do not delete arbitrary fields to make outputs equal. Compare:

- manifest hash and selected file list;
- file, document, symbol, and applicable edge counts;
- Markdown, dominant-language, and TypeScript observations;
- retrieval payloads;
- canonical ingest reports.

A single-store incremental rerun is supplementary, not proof of deterministic reingestion. Any difference is a failure requiring a recorded root cause, not a refreshed golden.

### Step F — negative controls

After positive checks, run all of these:

1. Search a phrase absent from every selected file; require typed empty/no-match.
2. Search a symbol absent from the manifest; require no symbol and no source path.
3. Query the positive Markdown phrase against a fresh empty store; require no match.
4. If a relation is claimed, query a deliberately nonexistent target; require no relationship.

False positives, silent truncation, nonzero commands, unexplained skips, or nondeterministic output are failures. `not_present` and `not_supported` are honest outcomes but do not satisfy a capability claim.

## 8. Reference-specific fixture and acceptance matrix

| Reference | Native fixture requirements | Additional acceptance condition | Current blocker |
|---|---|---|---|
| TokenEconomizer | Real Markdown heading/phrase, Python lifecycle symbol, tests/package file; native TypeScript status discovered from manifest | Retrieve lifecycle symbol + Markdown; deterministic rerun; do not use historical 17,777 LOC as current count | Snapshot absent; acquire exact approved snapshot |
| superpowers | Real skill heading/phrase, source-language symbol if available, native TypeScript symbol from one of the two `.ts` files | Use source checkout, not `/root/.hermes/skills/superpowers`; test one real cross-reference only if supported | Acceptance run absent |
| mattpocock/skills | Real `ask-matt` heading/phrase, source/config symbol; explicitly native TypeScript false | Use `/root/src/skills`; installed Hermes copies are insufficient | Acceptance run absent |
| pm-skills | Real `create-prd` heading/phrase and a second category document; Python/other native source if present; native TypeScript false if manifest confirms | Reconcile Markdown counts; optional TS sidecar must be labeled parser-only | Acceptance run absent |
| karpathy-skills | Real `karpathy-guidelines` heading and example phrase; native TypeScript status discovered from exact snapshot | Deterministic rerun; do not substitute installed skill or study note | Snapshot absent; acquire exact approved snapshot |

Overall closure is **ACCEPTED only when all five rows pass** every required check. Until then publish per-row `BLOCKED`, `ACQUIRED—NOT ACCEPTED`, or `FAILED`.

## 9. Evidence layout and acceptance record

Use a run directory outside source, for example:

```text
/root/know-your-context/scratch/reference-closure/<reference-id>/
  manifest.json
  fixture-selection.json
  run-1/
    command.txt
    version.txt
    ingest.stdout
    ingest.stderr
    ingest.exit
    health.json
    retrieval-markdown.json
    retrieval-language.json
    retrieval-typescript.json
    retrieval-cross-file.json
    negatives.json
  run-2/...
  determinism.json
  acceptance.json
```

The final `acceptance.json` should carry:

- reference identity and manifest hash;
- product version and command surface;
- selected/excluded file policy and counts;
- native TypeScript boolean and rationale;
- positive assertion outcomes;
- deterministic comparison hashes and equality result;
- negative-control outcomes;
- all command exit codes and artifact paths;
- final row status and explicit failure/blocker reason.

A human-readable summary may link to these records, but must not replace them.

## 10. Execution order and gates

### Wave 0 — freeze evidence rules

- [ ] Confirm this plan and the existing ingestion/retrieval contracts are the authority.
- [ ] Confirm no source, product tests, or contracts are changed.
- [ ] Confirm approved upstream URLs/refs for the two missing snapshots.
- [ ] Confirm run-artifact location and retention policy.

**Gate:** no acceptance run starts with an unpinned or missing reference.

### Wave 1 — acquire and manifest

- [ ] Verify the three available clean commits.
- [ ] Acquire and pin TokenEconomizer and karpathy-skills, or record BLOCKED.
- [ ] Generate all five manifests using the standard-library algorithm.
- [ ] Review file-type counts, excluded directories, and fixture selections.

**Gate:** each row has a manifest or remains explicitly BLOCKED; no historical count is silently reused.

### Wave 2 — execute one reference at a time

- [ ] Run ingest on a pristine store.
- [ ] Reconcile selected files and guards.
- [ ] Run Markdown, dominant-language, TypeScript/native-absence, and applicable relation checks.
- [ ] Run negative controls.
- [ ] Run the isolated deterministic second ingest.
- [ ] Write the row’s `acceptance.json`.

**Gate:** a row passes only if every mandatory assertion and artifact exists with fresh output.

### Wave 3 — independent review

- [ ] Review each row from artifacts, not from a summary.
- [ ] Check that installed skill counts were not used as upstream counts.
- [ ] Check that “studied,” “acquired,” “ingested,” and “accepted” labels remain distinct.
- [ ] Check all TypeScript claims against native manifest files.
- [ ] Check canonical equality did not remove undocumented fields.
- [ ] Re-run any failed row after root-cause correction; preserve the failed record.

**Gate:** publish overall ACCEPTED only with five PASS records; otherwise publish the exact blocker matrix.

## 11. Acceptance criteria

Finish #2 is complete only if:

- [ ] Five snapshots are pinned, or missing rows are explicitly BLOCKED and Finish #2 remains unaccepted.
- [ ] Every selected file has a raw-byte hash and every exclusion is explicit.
- [ ] Ingest reports no silent truncation and reconciles to the manifest.
- [ ] Markdown heading + distinctive phrase are retained/retrievable for every acquired reference.
- [ ] Native TypeScript is retrieved where present; native absence is stated where absent.
- [ ] Dominant-language symbol/path evidence exists for every acquired reference.
- [ ] Cross-file behavior is marked pass only with real source evidence and supported product behavior.
- [ ] Two clean ingests produce equal canonical evidence.
- [ ] All negative controls return typed empty/no-match results.
- [ ] Every claim has command, output, exit code, version, timestamp, and artifact path.
- [ ] No AI/model/provider/vector/embedding dependency or behavior is introduced.

## 12. Known gaps and no-invention rules

- The two missing snapshots are real blockers, not low scores.
- No current five-reference ingestion run has been observed in the supplied evidence.
- The available source counts are audit observations and must be regenerated into manifests.
- The earlier stress corpus proves product/corpus behavior only; it does not identify any of the five references.
- Markdown and TypeScript acceptance are not implied by Python parsing or symbol totals.
- Installed Hermes skill trees are partial distributions and cannot stand in for upstream repos.
- If a product command cannot preserve Markdown nodes or cannot provide a documented retrieval surface, record the capability as failed or not supported; do not infer it from code-index success.
- If a reference contains no native TypeScript, state that fact and test parser behavior only with a labeled sidecar if needed; never call sidecar evidence native coverage.
- If acquisition, ingestion, retrieval, or determinism fails, preserve the failure artifact and report it. Do not fabricate counts, hashes, phrases, symbols, or pass results.

## 13. Source register

- `docs/research/reference-repo-coverage-audit.md` — current audit, source/installed counts, blind spots, and per-reference acceptance contract.
- `docs/research/reference-repo-closure-plan.md` — manifest schema, acquisition rules, commands, deterministic rerun, negative controls, and closure gate.
- `docs/research/skill-repos-study.md` — learned patterns, file:line citations, and explicit study boundaries.
- `docs/contracts/ingestion-contract-v3.md` — deterministic model-free ingestion, typed failures, path/size/budget/traversal contracts.
- `docs/contracts/retrieval-verbs-v2.md` — deterministic retrieval and typed missing-node behavior.
- `docs/research/finish-acceptance-checklist.md` — evidence discipline and no-invention acceptance rules.
- `src/know_your_context/ingest/languages.py` — supported language table and TypeScript mapping; source inspection only for this plan.
- `/root/src/pm-skills`, `/root/src/superpowers`, `/root/src/skills` — observed frozen source checkouts listed in the status table.
- `/root/know-your-context/.superpowers/collab/TELEGRAM-HANDOFF.md` — boundary reminder: no AI/model/provider/vector/embedding in the system and no unsupported completion claims.
