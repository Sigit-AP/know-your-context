"""Materialize admitted competitive corpus levels from a source selection.

This module deliberately performs no selection and creates no synthetic files.
The selection manifest is the admission boundary: only explicitly listed,
real sources are handed to :func:`corpus_builder.materialize_corpus`.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    # Direct execution puts this directory, not the repository root, on
    # sys.path. Add the root only for this invocation; package imports keep
    # using the normal relative import below.
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from bench.competitive.corpus_builder import MaterializationError, materialize_corpus
else:
    from ..corpus_builder import MaterializationError, materialize_corpus

_ALLOWED_LEVELS = frozenset({"L1", "L2", "L3", "L4"})
_REQUIRED_TOTALS = frozenset({"file_count", "loc", "bytes"})


def _read_selection(path: str | os.PathLike[str]) -> dict[str, Any]:
    selection = Path(path)
    if not selection.is_file():
        raise MaterializationError(f"source-selection manifest is missing: {selection}")
    try:
        document = json.loads(selection.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MaterializationError(f"invalid source-selection manifest: {selection}") from exc
    if not isinstance(document, dict):
        raise MaterializationError("source-selection manifest must be an object")
    return document


def _levels(document: dict[str, Any]) -> dict[str, Any]:
    levels = document.get("levels")
    if not isinstance(levels, dict):
        raise MaterializationError("source-selection manifest has no levels")
    return levels


def _require_admission(document: dict[str, Any], selected: dict[str, Any]) -> None:
    """Reject the proposal manifest before creating or replacing output."""
    schema = document.get("schema")
    if not isinstance(schema, str) or not schema.startswith("competitive-corpus-source-selection."):
        return
    admission = document.get("admission")
    admitted = admission.get("admitted_levels") if isinstance(admission, dict) else None
    if not isinstance(admitted, list) or any(level not in admitted for level in selected):
        raise MaterializationError("admission_pending: source-selection proposal is not admitted")
    pending = [
        level
        for level, value in selected.items()
        if not isinstance(value, dict) or value.get("status") != "admitted"
    ]
    if pending:
        raise MaterializationError(
            f"admission_pending: levels are not admitted: {', '.join(sorted(pending))}"
        )


def _entry(level: str, value: Any) -> tuple[list[str], dict[str, int], str]:
    if not isinstance(value, dict):
        raise MaterializationError(f"selection for {level} must be an object")
    raw_sources = value.get("sources")
    if not isinstance(raw_sources, list) or not raw_sources or not all(
        isinstance(source, (str, os.PathLike)) and str(source) for source in raw_sources
    ):
        raise MaterializationError(f"selection for {level} must list explicit sources")
    mode = value.get("admission_mode", "exact")
    if mode not in {"exact", "lower_bound"}:
        raise MaterializationError(f"selection for {level} has invalid admission mode")
    requirements = value.get("requirements", value.get("totals"))
    if mode == "lower_bound":
        requirements = value.get("minimums", value.get("requirements_min", requirements))
        if requirements is None and all(f"{key}_min" in value for key in _REQUIRED_TOTALS):
            requirements = {key: value[f"{key}_min"] for key in _REQUIRED_TOTALS}
    if not isinstance(requirements, dict) or set(requirements) != _REQUIRED_TOTALS:
        raise MaterializationError(f"selection for {level} must declare requirements")
    if not all(isinstance(item, int) and not isinstance(item, bool) and item >= 0 for item in requirements.values()):
        raise MaterializationError(f"selection for {level} has invalid requirements")
    return [str(source) for source in raw_sources], {key: requirements[key] for key in _REQUIRED_TOTALS}, mode


def materialize_levels(
    selection_manifest: str | os.PathLike[str],
    destination: str | os.PathLike[str],
) -> dict[str, dict[str, Any]]:
    """Materialize all selected L1-L4 levels as one atomic publication.

    ``selection_manifest`` must contain ``levels`` entries with explicit
    ``sources`` and exact ``requirements``.  L5/L6 entries are rejected rather
    than ignored, and omitted levels are not inferred.  The destination is
    unchanged if any level fails.
    """
    document = _read_selection(selection_manifest)
    selected = _levels(document)
    _require_admission(document, selected)
    blocked = sorted(set(selected) - _ALLOWED_LEVELS)
    if blocked:
        raise MaterializationError(f"levels are not materializable: {', '.join(blocked)}")
    if not selected:
        raise MaterializationError("source-selection manifest selected no levels")

    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    results: dict[str, dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        staging = Path(temporary) / destination.name
        for level in sorted(selected):
            sources, requirements, admission_mode = _entry(level, selected[level])
            # The builder writes provenance (source path, commit/archive hash,
            # and every file hash) into each level's own manifest.
            results[level] = materialize_corpus(
                level,
                list(sources),
                staging / level,
                requirements=requirements,
                admission_mode=admission_mode,
            )
        backup = Path(temporary) / "previous"
        had_previous = destination.exists()
        if had_previous:
            os.replace(destination, backup)
        try:
            os.replace(staging, destination)
        except BaseException:
            if had_previous:
                os.replace(backup, destination)
            raise
        if had_previous:
            shutil.rmtree(backup)
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Materialize an admitted competitive corpus selection."
    )
    parser.add_argument("selection_manifest", type=Path, help="source-selection manifest JSON")
    parser.add_argument("destination", type=Path, help="directory for the materialized corpus")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        materialize_levels(args.selection_manifest, args.destination)
    except MaterializationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


__all__ = ["build_parser", "main", "materialize_levels"]


if __name__ == "__main__":
    raise SystemExit(main())
