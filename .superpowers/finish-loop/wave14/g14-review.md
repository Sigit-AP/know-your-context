# G14 INDEPENDENT REVIEW — Know Your Context Finish #1/#2 Competitive Loop

**Verdict: PASS**

**Audit date:** 2026-11-25
**Auditor:** G14 Independent Reviewer (subagent)
**Scope:** Freeze integrity, G11 raw data, G12 scored output, scorer arithmetic, improvement ledger, hidden gaps

---

## Findings Summary

| Severity | Count | Description |
|----------|-------|-------------|
| BLOCKER | 0 | — |
| MAJOR | 0 | — |
| MINOR | 0 | — |
| INFO | 2 | Repetition field defect disclosed; codegraph host-blocked honestly |

**Total findings:** 2 (both INFO, both properly disclosed by coordinator)

---

## A. FREEZE INTEGRITY

**Method:** Recomputed corpus digests using both documented methods on all three staging trees. Compared like-for-like (pin-to-pin, harness-to-harness), never cross-method.

| Check | Expected | Recomputed | Match |
|-------|----------|------------|-------|
| HEAD commit | `4064f32e9e79abe3ca0e9195f4373511894faf60` | `4064f32e9e79abe3ca0e9195f4373511894faf60` | ✓ |
| kyc pin-method | `2c6702d01e1dd1b04ccedbc8eb738e7adbc71fee7cd87b4fd7266a20d92ba81e` | `2c6702d01e1dd1b04ccedbc8eb738e7adbc71fee7cd87b4fd7266a20d92ba81e` | ✓ |
| kyc harness-method | `8a31fb71c6de8dff58cdd89b4912d97bb98e1a41d4d01e2d75236e7e51964b5a` | `8a31fb71c6de8dff58cdd89b4912d97bb98e1a41d4d01e2d75236e7e51964b5a` | ✓ |
| graphify pin-method | `2c6702d01e1dd1b04ccedbc8eb738e7adbc71fee7cd87b4fd7266a20d92ba81e` | `2c6702d01e1dd1b04ccedbc8eb738e7adbc71fee7cd87b4fd7266a20d92ba81e` | ✓ |
| graphify harness-method | `8a31fb71c6de8dff58cdd89b4912d97bb98e1a41d4d01e2d75236e7e51964b5a` | `8a31fb71c6de8dff58cdd89b4912d97bb98e1a41d4d01e2d75236e7e51964b5a` | ✓ |
| codegraph pin-method | `2c6702d01e1dd1b04ccedbc8eb738e7adbc71fee7cd87b4fd7266a20d92ba81e` | `2c6702d01e1dd1b04ccedbc8eb738e7adbc71fee7cd87b4fd7266a20d92ba81e` | ✓ |
| codegraph harness-method | `8a31fb71c6de8dff58cdd89b4912d97bb98e1a41d4d01e2d75236e7e51964b5a` | `8a31fb71c6de8dff58cdd89b4912d97bb98e1a41d4d01e2d75236e7e51964b5a` | ✓ |

**File counts verified:** 100 files, 677,295 bytes per product (matches freeze claim).

**Pin method:** SHA-256 of concatenated per-file SHA-256 hex strings, files sorted by relative path, `manifest.json` excluded.
**Harness method:** SHA-256 over per-file records of `(relative_path + \0 + file_sha256_hex + \n)`, files sorted.

**Result:** All 6 digest recomputations match. Freeze is intact.

---

## B. HARNESS INTEGRITY

| File | Expected SHA-256 | Recomputed SHA-256 | Match |
|------|-----------------|-------------------|-------|
| harness_final.py | `c890c3610911fe92491ae99157b8a246526575028f6ef87949af234e787f9371` | `c890c3610911fe92491ae99157b8a246526575028f6ef87949af234e787f9371` | ✓ |
| gen_corpus.py | `d78a6ae56e93ddd74f49ed2bf2f94f5ddad716925b974f91dfb6d4854cf557a7` | `d78a6ae56e93ddd74f49ed2bf2f94f5ddad716925b974f91dfb6d4854cf557a7` | ✓ |
| build_l4.py | `63b3b44ee45f4d590f5ca8f6bda01ae58e86253517e9bade0d65343b34d5cec1` | `63b3b44ee45f4d590f5ca8f6bda01ae58e86253517e9bade0d65343b34d5cec1` | ✓ |
| measure.py | `a7895c37f768752d61d12aaa7083a2f646af5e4f6a8444482aeac5c8f981e7ab` | `a7895c37f768752d61d12aaa7083a2f646af5e4f6a8444482aeac5c8f981e7ab` | ✓ |

**Result:** All 4 harness files match. Harness integrity confirmed.

---

## C. QUERY MANIFEST

| Check | Expected | Recomputed | Match |
|-------|----------|------------|-------|
| l1-query-manifest-draft.json | `ec5c7b00bab5a35b5cda265f4d38c725197f4098c21f6e01b5e5fc593f358f3b` | `ec5c7b00bab5a35b5cda265f4d38c725197f4098c21f6e01b5e5fc593f358f3b` | ✓ |

**Manifest content:** 10 queries (6 W1, 4 W2). All query IDs match those used in G11/G12 rows.

**Result:** Query manifest intact.

---

## D. G11 RAW → G12 LEDGER CONSISTENCY

**Method:** Field-by-field comparison of all 6 G11 raw rows (3 kyc, 3 graphify) against corresponding G12 ledger rows.

**Fields compared:** `artifact_declared_as`, `attempt_id`, `corpus_expected_sha256`, `corpus_id`, `corpus_sha256`, `ended_utc`, `executable`, `executable_sha256`, `git_head`, `harness_sha256`, `host_id`, `kyc_tier`, `level`, `parser_version`, `product`, `product_version`, `repetition`, `run_id`, `started_utc`, plus all ingest sub-fields (`artifact_mb`, `cpu_s`, `exit`, `peak_rss_mb`, `sigkill`, `timed_out`, `wall_s`) and query sub-fields (`error_count`, `peak_agg_rss_mb`, `queries`, `sigkill`, hit rates).

| Product | Rep | Mismatches |
|---------|-----|------------|
| kyc | 1 | 0 |
| kyc | 2 | 0 |
| kyc | 3 | 0 |
| graphify | 1 | 0 |
| graphify | 2 | 0 |
| graphify | 3 | 0 |

**Corpus field verification:**
- `corpus_sha256` == `8a31fb71...` in all 6 rows ✓
- `corpus_expected_sha256` == `2c6702d0...` in all 6 rows ✓

**Result:** 0 mismatches. G11 raw data perfectly preserved in G12 ledgers.

---

## E. SCORER ARITHMETIC

**Method:** Independently recomputed all medians and verdicts using the same logic as `l1_baseline.py`, compared against `parsial-verdict-L1.json`.

### Median Recomputation (12 medians: 6 metrics × 2 products)

| Metric | Product | My Median | Scorer Median | Match |
|--------|---------|-----------|---------------|-------|
| ingest_wall_s | kyc | 3.098720673006028 | 3.098720673006028 | ✓ |
| ingest_wall_s | graphify | 7.113120357011212 | 7.113120357011212 | ✓ |
| ingest_peak_rss_mb | kyc | 80.16015625 | 80.16015625 | ✓ |
| ingest_peak_rss_mb | graphify | 69.3828125 | 69.3828125 | ✓ |
| ingest_artifact_mb | kyc | 1.6328125 | 1.6328125 | ✓ |
| ingest_artifact_mb | graphify | 0.6849145889282227 | 0.6849145889282227 | ✓ |
| query_all_p50_ms | kyc | None | None | ✓ |
| query_all_p50_ms | graphify | None | None | ✓ |
| solo_w1_p50_ms | kyc | None | None | ✓ |
| solo_w1_p50_ms | graphify | None | None | ✓ |
| query_peak_agg_rss_mb | kyc | 38.875 | 38.875 | ✓ |
| query_peak_agg_rss_mb | graphify | 45.91796875 | 45.91796875 | ✓ |
| w1_hit_rate | kyc | 0.8333333333333334 | 0.8333333333333334 | ✓ |
| w1_hit_rate | graphify | 0.6666666666666666 | 0.6666666666666666 | ✓ |
| w2_hit_rate | kyc | 0.0 | 0.0 | ✓ |
| w2_hit_rate | graphify | 0.0 | 0.0 | ✓ |
| query_error_rate | kyc | 0.1 | 0.1 | ✓ |
| query_error_rate | graphify | 0.2 | 0.2 | ✓ |
| query_sigkill | kyc | 0.0 | 0.0 | ✓ |
| query_sigkill | graphify | 0.0 | 0.0 | ✓ |

**Median mismatches:** 0

### Verdict Recomputation (20 cells: 10 metrics × 2 opponents)

| Metric | vs graphify | vs codegraph |
|--------|-------------|--------------|
| ingest_artifact_mb | SETARA ✓ | BELUM TERUKUR ✓ |
| ingest_peak_rss_mb | KALAH ✓ | BELUM TERUKUR ✓ |
| ingest_wall_s | MENANG ✓ | BELUM TERUKUR ✓ |
| query_all_p50_ms | BELUM TERUKUR ✓ | BELUM TERUKUR ✓ |
| query_error_rate | MENANG ✓ | BELUM TERUKUR ✓ |
| query_peak_agg_rss_mb | SETARA ✓ | BELUM TERUKUR ✓ |
| query_sigkill | SETARA ✓ | BELUM TERUKUR ✓ |
| solo_w1_p50_ms | BELUM TERUKUR ✓ | BELUM TERUKUR ✓ |
| w1_hit_rate | MENANG ✓ | BELUM TERUKUR ✓ |
| w2_hit_rate | SETARA ✓ | BELUM TERUKUR ✓ |

**Verdict mismatches:** 0

### p50 Inadmissibility Rule

Rule: `error_count > 0` → `query_all_p50_ms` and `solo_w1_p50_ms` must be `None` (BELUM TERUKUR).

| Product | Rep | error_count | query_all_p50_ms | solo_w1_p50_ms | Correct |
|---------|-----|-------------|------------------|----------------|---------|
| kyc | 1 | 1 | None | None | ✓ |
| kyc | 2 | 1 | 1 | None | None | ✓ |
| kyc | 3 | 1 | 1 | None | None | ✓ |
| graphify | 1 | 2 | 2 | None | None | ✓ |
| graphify | 2 | 2 | 2 | None | None | ✓ |
| graphify | 3 | 2 | 2 | None | None | ✓ |

**Result:** p50 inadmissibility rule correctly applied for both products.

---

## F. IMPROVEMENT LEDGER

**File:** `improvement-ledger-graphify.jsonl`
**Expected findings:** 2

| Finding ID | Metric | Verdict | KYC Median | Graphify Median | Match Verdict JSON |
|------------|--------|---------|------------|-----------------|-------------------|
| F-g11w12-graphify-ingest_peak_rss_mb | ingest_peak_rss_mb | KALAH | 80.16015625 | 69.3828125 | ✓ |
| F-g11w12-graphify-ingest_artifact_mb | ingest_artifact_mb | SETARA (kyc behind) | 1.6328125 | 0.6849145889282227 | ✓ |

**Verification:**
- Both findings carry correct `corpus_sha256` (8a31fb71...) and `harness_sha256` (c890c361...)
- `repetitions_present: 3`, `repetitions_required: 3` in both
- `evidence_status: VALID` in both
- No `improvement-ledger-codegraph.jsonl` emitted (correct — all codegraph cells BELUM TERUKUR)

**Result:** Improvement ledger contains exactly the 2 expected findings with correct underlying numbers.

---

## G. HIDDEN GAPS

| Gap | Status | Notes |
|-----|--------|-------|
| codegraph ledger empty | ✓ Properly handled | `ledger-codegraph.jsonl` exists, 0 bytes. `run-manifest.json` marks `version: "BLOCKED-host-Node-26"`, `executable_sha256: null`. All 10 codegraph cells correctly BELUM TERUKUR. |
| codegraph host-blocked disclosed | ✓ Yes | G12 report explicitly states "codegraph: no rows (host-blocked, Node 26 vs required 20–24). Empty ledger → scorer produces BELUM TERUKUR for all codegraph cells. This is the honest outcome." |
| repetition:1 defect disclosed | ✓ Yes | G12 report explicitly states: "Repetition field: every row's `repetition` field is `1` (should be 1/2/3). The `run_id` suffix (`-r1`/`-r2`/`-r3`) correctly distinguishes reps, so ledger keys are unique and scoring is unaffected (median over rows per product)." |
| G11 raw stderr files | ✓ All empty | 0 bytes for all 6 cells — consistent with clean runs. |
| G12 stderr.txt | ✓ Empty | 0 bytes — scorer run produced no errors. |
| G12 stdout.txt | ✓ Contains verdict JSON | 5519 bytes, full `parsial-verdict-L1.json` content. |

**Result:** No hidden gaps. All known defects are properly disclosed.

---

## Recomputed Digest Values (Full)

**Pin method (wave8 documented):**
- kyc: `2c6702d01e1dd1b04ccedbc8eb738e7adbc71fee7cd87b4fd7266a20d92ba81e`
- graphify: `2c6702d01e1dd1b04ccedbc8eb738e7adbc71fee7cd87b4fd7266a20d92ba81e`
- codegraph: `2c6702d01e1dd1b04ccedbc8eb738e7adbc71fee7cd87b4fd7266a20d92ba81e`

**Harness method (harness_final.py::tree_sha256):**
- kyc: `8a31fb71c6de8dff58cdd89b4912d97bb98e1a41d4d01e2d75236e7e51964b5a`
- graphify: `8a31fb71c6de8dff58cdd89b4912d97bb98e1a41d4d01e2d75236e7e51964b5a`
- codegraph: `8a31fb71c6de8dff58cdd89b4912d97bb98e1a41d4d01e2d75236e7e51964b5a`

---

## Conclusion

All audit tasks A–G pass. The freeze is intact, G11 raw data is perfectly preserved in G12 ledgers, scorer arithmetic is correct (0 median mismatches, 0 verdict mismatches), the improvement ledger contains exactly the 2 expected findings with correct numbers, and all known gaps (codegraph host-block, repetition field defect) are properly disclosed. No discrepancies found.

**Verdict: PASS**
