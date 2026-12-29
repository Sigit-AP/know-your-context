# G11 Wave-12 Partial L1 Baseline Report

**Scope:** products `kyc` and `graphify` only, level L1, 3 clean repetitions each = 6 cells, strictly serial.
**Cell order (predeclared):** kyc rep1 → graphify rep1 → kyc rep2 → graphify rep2 → kyc rep3 → graphify rep3.
**Known block honored:** codegraph cells NOT attempted (host-blocked: Node 26.x present, codegraph requires Node 20–24).
**Harness:** `/root/.hermes/cache/scratch/stress3/harness_final.py` (from-spec rebuild, Option B).
**Corpus:** frozen staging under `/root/know-your-context/.superpowers/finish-loop/wave8/fanout/{kyc,graphify}` (tree sha256 `2c6702d0…ba81e` per wave12/g10-freeze.md).
**Measurement mode:** real (`STRESS3_NO_MEASURE` unset).

## Per-cell results

| # | Product | Rep | Exit | Row emitted | Ingest wall (s) | Ingest CPU (s) | Ingest peak RSS (MB) | Query p50 (ms) | Queries | Query errors | Cell wall (s) |
|---|---------|-----|------|-------------|-----------------|----------------|----------------------|----------------|---------|--------------|---------------|
| 1 | kyc | 1 | 0 | yes | 3.528015 | 0.002026 | 80.16 | 651.469 | 10 | 1 | 12.916 |
| 2 | kyc | 2 | 0 | yes | 3.098721 | 0.001164 | 80.18 | 664.496 | 10 | 1 | 12.628 |
| 3 | kyc | 3 | 0 | yes | 2.964002 | 0.000866 | 80.04 | 693.626 | 10 | 1 | 12.298 |
| 4 | graphify | 1 | 0 | yes | 7.316474 | 0.000713 | 69.38 | 928.846 | 10 | 2 | 19.560 |
| 5 | graphify | 2 | 0 | yes | 6.486974 | 0.000616 | 69.36 | 925.478 | 10 | 2 | 19.052 |
| 6 | graphify | 3 | 0 | yes | 7.113120 | 0.000769 | 69.58 | 864.757 | 10 | 2 | 19.662 |

## Per-product ingest wall-time summary (seconds)

| Product | rep1 | rep2 | rep3 | Median | Min | Max |
|---------|------|------|------|--------|-----|-----|
| kyc | 3.528015 | 3.098721 | 2.964002 | **3.098721** | 2.964002 | 3.528015 |
| graphify | 7.316474 | 6.486974 | 7.113120 | **7.113120** | 6.486974 | 7.316474 |

### Median arithmetic verification (mechanical, python `statistics.median`)

```
kyc      sorted reps: [2.964002380002057, 3.098720673006028, 3.5280150329926983]
kyc      median (middle of 3): 3.098720673006028
graphify sorted reps: [6.48697350799921, 7.113120357011212, 7.3164743130037095]
graphify median (middle of 3): 7.113120357011212
```

## Per-cell ingest + per-query latencies (from each row's `query.per_query`)

### kyc rep1 (exit=0, ingest=3.528015s)

| query_id | workload | wall_ms | hit | error |
|----------|----------|---------|-----|-------|
| q-l1-w1-exact-scenario | W1 | 572.496 | True |  |
| q-l1-w1-exact-latency-result | W1 | 651.469 | True |  |
| q-l1-w1-caller-run-scenario | W1 | 592.840 | True |  |
| q-l1-w1-callee-run-all | W1 | 606.356 | True |  |
| q-l1-w1-crossfile-agentic-conversation | W1 | 625.423 | False | no_root |
| q-l1-w1-ambiguous-main | W1 | 837.852 | True |  |
| q-l1-w2-text-do-not-track | W2 | 778.912 | False |  |
| q-l1-w2-text-warm-cache-share | W2 | 726.526 | False |  |
| q-l1-w2-negative-nonexistent-symbol | W2 | 951.588 | False |  |
| q-l1-w2-nonascii-cafe | W2 | 754.666 | False |  |

### kyc rep2 (exit=0, ingest=3.098721s)

| query_id | workload | wall_ms | hit | error |
|----------|----------|---------|-----|-------|
| q-l1-w1-exact-scenario | W1 | 585.211 | True |  |
| q-l1-w1-exact-latency-result | W1 | 681.669 | True |  |
| q-l1-w1-caller-run-scenario | W1 | 664.496 | True |  |
| q-l1-w1-callee-run-all | W1 | 562.618 | True |  |
| q-l1-w1-crossfile-agentic-conversation | W1 | 601.583 | False | no_root |
| q-l1-w1-ambiguous-main | W1 | 603.300 | True |  |
| q-l1-w2-text-do-not-track | W2 | 732.440 | False |  |
| q-l1-w2-text-warm-cache-share | W2 | 878.838 | False |  |
| q-l1-w2-negative-nonexistent-symbol | W2 | 843.616 | False |  |
| q-l1-w2-nonascii-cafe | W2 | 761.741 | False |  |

### kyc rep3 (exit=0, ingest=2.964002s)

| query_id | workload | wall_ms | hit | error |
|----------|----------|---------|-----|-------|
| q-l1-w1-exact-scenario | W1 | 693.626 | True |  |
| q-l1-w1-exact-latency-result | W1 | 569.054 | True |  |
| q-l1-w1-caller-run-scenario | W1 | 620.844 | True |  |
| q-l1-w1-callee-run-all | W1 | 571.470 | True |  |
| q-l1-w1-crossfile-agentic-conversation | W1 | 782.466 | False | no_root |
| q-l1-w1-ambiguous-main | W1 | 576.833 | True |  |
| q-l1-w2-text-do-not-track | W2 | 829.247 | False |  |
| q-l1-w2-text-warm-cache-share | W2 | 859.926 | False |  |
| q-l1-w2-negative-nonexistent-symbol | W2 | 797.103 | False |  |
| q-l1-w2-nonascii-cafe | W2 | 773.010 | False |  |

### graphify rep1 (exit=0, ingest=7.316474s)

| query_id | workload | wall_ms | hit | error |
|----------|----------|---------|-----|-------|
| q-l1-w1-exact-scenario | W1 | 932.300 | True |  |
| q-l1-w1-exact-latency-result | W1 | 818.668 | True |  |
| q-l1-w1-caller-run-scenario | W1 | 1055.679 | True |  |
| q-l1-w1-callee-run-all | W1 | 924.110 | True |  |
| q-l1-w1-crossfile-agentic-conversation | W1 | 928.846 | False | exit_-1024 |
| q-l1-w1-ambiguous-main | W1 | 810.416 | False | exit_-768 |
| q-l1-w2-text-do-not-track | W2 | 825.536 | False |  |
| q-l1-w2-text-warm-cache-share | W2 | 1128.738 | False |  |
| q-l1-w2-negative-nonexistent-symbol | W2 | 967.382 | False |  |
| q-l1-w2-nonascii-cafe | W2 | 932.152 | False |  |

### graphify rep2 (exit=0, ingest=6.486974s)

| query_id | workload | wall_ms | hit | error |
|----------|----------|---------|-----|-------|
| q-l1-w1-exact-scenario | W1 | 1210.542 | True |  |
| q-l1-w1-exact-latency-result | W1 | 923.707 | True |  |
| q-l1-w1-caller-run-scenario | W1 | 925.478 | True |  |
| q-l1-w1-callee-run-all | W1 | 777.309 | True |  |
| q-l1-w1-crossfile-agentic-conversation | W1 | 749.899 | False | exit_-1024 |
| q-l1-w1-ambiguous-main | W1 | 992.134 | False | exit_-768 |
| q-l1-w2-text-do-not-track | W2 | 965.193 | False |  |
| q-l1-w2-text-warm-cache-share | W2 | 999.988 | False |  |
| q-l1-w2-negative-nonexistent-symbol | W2 | 1075.535 | False |  |
| q-l1-w2-nonascii-cafe | W2 | 886.972 | False |  |

### graphify rep3 (exit=0, ingest=7.113120s)

| query_id | workload | wall_ms | hit | error |
|----------|----------|---------|-----|-------|
| q-l1-w1-exact-scenario | W1 | 783.793 | True |  |
| q-l1-w1-exact-latency-result | W1 | 1125.102 | True |  |
| q-l1-w1-caller-run-scenario | W1 | 1337.629 | True |  |
| q-l1-w1-callee-run-all | W1 | 796.772 | True |  |
| q-l1-w1-crossfile-agentic-conversation | W1 | 818.593 | False | exit_-1024 |
| q-l1-w1-ambiguous-main | W1 | 742.157 | False | exit_-768 |
| q-l1-w2-text-do-not-track | W2 | 981.955 | False |  |
| q-l1-w2-text-warm-cache-share | W2 | 1064.149 | False |  |
| q-l1-w2-negative-nonexistent-symbol | W2 | 864.757 | False |  |
| q-l1-w2-nonascii-cafe | W2 | 1022.329 | False |  |

## Failures

None. All 6 cells exited 0 and emitted a JSON row.

## Output layout

Per-cell artifacts under `/root/know-your-context/.superpowers/finish-loop/wave12/g11/`:

```
kyc-rep1.stdout.jsonl
kyc-rep1.stderr
kyc-rep1.meta
kyc-rep2.stdout.jsonl
kyc-rep2.stderr
kyc-rep2.meta
kyc-rep3.stdout.jsonl
kyc-rep3.stderr
kyc-rep3.meta
graphify-rep1.stdout.jsonl
graphify-rep1.stderr
graphify-rep1.meta
graphify-rep2.stdout.jsonl
graphify-rep2.stderr
graphify-rep2.meta
graphify-rep3.stdout.jsonl
graphify-rep3.stderr
graphify-rep3.meta
g11-report.md
```

Scratch work roots (per cell, fresh): `/root/.hermes/cache/scratch/g11-wave12/<product>/rep<N>`.

## Notes

- No modification to the frozen corpus, harness, repo source, or any file outside `wave12/g11/` and the per-cell scratch work roots.
- Nothing committed.
- codegraph was not run (host-blocked per wave12/g10-freeze.md known block).