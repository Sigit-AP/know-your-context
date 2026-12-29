"""Deterministic, provenance-first materialization of explicit corpus sources."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any


class MaterializationError(ValueError):
    """Raised when sources cannot satisfy an honest corpus level."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _loc(data: bytes) -> int:
    return len(data.splitlines())


def _commit(path: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return "not-a-git-source"
    value = result.stdout.strip()
    return value if len(value) == 40 else "not-a-git-source"


def _archive_files(path: Path) -> list[tuple[str, bytes]]:
    found: list[tuple[str, bytes]] = []
    try:
        if tarfile.is_tarfile(path):
            with tarfile.open(path) as archive:
                for member in archive.getmembers():
                    if member.isfile():
                        name = PurePosixPath(member.name)
                        if name.is_absolute() or ".." in name.parts:
                            raise MaterializationError(f"unsafe archive path: {member.name}")
                        handle = archive.extractfile(member)
                        if handle is None:
                            raise MaterializationError(f"unreadable archive member: {member.name}")
                        found.append((name.as_posix(), handle.read()))
            return found
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                for member in archive.infolist():
                    if member.is_dir():
                        continue
                    name = PurePosixPath(member.filename)
                    if name.is_absolute() or ".." in name.parts:
                        raise MaterializationError(f"unsafe archive path: {member.filename}")
                    found.append((name.as_posix(), archive.read(member)))
            return found
    except (OSError, tarfile.TarError, zipfile.BadZipFile) as exc:
        raise MaterializationError(f"cannot read archive {path}: {exc}") from exc
    raise MaterializationError(f"unsupported source archive: {path}")


def _padding(data: bytes) -> bool:
    lines = [line.strip() for line in data.decode("utf-8", errors="replace").splitlines() if line.strip()]
    return len(lines) >= 3 and len(set(lines)) == 1


def materialize_corpus(
    level: str,
    sources: list[str | os.PathLike[str]],
    destination: str | os.PathLike[str],
    *,
    requirements: dict[str, int],
    admission_mode: str = "exact",
) -> dict[str, Any]:
    """Copy explicit directory/archive sources and atomically publish a manifest.

    Requirements are exact by default. ``lower_bound`` records the requested
    minimums separately from the observed exact totals and never claims exact
    target equality.  The destination is untouched until every source and
    invariant has passed.
    """
    if not level or not sources or set(requirements) != {"file_count", "loc", "bytes"}:
        raise MaterializationError("explicit level requirements are required")
    if admission_mode not in {"exact", "lower_bound"}:
        raise MaterializationError(f"unsupported admission mode: {admission_mode}")
    if not all(
        isinstance(value, int) and not isinstance(value, bool) and value >= 0
        for value in requirements.values()
    ):
        raise MaterializationError("requirements must be non-negative integers")
    paths = [Path(item).resolve() for item in sources]
    if len(set(paths)) != len(paths):
        raise MaterializationError("duplicate source path")
    entries: list[dict[str, Any]] = []
    source_records: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    seen_hashes: set[str] = set()
    for source in paths:
        if source.is_dir():
            files = [
                (p.relative_to(source).as_posix(), p.read_bytes())
                for p in sorted(source.rglob("*"))
                if p.is_file()
            ]
            source_hash = None
            commit = _commit(source)
        elif source.is_file():
            files = _archive_files(source)
            source_hash = _sha256(source.read_bytes())
            commit = "not-a-git-source"
        else:
            raise MaterializationError(f"missing source: {source}")
        listed: list[dict[str, Any]] = []
        for relative, data in sorted(files):
            if not data:
                raise MaterializationError(f"empty file: {relative}")
            digest = _sha256(data)
            if digest in seen_hashes:
                raise MaterializationError(f"duplicate file content: {relative}")
            if _padding(data):
                raise MaterializationError(f"padding file: {relative}")
            target_name = relative if len(paths) == 1 else f"{source.name}/{relative}"
            if target_name in seen_names:
                raise MaterializationError(f"duplicate file path: {target_name}")
            seen_names.add(target_name)
            seen_hashes.add(digest)
            listed.append({"path": target_name, "sha256": digest, "bytes": len(data), "loc": _loc(data)})
            entries.append({"path": target_name, "data": data, "sha256": digest, "bytes": len(data), "loc": _loc(data)})
        source_records.append({"path": str(source), "commit": commit, "sha256": source_hash, "files": listed})
    entries.sort(key=lambda item: item["path"])
    totals = {
        "file_count": len(entries),
        "loc": sum(item["loc"] for item in entries),
        "bytes": sum(item["bytes"] for item in entries),
    }
    if admission_mode == "exact" and totals != requirements:
        raise MaterializationError(f"requirements not met: expected {requirements}, observed {totals}")
    if admission_mode == "lower_bound" and any(totals[key] < requirements[key] for key in requirements):
        raise MaterializationError(f"minimum requirements not met: minimum {requirements}, observed {totals}")
    manifest: dict[str, Any] = {
        "schema": "competitive-corpus-manifest.v1", "level": level,
        "sources": source_records, "files": [{k: v for k, v in item.items() if k != "data"} for item in entries],
        "totals": totals, "requirements": requirements, "admission_mode": admission_mode,
        "exact": admission_mode == "exact",
    }
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging:
        stage = Path(staging) / destination.name
        for item in entries:
            target = stage / item["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(item["data"])
        (stage / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        if destination.exists():
            shutil.rmtree(destination)
        os.replace(stage, destination)
    return manifest
