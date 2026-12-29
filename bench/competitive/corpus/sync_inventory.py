"""Synchronize the verified canonical inventory to an allocation cache.

The tracked canonical inventory is authoritative.  This command validates its
actual pinned Git commits and canonical tree hashes before publishing an exact
byte-for-byte cache copy.  It never edits hashes or source repositories.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from .allocate_admitted import validate_source_inventory


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sync_inventory(source: Path, destination: Path) -> dict[str, Any]:
    """Validate *source*, preserve before/after artifacts, and publish it."""
    source = source.resolve()
    destination = destination.resolve()
    report = validate_source_inventory(source)
    if report["status"] != "PASS":
        raise ValueError(json.dumps(report, sort_keys=True))

    destination.parent.mkdir(parents=True, exist_ok=True)
    before = destination.with_name(destination.name + ".before.json")
    after = destination.with_name(destination.name + ".after.json")
    if destination.exists():
        shutil.copyfile(destination, before)
    elif before.exists():
        before.unlink()

    with tempfile.NamedTemporaryFile(
        mode="wb", dir=destination.parent, prefix=f".{destination.name}.", delete=False
    ) as temp:
        temp.write(source.read_bytes())
        staged = Path(temp.name)
    try:
        os.replace(staged, destination)
    finally:
        staged.unlink(missing_ok=True)
    shutil.copyfile(destination, after)
    return {
        "schema": "competitive-corpus-inventory-sync.v1",
        "status": "PASS",
        "canonical_inventory": str(source),
        "verified_inventory": str(destination),
        "canonical_sha256": _sha256(source),
        "verified_sha256": _sha256(destination),
        "before_artifact": str(before) if before.exists() else None,
        "after_artifact": str(after),
        "validation": report,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("canonical_inventory", type=Path)
    parser.add_argument("verified_inventory", type=Path)
    args = parser.parse_args(argv)
    try:
        result = sync_inventory(args.canonical_inventory, args.verified_inventory)
    except (OSError, ValueError) as exc:
        print(f"inventory sync: FAIL: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
