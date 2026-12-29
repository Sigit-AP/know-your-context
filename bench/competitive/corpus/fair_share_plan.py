"""Planning-only fair-share nested selection from caller-reviewed eligible metadata.

Implements `.superpowers/finish-loop/wave4/fair-share-ruling.md`: sources are taken
in sorted ``source_id`` order, and selection proceeds in rounds where every source
with remaining unique content contributes one file per round, in canonical
``(source_id, path)`` order. Levels are prefixes of that single interleaved stream,
so level N+1 always contains level N. Content hashes are deduplicated across the
whole stream, which makes each level deduplicated as well and keeps dedup decisions
stable under nesting.

The core selector performs no file I/O, materialization, eligibility decision, or
admission. The optional CLI only reads caller-supplied JSON metadata documents and
writes a planning artifact; it never opens repository, corpus, or upstream data.

Fair shares are a construction choice: equal file counts per source keep the corpus
metric-neutral, but they are not evidence of corpus quality, and deep levels may
legitimately converge on larger sources once smaller sources are exhausted.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

_TOTALS = ("file_count", "loc", "bytes")
_FIELDS = ("source_id", "path", "sha256", "bytes", "loc")
_LEVELS = ("L1", "L2", "L3", "L4", "L5", "L6")
_POLICY = "fair-share-interleave.v1"


def _validated_minima(
    requirements: Mapping[str, Mapping[str, int]],
) -> dict[str, dict[str, int]]:
    if not isinstance(requirements, Mapping) or not requirements or any(
        level not in _LEVELS for level in requirements
    ):
        raise ValueError("explicit L1–L6 requirements are required")
    minima: dict[str, dict[str, int]] = {}
    for level, raw in requirements.items():
        if not isinstance(raw, Mapping) or set(raw) != set(_TOTALS) or any(
            type(raw[key]) is not int or raw[key] < 0 for key in _TOTALS
        ):
            raise ValueError("requirements must contain nonnegative integer totals")
        minima[level] = {key: raw[key] for key in _TOTALS}
    return minima


def _validated_candidates(
    eligible_files: Iterable[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Validate records and reject ambiguous identities or content totals."""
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

    # One identity and one content total per hash/path, independent of input order.
    totals: dict[str, tuple[int, int]] = {}
    identities: dict[tuple[str, str], str] = {}
    for entry in sorted(candidates, key=lambda f: (f["source_id"], f["path"])):
        identity = (entry["source_id"], entry["path"])
        digest = entry["sha256"]
        counts = (entry["bytes"], entry["loc"])
        if identity in identities and identities[identity] != digest:
            raise ValueError("conflicting content at the same source path")
        identities[identity] = digest
        if digest in totals and totals[digest] != counts:
            raise ValueError("conflicting totals for the same content hash")
        totals[digest] = counts
    return candidates


def _interleave(
    candidates: Sequence[Mapping[str, Any]],
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]], dict[str, int]]:
    """Build the round-robin stream: one file per source per round, dedup by hash."""
    streams: dict[str, list[dict[str, Any]]] = {}
    for entry in sorted(candidates, key=lambda f: (f["source_id"], f["path"])):
        streams.setdefault(entry["source_id"], []).append(dict(entry))
    sources = sorted(streams)
    pointers = dict.fromkeys(sources, 0)
    seen: set[str] = set()
    duplicates = dict.fromkeys(sources, 0)
    stream: list[dict[str, Any]] = []
    while True:
        progressed = False
        for source in sources:
            entries = streams[source]
            index = pointers[source]
            while index < len(entries) and entries[index]["sha256"] in seen:
                duplicates[source] += 1
                index += 1
            if index >= len(entries):
                pointers[source] = index
                continue
            entry = entries[index]
            seen.add(entry["sha256"])
            stream.append(entry)
            pointers[source] = index + 1
            progressed = True
        if not progressed:
            return streams, stream, duplicates


def _source_rows(
    streams: Mapping[str, Sequence[Mapping[str, Any]]],
    stream: Sequence[Mapping[str, Any]],
    chosen: Sequence[Mapping[str, Any]],
    duplicates: Mapping[str, int],
) -> dict[str, dict[str, Any]]:
    """Per-source share of this level; ``exhausted`` means no unique content remains."""
    rows: dict[str, dict[str, Any]] = {}
    for source in sorted(streams):
        packed = [f for f in chosen if f["source_id"] == source]
        available = sum(1 for f in stream if f["source_id"] == source)
        rows[source] = {
            "file_count": len(packed),
            "loc": sum(f["loc"] for f in packed),
            "bytes": sum(f["bytes"] for f in packed),
            "pool_file_count": len(streams[source]),
            "pool_bytes": sum(f["bytes"] for f in streams[source]),
            "unique_content_available": available,
            "duplicate_content_skipped": duplicates[source],
            "exhausted": len(packed) == available,
        }
    return rows


def plan_fair_share(
    eligible_files: Iterable[Mapping[str, Any]],
    requirements: Mapping[str, Mapping[str, int]],
) -> dict[str, Any]:
    """Select nested L1–L6 levels by fair-share source interleave.

    Records require source_id, path, lowercase sha256, positive bytes and
    nonnegative LOC (raw newline count, at most ``bytes``). Requirements contain
    exactly file_count/loc/bytes nonnegative integer minima. Each level extends the
    previous level's prefix until all three minima hold or unique content runs out.
    Whole-file overshoot is allowed and reported, never disguised as exactness.
    ``PLANNED`` means metadata minima satisfied, never admitted or materialized.
    """
    minima = _validated_minima(requirements)
    streams, stream, duplicates = _interleave(_validated_candidates(eligible_files))

    levels: dict[str, dict[str, Any]] = {}
    cursor = 0
    running = dict.fromkeys(_TOTALS, 0)
    for level in _LEVELS:
        if level not in minima:
            continue
        minimum = minima[level]
        while any(running[key] < minimum[key] for key in _TOTALS) and cursor < len(stream):
            entry = stream[cursor]
            cursor += 1
            running["file_count"] += 1
            running["loc"] += entry["loc"]
            running["bytes"] += entry["bytes"]
        chosen = stream[:cursor]
        actual = dict(running)
        deficits = {key: max(0, minimum[key] - actual[key]) for key in _TOTALS}
        represented = sorted({f["source_id"] for f in chosen})
        levels[level] = {
            "minimum": dict(minimum),
            "actual": actual,
            "observed": dict(actual),
            "deficits": deficits,
            "exact": actual == minimum,
            "status": "INSUFFICIENT_CAPACITY" if any(deficits.values()) else "PLANNED",
            "by_source": _source_rows(streams, stream, chosen, duplicates),
            "degenerate_single_source": len(represented) == 1,
            "degenerate_source_id": represented[0] if len(represented) == 1 else None,
            "files": [dict(entry) for entry in chosen],
        }

    return {
        "policy_version": _POLICY,
        "selection_order": "round-robin by sorted source_id, then canonical (source_id, path)",
        "status": "INSUFFICIENT_CAPACITY" if any(
            record["status"] == "INSUFFICIENT_CAPACITY" for record in levels.values()
        ) else "PLANNED",
        "admitted": False,
        "materialized": False,
        "pool": {
            "file_count": sum(len(entries) for entries in streams.values()),
            "loc": sum(f["loc"] for entries in streams.values() for f in entries),
            "bytes": sum(f["bytes"] for entries in streams.values() for f in entries),
            "unique_content_count": len(stream),
            "sources": sorted(streams),
        },
        "levels": levels,
    }


def _load_requirements(path: Path, levels: Sequence[str] | None) -> dict[str, Mapping[str, int]]:
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, Mapping):
        raise ValueError("requirements document must be a JSON object")
    raw = document.get("requirements", document)
    if levels:
        missing = [level for level in levels if level not in raw]
        if missing:
            raise ValueError(f"requested levels absent from requirements: {missing}")
        raw = {level: raw[level] for level in levels}
    return raw


def _load_pool_records(
    path: Path, classification: str | None
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw_bytes = path.read_bytes()
    document = json.loads(raw_bytes)
    if not isinstance(document, Mapping) or not isinstance(document.get("files"), list):
        raise ValueError(f"{path}: expected a JSON object with a 'files' array")
    records: list[dict[str, Any]] = []
    excluded_zero_byte: list[str] = []
    excluded_classification = 0
    for row in document["files"]:
        if not isinstance(row, Mapping):
            raise ValueError(f"{path}: file rows must be objects")
        if classification and "classification" in row and row["classification"] != classification:
            excluded_classification += 1
            continue
        if row.get("bytes", 0) <= 0:
            # wave1: only whole nonempty real files qualify; the planner rejects them too.
            excluded_zero_byte.append(str(row.get("path")))
            continue
        records.append({
            "source_id": row["source_id"],
            "path": row["path"],
            "sha256": row["sha256"],
            "bytes": row["bytes"],
            "loc": row["loc"],
        })
    provenance = {
        "file": str(path),
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "bytes_on_disk": len(raw_bytes),
        "records_in_document": len(document["files"]),
        "records_used": len(records),
        "records_excluded_zero_byte": excluded_zero_byte,
        "records_excluded_by_classification": excluded_classification,
    }
    return records, provenance


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Planning-only fair-share nested level selector over eligible metadata.",
    )
    parser.add_argument(
        "--pool-files", nargs="+", required=True, type=Path,
        help="JSON documents with a 'files' array of {source_id, path, sha256, bytes, loc}",
    )
    parser.add_argument(
        "--requirements", required=True, type=Path,
        help="JSON with per-level file_count/loc/bytes minima, bare or under 'requirements'",
    )
    parser.add_argument(
        "--classification", default=None,
        help="keep only rows whose 'classification' equals this value (rows without it kept)",
    )
    parser.add_argument("--levels", nargs="+", default=None, help="subset of levels to report")
    parser.add_argument("--json", required=True, type=Path, help="output planning artifact")
    args = parser.parse_args(argv)

    records: list[dict[str, Any]] = []
    provenance: list[dict[str, Any]] = []
    for path in args.pool_files:
        loaded, info = _load_pool_records(path, args.classification)
        records += loaded
        provenance.append(info)
    plan = plan_fair_share(records, _load_requirements(args.requirements, args.levels))
    plan["schema"] = "fair-share-level-plan/v1"
    plan["pool_inputs"] = provenance
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    for level, record in plan["levels"].items():
        print(
            f"{level} {record['status']} files={record['actual']['file_count']}"
            f"/{record['minimum']['file_count']} loc={record['actual']['loc']}"
            f"/{record['minimum']['loc']} bytes={record['actual']['bytes']}"
            f"/{record['minimum']['bytes']} deficits={record['deficits']}"
            f" by_source={ {k: v['file_count'] for k, v in record['by_source'].items()} }"
            f" degenerate={record['degenerate_single_source']}"
            f"{':' + record['degenerate_source_id'] if record['degenerate_source_id'] else ''}"
        )
    print(f"pool files={plan['pool']['file_count']} bytes={plan['pool']['bytes']}"
          f" loc={plan['pool']['loc']} unique={plan['pool']['unique_content_count']}")
    print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())