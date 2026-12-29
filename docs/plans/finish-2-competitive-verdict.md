# Finish #2 — Competitive Verdict Plan

**Status:** planning only. Dokumen ini tidak menjalankan benchmark berat, tidak mengubah `src/`, dan tidak membuat commit.

**Tujuan:** menghasilkan satu verdict kompetitif yang dapat diaudit untuk know-your-context (KYC) terhadap **Graphify** dan **CodeGraph secara terpisah**, pada L1–L4, lalu mengulang loop perbaikan dan eskalasi yang sama ke L5–L6, dari satu jendela pengukuran dan ledger mentah yang sama. L5 dan L6 wajib berada dua tingkat di atas L4 dalam ukuran, fan-in, concurrency, atau kombinasi yang dipra-daftarkan; keduanya bukan pengganti L1–L4.

## 1. Aturan non-negosiasi

1. **Jangan gabungkan kompetitor.** Semua tabel, sel, delta, dan verdict mempunyai dua kolom/relasi terpisah: `KYC vs Graphify` dan `KYC vs CodeGraph`. Tidak ada “rata-rata lawan”, “terbaik lawan”, atau skor gabungan sebagai headline.
2. Satu run final memakai satu commit KYC, versi produk yang dipin, host, interpreter, corpus, timeout, query set, dan harness digest. Angka dari `results2.jsonl`, `results_final.jsonl`, `final-head-to-head.md`, atau run berbeda hanya evidence historis/diagnostik, bukan input verdict final.
3. Semua hasil disimpan sebagai raw output per produk; report dan hitungan diturunkan secara mekanis. Posisi `tail -1` bukan identitas run.
4. `hit-rate` berarti **retrieval hit/no-hit**, bukan relevance, accuracy, atau quality.
5. `BELUM TERUKUR`/`N/A` tidak pernah diperlakukan sebagai nol, pass, tie, atau kalah.
6. Default benchmark adalah **CLI/process-per-query**, karena itu interface yang sudah apple-to-apple. Server/daemon adalah matrix terpisah; jangan mencampurkan latency server dengan CLI.
7. Stop bila kill criteria (§10) terpenuhi. Jangan mengubah threshold setelah melihat hasil.
8. **No-dummy/no-smoke/no-false-claim gate:** benchmark tidak boleh lulus dengan fixture dummy yang tidak memenuhi level, smoke test/placeholder, hard-coded output, data sintetis yang disajikan sebagai real-code evidence, hasil parsial, atau klaim yang melampaui denominator dan acceptance metric. Setiap gate harus menunjuk raw artifact, command, digest, dan verifier output; bila tidak ada, statusnya `INVALID` atau `BELUM TERUKUR`.
9. **Perbaikan tidak boleh mengubah lawan atau aturan.** Graphify dan CodeGraph memiliki ledger kegagalan, root cause, rencana, build, audit, retest, dan verdict masing-masing; tidak ada perbaikan yang menggabungkan evidence atau menyembunyikan regresi pada salah satu lawan.

## 2. Temuan audit yang menjadi input planning

- `docs/research/final-head-to-head.md` memiliki konflik headline `29/12/3` versus tabel rinci `23/14/5`, mixed window/HEAD, dan L1 yang belum diregenerasi.
- `docs/research/finish-red-team.md` menetapkan closure order: freeze commit/window, rerun semua produk/level, generate score mekanis, dan pertahankan missing cells.
- `docs/research/reference-repo-coverage-audit.md` membuktikan coverage referensi adalah isu ingestion/retrieval tersendiri; jangan mengklaim benchmark stress sebagai bukti lima reference repo.
- `docs/research/stress-3-products.md` mendefinisikan workload L1–L4, keterbatasan synthetic fan-in, timeout 120 s/query, peak RSS, solo probe, serta gap quality/daemon.
- `bench/competitive/run.py` adalah harness berbeda (pinned codebase targets, cold-start/concurrent/crash/determinism/tokens/differentiators). Ia tidak boleh dicampur dengan stress3 L1–L4 atau dipakai untuk mengisi sel stress3.
- `bench/final_manifest.py` sudah memberi pola manifest: metadata host/tool/corpus/harness, exact command, stdout/stderr, exit code, timestamp, lock, dan validasi 12 cell. Final plan memperluas kontrak itu agar menyimpan raw metrics, run identity, canonical selection, dan quality evidence.

## 3. Matrix workload L1–L4

| Level | Nama | Corpus wajib | Beban konkuren | Query/agent | Total query | Query shape |
|---|---|---|---:|---:|---:|---|
| L1 | LOW | synthetic seed 7, 100 files, ~5,843 LOC, ~0.4 MB | 1 | 10 | 10 | 6 W1 + 4 W2 |
| L2 | MEDIUM | synthetic seed 7, 1,000 files, ~58,295 LOC, ~4.0 MB | 10 | 6 | 60 | 4 W1 + 2 W2 |
| L3 | HIGH | synthetic seed 7, 5,000 files, ~294,082 LOC, ~20 MB | 50 | 2 | 100 | 1 W1 + 1 W2 |
| L4 | SUPER-COMPLEX | real-code union sha256-dedup, 5,137 files, ~2,117,598 LOC, ~76.8 MB | 50 | 2 | 100 | 1 W1 + 1 W2 |
| L5 | EXTREME-1 | L4-derived frozen corpus plus pre-registered scale increase; exact files/LOC/bytes/concurrency/query counts recorded before run | pre-registered | pre-registered | pre-registered | same W1/W2 semantics, expanded stress |
| L6 | EXTREME-2 | L5-derived frozen corpus plus second pre-registered scale increase; exact files/LOC/bytes/concurrency/query counts recorded before run | pre-registered | pre-registered | pre-registered | same W1/W2 semantics, expanded stress |

**W1:** callers/traversal depth 1, semantik sama untuk tiap produk; gunakan target yang dibuktikan ada di setiap index. **W2:** named/text lookup dengan query set dan budget yang dibekukan. Simpan query ID, bukan hanya query text, agar perubahan urutan terdeteksi.

L1–L3 memiliki fan-in hub ekstrem (`fn_0_0`); laporkan sebagai limitation, bukan generalisasi ke real code. L4 adalah skala nyata yang lebih representatif tetapi tetap bukan relevance ground truth.

### Mode yang wajib dipisah

- **Primary:** CLI, fresh process per query, satu pristine tree/store/artifact per produk.
- **Secondary (optional):** persistent/server/daemon. Jalankan hanya bila command, readiness, query semantics, timeout, dan metrics identik dapat dibekukan. Jika salah satu produk tidak punya mode setara, seluruh sel mode itu `N/A — interface tidak comparable`, bukan kemenangan.
- **Quality track:** query relevance dan corpus coverage; bukan performance score.

## 4. Benchmark manifest (schema minimum)

Simpan satu manifest final, misalnya `/root/.hermes/cache/scratch/finish2/<run_id>/manifest.json`, dengan status `PLANNED`, `RUNNING`, `COMPLETE`, atau `INVALID`.

```json
{
  "schema": "finish2-competitive-manifest.v1",
  "run_id": "finish2-<UTC>-<uuid>",
  "status": "COMPLETE",
  "git": {"repo": "/root/know-your-context", "head": "<40-char>", "dirty": false},
  "host": {"platform": "", "cpu_count": 0, "mem_total_bytes": 0, "swap_bytes": 0},
  "runtime": {"python": {"argv": [], "version": ""}, "node": {"argv": [], "version": ""}},
  "products": {
    "kyc": {"version": "", "command": [], "source_or_install_digest": ""},
    "graphify": {"version": "", "command": [], "install_digest": ""},
    "codegraph": {"version": "", "command": [], "install_digest": ""}
  },
  "harness": {"path": "", "sha256": "", "version": "", "query_manifest_sha256": ""},
  "levels": {
    "L1": {"path": "", "sha256": "", "file_count": 100, "loc": 5843, "agents": 1, "queries": 10},
    "L2": {"path": "", "sha256": "", "file_count": 1000, "loc": 58295, "agents": 10, "queries": 60},
    "L3": {"path": "", "sha256": "", "file_count": 5000, "loc": 294082, "agents": 50, "queries": 100},
    "L4": {"path": "", "sha256": "", "file_count": 5137, "loc": 2117598, "agents": 50, "queries": 100},
    "L5": {"path": "", "sha256": "", "file_count": 0, "loc": 0, "agents": 0, "queries": 0, "scale_contract": "two levels above L4"},
    "L6": {"path": "", "sha256": "", "file_count": 0, "loc": 0, "agents": 0, "queries": 0, "scale_contract": "two levels above L4"}
  },
  "cells": [{"level": "L1", "product": "kyc", "raw_output": "raw/L1/kyc.json"}],
  "quality": {"query_set": "", "labels": "", "status": "NOT_RUN"}
}
```

Setiap cell wajib mengandung: `run_id`, level/product, exact argv/env (redact secrets), start/end UTC, exit code or timeout, stdout/stderr paths plus SHA-256, raw metric payload, artifact path/digest, corpus digest, harness digest, query counts, error/kill counts, and `canonical=true|false` with a reason. A cell is canonical only when it matches the manifest identity, completed expected workload, and passed integrity checks.

## 5. Per-product raw output contract

### KYC raw output

`raw/<level>/kyc.json` harus mencatat:

- ingest: wall seconds, child CPU seconds, peak RSS, files selected/indexed/failed, symbols, edges, unresolved refs, artifact bytes, guards hit, exit code;
- query: every query ID, W1/W2, target, wall ms, exit code, timeout, typed error, hit boolean, result count, payload SHA-256, payload bytes/tokens;
- aggregate: p50/p95/p99, hit numerator/denominator per W1/W2, error rate, SIGKILL count, storm RSS, solo probe p50, CPU utilization;
- semantic flags: `ambiguous`, candidate count, `non_ascii`, `truncated`, `depth_capped`, `max_files`, `STALE_PROJECTION`.

### Graphify raw output

`raw/<level>/graphify.json` harus menyimpan versi/CLI exact, ingest command, graph artifact (`graph.json`) digest/bytes, node/link/hyperedge counts, wall/CPU/RSS, per-query payload and exit semantics (`0`, ambiguous, no-match), same query IDs, hit/error/timeout/SIGKILL metrics, storm RSS, and solo probe. Graphify’s `graphify-out/` must be outside the pristine input tree or excluded by an explicit manifest rule.

### CodeGraph raw output

`raw/<level>/codegraph.json` harus menyimpan version/bundle digest, index command, SQLite artifact digest/bytes, files/nodes/edges/status counts, wall/CPU/RSS, per-query JSON payload and exit code, same query IDs, hit/error/timeout/SIGKILL metrics, storm RSS, and solo probe. Record whether the run is CLI or daemon; never use daemon evidence to fill CLI cells.

### Raw-output validity

A product’s raw output is invalid if it omits expected query count, uses a different corpus digest, has no exact command, silently truncates, or reports a metric without a sampling/denominator. Failed/timeout cells remain raw evidence but cannot become a performance winner.

## 6. Competitive improvement loop (mandatory)

The verdict is a repeated, evidence-preserving loop, not a one-shot benchmark. Run the loop independently for Graphify and CodeGraph, while keeping the same frozen KYC commit, corpus, harness, query IDs, timeout, and metric definitions for each paired comparison:

1. **Equal-level baseline:** run KYC and exactly one competitor at the same level (L1, then L2, L3, L4, and only then L5/L6), interface mode, corpus bytes, query set, concurrency, and timeout. A missing or incomparable side is `BELUM TERUKUR`, never a win.
2. **Failure/weakness ledger:** record every failure, regression, limitation, and material weakness per competitor and per level/metric. Each entry has `ledger_id`, competitor, level, metric, observed value and denominator, expected contract, raw-artifact paths/digests, severity, reproducibility, and whether it is KYC or competitor behavior. Keep Graphify and CodeGraph ledgers separate.
3. **Root-cause research:** for each actionable KYC loss or parity gap, inspect the relevant source, harness, artifact, and failure trace; classify root cause (ingestion, indexing, query semantics, correctness, resource use, concurrency, determinism, or measurement). Distinguish confirmed cause from hypothesis and attach evidence. Do not patch based on a headline alone.
4. **Structured improvement plan:** convert each confirmed cause into a bounded change with owner, acceptance metric, baseline, target, affected levels, regression risks, rollback, and a named test. Prioritize safety/correctness and reproducibility before speed. The plan must preserve pairwise separation and the global acceptance rules.
5. **Build:** implement only the approved change in an isolated worktree/commit; capture build/test commands, diff, dependency changes, and artifact digest. No dummy implementation, smoke-only success, hard-coded fixture, or benchmark-specific branch is eligible.
6. **Independent review/audit:** a reviewer who did not make the change checks the diff, ledger evidence, test adequacy, benchmark neutrality, no-dummy/no-smoke/no-false-claim gates, and rollback. Findings require a local recovery plan, root cause, smallest fix, regression probe, and independent closure check. A failed audit blocks retest.
7. **Same-level retest:** rerun the exact failed level against the same competitor and all affected controls, from fresh pristine artifacts. Accept only if the target metric passes, no required metric regresses beyond its pre-registered guardrail, and raw outputs are canonical. Otherwise append a new ledger entry; never overwrite the baseline.
8. **Escalate:** after L1–L4 pass their gates, repeat the complete loop at L5 and L6. Define and freeze the L5/L6 scale contract before generation; if either level is not genuinely two levels above L4 or cannot run comparably, mark it `BELUM TERUKUR` and do not claim superiority.

### 6.1 Measured aspiration: 500% gap

A “500% improvement/gap” is an aspiration, not a claim or a single composite score. Before each run, register the metric direction, baseline, formula, denominator, unit, and acceptance threshold for each metric. Report each metric separately (for example, latency, RSS, artifact size, throughput, hit rate, error rate, and correctness/quality where labeled); do not average unlike metrics or combine Graphify and CodeGraph. A metric passes the aspiration only when its independently measured delta reaches the pre-registered 500% target under the correct higher-is-better/lower-is-better formula, with no guardrail regression and a canonical artifact. If fewer than all claimed metrics pass, report exactly which metrics pass, fail, or are unmeasured; never turn partial attainment into “500% overall.”

### 6.2 Loop kill criteria

Kill the improvement loop (preserve evidence and stop escalation) when two consecutive iterations produce no improvement on the named acceptance metric, a change improves one metric while violating a safety/correctness guardrail, root cause remains unconfirmed after the agreed research budget, independent audit cannot obtain reproducible evidence, the same failure is masked by changing workload/thresholds, or the required L5/L6 scale contract cannot be generated without dummy/smoke data. Resume only with a new hypothesis, ledger entry, and approved plan; do not churn patches or claim equivalence.

## 7. Execution plan and exact commands

All commands below are examples of the controlled final run; replace only `<RUN>` and paths resolved by the manifest. Do not run the heavy commands during planning.

### Freeze and preflight

```bash
cd /root/know-your-context
RUN="finish2-$(date -u +%Y%m%dT%H%M%SZ)"
OUT="/root/.hermes/cache/scratch/finish2/$RUN"
mkdir -p "$OUT/raw" "$OUT/logs"
.venv/bin/python -VV
.venv/bin/python -m pytest tests/test_fixture_corpus_manifest.py -q
.venv/bin/python bench/final_manifest.py check
.venv/bin/python bench/competitive/run.py check
.venv/bin/python bench/competitive/run.py verify
 git rev-parse HEAD
 git diff --exit-code -- src/ bench/ docs/ || true  # record, never hide dirty state
```

The final run must refuse to start if the KYC tree is dirty, a benchmark process/lock is active, or any corpus/tool digest differs from the manifest. Capture `git status --short`, `uname -a`, `/proc/meminfo`, versions, and all product paths before execution.

### Corpus/harness integrity

```bash
cd /root/know-your-context
sha256sum /root/.hermes/cache/scratch/stress3/{harness_final.py,gen_corpus.py,build_l4.py,measure.py}
.venv/bin/python /root/.hermes/cache/scratch/stress3/gen_corpus.py --help
.venv/bin/python /root/.hermes/cache/scratch/stress3/build_l4.py --help
find /root/.hermes/cache/scratch/stress3 -maxdepth 2 -type f -name manifest.json -o -name '*results*.jsonl'
```

If the legacy harness cannot emit the required run identity, canonical marker, exact raw outputs, and query IDs, copy/wrap it in the scratch run directory (not source) or mark the relevant cells `BELUM TERUKUR`; do not infer identity from filename or append order.

### Single controlled matrix run

```bash
cd /root/.hermes/cache/scratch/stress3
# The wrapper must create one pristine tree/store per product and append no ambiguous rows.
KYS_FINAL_BENCH_DIR="$OUT" \
KYS_FINAL_MANIFEST="$OUT/manifest.json" \
KYS_FINAL_HARNESS="/root/.hermes/cache/scratch/stress3/harness_final.py" \
KYS_FINAL_TIMEOUT=21600 \
/root/know-your-context/.venv/bin/python \
  /root/know-your-context/bench/final_manifest.py run
```

If `final_manifest.py` cannot record the expanded raw contract, use the equivalent scratch wrapper with one command per cell:

```bash
for level in L1 L2 L3 L4; do
  for product in kyc graphify codegraph; do
    /root/know-your-context/.venv/bin/python harness_final.py "$level" "$product" \
      >"$OUT/logs/$level-$product.stdout" 2>"$OUT/logs/$level-$product.stderr"
  done
done
```

The wrapper must stop on lock conflict, preserve partial records, and never rerun a failed cell into the same identity without recording an attempt ID.

### Mechanical validation and report

```bash
/root/know-your-context/.venv/bin/python /root/know-your-context/bench/final_manifest.py check
/root/know-your-context/.venv/bin/python - <<'PY'
import json, pathlib
p = pathlib.Path("$OUT/manifest.json")
d = json.loads(p.read_text())
assert d["status"] == "COMPLETE"
assert {(c["level"], c["product"]) for c in d["cells"] if c.get("canonical")} == {
    (l, x) for l in ("L1","L2","L3","L4","L5","L6") for x in ("kyc","graphify","codegraph")
}
print("18 canonical cells: OK")
PY
```

Generate all score tables from JSON, never by editing Markdown numbers. Save `summary.json`, `verdict-graphify.md`, `verdict-codegraph.md`, and a raw-output index under `$OUT`.

## 7. Arithmetic and verdict rules

### Metric normalization

For lower-is-better metrics (`ingest_wall_s`, ingest RSS, artifact bytes, query p50/p95/p99, storm RSS, solo p50), KYC is better when `KYC < opponent`. For higher-is-better metrics (`W1 hit`, `W2 hit`, successful-query fraction, throughput), KYC is better when `KYC > opponent`. Preserve raw units and denominators; do not round before comparison.

`error_rate = errors / total_queries`; `hit_rate = hits / expected_queries`; `sigkill` is a count, not a percentage. `p50` uses the fixed nearest-rank convention already used by the stress harness; record the convention in the manifest. A timeout is an error and its latency is censored at the fixed timeout for aggregate reporting, with timeout count shown separately.

### Tie band

Use a pre-registered practical tie band, not a visual judgment:

- latency/time/RSS/size: `abs(KYC - opponent) / opponent <= 5%`;
- hit/error/success rates: tie only when raw numerator and denominator are identical, or both are exactly 100% success / 0% error for the same query IDs;
- artifact/count metrics: exact equality for a tie unless the metric is explicitly approximate;
- any timeout, missing denominator, different query set, or different mode: not tie; `BELUM TERUKUR` or `INVALID`.

For metrics with only one observation (ingest wall/RSS), the 5% band is a practical tie band, not statistical confidence. Repeatability belongs in the quality gate (§8), not in post-hoc threshold changes.

### Pairwise cell verdict

For each `(level, metric)` calculate two independent verdicts:

- `KYC > Graphify`, `KYC = Graphify`, or `KYC < Graphify` under the metric direction and tie band;
- `KYC > CodeGraph`, `KYC = CodeGraph`, or `KYC < CodeGraph` under the same rules.

Use labels `MENANG`, `SETARA`, `KALAH`, `BELUM TERUKUR`, `INVALID`. A product-level headline may say “KYC menang atas Graphify on measured metrics” only if the denominator is stated and no required cell is missing. Never collapse the two pairwise verdicts into one.

### Arithmetic reconciliation

Maintain, per level and per opponent, counts of `MENANG/SETARA/KALAH/BELUM TERUKUR/INVALID` over the explicitly named metric set. Assert:

```text
wins + ties + losses + missing + invalid = number_of_scored_metrics
```

Report both metric-cell totals and a weighted quality summary only if weights are declared before the run. Do not sum W1/W2 query counts as if they were equal workloads; print each denominator. A total across L1–L4 is descriptive only and cannot override a missing L4 or a safety-critical failure.

## 8. Quality and retrieval evidence

Performance and retrieval quality are separate tracks.

### Frozen relevance set

Create `quality/query-manifest.json` before the final run. Each query has: stable ID, level/corpus, intent (`exact_symbol`, `caller`, `callee`, `text`, `negative`, `ambiguous`, `non_ascii`), expected answer IDs/file paths, acceptable relation/path constraints, and explicit `not_applicable` reason if a product lacks the capability.

Minimum evidence per level:

- exact symbol: expected symbol/file;
- callers/callees: expected edge set or labeled top-k;
- text/knowledge: expected document/phrase and relevant spans;
- negative: absent symbol/phrase must return typed no-match/empty;
- ambiguous: all expected candidates or explicitly documented disambiguation;
- non-ASCII: expected symbol/document and byte-preserving answer;
- truncation/depth caps: expected cap marker plus expected prefix/recall denominator.

### Evidence and scoring

Store fixture source, query manifest digest, expected-answer digest, raw payload, and an independent checker output per product. Calculate precision/recall/F1 only where labels exist; otherwise record `QUALITY_N/A`. Hit/no-hit remains a reliability metric. A successful exit with wrong/irrelevant results is a quality failure, not a hit.

A quality claim requires: same bytes, same query IDs, same expected labels, canonicalized payload comparison, negative controls, and deterministic second ingest/query. Source inspection or a competitor’s “it returned something” is not quality evidence. Reference-repo coverage requires the separate acceptance contract in `reference-repo-coverage-audit.md` and must not be substituted by L1–L4 stress.

## 9. Final deliverables

1. Immutable manifest and its SHA-256.
2. 18 canonical raw cells: 6 levels × (`kyc`, `graphify`, `codegraph`), plus failed/attempt records.
3. Two independent score reports: `KYC vs Graphify` and `KYC vs CodeGraph`.
4. Per-level tables with raw values, units, denominators, tie-band result, and evidence path.
5. Separate quality/retrieval report, including `N/A` and missing cells.
6. Arithmetic reconciliation output and a machine-readable verdict JSON.
7. Updated research narrative only after generated artifacts pass; preserve historical numbers as historical and label superseded windows.

Acceptance is **not complete** until every required CLI cell is canonical, both pairwise tables reconcile, no missing cell is silently scored, and the report states the unmeasured daemon/server and relevance limitations.

## 10. Kill criteria and recovery

Stop the run and mark `INVALID`/`BELUM TERUKUR` when any of these occurs:

- dirty or changing KYC HEAD, corpus bytes, product version, harness digest, or host identity;
- active lock/overlapping benchmark, shared product tree, or artifact contamination of an input corpus;
- missing exact command, stdout/stderr, exit code, timestamp, query denominator, or artifact digest;
- one product uses a different query set, timeout, interface mode, or corpus and no paired rerun is possible;
- silent file cap/truncation, `guards_hit max_files`, skipped/failed files without explicit count and explanation;
- timeout/kill rate makes the metric censored and the report would present it as ordinary latency;
- raw result cannot be selected by run ID + HEAD + harness/corpus digest + complete workload;
- deterministic rerun changes canonical counts/payloads unexpectedly;
- quality labels are absent but a relevance/accuracy claim is proposed;
- a proposed score requires combining Graphify and CodeGraph, or uses an arithmetic average to hide a loss to either product;
- host OOM/swap or SIGKILL invalidates the planned measurement window. Record the partial raw output, do not resume under the same run ID.

Recovery is a new run ID after root cause is documented. Never overwrite raw evidence and never rerun only KYC to repair a pairwise comparison.

## 11. Current planning verdict

The existing evidence is useful but not a safe final competitive verdict: it contains mixed windows, stale L1 arithmetic, and quality/daemon gaps. Finish #2 should close the **CLI L1–L4 pairwise matrix** first, with Graphify and CodeGraph kept as separate competitors. It should publish `BELUM TERUKUR` for daemon/server and relevance where the required evidence is not produced, rather than converting those gaps into a favorable headline.
