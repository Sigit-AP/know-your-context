"""Honest per-file ``loc`` backfill for already-decided eligible records.

The wave-1 Graphify and CodeGraph eligibility artifacts carry ``sha256`` and
``bytes`` per file but no ``loc``, so the nested corpus planner can only be fed
Headroom metadata. This module re-reads the committed blobs of the pinned
source for the paths those artifacts already mark eligible and adds
``loc = data.count(b"\\n")`` together with a real-bytes re-verification of the
claimed ``sha256`` and ``bytes``.

Scope and honesty boundaries:

* Nothing is re-decided. Eligibility comes from the caller's artifact; this
  module only consumes records already marked eligible and never widens,
  narrows, or re-ranks that set.
* Only committed blobs of the pinned commit are read (``git cat-file``), never
  the worktree. A HEAD other than the pin, a dirty worktree, or a records
  document that declares a different pin refuses before any record is built.
* Every claim is re-verified against the real blob. A sha256 mismatch, a byte
  mismatch, a recorded blob oid that disagrees with the commit's tree, a path
  absent at the pin, or an unreadable object fails closed and names the
  offending paths. No ``loc`` is ever defaulted or fabricated.
* ``loc`` is a raw newline count (the corpus allocator convention), not a
  language-aware benchmark LOC, and it does not depend on decodability:
  non-UTF-8 bytes are counted exactly the same way.
* Re-verification proves metadata-versus-bytes agreement only. It is not a
  license judgement, not legal advice, and not an approval.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

SCHEMA = "source-eligibility-loc-backfill/v1"
ARTIFACT_KIND = "eligible_path_loc_backfill"

#: The single eligibility decision this module consumes. Records carrying it
#: are backfilled; records carrying :data:`EXCLUDE` are left alone.
ELIGIBLE = "eligible_internal_ingestion"
EXCLUDE = "exclude"

#: The two reviewed wave-1 artifact shapes: Graphify uses
#: classification/bytes/git_blob, CodeGraph uses status/size_bytes/git_blob_oid.
STATUS_FIELDS: tuple[str, ...] = ("classification", "status")
BYTES_FIELDS: tuple[str, ...] = ("bytes", "size_bytes")
BLOB_FIELDS: tuple[str, ...] = ("git_blob", "git_blob_oid")
HEAD_FIELDS: tuple[str, ...] = ("head", "commit")

LOC_CONVENTION = (
    "loc is data.count(b'\\n') on the committed blob bytes: a raw newline count, not "
    "splitlines(), not a language-aware benchmark LOC, and independent of text decodability."
)

LIMITATIONS: tuple[str, ...] = (
    "Eligibility is not re-decided here: the caller's artifact owns it, and this module only "
    "reads records already marked eligible_internal_ingestion.",
    "loc is a raw newline count (allocator convention), NOT a language-aware benchmark LOC; do "
    "not report it as code lines, and do not compare it across languages.",
    "Re-verification proves metadata-versus-bytes agreement only. It is not a license judgement, "
    "not legal advice, and not an approval for redistribution.",
    "Whole-file records only: a partially readable blob fails the run instead of yielding a "
    "truncated loc, so no value in the artifact is estimated.",
    "Zero-byte eligible records keep bytes=0 and loc=0; the nested planner rejects bytes<=0, so a "
    "consumer must filter them rather than treat them as ingestible input.",
)


class LocBackfillError(ValueError):
    """Raised when the pinned source or a recorded claim cannot be honored."""


def _git(source: Path, *args: str) -> bytes:
    try:
        return subprocess.run(
            ["git", "-C", str(source), *args], check=True, capture_output=True
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise LocBackfillError(f"not a usable Git source: {source}") from exc


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _require_pin(pin: str) -> str:
    if not isinstance(pin, str) or not re.fullmatch(r"[0-9a-f]{40}", pin):
        raise LocBackfillError(f"invalid commit pin: {pin!r}")
    return pin


def verify_pinned_source(repo: str | os.PathLike[str], expected_head: str) -> Path:
    """Refuse unless ``repo`` is a clean checkout of ``expected_head``."""
    pin = _require_pin(expected_head)
    source = Path(repo).resolve()
    if not source.is_dir() or not (source / ".git").exists():
        raise LocBackfillError(f"pinned source directory is missing: {source}")
    head = _git(source, "rev-parse", "HEAD").decode("ascii", "replace").strip()
    if head != pin:
        raise LocBackfillError(f"pinned commit mismatch: HEAD is {head}, expected {pin}")
    if _git(source, "status", "--porcelain"):
        raise LocBackfillError(f"pinned source is dirty: {source}")
    return source


def pinned_path_index(repo: str | os.PathLike[str], pin: str) -> dict[str, str]:
    """Map every tracked path at ``pin`` to its blob object id."""
    listing = _git(Path(repo), "ls-tree", "-r", "-z", _require_pin(pin))
    index: dict[str, str] = {}
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        metadata, raw_name = entry.split(b"\t", 1)
        fields = metadata.split()
        mode, object_id = fields[0].decode("ascii"), fields[2].decode("ascii")
        if mode not in {"100644", "100755"}:
            raise LocBackfillError(f"unsupported tracked object mode {mode} for {raw_name!r}")
        path = os.fsdecode(raw_name)
        if path in index:
            raise LocBackfillError(f"duplicate tracked path at pin: {path}")
        index[path] = object_id
    return index


def read_blobs(repo: str | os.PathLike[str], object_ids: Iterable[str]) -> dict[str, bytes]:
    """Read committed blobs through one ``git cat-file --batch`` process.

    A missing object, a non-blob object, a truncated stream or a malformed batch
    frame raises :class:`LocBackfillError` instead of yielding partial bytes.
    """
    ordered = list(dict.fromkeys(object_ids))
    if not ordered:
        return {}
    for object_id in ordered:
        if not isinstance(object_id, str) or not re.fullmatch(r"[0-9a-f]{40,64}", object_id):
            raise LocBackfillError(f"invalid object id: {object_id!r}")
    try:
        completed = subprocess.run(
            ["git", "-C", str(Path(repo)), "cat-file", "--batch"],
            input=b"".join(object_id.encode("ascii") + b"\n" for object_id in ordered),
            check=True,
            capture_output=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise LocBackfillError(f"git cat-file --batch failed for {repo}") from exc

    stream = completed.stdout
    position = 0
    blobs: dict[str, bytes] = {}
    for object_id in ordered:
        frame_end = stream.find(b"\n", position)
        if frame_end < 0:
            raise LocBackfillError(f"truncated cat-file header for {object_id}")
        header = stream[position:frame_end].split()
        if len(header) == 2 and header[1] == b"missing":
            raise LocBackfillError(f"recorded blob is missing from the object database: {object_id}")
        if len(header) != 3:
            raise LocBackfillError(f"malformed cat-file header for {object_id}: {header!r}")
        object_type, size_field = header[1], header[2]
        if object_type != b"blob":
            raise LocBackfillError(f"recorded object is not a blob: {object_id}")
        try:
            size = int(size_field)
        except ValueError as exc:
            raise LocBackfillError(f"malformed blob size for {object_id}") from exc
        start = frame_end + 1
        end = start + size
        if end > len(stream) or stream[end:end + 1] != b"\n":
            raise LocBackfillError(f"truncated blob payload for {object_id}")
        blobs[object_id] = stream[start:end]
        position = end + 1
    if position != len(stream):
        raise LocBackfillError("unexpected trailing bytes after cat-file --batch output")
    return blobs


def _field(record: Mapping[str, Any], names: Sequence[str]) -> Any:
    for name in names:
        if name in record:
            return record[name]
    return None


def declared_commit(document: Mapping[str, Any]) -> str | None:
    """Return the pin a wave-1 document claims for itself, if any."""
    for field in HEAD_FIELDS:
        value = document.get(field)
        if isinstance(value, str) and value:
            return value
    source = document.get("source")
    if isinstance(source, Mapping):
        for field in HEAD_FIELDS:
            value = source.get(field)
            if isinstance(value, str) and value:
                return value
    return None


def load_eligible(document: Mapping[str, Any] | Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Extract the already-decided eligible records; decide nothing here."""
    raw_files: Any = document.get("files") if isinstance(document, Mapping) else document
    if not isinstance(raw_files, Sequence) or isinstance(raw_files, (str, bytes)) or not raw_files:
        raise LocBackfillError("eligibility document carries no per-file records")

    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, record in enumerate(raw_files):
        if not isinstance(record, Mapping):
            raise LocBackfillError(f"eligibility record {index} is not an object")
        status = _field(record, STATUS_FIELDS)
        if status == EXCLUDE:
            continue
        if status != ELIGIBLE:
            raise LocBackfillError(
                f"eligibility record {index} has an unrecognized status {status!r}; "
                "refusing rather than guessing the decision"
            )
        path = record.get("path")
        if not isinstance(path, str) or not path or path.startswith("/") or ".." in path.split("/"):
            raise LocBackfillError(f"eligibility record {index} has an invalid path: {path!r}")
        if path in seen:
            raise LocBackfillError(f"duplicate eligible path: {path}")
        seen.add(path)
        digest = record.get("sha256")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise LocBackfillError(f"eligible path {path} lacks a lowercase sha256")
        size = _field(record, BYTES_FIELDS)
        if type(size) is not int or size < 0:
            raise LocBackfillError(f"eligible path {path} lacks a nonnegative integer byte count")
        blob = _field(record, BLOB_FIELDS)
        if blob is not None and (not isinstance(blob, str) or not re.fullmatch(r"[0-9a-f]{40,64}", blob)):
            raise LocBackfillError(f"eligible path {path} carries a malformed blob id")
        selected.append({"path": path, "sha256": digest, "bytes": size, "git_blob": blob})
    return selected


def backfill(
    source_id: str,
    repo: str | os.PathLike[str],
    expected_head: str,
    document: Mapping[str, Any] | Sequence[Mapping[str, Any]],
    *,
    records_name: str | None = None,
    records_sha256: str | None = None,
) -> dict[str, Any]:
    """Re-read the pinned blobs for eligible records and add verified ``loc``."""
    if not isinstance(source_id, str) or not source_id:
        raise LocBackfillError("source_id must be a nonempty string")
    pin = _require_pin(expected_head)
    source = verify_pinned_source(repo, pin)
    claimed = declared_commit(document) if isinstance(document, Mapping) else None
    if claimed is not None and claimed != pin:
        raise LocBackfillError(
            f"records document declares head {claimed}, expected pinned head {pin}"
        )

    eligible = load_eligible(document)
    index = pinned_path_index(source, pin)

    absent: list[str] = []
    oid_conflicts: list[str] = []
    resolved: list[tuple[dict[str, Any], str]] = []
    for entry in eligible:
        object_id = index.get(entry["path"])
        if object_id is None:
            absent.append(entry["path"])
            continue
        if entry["git_blob"] is not None and entry["git_blob"] != object_id:
            oid_conflicts.append(entry["path"])
            continue
        resolved.append((entry, object_id))
    if absent:
        raise LocBackfillError(
            "eligible path(s) absent at pinned commit "
            f"{pin}: " + ", ".join(sorted(absent, key=lambda p: p.encode('utf-8')))
        )
    if oid_conflicts:
        raise LocBackfillError(
            "recorded blob id disagrees with the pinned tree for: "
            + ", ".join(sorted(oid_conflicts, key=lambda p: p.encode("utf-8")))
        )

    blobs = read_blobs(source, (object_id for _, object_id in resolved))

    files: list[dict[str, Any]] = []
    mismatched: list[str] = []
    verified = 0
    for entry, object_id in resolved:
        data = blobs[object_id]
        problems = []
        if _sha256(data) != entry["sha256"]:
            problems.append("sha256")
        if len(data) != entry["bytes"]:
            problems.append("bytes")
        if problems:
            mismatched.append(f"{entry['path']} ({'/'.join(problems)})")
            continue
        verified += 1
        files.append(
            {
                "source_id": source_id,
                "path": entry["path"],
                "sha256": entry["sha256"],
                "bytes": len(data),
                "loc": data.count(b"\n"),
            }
        )
    if mismatched:
        raise LocBackfillError(
            f"content re-verification failed for {len(mismatched)} path(s): "
            + ", ".join(sorted(mismatched, key=lambda entry: entry.encode("utf-8")))
        )

    files.sort(key=lambda record: record["path"].encode("utf-8"))
    paths = [record["path"] for record in files]
    if len(paths) != len(set(paths)):
        raise LocBackfillError("duplicate path after backfill")
    zero_byte = [record["path"] for record in files if record["bytes"] == 0]
    return {
        "schema": SCHEMA,
        "artifact_kind": ARTIFACT_KIND,
        "source_id": source_id,
        "repo": str(source),
        "head": pin,
        "working_tree_clean": True,
        "records_document": records_name,
        "records_document_sha256": records_sha256,
        "eligible_record_count": len(eligible),
        "verified": {
            "sha256_and_bytes_matches": verified,
            "mismatches": 0,
            "blob_ids_checked": sum(1 for entry in eligible if entry["git_blob"] is not None),
            "blob_id_mismatches": 0,
        },
        "totals": {
            "file_count": len(files),
            "bytes": sum(record["bytes"] for record in files),
            "loc": sum(record["loc"] for record in files),
        },
        "zero_byte_count": len(zero_byte),
        "zero_byte_paths": zero_byte,
        "loc_convention": LOC_CONVENTION,
        "eligibility_decided_here": False,
        "admitted": False,
        "materialized": False,
        "limitations": list(LIMITATIONS),
        "files": files,
    }


def write_json(document: Mapping[str, Any], destination: str | os.PathLike[str]) -> Path:
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(document, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    return target


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Backfill verified per-file loc for already-eligible pinned-source records."
    )
    parser.add_argument("--source-id", required=True, help="source id, e.g. graphify or codegraph")
    parser.add_argument("--repo", type=Path, required=True, help="pinned source repository")
    parser.add_argument("--expected-head", required=True, help="pinned 40-hex commit")
    parser.add_argument("--records", type=Path, required=True, help="wave-1 eligibility artifact")
    parser.add_argument("--json", type=Path, default=None, help="write the backfill document here")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        raw = args.records.read_bytes()
        document = json.loads(raw)
        result = backfill(
            args.source_id,
            args.repo,
            args.expected_head,
            document,
            records_name=str(args.records),
            records_sha256=_sha256(raw),
        )
    except (OSError, json.JSONDecodeError, LocBackfillError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json is not None:
        write_json(result, args.json)
    summary = {
        "source_id": result["source_id"],
        "head": result["head"],
        "eligible_record_count": result["eligible_record_count"],
        "totals": result["totals"],
        "verified": result["verified"],
        "zero_byte_count": result["zero_byte_count"],
    }
    print(json.dumps(summary, indent=2))
    return 0


__all__ = [
    "ELIGIBLE",
    "EXCLUDE",
    "LIMITATIONS",
    "LOC_CONVENTION",
    "LocBackfillError",
    "SCHEMA",
    "backfill",
    "build_parser",
    "declared_commit",
    "load_eligible",
    "main",
    "pinned_path_index",
    "read_blobs",
    "verify_pinned_source",
    "write_json",
]


if __name__ == "__main__":
    raise SystemExit(main())