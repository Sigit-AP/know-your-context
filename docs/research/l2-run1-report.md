# L2 run1 — contract admission vs physical capability

**Level:** L2 (MEDIUM) · **Contract:** `bench/competitive/levels.py` (`LEVELS[1]`), unmodified
**Device:** 2 physical cores (2 logical) · MemTotal 4,101,312,512 B (3.820 GiB) · 90,515,689,472 B free on `/`
**Date:** 2026-11-26 (UTC)
**Outcome:** contract admission **REFUSED** (one reason, `ram_bytes`); physical execution of the full L2 workload **COMPLETED** with zero errors, zero SIGKILL, zero OOM.

The two verdicts are reported separately on purpose. A contract refusal is not evidence that
the workload is infeasible, and a completed run is not admission. Neither number below is a
competitive benchmark result: this run measures the *device*, not a product comparison, and no
KYC/Graphify/CodeGraph metric is claimed here.

---

## 1. Corpus — real, pinned, materialized

Produced with the repository's own tooling, not by hand:

1. `bench.competitive.corpus.allocate_admitted --validate` over `bench/competitive/corpus/canonical-inventory.json` → **PASS**, all 7 sources, exit 0. Every tree digest recomputed and equal to its pin:

   | source | commit | tracked non-empty files | tree_sha256 | status |
   |---|---|---:|---|---|
   | graphify | `10130e79` | 1,065 | `fb80f2b6…05 095b` | PASS |
   | codegraph | `c3069670` | 1,695 | `fe5f1c91…4bbabe6` | PASS |
   | headroom | `df11f274` | 2,626 | `ca626a2c…c911686` | PASS |
   | pm-skills | `07b34f64` | 161 | `37fbe6a5…c73247f` | PASS |
   | rtk | `f16becac` | 797 | `e9bc5cf7…b9da084` | PASS |
   | skills | `49dd158d` | 190 | `459b8bc8…574af11` | PASS |
   | superpowers | `bb92a777` | 237 | `51ba2f36…bf3e6b8` | PASS |

2. `allocate_admitted` (global no-content-reuse allocation, L1→L2→L3) → `.cache/competitive-acquisition/benchmarks/L2/admitted/`, exit 0, 6,100 unique files consumed, 20 empty files rejected as `empty_file`, 0 duplicates.
3. `bench.competitive.corpus.verify_materialized --level L2` → **PASS**, exit 0: 1,000 files re-hashed from disk *and* re-read from the pinned Git blobs; `mismatch_count 0`, `duplicate_content_count 0`.

**Measured L2 totals vs the contract (minimums):**

| dimension | contract | materialized | ratio |
|---|---:|---:|---:|
| file_count | 1,000 | **1,000** | 1.00× |
| loc | 58,295 | **2,629,946** | **45.1×** |
| bytes | 4,000,000 | **91,130,432** | **22.8×** |

Manifest: `.cache/competitive-acquisition/benchmarks/L2/admitted/manifest.json`
sha256 `e8ddb0a4f69bd602581d64708743c1337822363f3a4255f70b68b5df63f79e6a`
Tree digest: `9bd370ca213c2f4738eaff12092bd6ef719e1b496263507829de8fb0fbcfeb9d`
Verification report sha256 `d04bf0a5…3dc082d`

**Composition defect (reported, not patched).** The allocator stops the moment all three
minimums are met, and it iterates candidates in `(source_id, path)` order. `codegraph` sorts
first, so L2 is **100 % codegraph** (`1000/1000` files from one source), and five generated
tree-sitter grammars supply **85.1 % of the bytes and 89.6 % of the LOC**:

| file | bytes | loc |
|---|---:|---:|
| `codegraph-kernel/grammars/scala/parser.c` | 26,814,426 | 849,088 |
| `codegraph-kernel/grammars/kotlin/parser.c` | 23,649,909 | 678,360 |
| `codegraph-kernel/grammars/swift/parser.c` | 20,642,243 | 615,258 |
| `codegraph-kernel/grammars/dart/parser.c` | 6,160,134 | 199,872 |
| `codegraph-kernel/grammars/lua/parser.c` | 326,909 | 12,734 |

Two consequences, both material: the level is not a *fair-share* corpus (the repo's own
`fair_share_plan.py` exists precisely to interleave sources and reports
`degenerate_single_source`), and the 22.8× byte overshoot makes this run a *superset* of the
contract, not an equal-level comparison. The contract allows overshoot (whole-file allocation,
minimums only), so admission is unaffected — but any later L2 quality claim from this tree
would be measuring 91 MB of C parser tables, not 4 MB of project code. `source-selection.json`
(the reviewed fair-share proposal) is still `admission_pending` and `materialize_levels`
correctly refuses it with exit 2, so it was not used as the basis.

---

## 2. Contract admission — **REFUSED** (verbatim)

`.cache/competitive-acquisition/benchmarks/L2/admission-L2.json`
(sha256 `4961ca41…2daea86a`), produced by `levels.admission_check("L2", observed)` — the single
comparison implementation, with `corpus_real: true`, `materialized: true`, and the measured
corpus totals:

```json
"admitted": false,
"verdict": "REFUSED",
"reasons": ["ram_bytes below contract (4294967296)"]
```

Observed vs required:

| key | required | observed | verdict |
|---|---:|---:|---|
| file_count | 1,000 | 1,000 | ok |
| loc | 58,295 | 2,629,946 | ok |
| bytes | 4,000,000 | 91,130,432 | ok |
| concurrency | 10 | 10 | ok |
| query_count | 60 | 60 | ok |
| physical_cores | 2 | **2** | ok |
| free_disk_bytes | 2,147,483,648 | 90,515,689,472 | ok |
| **ram_bytes** | **4,294,967,296** | **4,101,312,512** | **below contract** |

Shortfall: **193,654,784 B = 184.7 MiB = 0.180 GiB**. The device misses L2 on exactly one
dimension and by 4.5 %. Cores match exactly; disk clears by 42×.

Cross-check, independent implementation: `bench.competitive.host_admission --json` agrees —
`host_admitted: false`, `first_failing_reason: "ram_bytes below contract (4294967296)"`,
`deficits.ram_bytes: 193654784`, `measurable: true` (`.cache/.../L2/host-admission.json`).

---

## 3. Physical capability — **COMPLETED** (measured separately from admission)

Run 1, `.cache/competitive-acquisition/benchmarks/L2/run1/`. Sibling of the admitted tree
(`run1/input`, 1,000 files, 90 MB), so the manifest above is the identity of the input.

### 3.1 Ingest

The contract's query path is the provisional `ingest-directory` verb. Run with the L1 runner's
exact argv (`ingest-directory input --max-files 1024`) it **fails closed**:

| run | command | exit | wall | CPU-s | peak RSS | outcome |
|---|---|---:|---:|---:|---:|---|
| ingest A | `ingest-directory input --max-files 1024` | **1** | 29.11 s | 29.55 s | 138.1 MB | `INGESTION_BUDGET_EXCEEDED: refs budget exceeded: 65582 > 65536 (fail-closed)` |
| ingest B | `ingest input --max-files 65536 --max-refs 2000000 --max-nodes 2000000 --max-edges 4000000` | **0** | **550.5 s** | **550.0 s** | **234.3 MB** | 999 scanned, 927 proposed, 72 failed, `truncated: false`, `resolution_status: ok` |

Ingest A's refusal is a **product limit, not a host limit** — 65,582 refs against a 65,536 cap,
46 refs over, on a 4 MB-contract-but-91 MB-actual corpus. It is the corpus overshoot in §1
being charged to a fixed product budget. Ingest B clears the same corpus by raising only those
caps; no file, byte, query, or concurrency was reduced. Its 72 failures are unsupported media
(`.pyc`, extensionless fixtures, `.R`, `.luau`, `.tsx`), not resource errors: coverage
**927/1,000 = 92.7 %** (`nodes 30,832`, `edges 29,905`, `refs_parked 132,884`).

Under L-015/L-004 this coverage split is declared, not absorbed: 92.7 % of the corpus is what
the numbers below describe.

### 3.2 Query workload — 60 queries (40 W1 + 20 W2), concurrency 10

Workload derived deterministically from the materialized tree, then filtered by the L1
runner's resolvability-probe method (every candidate run once untimed; only exit-0 targets kept):
160 candidate symbols → 84 probed → **40 resolved**; 20 W2 text queries taken verbatim from the
corpus's own `.md` prose. Manifest `query-manifest-L2-resolved.json`
sha256 `872bd30d…a0ee76`; validated by `bench.competitive.quality.contract.load_manifest`; probe
record `query-resolvability-L2.json`.

| metric | value |
|---|---:|
| queries / concurrency | 60 (40 W1 + 20 W2) / **10** |
| wall | **24.76 s** / 24.09 s (rep2) |
| CPU-s (children rusage) | **44.40 s** / 44.17 s (rep2) |
| **peak aggregate RSS across 10 concurrent processes** | **390.3 MB** / 387.0 MB (rep2) |
| peak single-process RSS | 40.6 MB |
| **errors** | **0** |
| SIGKILL | 0 |
| OOM signature (stderr or dmesg) | **0** |
| W1 p50 / p95 / max | 3,385 / 3,794 / 3,944 ms |
| W2 p50 / p95 / max | 5,699 / 5,993 / 6,214 ms |

Report sha256 `bb010f13…187d878`. `dmesg` OOM-kill lines during the whole window: **0**.
Exit codes: ingest A 1 (typed, budget), ingest B 0, workload 0.

**Peak memory ever observed on this device during L2: 390.3 MB** (query fan-out) — 9.5 % of the
contract's 4 GiB. The ingest peak was 234.3 MB. Nothing approached the 3.82 GiB ceiling, and the
kernel never invoked the OOM killer.

---

## 4. What has to grow for L2 to be admitted

**RAM: +184.7 MiB (193,654,784 B), from 3.820 GiB measured to the 4.000 GiB contract floor.**
That is the only dimension; cores (2) and free disk (90.5 GB vs 2 GiB) already clear L2.

Stated plainly, because the two verdicts disagree: the contract refuses this host by 184.7 MiB
of *installed* RAM while the measured L2 workload needed 390.3 MB of *used* RAM — a 10.5×
margin. `ram_bytes` gates on `MemTotal`, which is a hardware constant and cannot be raised by
tuning; it can only be met on a host with ≥ 4 GiB installed. The 4 GiB figure is therefore not
predictive of L2's actual physical requirement on this workload (the L4-scale proxy needed
114.4 MB; L2 needed 234 MB ingest / 390 MB query). That is a finding about the contract's
resource model, not a request to change it — and per the brief, no contract value was altered.

---

## 5. Evidence index

| artifact | path | sha256 |
|---|---|---|
| corpus manifest (L1–L3) | `.cache/.../L2/admitted/manifest.json` | `e8ddb0a4…63f79e6a` |
| independent verification | `.cache/.../L2/verification-L2.json` | `d04bf0a5…3dc082d` |
| admission verdict | `.cache/.../L2/admission-L2.json` | `4961ca41…2daea86a` |
| host probe (independent) | `.cache/.../L2/host-admission.json` | — |
| query manifest (frozen) | `.cache/.../L2/query-manifest-L2-resolved.json` | `872bd30d…a0ee76` |
| resolvability probe | `.cache/.../L2/run1/query-resolvability-L2.json` | — |
| ingest A (contract verb, refused) | `.cache/.../L2/run1/logs/ingest-A-contract-verb.time` | — |
| ingest B (raised caps, exit 0) | `.cache/.../L2/run1/logs/ingest-cap.{stdout,time}` | — |
| query workload | `.cache/.../L2/run1/query-workload-report.json` (= rep2) | `bb010f13…187d878` (rep1) |
| query workload rep1 | `.cache/.../L2/run1/query-workload-report-rep1.json` | `bb010f13…187d878` |
| query workload rep2 | `.cache/.../L2/run1/query-workload-report-rep2.json` | — |

**Classification: this report is evidence of device capability, not a `VALID` competitive
benchmark.** No per-opponent ledger row was written, no quality score is claimed, and the corpus
overshoot in §1 disqualifies it as an equal-level comparison until a fair-share L2 exists.
