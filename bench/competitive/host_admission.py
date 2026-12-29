"""Fail-closed host admission probe for the competitive bench contracts.

The bench may only run a level on a host that clears that level's own
``ResourceRequirement`` gate.  This module measures the three host signals the
contract names -- physical cores, RAM, free disk -- and hands them to
``levels.admission_check`` so there is exactly one comparison implementation.

Design rules, all of them deliberate:

* **Physical, not logical, cores.**  ``ResourceRequirement.physical_cores`` is
  named for physical cores and the plan (``docs/plans/finish-1-performance-
  hardware.md``) requires the host profile to record *physical/logical* CPUs
  separately.  SMT siblings are therefore collapsed via sysfs
  ``(physical_package_id, core_id)``, with ``/proc/cpuinfo`` as the fallback.
* **Total RAM, not available RAM.**  ``ram_bytes`` is compared against
  ``MemTotal``.  ``MemAvailable`` is recorded for context but is never
  substituted: it moves with page cache and would make admission
  non-deterministic between two probes of the same machine.
* **Unprivileged free disk.**  ``f_bavail`` (what a process may actually write)
  is the gate; ``f_bfree`` (which includes root-reserved blocks) is only
  reported.
* **Unknown is a failure, never a guess.**  Any signal that cannot be measured
  is ``None``; ``admission_check`` already rejects non-int values, so an
  unmeasurable host is rejected exactly like a too-small one.

This module never materializes a corpus, never runs a benchmark, and never
claims workload admission -- a host probe cannot observe ``corpus_real``,
``materialized``, file/LOC counts, concurrency or query counts.  Those reasons
are surfaced verbatim as ``workload_reasons`` so a caller cannot mistake
"host is big enough" for "level is admitted".
"""
from __future__ import annotations

import argparse
import json
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .levels import LEVELS, WorkloadContract, admission_check, get_level

SCHEMA = "competitive-host-admission.v1"

#: The three signals the contract gates on.  Order is contract order and is
#: preserved in every reason tuple and table row.
RESOURCE_KEYS: tuple[str, ...] = ("physical_cores", "ram_bytes", "free_disk_bytes")

#: Contract key -> ``HostObservations`` attribute.  Kept explicit because the
#: contract's name for free disk is ``free_disk_bytes`` while the measurement is
#: a filesystem ``statvfs`` value; renaming either one silently would hide a
#: mismatch from ``admission_check``.
_FIELD_BY_KEY: Mapping[str, str] = {
    "physical_cores": "physical_cores",
    "ram_bytes": "ram_bytes",
    "free_disk_bytes": "disk_free_bytes",
}


_KIB = 1024


def _default_affinity() -> set[int]:
    try:
        return set(os.sched_getaffinity(0))
    except (AttributeError, NotImplementedError, OSError):  # pragma: no cover - platform dependent
        return set()


@dataclass(frozen=True)
class HostReaders:
    """Injectable I/O surface so tests can describe a host that is not this one."""

    proc_meminfo: Path = Path("/proc/meminfo")
    proc_cpuinfo: Path = Path("/proc/cpuinfo")
    sys_cpu_root: Path = Path("/sys/devices/system/cpu")
    disk_path: Path = Path(".")
    sysconf: Callable[[str], int] = os.sysconf
    statvfs: Callable[[Any], Any] = os.statvfs
    cpu_count: Callable[[], int | None] = os.cpu_count
    affinity: Callable[[], set[int]] = _default_affinity


@dataclass(frozen=True)
class HostObservations:
    """Measured host facts.  ``None`` means "could not be measured"."""

    physical_cores: int | None
    logical_cores: int | None
    ram_bytes: int | None
    mem_available_bytes: int | None
    disk_free_bytes: int | None
    disk_free_bytes_root: int | None
    disk_path: str
    sources: Mapping[str, str] = field(default_factory=dict)
    notes: tuple[str, ...] = ()

    def resource_observations(self) -> dict[str, Any]:
        """The three contract keys, and nothing else.

        Corpus/workload keys are intentionally absent: a host probe has no
        evidence for them, and ``admission_check`` must keep failing closed on
        their absence.
        """
        return {key: getattr(self, _FIELD_BY_KEY[key]) for key in RESOURCE_KEYS}

    def is_fully_measured(self) -> bool:
        return all(isinstance(getattr(self, _FIELD_BY_KEY[key]), int) for key in RESOURCE_KEYS)

    def to_dict(self) -> dict[str, Any]:
        return {
            "physical_cores": self.physical_cores,
            "logical_cores": self.logical_cores,
            "ram_bytes": self.ram_bytes,
            "mem_available_bytes": self.mem_available_bytes,
            "disk_free_bytes": self.disk_free_bytes,
            "disk_free_bytes_root": self.disk_free_bytes_root,
            "disk_path": self.disk_path,
            "sources": dict(self.sources),
            "notes": list(self.notes),
        }


@dataclass(frozen=True)
class LevelVerdict:
    """Per-level host verdict.

    ``admitted`` is the *resource* gate only.  A host probe cannot observe
    corpus materialization or the exact query/concurrency workload, so it never
    claims full level admission; ``to_dict`` publishes that explicitly as
    ``level_admitted: null`` (not ``false``, which would read as a measured
    rejection).
    """

    level: str
    admitted: bool
    measurable: bool
    first_failing_reason: str | None
    resource_reasons: tuple[str, ...]
    workload_reasons: tuple[str, ...]
    required: Mapping[str, int]
    observed: Mapping[str, int | None]
    deficits: Mapping[str, int | None]

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "host_admitted": self.admitted,
            "level_admitted": None,
            "level_admission": "NOT_CLAIMED_BY_HOST_PROBE",
            "measurable": self.measurable,
            "first_failing_reason": self.first_failing_reason,
            "resource_reasons": [*self.resource_reasons],
            "workload_reasons": [*self.workload_reasons],
            "required": dict(self.required),
            "observed": dict(self.observed),
            "deficits": dict(self.deficits),
        }


# ------------------------------------------------------------------- observation


def _read_meminfo(path: Path) -> tuple[dict[str, int], str | None]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {}, f"meminfo unreadable ({exc.__class__.__name__})"
    fields: dict[str, int] = {}
    for line in text.splitlines():
        key, _, rest = line.partition(":")
        parts = rest.split()
        if not parts:
            continue
        try:
            fields[key.strip()] = int(parts[0])
        except ValueError:
            continue
    return fields, None


def _read_cpuinfo_pairs(path: Path) -> set[tuple[int, int]]:
    """Collapse ``/proc/cpuinfo`` blocks to unique (physical id, core id)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return set()
    pairs: set[tuple[int, int]] = set()
    package: int | None = None
    core: int | None = None
    have_blocks = False
    for line in [*text.splitlines(), ""]:
        if not line.strip():
            if package is not None and core is not None:
                pairs.add((package, core))
                have_blocks = True
            package = core = None
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip()
        if key in {"physical id", "core id"}:
            try:
                number = int(value)
            except ValueError:
                continue
            if key == "physical id":
                package = number
            else:
                core = number
    if not have_blocks:
        return set()
    return pairs


def _read_sysfs_pairs(sys_cpu_root: Path) -> set[tuple[int, int]]:
    """Collapse sysfs CPU dirs to unique (package, core) pairs."""
    pairs: set[tuple[int, int]] = set()
    try:
        entries = sorted(sys_cpu_root.glob("cpu[0-9]*"))
    except OSError:
        return set()
    for entry in entries:
        topology = entry / "topology"
        try:
            package = int((topology / "physical_package_id").read_text().strip())
            core = int((topology / "core_id").read_text().strip())
        except (OSError, ValueError):
            continue
        pairs.add((package, core))
    return pairs


def observe_host(readers: HostReaders | None = None) -> HostObservations:
    """Measure physical cores, total RAM, and unprivileged free disk."""
    readers = readers or HostReaders()
    notes: list[str] = []
    sources: dict[str, str] = {}

    # ------------------------------------------------------------------ cores
    physical: int | None = None
    pairs = _read_sysfs_pairs(readers.sys_cpu_root)
    if pairs:
        physical = len(pairs)
        sources["physical_cores"] = "sysfs:topology/(physical_package_id,core_id)"
    else:
        pairs = _read_cpuinfo_pairs(readers.proc_cpuinfo)
        if pairs:
            physical = len(pairs)
            sources["physical_cores"] = "procfs:cpuinfo/(physical id,core id)"
        else:
            notes.append("physical core topology unmeasurable (no sysfs topology, no cpuinfo ids)")

    logical: int | None = None
    affinity = readers.affinity()
    if affinity:
        logical = len(affinity)
        sources["logical_cores"] = "sched_getaffinity"
    else:
        counted = readers.cpu_count()
        if isinstance(counted, int) and not isinstance(counted, bool) and counted > 0:
            logical = counted
            sources["logical_cores"] = "os.cpu_count"
        else:
            notes.append("logical CPU count unmeasurable")

    # -------------------------------------------------------------------- ram
    meminfo, error = _read_meminfo(readers.proc_meminfo)
    if error:
        notes.append(error)
    total_kb = meminfo.get("MemTotal")
    ram_bytes: int | None = (total_kb * _KIB) if isinstance(total_kb, int) and total_kb > 0 else None
    if ram_bytes is None:
        # Cross-check only: sysconf's SC_PHYS_PAGES is the same quantity, but a
        # zero/absent value must stay unmeasurable rather than become 0 bytes.
        try:
            pages = readers.sysconf("SC_PHYS_PAGES")
            page_size = readers.sysconf("SC_PAGE_SIZE")
        except (OSError, ValueError):
            pages = page_size = 0
        if isinstance(pages, int) and isinstance(page_size, int) and pages > 0 and page_size > 0:
            ram_bytes = pages * page_size
            sources["ram_bytes"] = "sysconf:SC_PHYS_PAGES*SC_PAGE_SIZE"
            notes.append("MemTotal absent; RAM taken from sysconf cross-check")
        else:
            notes.append("total RAM unmeasurable (no MemTotal, no usable sysconf)")
    else:
        sources["ram_bytes"] = "procfs:meminfo/MemTotal"

    available_kb = meminfo.get("MemAvailable")
    mem_available: int | None = (
        available_kb * _KIB if isinstance(available_kb, int) and available_kb > 0 else None
    )
    if mem_available is None:
        notes.append("MemAvailable absent; available RAM not reported (never used as the gate)")

    # ------------------------------------------------------------------- disk
    disk_path = str(readers.disk_path)
    disk_free: int | None = None
    disk_free_root: int | None = None
    try:
        stat = readers.statvfs(disk_path)
        frsize = int(stat.f_frsize)
        bavail = int(stat.f_bavail)
        bfree = int(stat.f_bfree)
        blocks = int(stat.f_blocks)
    except (OSError, ValueError, AttributeError) as exc:
        notes.append(f"statvfs failed on {disk_path} ({exc.__class__.__name__})")
    else:
        if frsize > 0 and blocks > 0:
            disk_free = bavail * frsize
            disk_free_root = bfree * frsize
            sources["disk_free_bytes"] = "statvfs:f_bavail*f_frsize"
        else:
            notes.append(f"statvfs returned an unusable filesystem on {disk_path}")

    return HostObservations(
        physical_cores=physical,
        logical_cores=logical,
        ram_bytes=ram_bytes,
        mem_available_bytes=mem_available,
        disk_free_bytes=disk_free,
        disk_free_bytes_root=disk_free_root,
        disk_path=disk_path,
        sources=sources,
        notes=tuple(notes),
    )


# --------------------------------------------------------------------- verdicts


def _requirement(contract: WorkloadContract) -> dict[str, int]:
    return {
        "physical_cores": contract.resources.physical_cores,
        "ram_bytes": contract.resources.ram_bytes,
        "free_disk_bytes": contract.resources.free_disk_bytes,
    }


def evaluate_level(facts: HostObservations, level: str | WorkloadContract) -> LevelVerdict:
    """Compare one host against one level using ``admission_check`` itself."""
    contract = get_level(level) if isinstance(level, str) else level
    observed = facts.resource_observations()

    # Deliberately feed only the three resource keys: the corpus/workload gate
    # must fail closed rather than be faked by a probe that cannot observe it.
    _admitted, reasons = admission_check(contract, observed)
    resource_reasons = tuple(
        reason for reason in reasons if reason.split(" ", 1)[0] in RESOURCE_KEYS
    )
    workload_reasons = tuple(
        reason for reason in reasons if reason.split(" ", 1)[0] not in RESOURCE_KEYS
    )

    required = _requirement(contract)
    deficits: dict[str, int | None] = {}
    for key, minimum in required.items():
        value = observed.get(key)
        deficits[key] = minimum - value if isinstance(value, int) and value < minimum else (
            None if not isinstance(value, int) else 0
        )

    return LevelVerdict(
        level=contract.level_id,
        admitted=not resource_reasons,
        measurable=facts.is_fully_measured(),
        first_failing_reason=resource_reasons[0] if resource_reasons else None,
        resource_reasons=resource_reasons,
        workload_reasons=workload_reasons,
        required=required,
        observed=observed,
        deficits=deficits,
    )


def host_admission_report(facts: HostObservations | None = None) -> dict[str, Any]:
    """Machine-readable verdict for every contract level on this host."""
    facts = facts or observe_host()
    verdicts = [evaluate_level(facts, contract.level_id) for contract in LEVELS]
    return {
        "schema": SCHEMA,
        "host": facts.to_dict(),
        "levels": [verdict.to_dict() for verdict in verdicts],
        "admitted_levels": [v.level for v in verdicts if v.admitted],
        "blocked_levels": [v.level for v in verdicts if not v.admitted],
        "unmeasurable_host": not facts.is_fully_measured(),
        "notes": [
            *facts.notes,
            "verdicts cover host resources only; corpus/workload admission is never claimed here",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report host admission per contract level; runs no benchmark.")
    parser.add_argument("--disk-path", type=Path, default=Path.cwd())
    parser.add_argument("--json", action="store_true", help="emit the full report instead of a table")
    args = parser.parse_args(argv)

    facts = observe_host(HostReaders(disk_path=args.disk_path))
    report = host_admission_report(facts)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0

    header = f"{'lvl':<4}{'cores obs/req':>15}{'ram GiB obs/req':>20}{'disk GiB obs/req':>21}  "
    print(f"{header}{'host gate':<10}first failing reason")
    for row in report["levels"]:
        required = row["required"]
        observed = row["observed"]

        def _count(value: int | None) -> str:
            return "?" if value is None else str(value)

        def _gib(value: int | None) -> str:
            return "?" if value is None else f"{value / 1024**3:.2f}"

        print(
            f"{row['level']:<4}"
            f"{(_count(observed['physical_cores']) + '/' + str(required['physical_cores'])):>15}"
            f"{(_gib(observed['ram_bytes']) + '/' + _gib(required['ram_bytes'])):>20}"
            f"{(_gib(observed['free_disk_bytes']) + '/' + _gib(required['free_disk_bytes'])):>21}"
            f"  {str(row['host_admitted']):<10}{row['first_failing_reason'] or '-'}"
        )
    print(f"host-admitted: {', '.join(report['admitted_levels']) or 'none'}")
    print(f"host-blocked:  {', '.join(report['blocked_levels']) or 'none'}")
    print("full level admission is never claimed here: corpus + exact workload are unobserved by a host probe")
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI entry
    raise SystemExit(main())
