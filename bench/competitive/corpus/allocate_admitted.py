"""Allocate admitted L1-L3 corpora from a pinned local Git inventory.

Allocation is global: candidates are ordered by ``(source_id, path)`` and a
content hash is consumed at most once, reserving levels in L1, L2, L3 order.
Only bytes from the pinned commit are copied; no generated or partial files are
allowed.  The resulting manifest is an executable admission record and can be
used as the ancestor inventory when an external L4 is admitted later.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any


class AllocationError(ValueError):
    """Raised when pinned inventory cannot satisfy an honest allocation."""


_TOTAL_KEYS = ("file_count", "loc", "bytes")
_LEVELS = ("L1", "L2", "L3")


def _git(path: Path, *args: str) -> str:
    try:
        result = subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise AllocationError(f"not a usable Git source: {path}") from exc
    return result.stdout.strip()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _tree_hash(files: list[tuple[str, bytes]]) -> str:
    """Hash canonical Git paths and their committed blob bytes.

    Paths are ordered by their exact UTF-8 byte representation, rather than by
    Path/string comparison.  The digest is intentionally over raw blob bytes.
    """
    digest = hashlib.sha256()
    for relative, data in sorted(files, key=lambda item: os.fsencode(item[0])):
        path_bytes = relative.encode("utf-8", "surrogateescape")
        digest.update(path_bytes)
        digest.update(b"\0")
        digest.update(hashlib.sha256(data).digest())
    return digest.hexdigest()


_HASH256 = re.compile(r"^[0-9a-f]{64}$")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")


def _requirements(value: Any, level: str) -> dict[str, int]:
    if not isinstance(value, dict):
        raise AllocationError(f"requirements missing for {level}")
    raw = value.get("requirements", value.get("minimums", value))
    if isinstance(raw, dict) and all(f"{key}_min" in raw for key in _TOTAL_KEYS):
        raw = {key: raw[f"{key}_min"] for key in _TOTAL_KEYS}
    if not isinstance(raw, dict) or set(raw) != set(_TOTAL_KEYS):
        raise AllocationError(f"requirements for {level} must declare file_count, loc, bytes")
    if any(not isinstance(raw[key], int) or isinstance(raw[key], bool) or raw[key] < 0 for key in _TOTAL_KEYS):
        raise AllocationError(f"requirements for {level} must be non-negative integers")
    return {key: raw[key] for key in _TOTAL_KEYS}


def _inventory(path: str | os.PathLike[str]) -> dict[str, Any]:
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AllocationError(f"invalid source inventory: {path}") from exc
    if not isinstance(document, dict) or not isinstance(document.get("sources"), list):
        raise AllocationError("source inventory must contain sources")
    return document


def _pinned_files(
    source: dict[str, Any],
) -> tuple[Path, str, list[tuple[str, bytes]], list[dict[str, Any]], str]:
    source_id, raw_path, commit = source.get("source_id"), source.get("path"), source.get("commit")
    if not isinstance(source_id, str) or not source_id or not isinstance(raw_path, str) or not isinstance(commit, str):
        raise AllocationError("each source requires source_id, path, and commit")
    if not _COMMIT.fullmatch(commit):
        raise AllocationError(f"invalid commit pin for {source_id}")
    path = Path(raw_path).resolve()
    if _git(path, "rev-parse", "HEAD") != commit:
        raise AllocationError(f"pinned commit mismatch for {source_id}")
    if _git(path, "status", "--porcelain"):
        raise AllocationError(f"pinned commit source is dirty: {source_id}")
    # Keep Git's raw path bytes until hashing.  This also handles valid Git
    # paths which are not decodable as strict UTF-8.  cat-file reads the
    # committed blob directly, including symlinks (whose blob is the link
    # target bytes), never the worktree target.
    listing = subprocess.run(
        ["git", "-C", str(path), "ls-tree", "-r", "-z", commit],
        check=True,
        capture_output=True,
    ).stdout
    files: list[tuple[str, bytes]] = []
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        metadata, raw_name = entry.split(b"\t", 1)
        object_id = metadata.split()[2].decode("ascii")
        data = subprocess.run(
            ["git", "-C", str(path), "cat-file", "blob", object_id], check=True, capture_output=True
        ).stdout
        files.append((os.fsdecode(raw_name), data))
    tree = _tree_hash(files)
    expected = source.get("tree_sha256")
    if expected is not None and (not isinstance(expected, str) or not _HASH256.fullmatch(expected)):
        raise AllocationError(f"invalid tree hash pin for {source_id}")
    if expected is not None and expected != tree:
        raise AllocationError(f"tree hash mismatch for {source_id}")
    # Verify the complete pinned tree, including files excluded from admission.
    rejected = [
        {"source_id": source_id, "path": name, "sha256": _sha(data), "loc": 0, "bytes": 0, "reason": "empty_file"}
        for name, data in files
        if not data
    ]
    return path, source_id, [(name, data) for name, data in files if data], rejected, tree


def validate_source_inventory(inventory_path: str | os.PathLike[str]) -> dict[str, Any]:
    """Recompute every pinned source tree hash without allocating files.

    The report is intentionally non-mutating and reports all sources so an
    operator can correct reviewed pins in one inventory change.  A source is
    ``PASS`` only when its commit, clean status, canonical tree hash, and pin
    format all verify.
    """
    document = _inventory(inventory_path)
    results: list[dict[str, Any]] = []
    for source in document["sources"]:
        if not isinstance(source, dict):
            results.append({"status": "ERROR", "error": "source entry is not an object"})
            continue
        source_id = source.get("source_id")
        try:
            _, _, files, rejected, computed = _pinned_files(source)
            expected = source.get("tree_sha256")
            results.append({
                "source_id": source_id,
                "status": "PASS",
                "commit": source.get("commit"),
                "expected_tree_sha256": expected,
                "computed_tree_sha256": computed,
                "tracked_nonempty_files": len(files),
                "rejected_files": len(rejected),
            })
        except AllocationError as exc:
            # Recompute the hash mismatch separately where possible, so the
            # diagnostic remains useful instead of stopping at the first pin.
            result = {"source_id": source_id, "status": "FAIL", "error": str(exc)}
            try:
                probe = dict(source)
                probe.pop("tree_sha256", None)
                _, _, files, rejected, computed = _pinned_files(probe)
                result.update({
                    "expected_tree_sha256": source.get("tree_sha256"),
                    "computed_tree_sha256": computed,
                    "tracked_nonempty_files": len(files),
                    "rejected_files": len(rejected),
                })
            except AllocationError:
                pass
            results.append(result)
    return {
        "schema": "competitive-corpus-source-validation.v1",
        "inventory": str(inventory_path),
        "status": "PASS" if results and all(r["status"] == "PASS" for r in results) else "FAIL",
        "sources": results,
    }


def allocate_admitted(inventory_path: str | os.PathLike[str], destination: str | os.PathLike[str]) -> dict[str, Any]:
    """Allocate and atomically publish admitted L1-L3 files from pinned sources."""
    document = _inventory(inventory_path)
    requirements_doc = document.get("requirements", document.get("contract"))
    if not isinstance(requirements_doc, dict):
        raise AllocationError("source inventory has no requirements")
    requirements = {level: _requirements(requirements_doc.get(level), level) for level in _LEVELS}
    candidates: list[dict[str, Any]] = []
    revisions: list[dict[str, Any]] = []
    rejected_files: list[dict[str, Any]] = []
    seen_source_ids: set[str] = set()
    for source in document["sources"]:
        if not isinstance(source, dict):
            raise AllocationError("source entries must be objects")
        path, source_id, files, rejected, tree = _pinned_files(source)
        rejected_files.extend(rejected)
        if source_id in seen_source_ids:
            raise AllocationError(f"duplicate source_id: {source_id}")
        seen_source_ids.add(source_id)
        revisions.append(
            {
                "source_id": source_id,
                "kind": "git_commit",
                "revision": source["commit"],
                "verified": True,
                "verification_sha256": tree,
            }
        )
        for relative, data in files:
            candidates.append(
                {
                    "source_id": source_id,
                    "source_path": path,
                    "path": relative,
                    "data": data,
                    "sha256": _sha(data),
                    "bytes": len(data),
                    "loc": data.count(b"\n"),
                }
            )
    candidates.sort(key=lambda item: (item["source_id"].encode("utf-8"), os.fsencode(item["path"])))
    used: set[str] = set()
    levels: list[dict[str, Any]] = []
    for level in _LEVELS:
        selected: list[dict[str, Any]] = []
        totals = {key: 0 for key in _TOTAL_KEYS}
        for candidate in candidates:
            if candidate["sha256"] in used:
                continue
            selected.append(candidate)
            used.add(candidate["sha256"])
            totals["file_count"] += 1
            totals["loc"] += candidate["loc"]
            totals["bytes"] += candidate["bytes"]
            if all(totals[key] >= requirements[level][key] for key in _TOTAL_KEYS):
                break
        if not all(totals[key] >= requirements[level][key] for key in _TOTAL_KEYS):
            raise AllocationError(
                f"{level} minimum requirements not met: required {requirements[level]}, observed {totals}"
            )
        listed = [
            {key: candidate[key] for key in ("source_id", "path", "sha256", "loc", "bytes")} for candidate in selected
        ]
        levels.append(
            {
                "level": level,
                "requirements": requirements[level],
                "actual_totals": totals,
                "files": listed,
                "_selected": selected,
            }
        )
    manifest: dict[str, Any] = {
        "schema": "competitive-corpus-admitted.v1",
        "status": "admitted",
        "admission_mode": "lower_bound",
        "source_revisions": revisions,
        "rejected_files": sorted(rejected_files, key=lambda item: (item["source_id"], item["path"])),
        "content_hashes": [candidate["sha256"] for level in levels for candidate in level["files"]],
        "levels": [{key: value for key, value in level.items() if key != "_selected"} for level in levels],
    }
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / destination.name
        for level in levels:
            for candidate in level["_selected"]:
                relative = (
                    Path(candidate["path"])
                    if len(seen_source_ids) == 1
                    else Path(candidate["source_id"]) / candidate["path"]
                )
                target = stage / level["level"] / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(candidate["data"])
        (stage / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        if destination.exists():
            shutil.rmtree(destination)
        os.replace(stage, destination)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate pins or allocate admitted L1-L3 corpus files.")
    parser.add_argument("inventory", type=Path)
    parser.add_argument("destination", type=Path, nargs="?")
    parser.add_argument("--validate", action="store_true", help="validate every source pin without allocating")
    args = parser.parse_args(argv)
    try:
        if args.validate:
            report = validate_source_inventory(args.inventory)
            print(json.dumps(report, sort_keys=True, indent=2))
            return 0 if report["status"] == "PASS" else 2
        else:
            if args.destination is None:
                parser.error("destination is required unless --validate is used")
            allocate_admitted(args.inventory, args.destination)
    except AllocationError as exc:
        parser.error(str(exc))
    return 0


__all__ = ["AllocationError", "allocate_admitted", "main", "validate_source_inventory"]


if __name__ == "__main__":
    raise SystemExit(main())
