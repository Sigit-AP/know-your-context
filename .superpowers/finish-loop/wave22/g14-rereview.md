# G14 RE-REVIEW — Wave 22 L1 Refresh (g22w22), Independent Audit

**Verdict: PASS**

**Audit date:** 2026-11-25
**Auditor:** G14 Independent Re-Reviewer (subagent; did not produce the work under review)
**Scope:** wave22 freeze integrity, g11 cell validity (6 cells), g12 scorer arithmetic, report claim consistency, separation rules
**Format precedent:** wave14/g14-review.md

---

## Findings Summary

| Severity | Count | Description |
|----------|-------|-------------|
| BLOCKER | 0 | — |
| MAJOR | 0 | — |
| MINOR | 0 | — |
| INFO | 2 | drift-file mtime differs from disclosed time (conclusion unaffected); freeze_utc is a placeholder-looking value |

**Total findings:** 2 (both INFO, neither affects any number or verdict)

---

## A. FREEZE INTEGRITY

| Check | freeze.json claim | Independently recomputed | Match |
|-------|-------------------|--------------------------|-------|
| harness_sha256 | `c890c361…9371` | `sha256sum harness_final.py` = `c890c3610911fe92491ae99157b8a246526575028f6ef87949af234e787f9371` | ✓ |
| harness pin vs expected | pin_ok true | expected == actual | ✓ |
| head_sha | `4064f32e9e79abe3ca0e9195f4373511894faf60` | `git rev-parse HEAD` = identical (still tip, `git log` top = 4064f32) | ✓ |
| dirty_tracked_files | 20 | `git status --porcelain` (tracked only) = 20 | ✓ |
| dirty digest | `c5be35c2…fc99d5` | recompute now = `a60e96ba…f978ec9d` | mismatch EXPECTED ✓ |

Digest mismatch is the disclosed post-window drift, not a freeze defect: the same 20 paths are dirty, but `tests/test_schema_migrations.py` (already dirty at freeze) was re-written after the measurement window. Freeze digest pins the measured state; current digest differing is exactly what the disclosure predicts.

**Contamination analysis — sound:**
- Measurement window from .meta: first cell start `20:00:09.358Z` (kyc-r1) → last cell end `20:02:34.735Z` (graphify-r3). Ledger `ended_utc` values agree per cell.
- All 6 cells completed before the disclosed drift time 20:06:37 AND before the observed mtime of `tests/test_schema_migrations.py` (`stat` = **20:08:07.572Z**).
- `[INFO-1]` Disclosed drift time was 20:06:37; the file's actual mtime is 20:08:07. Both are ~4–6 min after the last cell end, so the no-contamination conclusion is unaffected; the disclosure's timestamp is imprecise.
- Preflight re-run before each cell cannot be retro-verified, but no ledger row or .meta carries any contamination flag, and serial gaps (below) leave room for the claimed preflight.

**Result:** Freeze intact; contamination analysis sound.

---

## B. CELL VALIDITY

| Cell | exit (.meta) | sigkill | timed_out | stderr sha256 | Contaminated flag |
|------|--------------|---------|-----------|---------------|-------------------|
| kyc-rep1 | 0 | false | false | `e3b0c442…` (empty) | none |
| graphify-rep1 | 0 | false | false | `e3b0c442…` | none |
| kyc-rep2 | 0 | false | false | `e3b0c442…` | none |
| graphify-rep2 | 0 | false | false | `e3b0c442…` | none |
| kyc-rep3 | 0 | false | false | `e3b0c442…` | none |
| graphify-rep3 | 0 | false | false | `e3b0c442…` | none |

(sigkill/timed_out per ledger `ingest.*`; query-level sigkill = 0 in all 6 rows; all 6 stderr files are 0 bytes = sha256 `e3b0c44298fc…b855`.)

**Serial order (.meta start/end, UTC):**
kyc1 `20:00:09.36–20:00:21.02` → gap 8.5s → graphify1 `20:00:29.51–20:00:47.22` → gap 4.6s → kyc2 `20:00:51.86–20:01:03.91` → gap 11.0s → graphify2 `20:01:14.92–20:01:37.56` → gap 9.0s → kyc3 `20:01:46.53–20:01:59.03` → gap 15.2s → graphify3 `20:02:14.21–20:02:34.73`.
Predeclared order honored exactly; **zero overlap**; positive gaps between every pair.

**Raw↔ledger consistency:** each `g11/*.stdout.jsonl` row is byte-content identical (canonical-JSON comparison) to its `g12/ledger-g22w22.jsonl` row, and the 6 filtered rows are identical to the `g22w22` rows in the global ledger `/root/.hermes/cache/scratch/stress3/ledger.jsonl` (6 rows, exact set). 0 mismatches.

**Result:** All 6 cells valid.

---

## C. SCORER ARITHMETIC (independent recomputation, `statistics.median` over the 6 raw ledger rows)

| Metric | Product | My median | scored-g22w22.json | wave22-report.md | Match |
|--------|---------|-----------|--------------------|------------------|-------|
| ingest_wall_s | kyc | 2.8197853379824664 | 2.8197853379824664 | 2.819785 (band 2.795886–2.821845) | ✓ |
| ingest_wall_s | graphify | 7.142645074985921 | 7.142645074985921 | 7.142645 (6.332252–8.280394) | ✓ |
| ingest_peak_rss_mb | kyc | 64.95703125 | 64.95703125 | 64.957 (64.406–65.453) | ✓ |
| ingest_peak_rss_mb | graphify | 69.80859375 | 69.80859375 | 69.809 (69.777–69.855) | ✓ |
| artifact bytes (×2²⁰) | kyc | 757,760 | 0.72265625 MiB | 757,760 (757,760–765,952) | ✓ |
| artifact bytes (×2²⁰) | graphify | 718,185 | 0.6849145889282227 MiB | 718,185 | ✓ |
| w1_hit_rate | kyc | 5/6 = 0.8333 (all 3 cells) | 0.8333333333333334 | 0.833 | ✓ |
| w1_hit_rate | graphify | 4/6 = 0.6667 (all 3 cells) | 0.6666666666666666 | lower than kyc | ✓ |
| query_error_rate | kyc / graphify | 0.1 / 0.2 (all cells) | 0.1 / 0.2 | 1/10, 2/10 | ✓ |
| query_all_p50 / solo_w1_p50 | both | inadmissible (error_count>0 every cell) | null, n=0, n_reps=3 | BELUM TERUKUR | ✓ |

Report's "mechanical median verification" block (report lines 43–48) matches my recomputation to full float precision on all six lines.

**Artifact bytes independently statted on disk** (work roots still present): kyc.sqlite3 = 757,760 / 765,952 / 757,760 B; graph.json = 718,185 B ×3 — exact match to `artifact_mb × 2²⁰`.

**Verdict arithmetic** (recomputed per `l1_baseline.py::pairwise_verdict`, METRICS registry):
- RSS boundary: wave12 graphify median 69.3828125 + absolute floor 10.0 MB = **79.3828125 ≈ 79.38** ✓ (the "14.4%" is 10/69.38; floor dominates 5% relative term). kyc 64.957 ≤ 79.38 → boundary PASS ✓; |64.957−69.809| = 4.852 ≤ tol 10.0 → SETARA ✓.
- Artifact: F2 gate 1,488,978 B (1.42 MiB, confirmed in wave19/f2-verify.md and STATE.md); 757,760 ≤ 1,488,978 → PASS ✓. Scorer pair: |0.7227−0.6849| MiB ≤ floor 1.0 → SETARA ✓.
- Wall: 2.820 vs 7.143, diff 4.32 > tol max(1.0, 0.357) → MENANG ✓.
- Hit rates (zero-tolerance exact fraction): 0.8333 > 0.6667 → MENANG ✓; w2 0==0 → SETARA ✓.
- error_rate 0.1 < 0.2, diff 0.1 > tol 0.01 → MENANG ✓; sigkill 0==0 → SETARA ✓; query_peak_agg_rss 38.746 vs 46.258, diff 7.51 ≤ 10 → SETARA ✓.
- p50 inadmissibility rule (`metric_value` lines 593–597: error_count>0 → None) correctly applied; raw p50s in the report table (647.574/826.594/601.864/992.786/661.932/1,001.372) match ledger `query.all.p50_ms` to rounding and are correctly labeled RAW/not scored.

**Result:** 0 median mismatches, 0 verdict mismatches.

---

## D. CLAIM CONSISTENCY (report ↔ raw artifacts ↔ wave12 baseline)

| Claim | Recomputed | Match |
|-------|-----------|-------|
| kyc wall 3.098721 → 2.819785, Δ −0.278936 | 2.8197853379824664 − 3.098720673006028 = −0.2789353 | ✓ |
| kyc RSS 80.16 → 64.957, Δ −15.20 | 64.95703125 − 80.16015625 = −15.203125 | ✓ |
| graphify wall 7.113120 → 7.142645, Δ +0.029525 | +0.0295247; wave12 graphify band 7.316474−6.486974 = 0.8295 ≈ "noise band 0.83 s"; 0.0295 < 0.83 | ✓ |
| graphify RSS 69.38 → 69.809, Δ +0.43 | 69.80859375 − 69.3828125 = +0.4258 | ✓ |
| F1 probe delta +0.15 MB (64.81 → 64.957) | +0.147 | ✓ (probe value from wave20, labeled probe) |
| F2 probe delta −122,880 B (880,640 → 757,760) | −122,880 | ✓ |
| kyc error = `q-l1-w1-crossfile-agentic-conversation` `no_root`, 1/10 | confirmed in all 3 kyc rows' per_query | ✓ |
| graphify 2/10 errors | `…crossfile…` exit_-1024 + `q-l1-w1-ambiguous-main` exit_-768 in all 3 rows | ✓ |
| graphify executable_sha256 `abd1f618…` | `sha256sum .venv/bin/graphify` = identical | ✓ |

Wave12 baseline figures traced to wave12/g11/g11-report.md (3.098721, 80.16, 7.113120, 69.38) ✓. Every number in wave22-report.md traced to a raw artifact.

**Result:** All claims trace and recompute.

---

## E. SEPARATION RULES

- codegraph: NOT run, explicitly host-blocked. Verified independently: `node --version` = **v26.12.1** (requirement 20–24) — block is truthful, not rhetorical. Scored JSON carries codegraph as all-null (n=0) with every vs-codegraph verdict BELUM TERUKUR; no codegraph number appears in any report table; no graphify figure is merged with codegraph.
- Engineering-measurement provenance: all 6 ledger rows carry **`"rebuild": true`** and `parser_version: stress3-rebuild-1.0.0`; F1/F2 probe comparisons are labeled probes, not competitive results.
- Pre-disclosed INFOs re-verified as non-findings: (1) corpus dual-method digests — every row has `corpus_sha256` 8a31fb71 (harness method) vs `corpus_expected_sha256` 2c6702d0 (pin method), identical situation to wave12/wave14, documented in wave12/g10-freeze.md; (2) codegraph host-block; (3) p50 BELUM TERUKUR rule, same error pattern as wave12.

**Result:** Separation rules honored.

---

## INFO findings detail

- **[INFO-1]** Disclosed tree-drift time (20:06:37 UTC) vs observed `tests/test_schema_migrations.py` mtime (20:08:07.572 UTC). Both are after the measurement window (20:00:09–20:02:34), so the no-contamination conclusion stands; only the disclosure timestamp is imprecise.
- **[INFO-2]** `freeze.json` `freeze_utc` = `2026-11-25T00:00:00Z` (exactly midnight) is placeholder-like given cells ran 20:00–20:02; the in-file note defers to the report header, but the report header carries no explicit window timestamps (authoritative times live only in g11 .meta files). Documentation blemish only — integrity is carried by head_sha + dirty-content digest, both verified.

## Conclusion

Freeze intact (harness sha, HEAD, dirty-file count verified; digest mismatch is the disclosed post-window drift). All 6 cells exit 0, empty stderr, no sigkill/timeout, strictly serial in the predeclared order with no overlap. All medians, verdicts, gates, deltas, and hit rates independently recomputed with zero mismatches against `scored-g22w22.json` and `wave22-report.md`; on-disk artifact bytes and the graphify executable hash match the ledger. codegraph separation and the engineering-measurement (`rebuild: true`) provenance are honored. Claimed results — kyc wall 2.819785 s MENANG, RSS 64.957 MB SETARA (≤ 79.38 boundary), artifact 757,760 B SETARA (≤ 1,488,978 B gate), w1_hit_rate MENANG (5/6 vs 4/6), p50 BELUM TERUKUR both — are all supported by raw evidence.

**Verdict: PASS** (0 BLOCKER / 0 MAJOR / 0 MINOR / 2 INFO)
