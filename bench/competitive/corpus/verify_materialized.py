"""Independent verification — and reproducible materialization — of a corpus level.

The verifier trusts nothing the materializer wrote.  It re-reads every file from
disk, re-computes SHA-256, byte length and the raw newline count, then re-reads
the same path out of the pinned Git commit with ``git cat-file`` and compares the
three sources of truth against each other:

* the planner record (which files, which hashes, which totals),
* the bytes on disk, and
* the committed blob at the pinned ``(repo, commit)``.

Anything that disagrees fails closed with a named path and the fields that
differed.  Duplicate content inside the level, a plan file that is missing, an
extra file that is not in the plan, an unverified pin, or a source with no pin
are all failures.  Nothing here re-decides eligibility or admission.

``loc`` follows the corpus allocator convention: a raw count of newline bytes
(``data.count(b"\\n")``), not ``splitlines()`` and not a language-aware LOC.
The two differ for a final line without a trailing newline, so verifying with
``splitlines()`` would silently disagree with the planner.

``build_level`` is the thin, reproducible materializer: it takes its selection
from :func:`bench.competitive.corpus.fair_share_plan.plan_fair_share` output,
enforces admission through
:func:`bench.competitive.corpus.materialize_levels._require_admission`, copies
whole committed blobs byte-for-byte into a staging tree, and publishes
atomically.  It never rewrites, truncates, or pads content.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:  # direct execution from a checkout
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from bench.competitive.corpus.allocate_admitted import _tree_hash
    from bench.competitive.corpus.eligibility_loc import (
        LocBackfillError,
        read_blobs,
        verify_pinned_source,
    )
    from bench.competitive.corpus.materialize_levels import _require_admission
    from bench.competitive.corpus_builder import MaterializationError
else:
    from ..corpus_builder import MaterializationError
    from .allocate_admitted import _tree_hash
    from .eligibility_loc import (
        LocBackfillError,
        read_blobs,
        verify_pinned_source,
    )
    from .materialize_levels import _require_admission

SCHEMA = "competitive-corpus-materialization-verification.v1"
MANIFEST_NAME = "manifest.json"
TREE_HASH_ALGORITHM = "git-blob-path-sha256-v1"
TOTAL_KEYS = ("file_count", "loc", "bytes")
FIELDS = ("source_id", "path", "sha256", "bytes", "loc")
LOC_CONVENTION = "loc is data.count(b'\\n') on the raw bytes: a newline count, not splitlines()."
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class VerificationError(ValueError):
    """Raised when a verification input cannot be honored at all."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tree_digest(entries: Iterable[tuple[str, bytes]]) -> str:
    """Digest over sorted relative paths plus each file's SHA-256.

    Same construction as the canonical inventory's ``tree_sha256``
    (``git-blob-path-sha256-v1``): ``sha256(path_bytes + NUL + sha256(bytes))``
    accumulated over paths ordered by their exact byte representation.
    """
    return _tree_hash(list(entries))


def _load_json(path: str | os.PathLike[str], what: str) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise VerificationError(f"invalid {what}: {path}") from exc


def pins_from_inventory(path: str | os.PathLike[str]) -> dict[str, dict[str, str]]:
    """Map ``source_id`` to its pinned ``repo``/``commit`` from the inventory."""
    document = _load_json(path, "canonical inventory")
    sources = document.get("sources") if isinstance(document, Mapping) else None
    if not isinstance(sources, list) or not sources:
        raise VerificationError(f"canonical inventory has no sources: {path}")
    pins: dict[str, dict[str, str]] = {}
    for source in sources:
        if not isinstance(source, Mapping):
            raise VerificationError(f"canonical inventory has a non-object source: {path}")
        source_id, repo, commit = source.get("source_id"), source.get("path"), source.get("commit")
        if not isinstance(source_id, str) or not source_id:
            raise VerificationError("canonical inventory has a source without source_id")
        if not isinstance(repo, str) or not repo:
            raise VerificationError(f"canonical inventory source {source_id} has no path")
        if not isinstance(commit, str) or not _COMMIT.fullmatch(commit):
            raise VerificationError(f"canonical inventory source {source_id} has no commit pin")
        if source_id in pins:
            raise VerificationError(f"duplicate source_id in canonical inventory: {source_id}")
        pins[source_id] = {"repo": repo, "commit": commit}
    return pins


def plan_files(document: Mapping[str, Any], level: str) -> dict[str, Any]:
    """Return the validated ``files``/totals of one planner level record."""
    levels = document.get("levels")
    record = levels.get(level) if isinstance(levels, Mapping) else document
    if not isinstance(record, Mapping) or not isinstance(record.get("files"), list):
        raise VerificationError(f"planner document has no {level} file list")
    files: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for index, row in enumerate(record["files"]):
        if not isinstance(row, Mapping) or any(key not in row for key in FIELDS):
            raise VerificationError(f"planner {level} record {index} lacks {', '.join(FIELDS)}")
        entry = {key: row[key] for key in FIELDS}
        if not isinstance(entry["source_id"], str) or not entry["source_id"]:
            raise VerificationError(f"planner {level} record {index} has no source_id")
        if not isinstance(entry["path"], str) or not entry["path"]:
            raise VerificationError(f"planner {level} record {index} has no path")
        if not isinstance(entry["sha256"], str) or not _SHA256.fullmatch(entry["sha256"]):
            raise VerificationError(f"planner {level} record {index} has no lowercase sha256")
        if type(entry["bytes"]) is not int or entry["bytes"] <= 0:
            raise VerificationError(f"planner {level} record {index} has no positive byte count")
        if type(entry["loc"]) is not int or entry["loc"] < 0:
            raise VerificationError(f"planner {level} record {index} has no nonnegative loc")
        identity = (entry["source_id"], entry["path"])
        if identity in seen:
            raise VerificationError(f"planner {level} repeats path {identity[0]}/{identity[1]}")
        seen.add(identity)
        files.append(entry)
    totals = record.get("actual") or record.get("totals") or {}
    computed = {
        "file_count": len(files),
        "loc": sum(item["loc"] for item in files),
        "bytes": sum(item["bytes"] for item in files),
    }
    recorded = {key: totals.get(key) for key in TOTAL_KEYS} if isinstance(totals, Mapping) else {}
    if recorded and recorded != computed:
        raise VerificationError(f"planner {level} totals {recorded} disagree with its own file list {computed}")
    return {"files": files, "totals": computed}


def _walk_level(level_dir: Path, source_ids: set[str]) -> tuple[dict[tuple[str, str], dict[str, Any]], list[str]]:
    """Read every materialized file; return it keyed by ``(source_id, path)``."""
    found: dict[tuple[str, str], dict[str, Any]] = {}
    unattributed: list[str] = []
    for path in sorted(level_dir.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(level_dir).as_posix()
        if relative == MANIFEST_NAME:
            continue
        head, _, tail = relative.partition("/")
        if head in source_ids and tail:
            key = (head, tail)
            if key in found:
                raise VerificationError(f"duplicate materialized path: {relative}")
            data = path.read_bytes()
            found[key] = {
                "relative": relative,
                "abspath": path,
                "data": data,
                "sha256": _sha256(data),
                "bytes": len(data),
                "loc": data.count(b"\n"),
            }
        else:
            unattributed.append(relative)
    return found, unattributed


def _pin_report(source_id: str, repo: Path, commit: str) -> dict[str, Any]:
    report: dict[str, Any] = {
        "source_id": source_id,
        "repo": str(repo),
        "commit": commit,
        "pin_verified": False,
    }
    try:
        verify_pinned_source(repo, commit)
    except LocBackfillError as exc:
        report["error"] = str(exc)
        return report
    report["pin_verified"] = True
    return report


def _pinned_index(repo: Path, commit: str) -> tuple[dict[str, str], dict[str, str]]:
    """Index tracked paths at ``commit``: regular files and non-regular entries.

    A tree that carries a symlink or a submodule elsewhere must not make the
    whole pin unusable, so non-regular entries are returned separately instead
    of raising.  A planned path that lands in that set is a hard failure: its
    blob is a link target, not file content.
    """
    try:
        listing = subprocess.run(
            ["git", "-C", str(repo), "ls-tree", "-r", "-z", commit],
            check=True,
            capture_output=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise VerificationError(f"cannot list the tree at {commit} in {repo}") from exc
    regular: dict[str, str] = {}
    nonregular: dict[str, str] = {}
    for raw in listing.split(b"\0"):
        if not raw:
            continue
        metadata, raw_name = raw.split(b"\t", 1)
        fields = metadata.split()
        mode, object_id = fields[0].decode("ascii"), fields[2].decode("ascii")
        path = os.fsdecode(raw_name)
        if path in regular or path in nonregular:
            raise VerificationError(f"duplicate tracked path at {commit}: {path}")
        if mode in {"100644", "100755"}:
            regular[path] = object_id
        else:
            nonregular[path] = mode
    return regular, nonregular


def _pinned_blobs(
    source_id: str, repo: Path, commit: str, paths: Sequence[str], report: dict[str, Any]
) -> dict[str, bytes]:
    """Read the committed blobs for ``paths``; record what the pin lacks."""
    try:
        index, nonregular = _pinned_index(repo, commit)
    except VerificationError as exc:
        report.setdefault("errors", []).append(str(exc))
        return {}
    report["nonregular_entries"] = len(nonregular)
    absent = sorted(path for path in paths if path not in index and path not in nonregular)
    not_regular = sorted(path for path in paths if path in nonregular)
    report["absent_at_pin"] = absent
    report["not_regular_at_pin"] = not_regular
    wanted = [index[path] for path in paths if path in index]
    try:
        blobs = read_blobs(repo, wanted)
    except LocBackfillError as exc:
        report.setdefault("errors", []).append(str(exc))
        return {}
    return {path: blobs[index[path]] for path in paths if path in index and index[path] in blobs}


def _compare(
    expected: Mapping[tuple[str, str], Mapping[str, Any]],
    found: dict[tuple[str, str], dict[str, Any]],
    blob_bytes: Mapping[tuple[str, str], bytes],
) -> tuple[list[dict[str, Any]], list[str], int]:
    """Compare plan, disk, and pinned blobs; return mismatches, extras, git checks."""
    mismatches: list[dict[str, Any]] = []
    git_checked = 0
    for identity, entry in sorted(expected.items()):
        relative = f"{identity[0]}/{identity[1]}"
        actual = found.get(identity)
        if actual is None:
            continue
        data = actual["data"]
        digest, size, loc = _sha256(data), len(data), data.count(b"\n")
        fields: list[str] = []
        if digest != entry["sha256"]:
            fields.append("sha256")
        if size != entry["bytes"]:
            fields.append("bytes")
        if loc != entry["loc"]:
            fields.append("loc")
        pinned = blob_bytes.get(identity)
        if pinned is not None:
            git_checked += 1
            if pinned != data:
                fields.append("git_blob")
        if fields:
            mismatches.append({"path": relative, "fields": fields})
    extras = sorted(f"{identity[0]}/{identity[1]}" for identity in found if identity not in expected)
    return mismatches, extras, git_checked


def verify_materialized(
    level_dir: str | os.PathLike[str],
    plan: Mapping[str, Any],
    pins: Mapping[str, Mapping[str, str]],
    *,
    level: str = "L1",
) -> dict[str, Any]:
    """Re-hash a materialized level against its plan and the pinned Git blobs.

    A ``PASS`` requires every plan file present with matching sha256, bytes and
    loc; no extra file; no duplicate content; no pin failure; and totals equal
    to the plan's.  ``pins`` maps ``source_id`` to ``{"repo", "commit"}``.
    """
    record = plan_files(plan, level)
    expected = {(item["source_id"], item["path"]): item for item in record["files"]}
    unknown = sorted({source for source, _ in expected} - set(pins))
    if unknown:
        raise VerificationError(f"no pin for source(s): {', '.join(unknown)}")
    directory = Path(level_dir)
    if not directory.is_dir():
        raise VerificationError(f"level directory is missing: {directory}")

    found, unattributed = _walk_level(directory, set(pins))
    by_source: dict[str, list[str]] = {}
    for source_id, path in expected:
        by_source.setdefault(source_id, []).append(path)
    blob_bytes: dict[tuple[str, str], bytes] = {}
    sources: list[dict[str, Any]] = []
    for source_id in sorted(by_source):
        pin = pins[source_id]
        repo, commit = Path(str(pin["repo"])).resolve(), str(pin["commit"])
        report = _pin_report(source_id, repo, commit)
        blobs = _pinned_blobs(source_id, repo, commit, sorted(by_source[source_id]), report)
        report["blobs_read"] = len(blobs)
        for path, data in blobs.items():
            blob_bytes[(source_id, path)] = data
        sources.append(report)

    mismatches, extras, git_checked = _compare(expected, found, blob_bytes)
    plan_missing = sorted(f"{source}/{path}" for source, path in expected if (source, path) not in found)
    plan_extra = sorted(extras + unattributed)

    seen: dict[str, list[str]] = {}
    for identity, actual in sorted(found.items()):
        seen.setdefault(actual["sha256"], []).append(f"{identity[0]}/{identity[1]}")
    duplicates = {digest: paths for digest, paths in seen.items() if len(paths) > 1}

    counts = {
        "file_count": len(found) + len(unattributed),
        "loc": sum(item["loc"] for item in found.values()),
        "bytes": sum(item["bytes"] for item in found.values()),
    }
    failures = [
        source
        for source in sources
        if not source["pin_verified"]
        or source.get("errors")
        or source.get("absent_at_pin")
        or source.get("not_regular_at_pin")
    ]
    passed = not (mismatches or plan_missing or plan_extra or duplicates or failures or counts != record["totals"])
    return {
        "schema": SCHEMA,
        "level": level,
        "status": "PASS" if passed else "FAIL",
        "level_dir": str(directory),
        "hash_algorithm": TREE_HASH_ALGORITHM,
        "loc_convention": LOC_CONVENTION,
        "counts": counts,
        "plan_totals": record["totals"],
        "totals_match_plan": counts == record["totals"],
        "files_checked": len(found),
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "plan_missing": plan_missing,
        "plan_extra": plan_extra,
        "duplicate_content_count": len(duplicates),
        "duplicate_content_hashes": sorted(duplicates),
        "duplicate_content_paths": {digest: sorted(paths) for digest, paths in sorted(duplicates.items())},
        "tree_digest": tree_digest((actual["relative"], actual["data"]) for _, actual in sorted(found.items())),
        "git_blob_checks": {
            "verified": git_checked - sum(1 for item in mismatches if "git_blob" in item["fields"]),
            "mismatches": sum(1 for item in mismatches if "git_blob" in item["fields"]),
            "absent_at_pin": sorted(
                f"{source['source_id']}/{path}" for source in sources for path in source.get("absent_at_pin", [])
            ),
            "not_regular_at_pin": sorted(
                f"{source['source_id']}/{path}" for source in sources for path in source.get("not_regular_at_pin", [])
            ),
        },
        "sources": sources,
    }


def build_level(
    selection_manifest: str | os.PathLike[str],
    plan: Mapping[str, Any],
    destination: str | os.PathLike[str],
    *,
    level: str = "L1",
    inventory: str | os.PathLike[str] | None = None,
    pins: Mapping[str, Mapping[str, str]] | None = None,
) -> dict[str, Any]:
    """Copy the planner's level prefix from pinned blobs and publish atomically.

    Admission is enforced by the real gate in ``materialize_levels``; the file
    set comes from the planner record; every copied blob is re-hashed against
    the planner's ``sha256`` before it is written, and a single disagreement
    aborts without touching ``destination``.
    """
    document = _load_json(selection_manifest, "source-selection manifest")
    if not isinstance(document, dict):
        raise VerificationError("source-selection manifest must be a JSON object")
    levels = document.get("levels")
    if not isinstance(levels, dict) or level not in levels:
        raise VerificationError(f"selection manifest has no {level} entry")
    try:
        _require_admission(document, {level: levels[level]})
    except MaterializationError as exc:
        raise VerificationError(str(exc)) from exc
    resolved_pins = dict(pins) if pins is not None else pins_from_inventory(inventory)  # type: ignore[arg-type]
    record = plan_files(plan, level)
    by_source: dict[str, list[dict[str, Any]]] = {}
    for entry in record["files"]:
        by_source.setdefault(entry["source_id"], []).append(entry)

    payload: list[tuple[str, bytes, dict[str, Any]]] = []
    source_records: list[dict[str, Any]] = []
    for source_id in sorted(by_source):
        pin = resolved_pins.get(source_id)
        if pin is None:
            raise VerificationError(f"no pin for source {source_id}")
        repo, commit = Path(str(pin["repo"])).resolve(), str(pin["commit"])
        report = _pin_report(source_id, repo, commit)
        if not report["pin_verified"]:
            raise VerificationError(f"refusing to materialize from an unverified pin: {report['error']}")
        entries = sorted(by_source[source_id], key=lambda item: item["path"].encode("utf-8"))
        blobs = _pinned_blobs(source_id, repo, commit, [item["path"] for item in entries], report)
        missing = sorted(item["path"] for item in entries if item["path"] not in blobs or report.get("errors"))
        if missing:
            detail = "; ".join(report.get("errors", [])) or ", ".join(missing)
            raise VerificationError(f"{source_id}: cannot read path(s) at pin {commit}: {detail}")
        listed: list[dict[str, Any]] = []
        for entry in entries:
            data = blobs[entry["path"]]
            if _sha256(data) != entry["sha256"]:
                raise VerificationError(f"{source_id}/{entry['path']}: content hash differs from plan")
            if len(data) != entry["bytes"]:
                raise VerificationError(f"{source_id}/{entry['path']}: byte length differs from plan")
            if data.count(b"\n") != entry["loc"]:
                raise VerificationError(f"{source_id}/{entry['path']}: newline count differs from plan")
            relative = f"{source_id}/{entry['path']}"
            payload.append((relative, data, entry))
            listed.append({"path": relative, "sha256": entry["sha256"], "bytes": len(data), "loc": entry["loc"]})
        source_records.append(
            {
                "source_id": source_id,
                "path": str(repo),
                "commit": commit,
                "files": listed,
                "pin_verified": True,
            }
        )

    totals = dict(record["totals"])
    manifest = {
        "schema": "competitive-corpus-manifest.v1",
        "level": level,
        "selection_manifest": str(Path(selection_manifest).resolve()),
        "selection_manifest_sha256": _sha256(Path(selection_manifest).read_bytes()),
        "policy_version": plan.get("policy_version"),
        "hash_algorithm": TREE_HASH_ALGORITHM,
        "loc_convention": LOC_CONVENTION,
        "sources": source_records,
        "files": sorted(
            (
                {"path": relative, "sha256": entry["sha256"], "bytes": len(data), "loc": entry["loc"]}
                for relative, data, entry in payload
            ),
            key=lambda item: item["path"],
        ),
        "totals": totals,
        "requirements": levels[level]["requirements"],
        "admission_mode": levels[level].get("admission_mode", "exact"),
        "tree_digest": tree_digest((relative, data) for relative, data, _ in payload),
    }
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
        stage = Path(temporary) / f"{target.name}-{level}"
        for relative, data, _ in payload:
            path = stage / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (stage / MANIFEST_NAME).write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        published = target / level
        if published.exists():
            shutil.rmtree(published)
        published.parent.mkdir(parents=True, exist_ok=True)
        os.replace(stage, published)
    return {"level": level, "totals": totals, "tree_digest": manifest["tree_digest"], "manifest": manifest}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Independently verify a materialized corpus level against its plan and pinned blobs."
    )
    parser.add_argument("--level-dir", type=Path, help="materialized level directory to verify")
    parser.add_argument("--plan", type=Path, required=True, help="planner document with a level record")
    parser.add_argument("--inventory", type=Path, default=None, help="canonical inventory with the pins")
    parser.add_argument("--level", default="L1", help="level to verify (default L1)")
    parser.add_argument("--json", type=Path, default=None, help="write the verification report here")
    parser.add_argument("--build", action="store_true", help="materialize first, then verify")
    parser.add_argument("--selection", type=Path, default=None, help="admitted selection manifest (with --build)")
    parser.add_argument("--destination", type=Path, default=None, help="corpus root (with --build)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.inventory is None:
        print("error: --inventory is required", file=sys.stderr)
        return 2
    try:
        pins = pins_from_inventory(args.inventory)
        plan = _load_json(args.plan, "planner document")
        level_dir = args.level_dir
        if args.build:
            if args.selection is None or args.destination is None:
                print("error: --build requires --selection and --destination", file=sys.stderr)
                return 2
            built = build_level(args.selection, plan, args.destination, level=args.level, pins=pins)
            level_dir = args.destination / args.level
            print(f"materialized {args.level}: {built['totals']} tree_digest={built['tree_digest']}")
        if level_dir is None:
            print("error: --level-dir is required unless --build is used", file=sys.stderr)
            return 2
        report = verify_materialized(level_dir, plan, pins, level=args.level)
    except (OSError, VerificationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary = {
        key: report[key]
        for key in ("level", "status", "counts", "mismatch_count", "duplicate_content_count", "tree_digest")
    }
    print(json.dumps(summary, indent=2))
    if report["status"] != "PASS":
        for item in report["mismatches"][:10]:
            print(f"  mismatch {item['path']}: {','.join(item['fields'])}", file=sys.stderr)
        for item in report["plan_missing"][:10]:
            print(f"  missing {item}", file=sys.stderr)
        for item in report["plan_extra"][:10]:
            print(f"  extra {item}", file=sys.stderr)
        return 2
    return 0


__all__ = [
    "LOC_CONVENTION",
    "VerificationError",
    "build_level",
    "build_parser",
    "main",
    "pins_from_inventory",
    "plan_files",
    "tree_digest",
    "verify_materialized",
]


if __name__ == "__main__":
    raise SystemExit(main())
