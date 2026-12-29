# L1 throughput calibration — why P5/P6/P7 cannot be certified as absolute wall-clock gates on this host

**Status:** analysis only. No code changed, no threshold lowered, no run re-scored.
**Date:** 2026-11-26 · **Measurements:** run8 (2026-11-25T22:04Z), attempt1 (06:09Z), attempt2 (06:17Z), run9 (06:42Z), live probe (07:08–07:10Z), plus one 24-row probe log and live `/proc` sampling.
**Question:** P5 `ingest_wall_s ≤ 3.29 s`, P6 `query_all_p50_ms ≤ 685 ms`, P7 `solo_w1_p50_ms ≤ 723 ms` are absolute. On this host the same bytes, harness and binaries move 1.6–1.95× between windows. Can these gates be made honest, and how?

**Answer in one paragraph.** The swing is real, host-side, and not measurable from inside the guest by any counter this VM exposes. Three of the four windows measured today are 1.6–1.95× slower than the 2026-11-25T22:04Z window on *byte-identical* corpora, harness and opponent binaries, with deterministic metrics moving ≤0.5%. Of the three designs considered, only in-window calibration (b) keeps the gate honest *and* answerable; a pre-window in-band gate (a) is what already deadlocked run9 (0 of 24 probes passed, the run fired anyway), and N-window medians with an IQR filter (c) silently select the fast windows. With (b) applied honestly — including the calibration's own uncertainty — **run9's P5 remains indeterminate (2.66–3.36 s at 3.29) and must stay INVALID, not be rescued.** The honest conclusion is that this host cannot certify absolute wall-clock gates at all; it can certify *reference-equivalent* ones.

---

## 0. What was measured, and what the probe log actually contains

Sources, all on disk, all re-read for this doc:

| source | path | what it proves |
|---|---|---|
| run8 ledgers | `.cache/competitive-acquisition/benchmarks/L1/run8/ledger-{kyc,graphify,codegraph}.jsonl` | last known in-band window (3 reps × 3 products) |
| run9 ledgers | `…/run9/ledger-*.jsonl` | the INVALID window |
| voided attempts | `…/run9/attempt{1-contaminated,2-invalid-drift}/ledger-*.jsonl` | two more windows inside the same degraded period |
| probe log | `…/run9/host-throughput-gate.jsonl` | 24 throughput probes + window markers |
| manifests | `…/run{8,9}/run-manifest.json` | pinned binaries, host id, digests |

**Control check that makes the comparison legitimate** — all four windows share every pin that matters:

```
run8                        corpus=225a9f7a9b0a workload=2d61b086c047 harness=e9ae50b9de55 kyc=033e3ee12856 n=3
run9/attempt1-contaminated  corpus=225a9f7a9b0a workload=2d61b086c047 harness=e9ae50b9de55 kyc=033e3ee12856 n=3
run9/attempt2-invalid-drift corpus=225a9f7a9b0a workload=2d61b086c047 harness=e9ae50b9de55 kyc=033e3ee12856 n=3
run9                        corpus=225a9f7a9b0a workload=2d61b086c047 harness=e9ae50b9de55 kyc=033e3ee12856 n=3
```

Same admitted corpus tree (`225a9f7a…`, 100 files / 16 860 loc / 1 307 413 B), same workload manifest (`2d61b086…`), same harness (`e9ae50b9…`), and graphify `abd1f618…` / codegraph `80419260…` are byte-identical between run8 and run9. **The only free variable is the host.**

**What the probe log does *not* contain — a defect in the very artifact meant to police honesty:**

- no timestamp on any row (only two `WINDOW_START`/`WINDOW_END` marker lines: `06:41:07Z` / `06:46:34Z`);
- no argv, no harness digest, no per-probe digests, no exit codes;
- only two of the three products (`kyc_*`, `cg_*`) — graphify is named in run9's retry precondition but never probed;
- no recorded reference value (`≤ 2.95 CPU-s` exists only as prose in `l1-run9-report.md`);
- **no producer in the repository.** `grep -rn "kyc_wall\|cg_wall"` matches only the log, `evidence.json`, `ps-snapshot-pre-run.txt` and the report — no script writes it.

So the probe log fails the repo's own invariant 1 (no claim without raw output + manifest + digests). It is evidence *about* the host, but it is not a reproducible instrument.

---

## 1. Quantification

### 1.1 The 24 probes

Parsed from the jsonl (24 object rows; 2 marker lines skipped).

| field | min | median | mean | max | stdev | CV | max/min |
|---|---|---|---|---|---|---|---|
| `kyc_cpu` | 3.28 | 3.68 | 3.705 | 4.22 | 0.239 | 6.5% | 1.287 |
| `kyc_wall` | 3.39 | 3.85 | 3.849 | 4.35 | 0.261 | 6.8% | 1.283 |
| `cg_cpu` | 4.30 | 4.99 | 5.000 | 6.07 | 0.392 | 7.8% | 1.412 |
| `cg_wall` | 3.49 | 4.03 | 4.077 | 5.07 | 0.361 | 8.9% | 1.453 |

- **`in_band = true` on 0 of 24 probes.** The gate never opened.
- The two probes move together: Pearson r(`kyc_cpu`, `cg_cpu`) = **0.836**. Independent code paths, same window state.
- The best probe (`gate6`: kyc 3.39 s / 3.28 CPU-s) is still **1.25× above run8's actual cell** (2.885 s / 2.618 CPU-s) and **above the 2.95 CPU-s precondition**, so under the recorded precondition the window could never have opened.
- **The run fired anyway.** `prewindow` at 06:41:07Z logged kyc 4.30 s / 3.97 CPU-s, `in_band=false`; the measured window opened at 06:42:26Z. The gate was advisory, not enforcing.

Per-row cadence cannot be recovered (no timestamps). The surrounding attempts are dated 06:09–06:21 by their own console logs and the file was closed at 06:46:42, so the 24 rows plausibly span ≈06:15–06:46 at ~75 s spacing. *Inference, not evidence.*

### 1.2 Windows: the same bytes, five times

kyc ingest, medians of 3 reps (live probe: 2 reps).

| window (UTC) | wall med [min–max] | cpu med | ×run8 cpu | vs 3.29 s |
|---|---|---|---|---|
| run8 · 2026-11-25 22:04–22:06 | **2.885** [2.732–2.897] | 2.618 | 1.00 | PASS |
| attempt1 · 2026-11-26 06:09–06:13 | **5.653** [4.102–6.010] | 5.105 | 1.95 | FAIL |
| attempt2 · 2026-11-26 06:17–06:21 | **4.818** [4.730–5.193] | 4.442 | 1.70 | FAIL |
| run9 · 2026-11-26 06:42–06:46 | **4.631** [4.438–5.200] | 4.234 | 1.62 | FAIL |
| live probe · 2026-11-26 07:08–07:10 | **3.992** [3.949–4.035] | 3.828 | 1.46 | FAIL |

Between-window spread: **1.95×** (2.885 → 5.653). **One** of the five windows is inside 3.29 s, and it is the only one from 2026-11-25. As of 07:10Z today the host has improved 10% from its 06:42 state and is still 1.46× off run8.

(Reference point outside the L1 corpus: `wave22` at 2026-11-25T19:59–20:04Z measured kyc 2.796/2.822/2.820 s — a 0.9% band. Different corpus digest (`2c6702d0…`, artifact 757 760 B), so not in the table, but it shows the 2026-11-25 evening window was stable *and* fast.)

### 1.3 The inflation is uniform across runtimes; the deterministic metrics do not move

run8 → run9, medians:

| product | ingest cpu_s | × | ingest wall_s | × | artifact MB | × | ingest peak RSS | × |
|---|---|---|---|---|---|---|---|---|
| kyc | 2.618 → 4.234 | **1.617** | 2.885 → 4.631 | 1.605 | 0.7812 → 0.7812 | 1.000 | 64.72 → 65.08 | 1.005 |
| graphify | 3.266 → 5.286 | **1.619** | 5.460 → 8.771 | 1.606 | 0.7375 → 0.7375 | 1.000 | 183.73 → 183.77 | 1.000 |
| codegraph | 5.578 → 9.473 | **1.698** | 5.266 → 8.800 | 1.671 | 0.8596 → 0.8635 | 1.005 | 306.91 → 309.21 | 1.007 |

`query_peak_agg_rss_mb` (kyc) 39.027 → 39.004 = **×0.9994**. Store schemas identical across all three reps (`edges 2750 / files 45 / symbols 2607 / tables 20`).

Three unrelated runtimes (Python+SQLite, Python graph builder, Node/V8) inflate by the same factor ±5%, while every deterministic metric stays within 0.7%. A code regression cannot produce that; a workload change cannot produce that; the corpus digest rules out a data change.

**Correction to the run9 narrative worth recording:** kyc's `executable_sha256` (`033e3eee…`) is a **327-byte launcher shim** for an *editable* install (`site-packages/__editable__` points at `/root/know-your-context/src`). It is constant across every run and pins nothing about KYC's code. KYC's identity pin is not a code pin. The "same code" claim for KYC therefore rests on (i) the two opponents whose pins *are* real binaries, and (ii) deterministic metrics unchanged — not on the sha256 field. Three of the four windows also lack a per-run tree digest: `cmd_run` writes the freeze to the *shared* `L1/wave6/` (`l1_baseline.py:1027`), so run8's tree digest was overwritten by run9's (`dfe49346…`, frozen 06:42:26Z).

### 1.4 Within-window is quiet; between-window is not

| window | n | mean wall | sd | CV | range |
|---|---|---|---|---|---|
| run8 | 3 | 2.838 | 0.075 | 2.6% | 5.8% |
| attempt1 | 3 | 5.255 | 0.828 | 15.8% | 36.3% ← moved *during* the window |
| attempt2 | 3 | 4.914 | 0.201 | 4.1% | 9.4% |
| run9 | 3 | 4.756 | 0.323 | 6.8% | 16.0% |
| live | 2 | 3.992 | 0.043 | 1.1% | 2.2% |

Mean within-window CV **6.1%**; between-window CV of the five means **19.8%** (sd of means 0.862 on a mean of 4.35); range ratio 1.95×. The 24 probes agree: within a 30-minute stretch the CV is 6.8%, and `in_band` never flips.

**Statistical consequence, and it is the whole argument:** the three reps are *not* three independent samples. They share one window state. Effective sample size per run is **1 window**, not 3 reps. Median-of-3 cannot detect a 1.6× window shift, because 1.6× lives between windows and the reps only sample 6% inside one.

---

## 2. Diagnosis — as far as the evidence goes

### 2.1 The discriminator that settles the mechanism class

A CPU-bound process that is descheduled gets **less wall clock per unit of work but exactly the same CPU seconds**: Linux accrues `utime`/`stime`, and `getrusage(RUSAGE_CHILDREN)` reads them, only while the task is on a vCPU. So:

- **scheduling delay (steal, CPU quota, co-tenant process) ⇒ wall inflates, CPU seconds do not.**
- **CPU seconds inflate ⇒ the vCPU executes fewer instructions per CPU-second.** That is a per-cycle penalty: frequency/power policy, SMT-sibling or LLC interference, or hypervisor execution throttling.

All three products inflate **1.62–1.70× in CPU seconds**. The mechanism is therefore *per-cycle*, not *scheduling*. That single fact excludes the most common "the machine was busy" explanation, and it is why "just run it again later" was never going to fix run9 on its own.

### 2.2 Live re-measurement (07:08–07:10Z), 25 minutes after run9 closed

Exact run9 ingest argv (identical except the `--store` path, pointed at scratch), same staged 100-file `input/`, fresh store, two reps:

| rep | wall | cpu | artifact | guest busy | steal | loadavg before |
|---|---|---|---|---|---|---|
| 1 | 4.035 s | 3.902 | 827 392 B | 56.5% | 0.00% | 0.52 |
| 2 | 3.949 s | 3.753 | 823 296 B | 52.4% | 0.00% | 0.56 |

A single-threaded ingest on a 2-vCPU box yields guest-busy ≈ 50%. Measured 52–56%. **The guest was otherwise idle and still spent 1.46× run8's CPU seconds.** Artifact 0.83 MB vs run9's 0.78 MB (+1.0%, WAL checkpoint slack) — the work performed is the same.

This also removes "run9 was a transient burst": the state persisted ≥ 61 minutes (06:09 → 07:10) and decayed only 10%.

### 2.3 Host facts, read live

| signal | value | reading |
|---|---|---|
| `/proc/cpuinfo` | `Intel(R) Xeon(R) CPU E5-2690 v2 @ 3.00GHz`, 2 logical, `hypervisor` flag, `vmtoolsd` running | guest VM on a shared E5-2690 v2 |
| `/proc/stat` `steal` | `cpu 3746996 11335 1871492 33157543 210343 0 175262 0 0 0` — steal **0** since boot (2 d 6 h) | either no steal, or the hypervisor does not expose steal accounting. Not decidable from inside. |
| `/proc/stat` utilisation | 391 730 CPU-s accounted over 392 394 available → 99.8% reconciled; busy fraction **14.8%** since boot, iowait 0.54% | the machine is idle on average; the slow windows are not sustained saturation |
| `/proc/pressure/cpu` | `some avg300=2.47`, `full avg300=0.00` | no guest-visible CPU stall pressure at rest (sampled at 07:03, after the pytest below exited) |
| `/sys/fs/cgroup/cpu.max` | absent (cgroup2, no per-VM CPU cap) | no guest-side quota throttling |
| `/sys/devices/system/cpu/cpu0/cpufreq/` | absent | **frequency is not observable from this guest** |
| `/sys/class/thermal/thermal_zone*` | only `cooling_device*` stubs, no `temp` | **temperature is not observable from this guest** |
| `ps` at 07:02 | `pytest … tests/…` at **49.1% CPU**, loadavg 1.17 → 2.20 | a real guest-local co-tenant exists *today*; it is not the explanation for run9 (see 2.1) |

### 2.4 Verdict per hypothesis

| hypothesis | status | what supports / refutes it |
|---|---|---|
| Code regression | **excluded** | identical corpus + workload + harness digests; graphify and codegraph binaries byte-identical; three unrelated runtimes inflate together. |
| Workload / data change | **excluded** | `225a9f7a…` tree digest and store schemas identical; artifact bytes ×1.000. |
| Guest-local Co-tenant load (a process in this VM) | **partly excluded** | run9's pre-run `ps` snapshot was clean; the live 07:10 run had 52–56% guest busy (i.e. no one else) and still cost 1.46× CPU. Also contradicts 2.1: local contention moves wall, not CPU seconds. A local process cannot inflate CPU seconds. |
| Cgroup / CPU quota throttling | **excluded** | no `cpu.max`; no `nr_throttled`. Throttling would show as wall-only inflation anyway. |
| **Host-side per-cycle slowdown — SMT-sibling / LLC / memory-controller interference from co-tenants on the shared physical core** | **most likely** | uniform ±5% across three runtimes with very different microarchitectural profiles (Python+SQLite, Python graph, V8 GC); no guest-visible steal; no guest process; persists >1 h; averages 14.8% guest load so the *guest* is not the cause. |
| **Host power/frequency policy or thermal throttling on the physical package** | **equally consistent, unprovable here** | same signature (uniform per-cycle penalty). Ruled *in*, not proven: no `cpufreq`, no thermal zone, no MSR access from this guest. Discriminating it needs host-side telemetry this VM does not receive. |
| Steal as *accounted* by the guest | **measured zero, uninformative** | 0 ticks over 2.3 days on a VMware guest; VMware commonly does not populate guest steal time. Steal cannot be neither confirmed nor excluded, and in any case 2.1 says accounted steal would not produce CPU-second inflation. |

**What the data supports, stated plainly:** the swing is a uniform host-side per-cycle throughput penalty, external to the guest's process namespace and cgroup, invisible to every counter this VM exposes (`steal`, pressure, loadavg, `cpu.max`). Whether the physical cause is SMT/LLC contention from co-tenants or package frequency/power policy is **unproven and not decidable from inside this guest**.

**Corollary that drives §3–§4:** because no guest counter witnesses it, *any* pre-run admission test must be a performance measurement, not a state inspection — and a performance measurement taken before the window is only a proxy for the window itself. The only instrument that cannot drift from the window is one measured *inside* it.

### 2.5 Where the thresholds came from (the structural problem)

`docs/research/l1-run4-gate.md` §3.2 lists P5/P6/P7, and `l1-improvement-wave-plan.md:40` records P5's provenance verbatim: **"`ingest_wall_s` median ≤3.29 s (run2 band max)"**. Run2's kyc row was `2.97 [2.59–3.29]` — so **the threshold is the single worst rep of one window on one day**, and P6/P7 are the same shape (`685` = run2's `query_all_p50` max 684.6; `723` = run2's solo max).

Two consequences, both measurable:

1. **Zero headroom by construction.** The threshold equals the extreme sample it was drawn from. On a perfectly stationary host, the probability that the median of the next window's 3 reps exceeds the max of the previous 3 is `C(3,2)(1/4)²(3/4) + (1/4)³ = 0.156` under iid (illustrative — reps are correlated, which changes the number but not the direction). Even the 2026-11-25 20:00 window (0.9% band) would fail ~1 run in 6 through ordinary sampling noise.

   The repo already knew this and wrote it down in the same breath: `l1-run2-report.md:50` calls the instability a **"host noise property (2-core shared box), not a run2 defect"** — and the 3.29/685/723 thresholds were then taken from that same noisy run's maxima. The defect was diagnosed and then encoded as the specification.
2. **A within-window statistic used as a between-window contract.** 3.29 s describes one window's tail; it says nothing about the host's next window, and there is no correction term. The gate is therefore not measuring the product — it is measuring *which window you got*.

`pairwise_verdict` (`l1_baseline.py:611`) inherits the same error in miniature: its noise tolerance is `max(band_a, band_b)/2`, i.e. the **within-window** band. Against between-window swings of 438–457 ms that tolerance is 4.4–4.6× too tight:

| metric | tolerance (`floor` / 5% / band) | between-window swing | swing ÷ tolerance |
|---|---|---|---|
| `ingest_wall_s` | 1.0 s | 1.746 s | 1.7× |
| `query_all_p50_ms` | 100 ms | 438.5 ms | 4.4× |
| `solo_w1_p50_ms` | 100 ms | 456.6 ms | 4.6× |

So cross-window pairwise verdicts are also decided by host state. **Within** a window the ratios are nearly host-invariant, which is why the 12-cell matrix survives where P5/P6/P7 do not:

| ratio (run8 → run9) | run8 | run9 | drift |
|---|---|---|---|
| kyc / graphify (ingest cpu) | 0.8016 | 0.8010 | **−0.07%** |
| kyc / codegraph (ingest cpu) | 0.4693 | 0.4470 | −4.8% |
| kyc / codegraph (ingest wall) | 0.5479 | 0.5262 | −3.9% |

A uniform `f` cancels in a same-window ratio; the residual 4.8% is the *differential* host sensitivity of codegraph (1.698) vs kyc (1.617). Per-opponent comparisons need no calibration; absolutes need all of it.

---

## 3. Three calibration designs

### (a) Pre-window throughput gate — refuse to open the run unless the host is in band

*Mechanism:* probe the reference workload N times before the window; open only if the probe median is inside a band derived from a known-good window.

- **Fixes:** prevents publishing numbers that were taken on a demonstrably degraded host. Makes "the window was valid" a precondition rather than an excuse. Cheap to run (the run9 log cost ~24 × 8 s ≈ 3 min).
- **Hides (Goodhart):** (i) **optional stopping** — with a noisy 6.8%-CV probe and a binary band, an operator retries until a lucky probe opens the gate, then reports that window; the reported number is then the minimum of a search, not a sample. (ii) **band-widening pressure** — the observed reaction to 24/24 failures is to move the band, and that is exactly how 3.29 acquired a 0% margin in the first place. (iii) **it measures the wrong instant** — the probe is *before* the window; attempt1 proved the state can move mid-window (36% range, 4.10 → 6.01 s). (iv) **deadlock** — on this host it produced 0/24 openings across 30+ minutes while the run fired anyway; a gate that is never obeyed is worse than no gate, because it launders the decision as "considered".
- **Costs:** unbounded calendar latency with no bound on retries; a new failure mode (`NO_WINDOW`) that yields no information at all about the product; and it still cannot certify the run it admits, only that the run *started* in band.
- **Verdict:** necessary as a *contamination* signal, wrong as the decision rule.

### (b) In-window normalization against a calibration micro-benchmark — report a ratio, not raw seconds

*Mechanism:* run a fixed, pinned calibration workload inside the same window; `f = median(calib_cpu_s) / REF`. Report `wall/f`, `p50/f`, `solo/f` alongside the raw values, and gate the normalized numbers.

- **Fixes:** cancels the host state because numerator and denominator share it; makes numbers comparable across windows and portable across hosts; leaves the absolute thresholds untouched as *reference-speed* budgets (nothing is lowered — 3.29 s at `f = 1.0` is still 3.29 s). It is also the only design that produces a *number* rather than an admission decision, so an out-of-band window still yields usable evidence.
- **Hides (Goodhart):** (i) **under-correction if the probe is insensitive to the workload's bottleneck.** The repo has already hit this exact failure: `tests/test_serve_gates.py:250–277` records *"The solo probe cannot see contention … (observed: factor 1.0 while storm read p95 breached the target)"* and fixed it by adding a contention probe. (ii) **over-correction** — a large `f` can absorb a genuine regression if the calibration workload slows for the same reason the product did (a global allocator/kernel change). Mitigation: `f` is measured from a *pinned third-party binary*, not from KYC, so a KYC regression cannot move `f`. (iii) **post-hoc choice of calibrator** — picking the calibrator (codegraph vs graphify vs a bespoke loop) after seeing results is p-hacking. The calibrator must be pre-registered, which is why §4 pins it by name and digest. (iv) `f` is itself a median of few samples: run9's codegraph reps give `f ∈ [1.380, 1.738]` (±13%), wide enough to straddle 3.29 — **the uncertainty must be reported and gated on, not just the point estimate.**
- **Costs:** one extra pinned command per window (~5 s × 9 samples ≈ 45 s, or reuse existing opponent cells at zero marginal cost), a versioned `REF` constant, `f` and its samples in the ledger, and a re-statement of every claim expressed in raw seconds.

### (c) Medians over N windows with an interquartile filter

*Mechanism:* collect N independent windows, drop values outside [Q1, Q3], take the median.

- **Fixes:** reduces sensitivity to a single bad window; robust to one outlier; keeps the raw-seconds unit.
- **Hides (Goodhart):** (i) **it is window-shopping with a statistic in front of it.** With the observed bimodal distribution (fast ≈ 2.8–2.9 s, slow ≈ 4.4–5.7 s), the IQR filter removes the *fast* windows as readily as the slow ones, and whichever mode the median lands in is the answer — a rule whose result is "whichever mode I sampled more of". (ii) **it does not reduce the variance that matters:** with effective n = number of windows (reps are correlated), N=3 windows buys one third of the noise of N=1, against a 1.95× signal; it cannot separate 2.885 from 3.10 s. (iii) **reporting a median across a bimodal host states a value no single environment reproduces** — a third party cannot replicate it, which is the practical definition of a dishonest benchmark number. (iv) it still cannot answer "is this window slow", so a product regression can hide inside the slow mode.
- **Costs:** N × ~5 min window plus re-fanout and N× the machine time; and a policy for which windows count, which is itself a knob.

### Comparison

| | (a) pre-window gate | (b) in-window normalization | (c) N-window medians + IQR |
|---|---|---|---|
| Cancels host state | only at the window's start | **yes, continuously** | by averaging, partially |
| Answers a question when out of band | no | **yes (normalized value)** | no |
| Goodhart exposure | optional stopping; band-widening; deadlock | under/over-correction; calibrator choice; `f` uncertainty | discards data by outcome; unreproducible headline |
| Marginal machine cost | ~3 min | ~45 s (0 if reusing opponent cells) | N × 5 min |
| Keeps absolute thresholds meaningful | yes, when it opens | yes, as reference-speed budgets | yes, but on a nonexistent "typical" host |
| Verdict on this host | **0/24 openings → deadlock** | **works; run9 becomes 2.66–3.36 s ⇒ INDETERMINATE** | **median of today's windows = 4.63 s ⇒ FAIL; buys nothing** |

---

## 4. Recommendation

**Adopt (b) as the measurement contract, demote (a) to a coarse "is the host broken" refusal, and reject (c).** Rationale in one line: (b) is the only option that both cancels a mechanism no guest counter can see and still returns a usable number; (a)'s binary decision is dominated by 6.8% probe noise against a 1.95× signal and already deadlocked; (c) spends 4× the machine time to land in whichever mode was sampled more.

### 4.1 The calibration unit (pre-registered, not chosen after the fact)

- **Calibrator:** the codegraph ingest cell — `codegraph update … --force`-equivalent at L1 (`bench/competitive/runners/l1_baseline.py:285 ingest_argv`), binary `80419260f06862d7a422d13ef69e3b24c7a21dbef4309bce41db02ad642b1877` (1.6.2).
- **Why codegraph and not KYC:** KYC is the product under test and its identity pin is a launcher shim (§1.3); a product must never be its own yardstick.
- **`REF_CALIB_CPU_S = 5.578`** — codegraph's run8 median `ingest.cpu_s` (2026-11-25T22:04Z window; run8 passed P5/P6/P7 with `f = 1.00` by definition).
- **Recorded residual:** using codegraph costs a systematic ~4.8% bias against KYC (codegraph is more host-sensitive, 1.698 vs 1.617) — an order of magnitude below the 95% swing it removes. Record it; do not "fix" it by calibrating on KYC.

### 4.2 Acceptance rule (a future run must satisfy all seven)

A run may emit a P5/P6/P7 verdict only if:

1. **In-window calibration:** ≥ 9 codegraph ingest samples in the same window — 3 before the first cell, 3 between rep 2 and rep 3, 3 after the last cell — each a fresh store, each row in `evidence.json` with wall, cpu, argv, exit.
2. **Factor:** `f = median(all 9 calib cpu_s) / 5.578`, `f_lo = percentile(25)/5.578`.
3. **Broken-host refusal:** `f > 2.50` ⇒ verdict `HOST_NOT_CERTIFIABLE`; no P5/P6/P7 verdict, no claim, and at most 3 window attempts (then stop and report the blocker — fail closed, no silent retry loop).
4. **Window stability:** `max/min` of the 9 samples ≤ 1.15; else `WINDOW_UNSTABLE`, no verdict.
5. **Normalized pass at the pessimistic end** (not just the point estimate):
   `ingest_wall_s/f_lo ≤ 3.29` **and** `query_all_p50_ms/f_lo ≤ 685` **and** `solo_w1_p50_ms/f_lo ≤ 723`.
6. **Deterministic tripwires unchanged and never normalized:** `w1 6/6`, `w2 4/4`, `error_count 0`, `sigkill 0`, `ingest_artifact_mb` and `query_peak_agg_rss_mb` within 1.01× of the paired run8 cell. These are what stop the normalizer from absorbing a real regression: a code change that slows the product cannot move `f`, so it must show up here or in the normalized value.
7. **Reporting:** raw **and** normalized values in every table, with `f`, `f_lo` and the 9 calibration rows; a raw number is never published without `f` beside it.

**What this rule does to run9 — worked, so the rule cannot be used to launder it:**

| | raw | `f` = 1.698 (median) | `f_lo` = 1.380 (Q1 = min of the 3 available samples) | verdict |
|---|---|---|---|---|
| `ingest_wall_s` | 4.631 | 2.727 | **3.356** | **INDETERMINATE** (> 3.29) |
| `query_all_p50_ms` | 1021.3 | 601.3 | **740.1** | **INDETERMINATE** (> 685) |
| `solo_w1_p50_ms` | 994.2 | 585.4 | 720.5 | PASS (barely) |

Under the point estimate run9 "passes"; under the calibration's own uncertainty it does not clear. **run9 stays INVALID.** That is the correct outcome — its window's calibration band `[1.380, 1.738]` is itself too wide to decide a 3.29 s question, and the honest reading is "this window could not answer P5", not "the product missed by 41%".

**run8 under the same rule:** `f = 1.000`, band `[0.985, 1.086]`, wall 2.885 → `[2.657, 2.930]`, p50 582.8, solo 537.6 — **PASS at both ends.** The rule ratifies the one window that was taken on a healthy host and refuses the two that were not.

**Consistency check that validates the model** (not just its arithmetic): run8 and run9 normalized agree to **5.5% on wall** (2.885 vs 2.727) and 3.3% on p50, against a **60.5%** raw disagreement. Normalization does not manufacture a pass; it reconstructs the 2026-11-25 answer from a 2026-11-26 measurement.

### 4.3 Runtime cost

9 × ~10 s codegraph ingest ≈ 90 s per window, or **zero marginal cost** if the 3 per-rep codegraph cells are reused plus 6 extra probes (~60 s). Compare: one 3-rep serial window is 4 min 08 s (run9: 06:42:26 → 06:46:34). The calibration is ≤36% of a window, and 0% if the three codegraph cells are reused.

### 4.4 Claims that must be re-stated if this is adopted

Everything that used seconds or milliseconds as an absolute, cross-window claim:

| claim | where | why it must change |
|---|---|---|
| P5, P6, P7 pass/fail for run1–run9 | `docs/research/l1-run{1..9}-*.md`, `l1-equivalence-assessment.md:102–104`, `l1-run4-gate.md` §3.2, `l1-run7-verification.md:45–47` | computed with no calibration; each is a statement about its window |
| run3 `2.65 PASS`, run4 `3.41 FAIL`, run5 `2.69 PASS`, run7 `2.90 PASS` | `l1-equivalence-assessment.md` | run4's FAIL in particular is labelled a W-A code regression; under (b) it must be re-checked, because 3.41/2.885 = 1.18× is inside plausible host drift |
| "protected metrics" list with the 3.29 / 685 / 723 literals | `l1-improvement-wave-plan.md:40`, `l1-next-findings-plan.md:61`, `l1-run4-gate.md` §3.2 | the literals survive, but only as "at `f = 1.00`" |
| run9's "host-attributed" note | `l1-run9-report.md:4,22–24` | becomes a derived result (`f = 1.698`, three pinned binaries) instead of an argument, and the verdict changes from FAIL to INDETERMINATE |
| "run2 band max" as the definition of the thresholds | `l1-improvement-wave-plan.md:40` | must be restated as "run2's worst rep at an uncalibrated window" — the current wording presents a single sample as a specification |
| the 12-cell MENANG/SETARA/KALAH matrix | `final-head-to-head.md`, wave22 | **survives** — same-window ratios cancel `f` (−0.07% vs graphify); only the note about codegraph's 4.8% differential sensitivity is new |
| artifact bytes, peak RSS, hit rates, error/sigkill | everywhere | **survive unchanged** — deterministic, ×1.000–1.007, and deliberately excluded from normalization |

No threshold is moved. 3.29 / 685 / 723 keep their numbers and gain a stated condition: *measured at `f = 1.00` on the run2 host class*.

---

## 5. Exact code touchpoints (listed, not changed)

| # | file:line | symbol | what a (b) implementation touches |
|---|---|---|---|
| 1 | `bench/competitive/runners/l1_baseline.py:68` | `METRICS` | add normalization metadata per metric (`normalize: true` for `ingest_wall_s`, `query_all_p50_ms`, `solo_w1_p50_ms`; `false` for every deterministic metric). Note: P5/P6/P7 are **not in `METRICS` at all** — the absolute gates have no code home today. |
| 2 | `…/l1_baseline.py:34` | `RUNNER_VERSION = "l1-baseline.v1"` | bump (`l1-baseline.v2`) when rows gain a `calibration` block; ledger rows are keyed by this and old/new rows must not be mixed. |
| 3 | `…/l1_baseline.py:179` | `run_timed()` | already the correct primitive (`wall_s`, `cpu_s` from `RUSAGE_CHILDREN`, raw streams, digests); the calibration cell reuses it unchanged. |
| 4 | `…/l1_baseline.py:457` | `run_cell()` | write `row["calibration"] = {ref, samples:[…], f, f_lo}`; call the probe at the 3 pre-registered positions. |
| 5 | `…/l1_baseline.py:585` | `metric_value()` | accept `f` (or add `normalized_value(row, metric)`), returning `None` when `f` is missing — fail closed rather than falling back to raw. |
| 6 | `…/l1_baseline.py:611` | `pairwise_verdict()` | tolerance currently `max(band_a, band_b)/2` = within-window band only (§2.5); must take the between-window/calibration uncertainty and the 4.8% codegraph differential into account. |
| 7 | `…/l1_baseline.py:631` | `score_ledgers()` | compute `f`, `f_lo` per window; emit `median`, `median_normalized`, `n_reps`, `f`, `f_lo` per metric. |
| 8 | `…/l1_baseline.py:119` / `:101` | `median_band()`, `nearest_rank_p50()` | unchanged; a `robust_ratio_estimate()` helper belongs beside them. |
| 9 | `…/l1_baseline.py:985` | `contamination_snapshot()` | currently `ps` + blocklist `("pytest","graphify watch","codegraph daemon")` at one instant. Add `loadavg`, `/proc/stat` steal delta and `/proc/pressure/cpu` — the signals that would have shown the 07:02 pytest. It cannot see the host-side co-tenant; say so in the returned dict. |
| 10 | `…/l1_baseline.py:1018`–`1027` | `cmd_run()` / `_ensure_wave6(bench_root)` | the per-run freeze is written to the **shared** `L1/wave6/` and overwritten each run (run8's tree digest is already lost). Move to `run_dir/wave6/` — required for any cross-window code comparison. |
| 11 | `…/l1_baseline.py:1112` / `:1154` | `render_parsial_md()`, `cmd_report()` | add `raw | f | normalized` columns; refuse to render a normalized column when `f` is absent. |
| 12 | `bench/competitive/host_admission.py:235` | `observe_host()` | natural home for `throughput_band()`: today it gates only static resources and explicitly claims nothing about timing. The module docstring's "unknown is a failure" rule is the right precedent for an unmeasured `f`. |
| 13 | `bench/serve/run.py:45,303,332` + `tests/test_serve_gates.py:250–303` | `REFERENCE_READ_P50_MS`, `factor`, `p95 < TARGET * factor` | **the in-repo precedent to copy**, including its documented pitfall (solo probe blind to contention) and its clamp `SPEED_FACTOR_MIN/MAX`. |
| 14 | `tests/competitive/test_l1_baseline.py:91,142` (25 tests) | `test_pairwise_noise_band_widens_tolerance`, `test_score_ledgers_reconciliation` | need calibration fixtures; plus new tests for `f > 2.50` refusal, missing-`f` fail-closed, and `f_lo`-based gating. |
| 15 | `docs/research/l1-run4-gate.md` §3.2, `l1-improvement-wave-plan.md:40`, `l1-next-findings-plan.md:61` | prose only | the thresholds live **only** here — there is no executable gate for P5/P6/P7 to edit. Until #1 exists, "the gate" is a convention applied by hand in each verification doc. |

---

## 6. Honest conclusion

**This host cannot certify absolute wall-clock gates.** Not "cannot today" — cannot, as a class of claim:

1. The gate thresholds were derived as the worst rep of one uncalibrated window, so they carry a ~16% false-fail rate against ordinary sampling noise on a *stationary* host, before any host drift.
2. The host drifts 1.6–1.95× in CPU seconds on byte-identical inputs, uniformly across unrelated runtimes, with every deterministic metric flat. That is a per-cycle penalty, so the CPU-second inflation is real and not a scheduling artefact.
3. No counter inside this guest witnesses the cause: `steal` 0 for 2.3 days, no `cpu.max`, no `cpufreq`, no thermal zone, `ps` blind to host-side co-tenants. `ps`-based contamination (`contamination_snapshot`) reported `clean: true` for a window that was 1.62× slow — it is structurally incapable of seeing this.
4. Therefore an absolute "≤ 3.29 s" verdict on this host is a statement about the window, and the only way to make it a statement about the product is to divide by a same-window reference — which converts it into a *reference-equivalent* claim, i.e. not an absolute one.

What can be certified here, honestly:

- **deterministic metrics** — artifact bytes, peak RSS, hit rates, error/sigkill (×1.000–1.007 across a 1.62× host swing);
- **same-window pairwise comparisons, per opponent** — `f` cancels (−0.07% drift vs graphify), which is why the 12-cell matrix stands and P5/P6/P7 do not;
- **reference-equivalent timing** at a stated `f`, with the calibration rows and their uncertainty attached, and with the pessimistic end of `f` required to clear the threshold.

And the residual limit that must be written into any claim: reference-equivalence is only as good as the calibrator's sensitivity profile. Codegraph and KYC differ by 4.8% in host sensitivity; a workload whose bottleneck is different from codegraph's would carry a different residual, and this host offers no second, independent instrument to detect that. A future run should treat `f` from codegraph and `f` from graphify as two estimators (run9: 1.698 and 1.619, agreeing to 4.9%) and refuse to certify when they disagree by more than 10% — a cross-check that costs nothing because both cells are already measured.

---

## 7. Reproduction

```bash
cd /root/know-your-context

# §1.1 probe statistics (24 rows, 0 in_band)
.venv/bin/python -c "
import json,statistics as st
r=[json.loads(l) for l in open('.cache/competitive-acquisition/benchmarks/L1/run9/host-throughput-gate.jsonl') if l.startswith('{')]
print(len(r), sum(x['in_band'] for x in r))
print('kyc_cpu', min(x['kyc_cpu'] for x in r), st.median([x['kyc_cpu'] for x in r]), max(x['kyc_cpu'] for x in r))"

# §1.2–1.3 window table (medians from ledgers, run8 vs run9)
.venv/bin/python -c "
import json,statistics as st
for run in ('run8','run9'):
    for p in ('kyc','graphify','codegraph'):
        rows=[json.loads(l) for l in open(f'.cache/competitive-acquisition/benchmarks/L1/{run}/ledger-{p}.jsonl')]
        print(run,p,'cpu',round(st.median([r['ingest']['cpu_s'] for r in rows]),3),
              'wall',round(st.median([r['ingest']['wall_s'] for r in rows]),3))"

# §2.2 live re-measurement of the exact run9 ingest argv (2 reps, fresh stores)
#   argv + cwd are in run9/ledger-kyc.jsonl -> ingest.argv ; cwd = stores/kyc/rep1

# §2.3 host facts
grep -E '^(cpu |btime)' /proc/stat; cat /proc/pressure/cpu; cat /proc/loadavg
ls /sys/devices/system/cpu/cpu0/cpufreq/ 2>&1 | head -1   # No such file -> frequency unobservable
cat /sys/class/thermal/thermal_zone*/temp 2>&1 | head -1   # unobservable
cat /sys/fs/cgroup/cpu.max 2>&1                            # absent -> no quota throttling
```

No commit. Only this file was written.