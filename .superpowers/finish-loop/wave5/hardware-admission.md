# Hardware admission — which bench levels are measurable on this host

Scope: `bench/competitive/levels.py` L1–L6 `ResourceRequirement` gates vs. this
host's measured resources. Diagnostic only. No contract, corpus, README, or
STATE.md was edited; no benchmark ran.

- Repo: `/root/know-your-context`, HEAD `4064f32`
- Probe: `bench/competitive/host_admission.py` (new), tests `tests/competitive/test_host_admission.py`
- Machine-readable evidence: `.superpowers/finish-loop/wave5/host-admission.json`
- Verdict: **L1 host-admissible. L2–L6 host-blocked.** Full level admission is
  *not* claimed for L1 either — a host probe cannot observe corpus
  materialization or the exact workload, so L1 is also blocked in the full
  `admission_check` sense (and separately blocked by corpus capacity, per
  `STATE.md`).

## 1. Per-level verdict for THIS host

Recomputed from `/proc/meminfo`, `/sys/devices/system/cpu/*/topology`,
`os.statvfs`, `/proc/cpuinfo`, `lscpu`, `free -b` — nothing hardcoded.

| level | cores obs/req | RAM obs/req (GiB) | disk obs/req (GiB) | host gate | first failing reason |
|---|---|---|---|---|---|
| L1 | 2 / 1 | 3.8196 / 2 | 91.68 / 1 | **True** | — |
| L2 | 2 / 2 | 3.8196 / 4 | 91.68 / 2 | False | `ram_bytes below contract (4294967296)` |
| L3 | 2 / 4 | 3.8196 / 8 | 91.68 / 4 | False | `physical_cores below contract (4)` |
| L4 | 2 / 4 | 3.8196 / 8 | 91.68 / 4 | False | `physical_cores below contract (4)` |
| L5 | 2 / 4 | 3.8196 / 8 | 91.68 / 8 | False | `physical_cores below contract (4)` |
| L6 | 2 / 8 | 3.8196 / 16 | 91.68 / 16 | False | `physical_cores below contract (8)` |

Exact bytes: cores 2; RAM 4,101,312,512; disk 98,445,242,368
(`f_bavail * f_frsize`; `f_bfree` is 105,277,501,440 because 6,832,259,072 B of
root-reserved blocks are not writable by a normal process).

Every non-L1 level fails on **more than one** signal, except L2 which fails on
RAM alone. Disk is never the binding constraint:

| level | failing signals |
|---|---|
| L2 | `ram_bytes` only (cores 2/2 and disk 91.68/2 both pass) |
| L3 | `physical_cores`, `ram_bytes` |
| L4 | `physical_cores`, `ram_bytes` |
| L5 | `physical_cores`, `ram_bytes` (disk 91.68 ≥ 8 passes) |
| L6 | `physical_cores`, `ram_bytes` (disk 91.68 ≥ 16 passes) |

So only **one** gate on this host is a RAM-only failure (L2); L3–L6 fail on
cores as well, and no level fails on disk.

## 2. How the repo actually observes the three values

`admission_check()` is the *only* comparison implementation and it takes an
already-collected mapping — it does not probe anything itself. Nothing in the
tree calls it with real host values yet; the resource producers are separate:

| file:line | symbol | what it emits | agrees with the contract? |
|---|---|---|---|
| `bench/competitive/levels.py:137` | `admission_check` | compares a caller-supplied mapping, fails closed on missing/non-int/bool | **is** the contract |
| `bench/competitive/preflight/kyc.py:216-227` | `_hardware` | `cpu_count=os.cpu_count()`, `ram_bytes=SC_PHYS_PAGES*SC_PAGE_SIZE`, `disk_free_bytes=shutil.disk_usage().free` | RAM: **total** (matches). Disk: **unprivileged free** (matches). Cores: **logical**, and emitted under `cpu_count` — **no `physical_cores` key at all**, so its output cannot be passed to `admission_check` unchanged |
| `bench/final_manifest.py:82` | hardware block | `cpu_count=os.cpu_count()`, `mem_total_bytes` from `MemTotal` | RAM total (matches, different name). Cores **logical** |
| `src/know_your_context/hardware/probe.py:348` | `probe_cpu_count` | affinity-first *usable* CPU count | informational; not an admission gate |
| `src/know_your_context/hardware/tiers.py:162` | `select_tier` | cores + **MemAvailable** (2560 MiB floor) | a *different* gate: available RAM, for product tiering, not competitive admission |

Three findings, in order of severity:

1. **`kyc.py::_hardware` cannot feed `admission_check`.** It emits `cpu_count`,
   not `physical_cores`. Passing its output to `admission_check` yields
   `physical_cores below contract` for every level — fail-closed (safe) but
   wrong in the other direction: it would reject a genuinely 8-core host. This
   is a naming/shape gap, not a fail-open hole.
2. **Two call sites report logical cores.** `os.cpu_count()` counts SMT threads
   and, on Linux ≥3.14, is *not* affinity-aware, so it can overstate usable CPUs
   too. Verified here: under `taskset -c 0`, `os.cpu_count()` = 2 while
   `os.sched_getaffinity(0)` and `os.process_cpu_count()` = 1. On a 4-core
   /8-thread laptop, `os.cpu_count()` = 8 → would report 8 "cores" against a
   `physical_cores` gate. That is the direction that matters (over-admission).
3. **`ram_bytes` is total RAM at every site** — `MemTotal` (procfs) or
   `SC_PHYS_PAGES*SC_PAGE_SIZE` (sysconf), which are the same quantity.
   Confirmed equal here: 4,101,312,512 both ways. `tiers.py` uses
   `MemAvailable`, but that is the product's own tiering, not this contract.

The new probe therefore reads its own signals: physical cores from sysfs
`(physical_package_id, core_id)` with `/proc/cpuinfo` fallback, `MemTotal`, and
`f_bavail*f_frsize`, then hands exactly those three keys to `admission_check` so
there is still one comparison implementation.

## 3. Is the L2 4 GiB floor satisfiable by any 4 GB-class host? **No.**

Arithmetic, on this host's own numbers:

- Nominal 4 GiB of DRAM           = 4,294,967,296 B
- Observed `MemTotal`             = 4,101,312,512 B (3.8196 GiB)
- L2 floor                        = 4,294,967,296 B
- **Shortfall = 193,654,784 B = 184.7 MiB = 4.51 % of nominal**

Why this is structural, not a quirk of this VM. From `dmesg`:

- e820 highest physical address = 5,368,709,120 B (5.000 GiB address space)
- sum of e820 `usable` ranges   = 4,293,971,968 B (3.9991 GiB) — the PCI/ACPI
  hole at `0xc0000000–0xffffffff` (1.00 GiB) is already carved out below 4 GiB
- `MemTotal`                    = 4,101,312,512 B
- kernel retains                = 192,659,456 B (183.7 MiB) of e820-usable for
  its own image, page tables and slab (`Memory: … 339480K reserved`)

So `MemTotal < installed capacity` on every real machine: firmware maps a hole
below 4 GiB and the kernel then reserves on top of what remains. Since L2's
floor is exactly `4 * 1024**3` and the gate compares `MemTotal`, **a host with
exactly 4 GiB installed can never clear L2**, whatever the probe does.

Minimum installed capacity that clears L2, at reserve rate *r*:
`4 GiB / (1 - r)`.

| reserve r | installed DRAM needed |
|---|---|
| 0.5 % | 4,316,550,046 B = 4.020 GiB |
| 1 % | 4,338,350,804 B = 4.040 GiB |
| 2 % | 4,382,619,690 B = 4.082 GiB |
| 3 % | 4,427,801,336 B = 4.124 GiB |
| **4.51 % (this host)** | **4,497,818,930 B = 4.189 GiB** |
| 5 % | 4,521,018,206 B = 4.211 GiB |
| 8 % | 4,668,442,713 B = 4.348 GiB |

Conclusion: the L2 4 GiB floor is **unsatisfiable by construction on 4 GB
hardware** and requires ≥ ~4.2 GiB installed — in practice an 8 GB machine.
This is a *contract* observation, not a defect in the probe, and it is pinned by
`test_l2_ram_floor_is_unsatisfiable_on_nominal_4gib_hardware`, which fails if
the floor ever drops to a value a 4 GiB host could report.

It is also not merely academic here: `STATE.md` already records L2 as the
largest level the *corpus* can support (L3+ is short 367 files). So L2 is the
one level where the corpus is ready and only the RAM gate stands in the way.

### Proposal (not implemented — required by the boundary)

Do **not** lower the minimum silently. If L2 is meant to be reachable on a
4 GB-class machine, the contract needs an explicit, reviewed decision on one of:

1. **Re-baseline L2 `ram_bytes` to a measured floor**, e.g. `3584 * 1024**2`
   (3.5 GiB) — comfortably below any 4 GiB host's `MemTotal` (~3.82 GiB here)
   while still excluding 2 GiB hosts. Cheap, but changes the published contract
   and every pinned `serialized_sha256`/`requirements_sha256` in
   `canonical-inventory.json`, so it needs a generation bump.
2. **State intent in the contract**: keep 4 GiB and document that L2 means
   "≥8 GB installed class", i.e. admission is by *installed* capacity, not
   `MemTotal`. This requires the probe to add a firmware-reserve allowance,
   which is a new (and more easily gamed) concept — not recommended.
3. **Keep the gate and record L2 as not measurable on this host** (the honest
   option, and the one this report's verdict already reflects).

Recommendation: option 1 with a generation bump, or option 3. Never option 2.

## 4. Physical vs. logical cores

**What `levels.py` intends: physical.** The field is literally
`ResourceRequirement.physical_cores` (`levels.py:35`), the docstring at
`levels.py:60-65` describes the resource floors as proven minima for real
work, and `docs/plans/finish-1-performance-hardware.md:56` requires the host
profile to record *"physical/logical CPUs"* as separate facts. The contract is
unambiguous.

**Does this host pass L3/L4 if logical cores are counted instead?** No —
because on this host logical == physical == 2.

- `lscpu`: 2 sockets × 1 core × 1 thread = 2 CPUs; `Thread(s) per core: 1`
- sysfs: `cpu0` → pkg 0/core 0, `cpu1` → pkg 2/core 0, `thread_siblings_list`
  is `0` and `1` respectively (each CPU is its own sibling group)
- `os.cpu_count()` = 2, `sched_getaffinity` = 2, `/proc/cpuinfo` unique
  (physical id, core id) pairs = 2

There is no SMT on this host, so the logical interpretation is worth **zero**
extra cores here. L3/L4 would still fail on cores (2 < 4) *and* on RAM
(3.82 < 8 GiB). The distinction matters for other hosts, not this one: a
4-core/8-thread machine would pass a logical-counted L3/L4 core gate while a
physical-counted one would not, and that is exactly the over-admission the
physical reading prevents.

## 5. Fail-closed behaviour (what the probe does with bad input)

`admission_check` already rejects `None`, non-`int`, and `bool`. The probe adds:

- **Unmeasurable cores** (no sysfs topology, no cpuinfo ids) → `None` → rejected;
  never silently falls back to logical count.
- **Missing `MemTotal`** → `None`. `SC_PHYS_PAGES` is a cross-check, but a
  zero/absent sysconf stays unmeasurable rather than becoming 0 bytes.
- **`MemAvailable`** is recorded but never substituted for the gate: it moves
  with page cache, so two probes of the same host would disagree.
- **Disk** uses `f_bavail`, not `f_bfree`, so root-reserved blocks cannot make
  a full filesystem look free.
- Every verdict carries `level_admitted: null` /
  `"NOT_CLAIMED_BY_HOST_PROBE"`: a host probe never asserts full level
  admission, because it cannot observe corpus or workload.

## 6. Bottom line

- **L1 is the only level whose host gate passes**, and it is measured, not
  assumed.
- **L2 fails by 184.7 MiB**, and the 4 GiB floor cannot be met by any 4 GB
  machine — an arithmetic fact, not a measurement error.
- **L3–L6 fail on physical cores** (2 vs 4/8) and on RAM; a logical-core
  reading changes nothing on this host.
- **Disk is never the binding constraint** (91.68 GiB free vs ≤16 GiB required).
- Practical consequence: this host can host-gate **L1 only**. L2's blocker is
  the contract floor, not the machine; L3+ is blocked by hardware *and*, per
  `STATE.md`, by corpus capacity.

## Verification

```
.venv/bin/python -m pytest tests/competitive/test_host_admission.py -q
21 passed in 0.69s

.venv/bin/python -m pytest tests/competitive/ -q -k 'host_admission or levels or canonical_inventory'
95 passed, 326 deselected in 1.49s

.venv/bin/ruff check bench/competitive/host_admission.py tests/competitive/test_host_admission.py
All checks passed!   (exit 0)
```
