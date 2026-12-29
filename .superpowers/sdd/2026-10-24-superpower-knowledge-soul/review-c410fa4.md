# SUB-13 Review — c410fa4 "fix: route natural-language queries with stopword and plural folding"

**Verdict: NEEDS FIX** — the diff itself is sound engineering (deterministic, contract-clean, gates green), but it does not resolve the benchmark finding it claims to fix: the quality gate still rejects **24/24** cases, and one case regressed.

Scope: reviewed committed code only, in fresh worktrees `/tmp/review-c410fa4` @ e1835b8 (HEAD) and `/tmp/review-prefix` @ ed53aba (c410fa4^). No repo edits.

## Before / after (measured, not claimed)

| Metric | Pre-fix (ed53aba) | Post-fix (HEAD e1835b8) |
|---|---|---|
| Roots correctly routed (24 frozen NL cases, live probe) | **13/24** | **18/24** |
| Bench mean rubric quality | 0.067 (ledger-20261025T130404Z) | **0.078** (fresh ledger-20261025T145152Z; matches post-fix ledgers T144720/T144744/T144839) |
| Bench accepted cases | **0/24** | **0/24** |
| Bench status | failed | **failed** |

Routing improvement is real (+5 roots; per-case probes at both commits). Quality improvement is noise-level: q10 0→0.5, **q06 regressed 0.25→0**, everything else unchanged.

## Findings

### Critical

1. **The benchmark finding is not fixed.** Rubric terms (e.g. q01: `FAKTA`, `ASUMSI`, `TIDAK DIKETAHUI`; q02: `base rate`, `30%`) live in node *content*, but `QueryResponse.results` carry only `summary` strings (e.g. "SOUL 25 — Measured facts"). Routing can be perfect and the rubric still scores 0 — proven by q01/q05/q08/etc. routing `ranked` to the correct root with quality 0.000. The remaining gap is payload content assembly in `service.py` (`KnowledgeService.query` response building), untouched by this commit. Until results include content (or rubric-matching text), the quality gate cannot pass regardless of routing. The commit message's bench framing ("17/24 roots correct") measures an intermediate metric, not the finding's metric.

### Important

2. **q06-heuristic-count regressed**: quality 0.25 → 0.0, payload tokens 901 → 357 (pre-fix ledger T130404 vs fresh T145152Z). It now routes to the correct root (P2), so the regression is in content selection/ranking downstream of routing — narrower payload drops the rubric term that previously matched.
3. **Residual misroutes at HEAD**: q03-overconfidence-countermeasure → P5 (expected P1), q07-goodhart → P7 (expected P2). Four cases still `ambiguous` (q04, q11, q14, q22 — fail-closed, acceptable but unanswered).

### Minor

4. Stopword list strips negators (`no`, `not`, `never` — retrieval.py:82-279). Deterministic, but semantically lossy for questions like "which claims may **never** be presented as fact"; acceptable for routing, noted for future answer extraction.
5. Plural rule `ies`→`y` over-folds a class ("cookies"→"cooky"; retrieval.py:334-335). Harmless because normalization is applied symmetrically to index and query (retrieval.py:443-447, 528, 549, 559) — fold collisions are faithful by construction, and `_NO_STRIP`/`_IRREGULAR` guard the ambiguous cases (`bias`, `status`, `analyses`→`analysis`). Not gameable into wrong-domain routing: an attacker-controlled query term folds the same way the corpus term does, so it can only match what a raw match would have matched.
6. Commit message claims "17/24 roots correct"; measured 18/24 at HEAD (13/24 pre-fix). Ballpark right, understated — minor bookkeeping.

## Verified sound (no action needed)

- **Determinism**: Decimal scoring, sorted tie-breaks, closed frozenset stopword lists (en + id), no corpus statistics or model at import; three post-fix ledgers + one fresh run produce identical per-case quality scores.
- **Frozen contracts hold**: ambiguous tie → `ambiguous` (observed live on q04/q11/q14/q22), zero hit → `no_match`, missing root → fail-closed `missing_root` with no keyword fallback (retrieval.py:647-653). Full suite at HEAD worktree: **532 passed, 30 skipped (design skip-gates), 0 failed**; `tests/test_retrieval.py` + `tests/test_service.py`: 55 passed.
- **No contract violation**: service.py diff is 6 lines confined to relevance ordering (`tokenize` → `query_terms`, service.py:599-604); recommendation block, budgets, response schema untouched. Top-3 root aggregation (retrieval.py:657-667) is bounded both sides and tie-breaks identically to before.
- **Locale safety**: `tokenize` uses `casefold()` + unicode `\w` with control/bidi/zero-width stripping; Indonesian function-word list present; bilingual test coverage added in the commit.

## Gate outputs (fresh, worktree @ e1835b8)

- `pytest tests/ -q` → `532 passed, 30 skipped` exit 0
- `pytest tests/test_retrieval.py tests/test_service.py -q` → `55 passed` exit 0
- `python bench/run.py check` → `check: OK` exit 0
- `python bench/run.py run` → `run: FAILED` exit 1, ledger `/tmp/review-c410fa4/bench/results/ledger-20261025T145152Z.json` (0/24 accepted, mean quality 0.078)

## Recommendation

Keep the commit (routing layer is a genuine improvement and regression-free at the contract level), but re-open the benchmark finding: the fix for rubric quality belongs in the query response payload (include node content/claims in `results`, within budget), not in routing. Owner: whoever owns `KnowledgeService.query` payload assembly (Agent-2's Task 4 surface).
