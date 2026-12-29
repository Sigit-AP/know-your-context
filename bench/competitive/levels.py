"""Deterministic equal-level workload contracts for the competitive bench.

The contracts are admission gates, not benchmark results.  Every level requires
an independently materialized corpus and an exact query workload; callers must
never replace a failed gate with a smaller or synthetic workload.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class CorpusRequirement:
    file_count: int
    loc: int
    bytes: int
    manifest: str
    materialized: bool = True


@dataclass(frozen=True)
class QueryRequirement:
    total: int
    per_agent: int
    w1: int
    w2: int
    timeout_seconds: int = 120


@dataclass(frozen=True)
class ResourceRequirement:
    physical_cores: int
    ram_bytes: int
    free_disk_bytes: int


@dataclass(frozen=True)
class WorkloadContract:
    level_id: str
    name: str
    corpus: CorpusRequirement
    concurrency: int
    queries: QueryRequirement
    resources: ResourceRequirement
    real_workload: bool = True
    escalation_from: str | None = None
    escalation_step: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def serialize(self) -> str:
        """Return canonical, byte-for-byte stable JSON."""
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))


# Corpus bytes are pinned minimum artifact sizes for admission, not extrapolated
# measurements.  Free disk is a safety reserve, not the corpus size: L1-L4 use
# the proven 1/2/4 GiB floors, while L5/L6 retain the plan's 2x-artifact gate
# and raise it to 8/16 GiB so the new levels cannot admit less headroom than L4.
# L5 and L6 deliberately have complete, materialized requirements rather than
# the old zero-valued "pre-registered" placeholders.
_LEVELS: tuple[WorkloadContract, ...] = (
    WorkloadContract(
        "L1",
        "LOW",
        CorpusRequirement(100, 5843, 400_000, "corpus/L1/manifest.json"),
        1,
        QueryRequirement(10, 10, 6, 4),
        ResourceRequirement(1, 2 * 1024**3, 1 * 1024**3),
    ),
    WorkloadContract(
        "L2",
        "MEDIUM",
        CorpusRequirement(1000, 58295, 4_000_000, "corpus/L2/manifest.json"),
        10,
        QueryRequirement(60, 6, 40, 20),
        ResourceRequirement(2, 4 * 1024**3, 2 * 1024**3),
    ),
    WorkloadContract(
        "L3",
        "HIGH",
        CorpusRequirement(5000, 294082, 20_000_000, "corpus/L3/manifest.json"),
        50,
        QueryRequirement(100, 2, 50, 50),
        ResourceRequirement(4, 8 * 1024**3, 4 * 1024**3),
    ),
    WorkloadContract(
        "L4",
        "SUPER-COMPLEX",
        CorpusRequirement(5137, 2_117_598, 76_800_000, "corpus/L4/manifest.json"),
        50,
        QueryRequirement(100, 2, 50, 50),
        ResourceRequirement(4, 8 * 1024**3, 4 * 1024**3),
    ),
    WorkloadContract(
        "L5",
        "EXTREME-1",
        CorpusRequirement(10274, 4_235_196, 153_600_000, "corpus/L5/manifest.json"),
        100,
        QueryRequirement(200, 2, 100, 100),
        ResourceRequirement(4, 8 * 1024**3, 8 * 1024**3),
        escalation_from="L4",
        escalation_step=1,
    ),
    WorkloadContract(
        "L6",
        "EXTREME-2",
        CorpusRequirement(20548, 8_470_392, 307_200_000, "corpus/L6/manifest.json"),
        200,
        QueryRequirement(400, 2, 200, 200),
        ResourceRequirement(8, 16 * 1024**3, 16 * 1024**3),
        escalation_from="L4",
        escalation_step=2,
    ),
)

LEVELS: tuple[WorkloadContract, ...] = _LEVELS
LEVEL_BY_ID: Mapping[str, WorkloadContract] = {level.level_id: level for level in LEVELS}


def get_level(level_id: str) -> WorkloadContract:
    try:
        return LEVEL_BY_ID[level_id]
    except KeyError as exc:
        raise ValueError(f"unknown workload level: {level_id}") from exc


def serialize_levels() -> str:
    """Serialize all six levels in level order using canonical JSON."""
    return json.dumps([level.to_dict() for level in LEVELS], sort_keys=True, separators=(",", ":"))


def admission_check(level: str | WorkloadContract, observed: Mapping[str, Any]) -> tuple[bool, tuple[str, ...]]:
    """Check exact workload/resource admission; return (admitted, reasons).

    ``observed`` must describe a materialized corpus and host. Missing values
    fail closed.  Values are minimums except query/concurrency, which must be
    exact to preserve equal-level comparisons.
    """
    contract = get_level(level) if isinstance(level, str) else level
    required = {
        "file_count": contract.corpus.file_count,
        "loc": contract.corpus.loc,
        "bytes": contract.corpus.bytes,
        "concurrency": contract.concurrency,
        "query_count": contract.queries.total,
        "physical_cores": contract.resources.physical_cores,
        "ram_bytes": contract.resources.ram_bytes,
        "free_disk_bytes": contract.resources.free_disk_bytes,
    }
    reasons: list[str] = []
    if observed.get("corpus_real") is not True or observed.get("materialized") is not True:
        reasons.append("corpus must be real and materialized")
    for key, minimum in required.items():
        value = observed.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
            reasons.append(f"{key} below contract ({minimum})")
    for key in ("concurrency", "query_count"):
        if observed.get(key) != required[key]:
            reasons.append(f"{key} must equal contract ({required[key]})")
    return not reasons, tuple(reasons)


def escalation_above_l4() -> tuple[WorkloadContract, WorkloadContract]:
    return get_level("L5"), get_level("L6")
