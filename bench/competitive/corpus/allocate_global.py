"""Deterministic, L4-first global corpus allocation and publication.

The planner treats whole files as the unit of allocation.  L4 (and explicitly
requested escalations) are reserved before the residual L1-L3 pass; no failed
plan is materialized.  Inputs are pinned Git repositories and every published
manifest carries measured totals, provenance, and content/tree hashes.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any


class AllocationError(ValueError):
    """The inventory or an allocation/publication gate is invalid."""


_TOTALS = ("file_count", "loc", "bytes")
_LEVEL_ORDER = ("L4", "L3", "L2", "L1", "L5", "L6")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _git(path: Path, *args: str) -> str:
    try:
        return subprocess.run(
            ["git", "-C", str(path), *args], check=True, capture_output=True, text=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise AllocationError(f"not a usable pinned Git source: {path}") from exc


def _req(value: Any, level: str) -> dict[str, int]:
    if isinstance(value, dict):
        value = value.get("requirements", value.get("minimums", value))
    if not isinstance(value, dict):
        raise AllocationError(f"requirements missing for {level}")
    if all(f"{k}_min" in value for k in _TOTALS):
        value = {k: value[f"{k}_min"] for k in _TOTALS}
    if set(value) != set(_TOTALS) or any(
        not isinstance(value[k], int) or isinstance(value[k], bool) or value[k] < 0 for k in _TOTALS
    ):
        raise AllocationError(f"requirements for {level} must contain non-negative totals")
    return {k: value[k] for k in _TOTALS}


def _inventory(path: str | os.PathLike[str]) -> dict[str, Any]:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AllocationError(f"invalid inventory: {path}") from exc
    if not isinstance(doc, dict) or not isinstance(doc.get("sources"), list):
        raise AllocationError("inventory must contain sources")
    return doc


def _source_files(source: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    sid, raw, commit = source.get("source_id"), source.get("path"), source.get("commit")
    if not isinstance(sid, str) or not sid or not isinstance(raw, str) or not isinstance(commit, str):
        raise AllocationError("each source requires source_id, path, and commit")
    path = Path(raw).resolve()
    if _git(path, "rev-parse", "HEAD") != commit or _git(path, "status", "--porcelain"):
        raise AllocationError(f"pinned commit is changed or dirty: {sid}")
    names = _git(path, "ls-tree", "-r", "--name-only", commit).splitlines()
    files: list[dict[str, Any]] = []
    for name in names:
        try:
            data = subprocess.run(
                ["git", "-C", str(path), "show", f"{commit}:{name}"], check=True, capture_output=True
            ).stdout
        except (OSError, subprocess.CalledProcessError) as exc:
            raise AllocationError(f"cannot read pinned file {sid}:{name}") from exc
        if not data:
            continue
        files.append(
            {
                "source_id": sid,
                "source_path": str(path),
                "commit": commit,
                "path": name,
                "sha256": _sha(data),
                "loc": data.count(b"\n"),
                "bytes": len(data),
                "data": data,
            }
        )
    return files, {"source_id": sid, "kind": "git_commit", "revision": commit, "path": str(path), "verified": True}


def _actual(files: list[dict[str, Any]]) -> dict[str, int]:
    return {"file_count": len(files), "loc": sum(x["loc"] for x in files), "bytes": sum(x["bytes"] for x in files)}


def _passes(actual: dict[str, int], minimum: dict[str, int]) -> bool:
    return all(actual[k] >= minimum[k] for k in _TOTALS)


def _deficits(actual: dict[str, int], minimum: dict[str, int]) -> dict[str, int]:
    return {k: max(0, minimum[k] - actual[k]) for k in _TOTALS if actual[k] < minimum[k]}


def _tree_hash(files: list[dict[str, Any]]) -> str:
    rows = [{k: f[k] for k in ("source_id", "path", "sha256", "loc", "bytes")} for f in files]
    return _sha(_canonical(sorted(rows, key=lambda x: (x["source_id"], x["path"]))))


def _level_record(
    level: str,
    minimum: dict[str, int],
    files: list[dict[str, Any]],
    *,
    status: str,
    deficits: dict[str, int] | None = None,
) -> dict[str, Any]:
    public = [{k: f[k] for k in ("source_id", "path", "sha256", "loc", "bytes")} for f in files]
    actual = _actual(files)
    return {
        "level": level,
        "status": status,
        "minimum": minimum,
        "actual": actual,
        "exact": actual == minimum,
        "lower_bound": True,
        "deficits": deficits or {},
        "files": public,
        "selected_content_hashes": sorted(f["sha256"] for f in files),
        "tree_hash": _tree_hash(files),
    }


def plan_global_allocation(
    inventory_path: str | os.PathLike[str], *, requested_levels: tuple[str, ...] = ("L1", "L2", "L3", "L4")
) -> dict[str, Any]:
    """Plan an L4-first allocation; return a non-admitted report on shortage."""
    doc = _inventory(inventory_path)
    requirements_doc = doc.get("requirements", doc.get("contract", {}))
    requirements = {level: _req(requirements_doc.get(level), level) for level in set(requested_levels)}
    requested = tuple(dict.fromkeys(requested_levels))
    if any(level not in _LEVEL_ORDER for level in requested):
        raise AllocationError("unknown requested level")
    if "L4" not in requested:
        raise AllocationError("L4 must be requested and reserved first")
    candidates: list[dict[str, Any]] = []
    revisions: list[dict[str, Any]] = []
    seen: set[str] = set()
    for source in doc["sources"]:
        if not isinstance(source, dict):
            raise AllocationError("source entries must be objects")
        files, revision = _source_files(source)
        if revision["source_id"] in seen:
            raise AllocationError(f"duplicate source_id: {revision['source_id']}")
        seen.add(revision["source_id"])
        revisions.append(revision)
        candidates.extend(files)
    # Keep the lexicographically first provenance representative of duplicate bytes.
    candidates.sort(key=lambda f: (f["source_id"], f["path"]))
    unique, aliases, hashes = [], [], set()
    for f in candidates:
        if f["sha256"] in hashes:
            aliases.append(
                {
                    "source_id": f["source_id"],
                    "path": f["path"],
                    "sha256": f["sha256"],
                    "retained": next(x["path"] for x in unique if x["sha256"] == f["sha256"]),
                }
            )
        else:
            hashes.add(f["sha256"])
            unique.append(f)

    remaining = list(unique)
    records: dict[str, dict[str, Any]] = {}
    # Protected levels are allocated before residual levels. L5/L6 are never inferred.
    protected = [level for level in ("L4", "L5", "L6") if level in requested]
    for level in protected + [x for x in ("L3", "L2", "L1") if x in requested]:
        minimum = requirements[level]
        selected: list[dict[str, Any]] = []
        totals = {k: 0 for k in _TOTALS}
        for candidate in remaining:
            selected.append(candidate)
            remaining.remove(candidate)
            totals["file_count"] += 1
            totals["loc"] += candidate["loc"]
            totals["bytes"] += candidate["bytes"]
            if _passes(totals, minimum):
                break
        status = (
            "ADMITTED"
            if _passes(totals, minimum)
            else ("INSUFFICIENT_UNIQUE_CAPACITY" if level in ("L4", "L5", "L6") else "INSUFFICIENT_RESIDUAL_CAPACITY")
        )
        deficits = _deficits(totals, minimum)
        # An escalation is only available when its reservation leaves enough
        # unique capacity for the rest of the requested global contract.  Do
        # not let a tiny fixture minimum make L5/L6 appear admitted while the
        # same unique pool cannot complete L1-L3.
        if status == "ADMITTED" and level in ("L5", "L6"):
            lower_minimum = {
                key: sum(
                    requirements[lower][key]
                    for lower in requested
                    if lower in ("L1", "L2", "L3")
                )
                for key in _TOTALS
            }
            lower_deficits = _deficits(_actual(remaining), lower_minimum)
            if lower_deficits:
                status = "INSUFFICIENT_UNIQUE_CAPACITY"
                deficits = lower_deficits
        records[level] = _level_record(level, minimum, selected, status=status, deficits=deficits)
        if status != "ADMITTED":
            break

    # L4/L5/L6 shortage is a hard refusal; no lower level can consume its evidence.
    admitted = all(records.get(level, {}).get("status") == "ADMITTED" for level in requested)
    residual = _actual(remaining)
    remaining_min = {
        k: sum(requirements[level][k] for level in requested if level in ("L1", "L2", "L3") and level not in records)
        for k in _TOTALS
    }
    report = {
        "available_after_protected": residual,
        "remaining_minima": remaining_min,
        "residual_deficits": _deficits(residual, remaining_min),
        "status": "ADMITTED" if admitted else "BLOCKED",
        "levels": records,
        "source_revisions": revisions,
        "excluded_duplicate_aliases": aliases,
        "policy_version": doc.get("policy_version", "global-l4-first.v1"),
    }
    if admitted:
        selected_hashes = sorted(h for level in records.values() for h in level["selected_content_hashes"])
        report["global_uniqueness_hash"] = _sha(_canonical(selected_hashes))
        report["allocation_run_id"] = _sha(
            _canonical({"requirements": requirements, "levels": records, "sources": revisions})
        )
        report["manifest_hash"] = _sha(_canonical(report))
    return report


def materialize_global_allocation(plan: dict[str, Any], destination: str | os.PathLike[str]) -> dict[str, Any]:
    """Verify and atomically publish one complete admitted generation."""
    if plan.get("status") != "ADMITTED":
        raise AllocationError("cannot materialize a non-admitted generation")
    levels = plan.get("levels", {})
    if set(levels) != set(plan.get("levels", {})) or any(x.get("status") != "ADMITTED" for x in levels.values()):
        raise AllocationError("generation is incomplete")
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / destination.name
        for level, record in sorted(levels.items()):
            for entry in record["files"]:
                source = next(x for x in plan["source_revisions"] if x["source_id"] == entry["source_id"])
                data = subprocess.run(
                    ["git", "-C", source["path"], "show", f"{source['revision']}:{entry['path']}"],
                    check=True,
                    capture_output=True,
                ).stdout
                if _sha(data) != entry["sha256"] or len(data) != entry["bytes"] or data.count(b"\n") != entry["loc"]:
                    raise AllocationError("pinned file hash or totals changed")
                target = stage / level / entry["source_id"] / entry["path"]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        manifest = dict(plan)
        manifest["manifest_hash"] = _sha(_canonical({k: v for k, v in manifest.items() if k != "manifest_hash"}))
        (stage / "manifest.json").write_bytes(_canonical(manifest) + b"\n")
        backup = Path(temp) / "previous"
        if destination.exists():
            os.replace(destination, backup)
        try:
            os.replace(stage, destination)
        except BaseException:
            if backup.exists():
                os.replace(backup, destination)
            raise
        if backup.exists():
            shutil.rmtree(backup)
    return manifest


allocate_global = plan_global_allocation
__all__ = ["AllocationError", "allocate_global", "plan_global_allocation", "materialize_global_allocation"]
