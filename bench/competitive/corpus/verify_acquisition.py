"""Independent, fail-closed verification of staged acquisition artifacts."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

STATUS_ADMITTED = "ADMITTED"
STATUS_STAGED_NOT_ADMITTED = "STAGED_NOT_ADMITTED"
_METRICS = ("file_count", "loc", "bytes")


def _digest(entries: list[dict[str, Any]]) -> str:
    ordered = sorted(entries, key=lambda entry: entry["corpus_path"])
    payload = b"".join(
        entry["corpus_path"].encode() + b"\0" + entry["sha256"].encode() + b"\n" for entry in ordered
    )
    return hashlib.sha256(payload).hexdigest()


def _empty_observed() -> dict[str, int]:
    return dict.fromkeys(_METRICS, 0)


def _shortfall(observed: dict[str, int], minimums: dict[str, int] | None) -> dict[str, int | None]:
    if minimums is None:
        return dict.fromkeys(_METRICS)
    return {metric: max(0, minimums[metric] - observed[metric]) for metric in _METRICS}


def verify_acquisition(root: str | Path) -> dict[str, Any]:
    """Verify a staged tree without trusting its claims for measured values.

    The manifest is an authorization record, not a source of observed totals:
    every total and digest is recalculated from ``files/``. Missing or malformed
    admission evidence leaves the result staged but never admitted.
    """
    root = Path(root)
    errors: list[str] = []
    blocked: list[str] = []
    manifest_path = root / "manifest.json"
    manifest: dict[str, Any] = {}
    if not manifest_path.is_file():
        errors.append("missing manifest")
    else:
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("manifest must be an object")
            manifest = loaded
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            errors.append(f"invalid manifest: {exc}")

    raw_entries = manifest.get("entries")
    entries: list[dict[str, Any]] = []
    if not isinstance(raw_entries, list) or not raw_entries:
        errors.append("empty manifest entries")
    else:
        for index, item in enumerate(raw_entries):
            required = ("corpus_path", "sha256", "bytes", "loc")
            if not isinstance(item, dict) or not all(key in item for key in required):
                errors.append(f"missing file hash or totals: entry {index}")
                continue
            if not isinstance(item["corpus_path"], str) or not isinstance(item["sha256"], str):
                errors.append(f"invalid file hash or path: entry {index}")
                continue
            entries.append(item)

    raw_minimums = manifest.get("minimums")
    minimums: dict[str, int] | None = None
    if isinstance(raw_minimums, dict) and all(
        isinstance(raw_minimums.get(metric), int)
        and not isinstance(raw_minimums.get(metric), bool)
        and raw_minimums[metric] >= 0
        for metric in _METRICS
    ):
        minimums = {metric: raw_minimums[metric] for metric in _METRICS}
    else:
        errors.append("missing totals/minimums")

    raw_totals = manifest.get("totals")
    if not isinstance(raw_totals, dict) or not all(metric in raw_totals for metric in _METRICS):
        errors.append("missing declared totals")

    gates = (
        ("license_review", "license_review"),
        ("ancestor_manifests", "ancestor_manifests"),
        ("admission_signature", "admission_signature"),
    )
    for field, label in gates:
        value = manifest.get(field)
        if value is None or value == "" or value == [] or value == {}:
            blocked.append(label)
            errors.append(f"missing {label}")

    observed_entries: list[dict[str, Any]] = []
    files_root = root / "files"
    if files_root.is_dir():
        for path in sorted(item for item in files_root.rglob("*") if item.is_file() and not item.is_symlink()):
            data = path.read_bytes()
            observed_entries.append({
                "corpus_path": path.relative_to(files_root).as_posix(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
                "loc": data.count(b"\n"),
            })
    else:
        errors.append("missing files tree")
    observed = {
        "file_count": len(observed_entries),
        "loc": sum(item["loc"] for item in observed_entries),
        "bytes": sum(item["bytes"] for item in observed_entries),
    }
    by_path = {item["corpus_path"]: item for item in observed_entries}
    for entry in entries:
        actual = by_path.get(entry["corpus_path"])
        if actual is None:
            errors.append(f"missing staged file: {entry['corpus_path']}")
        elif any(actual[key] != entry[key] for key in ("sha256", "bytes", "loc")):
            errors.append(f"drift: {entry['corpus_path']}")
    declared_paths = {entry.get("corpus_path") for entry in entries}
    for path in by_path.keys() - declared_paths:
        errors.append(f"unmanifested staged file: {path}")
    if len(declared_paths) != len(entries):
        errors.append("duplicate manifest path")
    if len({entry.get("sha256") for entry in entries}) != len(entries):
        errors.append("duplicate manifest hash")
    if isinstance(raw_totals, dict) and all(metric in raw_totals for metric in _METRICS):
        if any(
            raw_totals[metric] != observed[metric] for metric in _METRICS
        ):
            errors.append("declared totals do not match observed")

    digest = _digest(observed_entries)
    declared_digest = manifest.get("corpus_sha256")
    if not isinstance(declared_digest, str):
        errors.append("missing corpus digest")
    elif digest != declared_digest:
        errors.append("corpus digest mismatch")
    result = {
        "schema": "l4-acquisition-verifier.v1",
        "status": (
            STATUS_ADMITTED
            if not errors and not blocked and minimums is not None
            else STATUS_STAGED_NOT_ADMITTED
        ),
        "errors": sorted(set(errors)),
        "blocked_gates": blocked,
        "observed": observed,
        "shortfall": _shortfall(observed, minimums),
        "corpus_sha256": digest,
        "manifest_corpus_sha256": declared_digest,
    }
    return result


def main(argv: list[str] | None = None) -> int:
    path = Path((argv or sys.argv[1:])[0])
    result = verify_acquisition(path)
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0 if result["status"] == STATUS_ADMITTED else 2


if __name__ == "__main__":
    raise SystemExit(main())
