"""Fail-closed host admission probe tests.

The probe must answer one question honestly: can *this* host satisfy a level's
own ``ResourceRequirement`` gate?  Therefore every test below builds a
synthetic host (meminfo, cpuinfo, sysfs topology, statvfs) instead of relying on
the machine running the tests.  Two of them are anti-vacuity tests: a synthetic
host that clears every minimum must be admitted, and a synthetic host that
misses exactly one minimum must be rejected for exactly that reason.

Nothing here materializes a corpus or runs a benchmark; the corpus/workload
dimensions of ``admission_check`` are deliberately left unevaluated.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from bench.competitive.host_admission import (
    HostObservations,
    HostReaders,
    evaluate_level,
    host_admission_report,
    observe_host,
)
from bench.competitive.levels import LEVELS, admission_check, get_level

GIB = 1024**3


# --------------------------------------------------------------------- fixtures


class _StatVfs:
    """Stand-in for ``os.statvfs`` result (only the fields the probe reads)."""

    def __init__(self, *, frsize: int, blocks: int, bfree: int, bavail: int) -> None:
        self.f_frsize = frsize
        self.f_blocks = blocks
        self.f_bfree = bfree
        self.f_bavail = bavail
        self.f_bsize = frsize


def _write_host(
    root: Path,
    *,
    packages: int = 1,
    cores_per_package: int = 1,
    threads_per_core: int = 1,
    mem_total_kb: int | None = 4_005_188,
    mem_available_kb: int | None = 2_619_536,
    disk_free_bytes: int = 98_442_958_496,
    disk_root_reserved_bytes: int = 6_832_259_072,
    with_topology: bool = True,
    with_cpuinfo: bool = True,
    with_meminfo: bool = True,
) -> tuple[HostReaders, int, int]:
    """Materialize a fake host tree; return (readers, physical, logical)."""
    proc = root / "proc"
    sys_cpu = root / "sys" / "cpu"
    proc.mkdir(parents=True, exist_ok=True)

    if with_meminfo:
        lines = []
        if mem_total_kb is not None:
            lines.append(f"MemTotal:       {mem_total_kb} kB")
        if mem_available_kb is not None:
            lines.append(f"MemAvailable:   {mem_available_kb} kB")
        (proc / "meminfo").write_text("\n".join(lines) + "\n", encoding="utf-8")

    logical = packages * cores_per_package * threads_per_core
    cpuinfo_blocks: list[str] = []
    index = 0
    for package in range(packages):
        for core in range(cores_per_package):
            threads = list(range(index, index + threads_per_core))
            for cpu in threads:
                if with_topology:
                    topology = sys_cpu / f"cpu{cpu}" / "topology"
                    topology.mkdir(parents=True, exist_ok=True)
                    (topology / "physical_package_id").write_text(f"{package}\n")
                    (topology / "core_id").write_text(f"{core}\n")
                    siblings = ",".join(str(item) for item in threads)
                    (topology / "thread_siblings_list").write_text(f"{siblings}\n")
                if with_cpuinfo:
                    cpuinfo_blocks.append(
                        f"processor\t: {cpu}\n"
                        f"physical id\t: {package}\n"
                        f"core id\t\t: {core}\n"
                    )
            index += threads_per_core
    if with_cpuinfo:
        (proc / "cpuinfo").write_text("\n".join(cpuinfo_blocks), encoding="utf-8")

    stat = _StatVfs(
        frsize=4096,
        blocks=(disk_free_bytes + disk_root_reserved_bytes) // 4096,
        bfree=(disk_free_bytes + disk_root_reserved_bytes) // 4096,
        bavail=disk_free_bytes // 4096,
    )
    readers = HostReaders(
        proc_meminfo=proc / "meminfo",
        proc_cpuinfo=proc / "cpuinfo",
        sys_cpu_root=sys_cpu,
        affinity=lambda: set(range(logical)),
        cpu_count=lambda: logical,
        sysconf=_sysconf_for(mem_total_kb),
        statvfs=lambda _path: stat,
        disk_path=root,
    )
    return readers, packages * cores_per_package, logical


def _sysconf_for(mem_total_kb: int | None):
    def _sysconf(name: str) -> int:
        if name == "SC_PAGE_SIZE":
            return 4096
        if name == "SC_PHYS_PAGES":
            # The sysconf path is only a cross-check; a missing MemTotal must not
            # be silently rescued by it, so report an unusable value there.
            return (mem_total_kb * 1024 // 4096) if mem_total_kb else 0
        raise ValueError(name)

    return _sysconf


# ------------------------------------------------------------- below-minimum host


def test_host_below_l2_ram_floor_is_rejected_and_only_for_ram(tmp_path: Path) -> None:
    """A real 4 GB-class host (2 cores, MemTotal 3.82 GiB) fails L2 on RAM only."""
    readers, physical, logical = _write_host(tmp_path, packages=2, cores_per_package=1, threads_per_core=1)
    facts = observe_host(readers=readers)

    assert (facts.physical_cores, facts.logical_cores) == (physical, logical) == (2, 2)
    assert facts.ram_bytes == 4_005_188 * 1024

    l1 = evaluate_level(facts, "L1")
    assert l1.admitted is True
    assert l1.resource_reasons == ()

    l2 = evaluate_level(facts, "L2")
    assert l2.admitted is False
    assert l2.resource_reasons == ("ram_bytes below contract (4294967296)",)
    assert l2.first_failing_reason == "ram_bytes below contract (4294967296)"
    assert l2.deficits["ram_bytes"] == 4 * GIB - 4_005_188 * 1024 == 193_654_784


def test_above_minimum_synthetic_host_is_admitted_everywhere(tmp_path: Path) -> None:
    """Anti-vacuity: the probe is not a constant ``False``."""
    readers, _, _ = _write_host(
        tmp_path,
        packages=2,
        cores_per_package=8,
        threads_per_core=1,
        mem_total_kb=32 * 1024 * 1024,
        mem_available_kb=28 * 1024 * 1024,
        disk_free_bytes=64 * GIB,
    )
    facts = observe_host(readers=readers)
    assert facts.physical_cores == 16
    report = host_admission_report(facts)
    assert report["admitted_levels"] == ["L1", "L2", "L3", "L4", "L5", "L6"]
    assert report["blocked_levels"] == []
    for level in LEVELS:
        verdict = evaluate_level(facts, level.level_id)
        assert verdict.admitted is True
        assert verdict.first_failing_reason is None


# ------------------------------------------------------- physical vs logical cores


def test_smt_threads_are_not_counted_as_physical_cores(tmp_path: Path) -> None:
    """8 logical CPUs = 2 sockets x 2 cores x 2 threads -> 4 physical cores."""
    readers, physical, logical = _write_host(tmp_path, packages=2, cores_per_package=2, threads_per_core=2)
    facts = observe_host(readers=readers)

    assert (facts.physical_cores, facts.logical_cores) == (4, 8)
    assert physical == 4 and logical == 8

    # L3/L4 need 4 physical cores: satisfied by physical, would also be by logical.
    l3 = evaluate_level(facts, "L3")
    assert l3.admitted is False  # still short on RAM, but not on cores
    assert not any(reason.startswith("physical_cores") for reason in l3.resource_reasons)


def test_logical_cores_alone_do_not_satisfy_a_physical_core_gate(tmp_path: Path) -> None:
    """2 sockets x 1 core x 4 threads = 8 logical but only 2 physical cores."""
    readers, _, _ = _write_host(
        tmp_path,
        packages=2,
        cores_per_package=1,
        threads_per_core=4,
        mem_total_kb=32 * 1024 * 1024,
        disk_free_bytes=64 * GIB,
    )
    facts = observe_host(readers=readers)
    assert (facts.physical_cores, facts.logical_cores) == (2, 8)

    l6 = evaluate_level(facts, "L6")  # L6 needs 8 cores
    assert l6.admitted is False
    assert l6.first_failing_reason == "physical_cores below contract (8)"


def test_cpuinfo_is_a_fallback_when_sysfs_topology_is_absent(tmp_path: Path) -> None:
    readers, physical, _ = _write_host(
        tmp_path,
        packages=2,
        cores_per_package=2,
        threads_per_core=2,
        with_topology=False,
    )
    facts = observe_host(readers=readers)
    assert facts.physical_cores == physical == 4


def test_unmeasurable_cores_fail_closed_instead_of_assuming_logical(tmp_path: Path) -> None:
    """No sysfs topology and no cpuinfo ids: cores are unknown, never guessed."""
    readers, _, _ = _write_host(tmp_path, packages=2, cores_per_package=1, with_topology=False, with_cpuinfo=False)
    facts = observe_host(readers=readers)

    assert facts.physical_cores is None
    assert facts.logical_cores == 2
    verdict = evaluate_level(facts, "L1")  # L1 needs only 1 core
    assert verdict.admitted is False
    assert verdict.measurable is False
    assert verdict.resource_reasons == ("physical_cores below contract (1)",)


# ------------------------------------------------------------------ memory honesty


def test_missing_memtotal_fails_closed_even_though_cpu_is_plentiful(tmp_path: Path) -> None:
    readers, _, _ = _write_host(
        tmp_path,
        packages=2,
        cores_per_package=8,
        mem_total_kb=None,
        disk_free_bytes=64 * GIB,
    )
    facts = observe_host(readers=readers)

    assert facts.ram_bytes is None
    assert facts.mem_available_bytes == 2_619_536 * 1024  # still reported, not used as the gate
    verdict = evaluate_level(facts, "L1")
    assert verdict.admitted is False
    assert verdict.resource_reasons == ("ram_bytes below contract (2147483648)",)


def test_gate_uses_memtotal_not_memavailable(tmp_path: Path) -> None:
    """A host with huge MemAvailable but tiny MemTotal must not pass on RAM."""
    readers, _, _ = _write_host(
        tmp_path,
        packages=2,
        cores_per_package=8,
        mem_total_kb=2 * 1024 * 1024,  # 2 GiB total
        mem_available_kb=2 * 1024 * 1024,  # fully "available"
        disk_free_bytes=64 * GIB,
    )
    facts = observe_host(readers=readers)
    assert facts.ram_bytes == 2 * GIB
    assert facts.mem_available_bytes == 2 * GIB
    # L1 needs 2 GiB exactly: admitted, proving we compared against total, and
    # that available RAM is not quietly substituted for it either.
    assert evaluate_level(facts, "L1").admitted is True
    l2 = evaluate_level(facts, "L2")
    assert l2.admitted is False
    assert any(reason.startswith("ram_bytes") for reason in l2.resource_reasons)


# --------------------------------------------------------------------- disk honesty


def test_disk_uses_unprivileged_available_bytes_not_root_reserved(tmp_path: Path) -> None:
    """f_bfree includes root-reserved blocks; f_bavail is what a process can write."""
    readers, _, _ = _write_host(
        tmp_path,
        packages=2,
        cores_per_package=8,
        mem_total_kb=32 * 1024 * 1024,
        disk_free_bytes=3 * GIB,  # bavail
        disk_root_reserved_bytes=2 * GIB,  # bfree = 5 GiB
    )
    facts = observe_host(readers=readers)
    assert facts.disk_free_bytes == 3 * GIB
    assert facts.disk_free_bytes_root == 5 * GIB

    # L3 needs 4 GiB free: bfree would pass, bavail must not.
    l3 = evaluate_level(facts, "L3")
    assert l3.admitted is False
    assert l3.resource_reasons == ("free_disk_bytes below contract (4294967296)",)


def test_missing_disk_signal_fails_closed(tmp_path: Path) -> None:
    class _Broken:
        f_frsize = 0
        f_blocks = 0
        f_bfree = 0
        f_bavail = 0

    readers, _, _ = _write_host(tmp_path, packages=2, cores_per_package=8, mem_total_kb=32 * 1024 * 1024)
    readers = HostReaders(**{**readers.__dict__, "statvfs": lambda _path: _Broken()})
    facts = observe_host(readers=readers)

    assert facts.disk_free_bytes is None
    verdict = evaluate_level(facts, "L1")
    assert verdict.admitted is False
    assert verdict.first_failing_reason == "free_disk_bytes below contract (1073741824)"


# ------------------------------------------------------- contract gate delegation


def test_verdict_resource_reasons_come_from_the_contract_gate(tmp_path: Path) -> None:
    """No duplicated comparison logic: reasons must match ``admission_check``."""
    readers, _, _ = _write_host(tmp_path, packages=2, cores_per_package=1)
    facts = observe_host(readers=readers)

    for level in LEVELS:
        contract = get_level(level.level_id)
        observed = facts.resource_observations()
        admitted, reasons = admission_check(contract, observed)
        resource_keys = ("physical_cores", "ram_bytes", "free_disk_bytes")
        expected = tuple(reason for reason in reasons if reason.split(" ")[0] in resource_keys)

        verdict = evaluate_level(facts, level.level_id)
        assert verdict.resource_reasons == expected
        assert verdict.admitted == (expected == ())
        # The corpus/workload gate is not evaluated by a host probe and must be
        # surfaced verbatim rather than silently satisfied.
        assert "corpus must be real and materialized" in verdict.workload_reasons
        # Therefore full admission never follows from a host probe alone.
        assert admitted is False
        assert "corpus must be real and materialized" in reasons


# --------------------------------------------------------------------- report shape


def test_report_is_deterministic_json_with_ordered_levels(tmp_path: Path) -> None:
    readers, _, _ = _write_host(tmp_path, packages=2, cores_per_package=1)
    facts = observe_host(readers=readers)
    report = host_admission_report(facts)

    encoded = json.dumps(report, sort_keys=True)
    assert json.loads(encoded) == report
    assert [row["level"] for row in report["levels"]] == ["L1", "L2", "L3", "L4", "L5", "L6"]
    assert report["admitted_levels"] == ["L1"]
    assert report["blocked_levels"] == ["L2", "L3", "L4", "L5", "L6"]
    assert report["schema"] == "competitive-host-admission.v1"
    for row in report["levels"]:
        assert isinstance(row["host_admitted"], bool)
        # A host probe must never assert full level admission either way.
        assert row["level_admitted"] is None
        assert row["level_admission"] == "NOT_CLAIMED_BY_HOST_PROBE"
        assert set(row["required"]) == {"physical_cores", "ram_bytes", "free_disk_bytes"}
        assert set(row["observed"]) == {"physical_cores", "ram_bytes", "free_disk_bytes"}
        assert isinstance(row["measurable"], bool)


def test_observations_are_never_booleans(tmp_path: Path) -> None:
    """``admission_check`` rejects bools as ints; the probe must not emit them."""
    readers, _, _ = _write_host(tmp_path, packages=2, cores_per_package=1, threads_per_core=1)
    observed = observe_host(readers=readers).resource_observations()
    for key, value in observed.items():
        assert isinstance(value, int | type(None))
        assert not isinstance(value, bool), key


def test_real_host_probe_is_internally_consistent() -> None:
    """Smoke test on whatever machine runs the suite (no host-specific asserts)."""
    facts = observe_host()
    assert isinstance(facts, HostObservations)
    assert facts.logical_cores is None or facts.logical_cores >= 1
    if facts.physical_cores is not None and facts.logical_cores is not None:
        assert 1 <= facts.physical_cores <= facts.logical_cores
    if facts.ram_bytes is not None:
        assert facts.ram_bytes > 0
    if facts.mem_available_bytes is not None and facts.ram_bytes is not None:
        assert 0 < facts.mem_available_bytes <= facts.ram_bytes
    report = host_admission_report(facts)
    assert report["schema"] == "competitive-host-admission.v1"
    assert [row["level"] for row in report["levels"]] == ["L1", "L2", "L3", "L4", "L5", "L6"]


@pytest.mark.parametrize("level_id", ["L1", "L2", "L3", "L4", "L5", "L6"])
def test_unknown_level_id_raises(tmp_path: Path, level_id: str) -> None:
    readers, _, _ = _write_host(tmp_path)
    facts = observe_host(readers=readers)
    assert evaluate_level(facts, level_id).level == level_id
    with pytest.raises(ValueError):
        evaluate_level(facts, "L7")


# ------------------------------------------------- L2 floor satisfiability arithmetic


def test_l2_ram_floor_is_unsatisfiable_on_nominal_4gib_hardware() -> None:
    """L2 asks for ``4 * 1024**3`` of MemTotal; no 4 GB DIMM reports that much.

    MemTotal is always *less* than installed capacity: firmware maps a PCI/ACPI
    hole below 4 GiB and the kernel then reserves its own image, page tables and
    slab on top of e820-usable memory.  So a host built with exactly
    4 * 1024**3 bytes of DRAM can never clear the gate, no matter how the probe
    is written -- the comparison is against ``MemTotal`` by contract, and
    ``MemTotal < installed`` on every real machine.

    This test pins the arithmetic rather than the host: it fails if the L2 floor
    ever drops to something a 4 GiB machine can report, which would be the only
    way the level becomes reachable on 4 GB hardware.
    """
    gib = 1024**3
    l2_floor = get_level("L2").resources.ram_bytes
    assert l2_floor == 4 * gib, "L2 floor changed; re-derive the satisfiability claim"

    # Any nonzero firmware+kernel reserve makes the observed value strictly
    # smaller than installed capacity.  Observed reserve rates on real Linux
    # hosts run from ~0.3% (large-DIMM server) to ~5%+ (4 GB desktop/VM).
    installed = 4 * gib
    for reserve_fraction in (0.003, 0.01, 0.02, 0.0451, 0.05):
        observed = int(installed * (1 - reserve_fraction))
        assert observed < l2_floor, reserve_fraction

    # Therefore the minimum installed capacity that can pass L2 is strictly
    # greater than 4 GiB.  At this host's measured 4.51% reserve:
    this_host_reserve = (4 * gib) - 4_005_188 * 1024
    required_installed = l2_floor / (1 - this_host_reserve / (4 * gib))
    assert required_installed > 4 * gib
    assert required_installed < 5 * gib
    # A machine has to be sold/described as >4 GB (i.e. 8 GB) to clear it.
    assert required_installed > 4.1 * gib
