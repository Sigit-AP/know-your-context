# Adversarial Review — Wave 5 Artifacts

Reviewer hit its tool-call budget before writing files; findings persisted verbatim by the coordinator.
Line numbers refer to the latest artifact versions (both report files grew +194 chars during review).

## Findings

### BLOCKER
None. The central conclusions (BSL excluded from eligible sets; L4 infeasible on loc; L3 feasible) hold under every universe reconstructed.

### MAJOR

**M1 — `capacity-audit` headline ceiling number is unreproducible.**
`capacity-audit.md:222` / `capacity-audit.json:373`: "the 5,137 loc-richest eligible files total **1,777,697** loc — still **339,901 short**". On the audit's own stated universe (5,826 text-only files) the top-5,137-by-loc sum is **1,777,218** (short 340,380); on the plan's L4 pool (5,857 unique) it is **1,779,050** (short 338,548); on all-types (5,832) 1,777,833; on un-deduped records (5,863) 1,779,050. `1,777,697` is not a prefix sum at any k in any of these universes (nearest: k=5085 → 1,777,687, k=5086 → 1,777,713 on the plan pool). The L4-infeasible verdict survives, but the quoted ceiling matches no reproducible computation. *Fix: recompute from the artifact's declared universe and republish; note the tie window (cut at loc=25 with 27 ties on the plan pool) so the result is ordering-independent.*

**M2 — `four-source-report.md` "What this buys" routes to L4 are arithmetically insufficient.**
Headroom widening (265 files / +1,522,050 B) **or** carrying BSL engine (+119 files / +1,347,530 B / +38,261 loc), **or** a contract revision are framed as three viable routes. Plan L4 deficits are **329,309 loc / 1,972,103 B**. Headroom widening alone leaves −450,053 B; BSL alone leaves −624,573 B and −291,048 loc; **both combined** still leave ≈ −290k loc (BSL's entire loc contribution is 38,261; the 265 headroom files are docs/config-class). Only a contract revision or new sources closes L4. *Fix: state the first two routes are byte-partial and loc-insufficient even combined.*

**M3 — The coordinator's 7-source plan lets L1's byte floor be met by a single release-notes file from a legacy pool.**
`level-plan-seven-source.json` L1: 100 files, 1,307,413 B. `codegraph/CHANGELOG.md` alone is **642,093 B = 49.1% of L1 bytes**; codegraph is 62.8% of L1 bytes. Wave-5 rules exclude exactly this class (`X_CHANGELOG_GENERATED` for rtk/skills; headroom's `X3_GENERATED` excludes its 599,648 B CHANGELOG), and wave-5 excluded superpowers' `assets/*` artwork while wave-2 headroom admits `alpine.min.js`+`tailwind.min.js` (450,720 B minified vendor code, both in L3). The plan inherits wave-1/2 pools un-re-audited. *Fix: re-audit wave-1/2 eligibility under wave-5 rules, or disclose ~1.62 MB of the pool is changelog/minified-vendor content grandfathered under older rules.*

### MINOR

**m1 — "No BSL content eligible" is path-scoped, not content-scoped.** 15 `engine/tests/fixtures/posthook/*` blobs are byte-identical to eligible `tests/fixtures/posthook/*` files (incl. `readme_serde_raw.md` with its own Apache/MIT paragraph). 0/672 BSL *paths* eligible, but BSL-subtree bytes are in the pool via tests/ copies. Content is MIT/Apache-compatible; wording should say "path-scoped".

**m2 — `hardware-admission.md` prose diverges from `host-admission.json`.**
- md:117 "4,497,818,930 B" vs JSON `installed_bytes_needed_to_pass_l2_at_this_reserve_rate` = **4,497,766,025** (Δ 52,905; JSON computed at exact reserve rate, verified correct).
- md:30–31 disk numbers Δ 20,480 from JSON — different probe runs.

**m3 — Vacuous/overclaiming tests** (mutation-verified; with `_classify` stubbed, 57/74 fail but these pass):
- `test_every_rule_id_used_is_declared_with_a_decision` (test_four_source_eligibility.py:432–439): asserts `rules.rule_ids == tuple(rule.id for rule in rules.rules)` — tautology.
- `test_bsl_decision_is_quoted_and_never_presented_as_apache` (452–459): asserts on a static dict; cannot detect a classifier regression.
- `test_rtk_layering_never_attributes_bsl_bytes_to_the_apache_class`: passes under full classifier stub — structural, not behavioural.
- `test_license_evidence_lists_paths_that_exist_in_the_source` (442–449): never touches git; checks truthy strings + 3 hardcoded paths.
Context: suite NOT vacuous overall (all-rules-False → 52/74 fail; real-pin reproduction catches all stubs).

**m4 — Cross-artifact universe mismatch, unreconciled.** capacity-audit 5,826 / 1,785,658 loc vs plan 5,857 / 1,788,289. L5 shortfall 4,448 vs 4,417; L6 14,722 vs 14,691; L4 loc deficit 331,940 vs 329,309. Conclusions agree; numbersets unreconciled in the same wave.

**m5 — Provenance gap:** `bench/competitive/` untracked in git; no commit pins the code that produced these artifacts; `rule_source` recorded as path with no content hash.

**m6 — Latent crash on non-UTF-8 paths:** `records()` sorts by `record["path"].encode("utf-8")` (four_source_eligibility.py:1024) while `tree_sha256` uses surrogateescape — a repo with a non-UTF-8 filename crashes `evaluate()` (verified with scratch fixture). Zero impact at current pins (0 such paths across all 7).

### NIT
- **n1:** L1 remainder (100 = 15+15+14×5) puts both +1s on the two alphabetically-first sources; with the CHANGELOG, codegraph holds 62.8% of L1 bytes. Count-fair, not byte-fair — disclose.
- **n2:** Plan `pool` block mixes pre-dedupe (5,863 / 1,788,325 / 74,829,659) with L4 post-dedupe actuals (5,857 / 1,788,289 / 74,827,897); report quotes post-dedupe without noting both.
- **n3:** `four-source-report.md` claims "pytest tests/competitive -q → 495 passed" while its own hardware md says "95 passed, 326 deselected" (total 421) — mutually inconsistent collection counts; consistent with docs written before final tests landed.

## Checks that found nothing wrong
- **BSL eligibility: 0** of 672 rtk eligible paths under `engine/|proxy/|plugin/`; all 119 BSL rows excluded (artifact + fresh engine re-run).
- **Rule attribution:** re-ran `_classify` on every tracked row of all four sources — 0 rule_id/status mismatches; 0 eligible rows match any non-safety exclude rule.
- **Licence evidence** sha256 prefixes and `tracked_path_listing_sha256` for all four sources — all match JSON and git trees.
- **Foreign copyright holders** in eligible blobs: 0.
- **Plan mechanics:** L1⊂L2⊂L3⊂L4 as literal stream prefixes (nesting verified mechanically); no duplicate (source,path) keys; `degenerate_single_source` False at all six levels; L3's 5,000 = first 5,000 of the interleaved stream; L1 15/15/14×5 and L2 143×6+142 distributions count-fair; all plan deficits = min−actual exactly.
- **Host arithmetic:** reserve 193,654,784 B (= 2³² − MemTotal), 4.51%, 184.7 MiB, e820 high address 5,368,709,120, JSON's installed-needed 4,497,766,025 — all verified correct; only the md's rounded table value (m2) is wrong.
- **Safety rules:** no eligible row carries X_TEXT/X_EMPTY/X_NONREGULAR; the three rtk binaries, skills `AGENTS.md` symlink, and zero-byte `__init__.py` files correctly excluded.
- **pm-skills "adapted from" anchors** trace to the repo author's own other repo (phuryn = Paweł Huryn) — not undisclosed third-party derivation.
- **False alarm retired:** the `****` masks previously seen in `capacity-audit.json` tool output are a harness output-redaction artifact; on-disk bytes are `(+1****76)` (hex-verified). Not a file defect.
