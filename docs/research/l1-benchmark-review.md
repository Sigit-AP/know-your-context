# L1 benchmark plan — independent review

**Status:** audit of `docs/research/next-benchmark-wave.md` (the plan) against the benchmark
rules, plus verification of the evidence it cites. No benchmark commands were timed or run for
measurement; all checks below are read-only or version probes. Reviewer did not author the plan.

**Verdict: NOT READY — do not start the timed window.** The plan is rule-compliant in design
for the measurement discipline (serial reps, contamination, ledgers, tie band, zero denominators,
BELUM TERUKUR, no combined figures), but six pre-conditions are still open by the plan's own
admission, and this review found five additional concrete defects/ambiguities the plan does not
record. Blockers are listed in §3.

## 1. Independently verified evidence

| Claim in plan | Verification performed | Result |
|---|---|---|
| Corpus tree digest `225a9f7a…19dc0` (`git-blob-path-sha256-v1`) | Recomputed from disk: sha256 over `path_bytes + NUL + sha256(content)` for byte-sorted paths, excluding root `manifest.json` | **MATCH** |
| 100 files / 16,860 loc / 1,307,413 bytes | Recounted on disk, same exclusion | **MATCH** (101 files / 1,349,191 B on disk including `manifest.json`; 100 / 1,307,413 / 16,860 excluding it — see blocker B5) |
| Selection manifest sha256 `82cb6d7e…01fc` | `sha256sum .superpowers/finish-loop/wave5/l1-selection.json` | **MATCH** |
| G9 version split 0.9.91 vs 0.9.95 | Ran `--version` on both binaries | **CONFIRMED**: `.venv/bin/graphify` = 0.9.95, `/usr/local/bin/graphify` = 0.9.91; `.venv/bin/know-your-context` = 0.3.0; codegraph = 1.6.2 |
| Planned CLI verbs exist | `--help` on all three products | `kyc ingest-directory`, `codeintel callers-of`; `graphify update/query/explain` (exit 0/3/4 semantics confirmed in help); `codegraph callers/query` all exist — but see B3/B4 |
| Fan-out verifier CLI shape | `verify_materialized.py --help` | Supports `--plan --inventory --level-dir --level --json` as the plan invokes it |
| `ingest_probe.py` evidence model | Read source | Explicit-only executable resolution, per-product corpus copies, scrubbed telemetry env — sound probe discipline; **but its defaults conflict with G9** (B2) |

## 2. Rule-by-rule assessment of the plan

| Rule | Plan section | Assessment |
|---|---|---|
| Identical corpus bytes | §2 fan-out: `cp -a` per product, independent rehash, 100 rows × 3 products, 0 mismatches | **Compliant in design.** Not yet executed (G6 open). |
| Frozen HEAD / content digest | §0.2: content digest over tracked+untracked gate-deciding source + coordinator ruling | **Non-compliant as ordered** — freeze is sequenced before the artifacts it must cover (B1). Also `run-freeze.json` and the A1 ruling do not exist yet. |
| Serial reps | §4: `for rep in 1 2 3: for product …`, concurrency 1, fresh stores | **Compliant.** |
| No contamination | §4: `ps aux` snapshot, daemon checks, discard-and-rerun (never average) | **Compliant in design.** Runtime enforcement is the runner's obligation. |
| Per-product separate ledgers | §4: three append-only ledgers, full join key, duplicate rejection, no `tail -1` | **Compliant.** Matches score schema §1. |
| Tie band | §5: `max(floor, 5%·max(|a|,|b|), observed_noise_half_band)`, floors match | **Compliant** — cross-checked verbatim against `final-score-schema.md` §3. |
| Zero-denominator handling | §5: zero/absent opponent → `null` + `unbounded: true`; both-zero → `SETARA`; denominator zero → metric unavailable | **Compliant** — matches execution gate §6 and score schema §2. |
| BELUM TERUKUR semantics | §1.1, §4.5, §5, §6, §7: never zero/pass/tie/loss; absent opponent → BELUM TERUKUR not SETARA; reconciliation `10 − scored == BELUM TERUKUR` | **Compliant** — matches score schema §1/§3/§4. |
| No combined opponent figures | §5 combined verdict per schema §3 with either-missing → BELUM TERUKUR; §6 forbids combined opponent number, keeps pairwise separate | **Compliant.** |
| Improvement-finding intake schema | §7: per-opponent ledgers, intake rule (KALAH / nominal-behind SETARA / gap classification) | **Partially non-compliant** — field set diverges from `competitor-improvement-finding.v1` (B6). Intake rule itself is sound. |

## 3. Blockers (must close before the timed window)

**B1 — G10 freeze ordering is wrong (plan-internal).** The §0 gate table sequences G10
(run freeze) before G7/G8/G12, but the content digest is supposed to cover "tracked+untracked
source that decides gates" — which includes `l1_harness.py`, `score.py`, and
`query-manifest-L1.json`, none of which exist yet. A digest taken now freezes a tree without the
measurement apparatus. Fix: build G6–G9/G12 artifacts first, take the digest last, immediately
before the window; record that ordering explicitly. Additionally, the digest command writes
`wave6/tree-content-manifest.txt` inside the measured tree: re-running the freeze later yields a
different digest (the manifest and all wave6 artifacts become untracked inputs). Acceptable for a
one-time freeze, but the plan should state the freeze is single-shot and name which paths are
excluded (e.g. `wave6/` output, `.superpowers/`, `downloads/`) so the digest measures apparatus,
not scratch state.

**B2 — `ingest_probe.py` defaults to the excluded Graphify binary.** `DEFAULT_SPECS` resolves
Graphify to `/usr/local/bin/graphify` (0.9.91) — the exact binary G9 excludes. The §1.1
resolvability probe and any reuse of this module must override `GRAPHIFY_BIN` (or the spec
default must be edited to the venv path) or the probe evidence proves the wrong product identity.
The probe also uses `ingest --apply` (KYC) and `extract --code-only --out` (Graphify), while the
plan benchmarks `ingest-directory` and `update --force` — so existing probe evidence does **not**
de-risk the planned benchmark verbs; the §1.1 probe must run the planned verbs, not the probe
module's.

**B3 — Graphify ingest artifact location is unresolved.** `graphify update <path> --force`
writes `graphify-out/graph.json` **inside the input tree** by default, which violates the plan's
own §2 rule ("outputs always outside the input tree") and would contaminate the staged input for
rep 2+ (rehashes would then include a generated artifact). The plan's inline workaround (cwd
redirect + `--graph`) is unverified: `--graph` is documented under `cluster-only`, not `update`.
The probe-proven verb with output redirection is `extract --out`, which has different ingest
semantics (`--code-only`). The harness builder must resolve this — with a recorded ruling on
which verb/flags constitute "ingest" — before G8 can close.

**B4 — W2 budget semantics diverge per product and are not declared.** The manifest freezes
`budget_tokens: 1024`. KYC honors it (`token_budget`); Graphify honors it (`--budget`, tokens);
CodeGraph has **no token-budget flag** — the plan substitutes `--limit 10` (result count). That
is a different contract for one third of the W2 rows. Either map it explicitly in the manifest
with a declared limitation, or mark the affected comparability claim. Currently undeclared.

**B5 — The staged input contains a 101st file nobody accounts for.** Corpus root contains
`manifest.json` (40.8 KB, excluded from the 100-file digest). §2's `cp -a` copies it into every
product input, where file-ingesting products will index it as corpus content; the fan-out report
contract specifies 100 rows × 3 products and is silent on it. Fairness is preserved (same bytes
for all), but the measured corpus is then 101 files while the identity claim says 100. Decide and
record: exclude `manifest.json` from staged copies, or declare it measured content.

**B6 — §7 intake ledgers do not match the canonical finding schema.** The plan's entry fields
(`ledger_id, competitor, level, metric, observed value + denominator, expected contract,
raw-artifact paths/digests, severity, reproducibility, KYC-or-competitor`) are a subset of, and
rename, `competitor-improvement-finding.v1`, which additionally requires `schema`, `finding_id`,
`status` lifecycle, the full `comparison` block (workload_id, corpus_sha256, harness_sha256,
scorer_version, host_window_id, product_identity, repetitions required/present),
`metric_registration` with pre-registered formula/guardrails, dual `raw_evidence` blocks
(competitor + kyc_baseline), and `evidence_status`. As written, §7 output could not pass Gate A
of the review protocol. Fix is cheap (emit the v1 schema) but must land before scoring, since
intake consumes scored cells.

**B0 — Plan-acknowledged open gates (restated for completeness):** G6 fan-out report, G7 query
manifest + resolvability, G8 harness, G9 product-identity.json, G10 run-freeze + A1 ruling, G12
scorer — **none of the closure artifacts exist** (`.superpowers/finish-loop/wave6/` does not
exist; `bench/competitive/score.py`, `l1_harness.py`, `query-manifest-L1.json` all absent).

## 4. Non-blocking observations

- **RSS sampling race.** §3 records `VmHWM` "of the child process tree at exit (plus poll)" —
  `/proc/<pid>/status` is gone once the child exits; the at-exit read is racy. `/usr/bin/time -v`
  (already planned for ingest) reports max RSS reliably; queries need the poll or a wrapper.
  Plan already requires recording the sampling method in the manifest — keep that obligation.
- **`storm_rss_mb` degenerate handling is correct** (labeled degenerate, 3-rep band mandatory,
  never a single-sample win) — matches ruling A4 and score schema §3.
- **Composition warning is honest.** 41 `.md` / 4 `.py` / 0 `.ts` with up to 4/20 cells possibly
  BELUM TERUKUR is recorded as a limitation, never repaired post-hoc — compliant with A3.
- **Publication rules (§6) are complete**: PARSIAL label, mandatory five-item limitations block,
  no L1 headline, no cross-level aggregate, no 500% claim except per-metric from raw values.

## 5. Readiness statement

The plan's *measurement discipline* satisfies every rule it was audited against; the corpus
identity is real and verified byte-for-byte. The wave is nevertheless **not ready to run**:
six gate artifacts are absent (B0), and six defects (B1–B6) must be fixed in the plan or its
referenced artifacts first. B1–B5 block the timed window; B6 blocks only the post-run intake
but should be fixed before scoring so intake is not redesigned against live results.
