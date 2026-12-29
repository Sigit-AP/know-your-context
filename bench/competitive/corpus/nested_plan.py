"""Planning-only nested whole-file selection from caller-reviewed eligible metadata.

No file I/O, materialization, eligibility decision, or admission is performed.
Hash/size/LOC claims must be independently verified against real bytes later.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any

_TOTALS = ("file_count", "loc", "bytes")
_FIELDS = ("source_id", "path", "sha256", "bytes", "loc")
_LEVELS = ("L1", "L2", "L3", "L4", "L5", "L6")


def plan_nested(
    eligible_files: Iterable[Mapping[str, Any]],
    requirements: Mapping[str, Mapping[str, int]],
) -> dict[str, Any]:
    """Extend canonical unique prefixes across explicitly requested L1–L6 levels.

    Records require source_id, path, lowercase sha256, positive bytes and
    nonnegative LOC (raw newline count). Additional fields are not propagated.
    Requirements contain exactly file_count/loc/bytes nonnegative integer minima.
    Whole-file overshoot is allowed; this is not a size-optimal allocator.
    All requested levels are reported even when capacity is insufficient.
    ``PLANNED`` means metadata minima satisfied, never admitted/materialized.
    """
    if not isinstance(requirements, Mapping) or not requirements or any(
        level not in _LEVELS for level in requirements
    ):
        raise ValueError("explicit L1–L6 requirements are required")
    minima = {}
    for level, raw in requirements.items():
        if not isinstance(raw, Mapping) or set(raw) != set(_TOTALS) or any(
            type(raw[key]) is not int or raw[key] < 0 for key in _TOTALS
        ):
            raise ValueError("requirements must contain nonnegative integer totals")
        minima[level] = {key: raw[key] for key in _TOTALS}

    candidates = []
    for raw in eligible_files:
        if not isinstance(raw, Mapping) or any(key not in raw for key in _FIELDS):
            raise ValueError("file records require source_id, path, sha256, bytes, loc")
        entry = {key: raw[key] for key in _FIELDS}
        if any(not isinstance(entry[key], str) or not entry[key] for key in ("source_id", "path")):
            raise ValueError("source_id and path must be nonempty strings")
        if not isinstance(entry["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
            raise ValueError("sha256 must be lowercase hexadecimal")
        if (
            type(entry["bytes"]) is not int or entry["bytes"] <= 0
            or type(entry["loc"]) is not int or not 0 <= entry["loc"] <= entry["bytes"]
        ):
            raise ValueError("files must be nonempty with valid byte/newline counts")
        candidates.append(entry)

    unique = []
    hashes: dict[str, tuple[int, int]] = {}
    paths: dict[tuple[str, str], str] = {}
    for entry in sorted(candidates, key=lambda f: (f["source_id"], f["path"])):
        identity = (entry["source_id"], entry["path"])
        digest = entry["sha256"]
        counts = (entry["bytes"], entry["loc"])
        if identity in paths and paths[identity] != digest:
            raise ValueError("conflicting content at the same source path")
        paths[identity] = digest
        if digest in hashes:
            if hashes[digest] != counts:
                raise ValueError("conflicting totals for the same content hash")
        else:
            hashes[digest] = counts
            unique.append(entry)

    levels = {}
    actual = dict.fromkeys(_TOTALS, 0)
    selected = []
    for level in _LEVELS:
        if level not in minima:
            continue
        minimum = minima[level]
        while any(actual[key] < minimum[key] for key in _TOTALS) and len(selected) < len(unique):
            entry = unique[len(selected)]
            selected.append(entry)
            actual["file_count"] += 1
            actual["loc"] += entry["loc"]
            actual["bytes"] += entry["bytes"]
        deficits = {key: max(0, minimum[key] - actual[key]) for key in _TOTALS}
        levels[level] = {
            "minimum": minimum,
            "actual": dict(actual),
            "deficits": deficits,
            "exact": actual == minimum,
            "files": [dict(entry) for entry in selected],
            "status": "INSUFFICIENT_CAPACITY" if any(deficits.values()) else "PLANNED",
        }
    return {
        "policy_version": "nested-whole-files.v1",
        "status": "INSUFFICIENT_CAPACITY" if any(
            record["status"] == "INSUFFICIENT_CAPACITY" for record in levels.values()
        ) else "PLANNED",
        "admitted": False,
        "materialized": False,
        "levels": levels,
    }
