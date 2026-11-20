# Final head-to-head score schema

This document defines a mechanical score from the raw JSON emitted by
`harness_final.py`. It is an **additive research rule**: it does not edit or
reinterpret the existing tables in `final-head-to-head.md`.

## 1. Input contract and canonical rows

A score is computed from one controlled measurement window containing exactly
one admissible row for each `(level, product)` in:

```text
levels   = ["L1", "L2", "L3", "L4"]
products = ["kyc", "graphify", "codegraph"]
```

The raw row is the JSON object with the top-level fields `level`, `product`,
`ingest`, and `query`. A manifest or wrapper SHOULD also provide `run_id`,
`git_head`, harness hash, corpus hash, command, exit code, and timestamps.
Rows without those provenance fields may be scored only when the enclosing
input explicitly identifies the common run; provenance is never inferred from
file position.

The ledger is append-only, but `tail -1` is not a canonicalization rule. The
canonicalizer must either receive a manifest-selected row for every cell or
reject duplicate `(level, product)` keys. A later failed row must not silently
replace an earlier successful row.

A row is admissible only if all of the following hold:

* the level/product key is expected and the row belongs to the same run;
* ingest `exit == 0`, `timed_out == false`, and all required numeric values are
  finite and non-negative;
* the query has the required workload fields and its counts are consistent;
* a latency metric is not scored when `error_count > 0` (failed queries can
  make p50 look artificially fast);
* the row was measured serially, with no overlapping benchmark process. This is
  a provenance assertion, not something to guess from the numbers.

An inadmissible or missing cell is `BELUM TERUKUR`, not zero. It contributes
neither a win nor a loss and is reported in the denominator reconciliation.
A complete headline score requires all 12 cells to be admissible.

## 2. Metric registry and denominators

The final-head-to-head score has **10 equally weighted metric cells per level**.
The hit counts inside W1/W2 are not extra score points; their denominators are
used to validate and display the measurement.

| ID | Raw JSON path | Direction | Cell denominator |
|---|---|---|---:|
| `ingest_wall_s` | `ingest.wall_s` | lower is better | 1 |
| `ingest_rss_mb` | `ingest.peak_rss_mb` | lower | 1 |
| `artifact_mb` | `ingest.artifact_mb` | lower | 1 |
| `q_p50_ms` | `query.all.p50_ms` | lower | 1 |
| `w1_hit` | `query.w1.hits / query.w1.n` | higher | `query.w1.n` |
| `w2_hit` | `query.w2.hits / query.w2.n` | higher | `query.w2.n` |
| `err_rate` | `query.error_count / query.queries` | lower | `query.queries` |
| `sigkill` | `query.sigkill` | lower | 1 |
| `storm_rss_mb` | `query.peak_agg_rss_mb` | lower | 1 |
| `solo_w1_ms` | `query.solo_w1.p50_ms` | lower | `query.solo_w1.n` |

`w1_hit` and `w2_hit` are hit-rate observations, not relevance accuracy.
`query.queries` must equal `w1.n + w2.n` for this harness. `solo_w1.n` is the
number of solo probes and must be positive. A hit count must satisfy
`0 <= hits <= n`; `error_count <= queries`; and `sigkill >= 0`.

A metric cell is unavailable when its path is absent, its denominator is zero,
or its admissibility rule fails. In particular, `q_p50_ms` and
`solo_w1_ms` are unavailable if their source probe set contains an error. The
other non-latency metrics may still be scored if their own values are valid.

## 3. Tie tolerance and noise policy

Comparisons are made against each opponent separately. Let `a` be KYC's value
and `b` an opponent's value. For a metric whose direction is `lower`, first
invert the comparison (`score = -value`); for `higher`, use the value directly.
The following deterministic tolerance is applied to the original values:

```text
relative_tolerance = 0.05                 # 5 percent
absolute_floor = {
  "wall_s": 1.0, "rss_mb": 10.0, "artifact_mb": 1.0,
  "p50_ms": 100.0, "rate": 0.01, "sigkill": 1.0,
}
tolerance(a, b, metric) = max(
    absolute_floor[metric],
    relative_tolerance * max(abs(a), abs(b)),
    observed_noise_half_band(metric),
)
```

For rates, the 0.01 floor is one percentage point. For hit rates, use exact
fractions and a zero tolerance: `50/50` ties `50/50`; `49/50` does not tie
`50/50`. For count metrics (`sigkill`), a difference of one is noise only when
both values are otherwise within the configured count floor; a nonzero KYC
sigkill count is still reported prominently.

`observed_noise_half_band` is half the max-minus-min band from at least three
serial repeats of the same cell, after comparing repeat medians. If no repeat
band is supplied in the raw input, it is `0`; the fixed floors above remain the
conservative default. Latency and RSS claims within the observed band are
`SETARA`, never a win from a single sample. A repeat measured under overlap is
inadmissible and cannot widen the band.

The pairwise result is:

```text
if abs(normalized(a) - normalized(b)) <= tolerance: SETARA
elif normalized(a) > normalized(b):                 MENANG
else:                                                KALAH
```

For each metric, combine the two pairwise results into one public verdict:

```text
MENANG  iff (KYC vs graphify == MENANG and KYC vs codegraph == MENANG)
KALAH   iff (KYC vs graphify == KALAH  and KYC vs codegraph == KALAH)
SETARA  otherwise  # includes one win/one loss and any pairwise tie
```

Thus a metric where KYC is between the two opponents is not falsely called a
win or a loss. If either opponent's metric is unavailable, the combined metric
is `BELUM TERUKUR`; do not score against an average or silently drop that
opponent. Pairwise results SHOULD be retained in the generated report so a
mixed result is auditable.

## 4. Per-level and total reconciliation

For each level, count only the 10 metric verdicts that are `MENANG`, `SETARA`,
or `KALAH` after both opponents were validated. The invariant for a complete
level is:

```text
wins[level] + ties[level] + losses[level] == 10
```

For an incomplete level, the right-hand side is `scored_metrics[level]`, and
`10 - scored_metrics[level]` must equal the explicit `BELUM TERUKUR` count.
No level is rounded up to ten.

The total is the sum of level counts, not a fresh comparison of aggregate
averages:

```text
wins_total   = sum(wins[level]   for level in levels)
ties_total   = sum(ties[level]  for level in levels)
losses_total = sum(losses[level] for level in levels)
scored_total = wins_total + ties_total + losses_total
missing_total = 40 - scored_total
```

With four complete levels, `scored_total == 40`. The total headline must print
both the triple and its denominator, for example `23 MENANG / 14 SETARA /
5 KALAH (40 scored metric cells; 0 BELUM TERUKUR)`. Hit/query denominators
remain visible in the metric table but do not turn 40 cells into a larger
weighted hit count.

## 5. Reference pseudocode

```python
def score(raw_rows, selected_run, repeats=None):
    rows = canonical_rows(raw_rows, selected_run)       # rejects duplicates
    assert set(rows) == {(l, p) for l in LEVELS for p in PRODUCTS}

    result = {}
    for level in LEVELS:
        counts = Counter()
        for metric in METRICS:
            values = {p: extract(rows[level, p], metric) for p in PRODUCTS}
            if any(v is INVALID for v in values.values()):
                counts["BELUM TERUKUR"] += 1
                continue
            if metric.is_latency and any_query_errors(rows[level, p] for p in PRODUCTS):
                counts["BELUM TERUKUR"] += 1
                continue

            pair = {}
            for opponent in ("graphify", "codegraph"):
                pair[opponent] = compare(
                    values["kyc"], values[opponent], metric,
                    tolerance=tol(metric, values, repeats),
                )
            verdict = combine(pair["graphify"], pair["codegraph"])
            counts[verdict] += 1

        result[level] = counts
        scored = sum(counts[x] for x in ("MENANG", "SETARA", "KALAH"))
        assert scored + counts["BELUM TERUKUR"] == len(METRICS)

    total = sum_counters(result)
    assert total["MENANG"] + total["SETARA"] + total["KALAH"] \
           + total["BELUM TERUKUR"] == len(LEVELS) * len(METRICS)
    return result, total
```

The implementation must assert finite numeric inputs, positive query
­denominators, `w1.n + w2.n == query.queries`, `hits <= n`, and one common run
identity before emitting a headline. It must also assert that every reported
raw value came from the selected JSON row and that no unavailable value was
coerced to zero. These assertions make arithmetic drift, stale-row selection,
and denominator changes fail closed rather than changing a final table by
accident.
