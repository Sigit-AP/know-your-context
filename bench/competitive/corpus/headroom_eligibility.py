"""Deterministic per-file eligibility records for the pinned Headroom source.

This module evaluates the wave-1 Headroom rule set
(``.superpowers/finish-loop/wave1/headroom-eligibility.json``) against the file
list tracked at the pinned commit and emits one machine-readable record per
tracked path, so the nested corpus planner can consume Headroom metadata with
the same shape as Graphify and CodeGraph.

Scope and honesty boundaries:

* Eligibility metadata only. Nothing is copied, admitted, or materialized, no
  product is run, and no bytes on disk are verified against these hashes. A
  separate independent check owns byte-level verification.
* Not legal advice and not an approval. The rules are a path-scoped internal
  ingestion classification derived from the wave-1 artifact; the same
  artifact's authorization basis is the existing user authorization in
  ``docs/plans/FINISH-COORDINATOR.md``.
* Only committed blobs of the pinned commit are read (``git cat-file blob``),
  never the worktree, and evaluation refuses on a HEAD mismatch or a dirty
  worktree, so a record can never describe uncommitted local content.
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

SOURCE_ID = "headroom"
DEFAULT_SOURCE = Path("/root/src/headroom")

#: Wave-1 pin. Both constants come from
#: ``.superpowers/finish-loop/wave1/headroom-eligibility.json`` and are
#: recomputed from the real repository on every run.
PINNED_COMMIT = "df11f2749862a0090db11f7fca3e7dc42a75b612"
PINNED_TRACKED_FILE_COUNT = 2641
PINNED_TRACKED_LISTING_SHA256 = "9bfb52f8e80ceb39a194b3ba52ea2d87785411c48ac60b40650522c86acc3a19"

SCHEMA = "headroom-path-eligibility-per-file/v1"

ELIGIBLE = "eligible_internal_ingestion"
EXCLUDE = "exclude"

#: Include scopes exactly as enumerated by wave-1 rule R1.
R1_SCOPE_PREFIXES: tuple[str, ...] = (
    "headroom/",
    "crates/",
    "plugins/headroom-oauth2/",
    "tests/",
    "benchmarks/",
    "docs/",
    "wiki/",
    "scripts/",
    "deploy/",
    "e2e/",
)

#: Root project files named by wave-1 rule R1, plus the tracked legal files it
#: requires retaining (``LICENSE``/``NOTICE`` are the wave-1 evidence paths).
R1_ROOT_FILES: frozenset[str] = frozenset(
    {
        "README.md",
        "README.id.md",
        "CONTRIBUTING.md",
        "CODE_OF_CONDUCT.md",
        "SECURITY.md",
        "RUST_DEV.md",
        "Makefile",
        "Dockerfile",
        "docker-compose.yml",
        "Cargo.toml",
        "pyproject.toml",
        "LICENSE",
        "NOTICE",
    }
)

#: wave-1 rule R2, the only reviewed vendored-asset exception (MIT in NOTICE).
R2_DASHBOARD_ASSETS: frozenset[str] = frozenset(
    {
        "headroom/dashboard/static/tailwind.min.js",
        "headroom/dashboard/static/alpine.min.js",
    }
)

#: wave-1 rule X1. ``headroom/evals/datasets.py`` declares CC-BY-NC-SA-4.0; the
#: dataset content paths it names or loads (HuggingFace hub ids, BFCL json) are
#: not tracked in this repository, so only the module itself matches today. The
#: content patterns stay in place so a later tree that vendors them is excluded
#: rather than silently admitted.
X1_PATHS: frozenset[str] = frozenset({"headroom/evals/datasets.py"})
X1_CONTENT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^headroom/evals/datasets/"),
    re.compile(r"(^|/)BFCL_v3_[^/]*\.json$"),
)

#: wave-1 rule X2. Named lock records plus the same lock-record class
#: (dependency resolution output) at any depth.
X2_SBOM_PREFIX = "sbom/"
X2_LOCK_BASENAMES: frozenset[str] = frozenset(
    {
        "Cargo.lock",
        "uv.lock",
        "bun.lock",
        "bun.lockb",
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "poetry.lock",
    }
)

#: wave-1 rule X3. Release-generated changelog material, generated reports and
#: benchmark result outputs, and tracked build/bundled dist output.
#: ``CHANGELOG.md`` is produced by release-please
#: (``.github/workflows/changelog-guard.yml``) and ``.changelog.md`` is written by
#: ``scripts/changelog-gen.py`` / ``.github/workflows/release.yml``.
X3_EXACT_PATHS: frozenset[str] = frozenset({"CHANGELOG.md", ".changelog.md"})
X3_PREFIXES: tuple[str, ...] = (
    "benchmarks/results/",
    "headroom/providers/opencode/_dist/",
)

#: wave-1 rule X5. A full text scan of the pinned tree for CC-BY-NC/non-commercial,
#: NOASSERTION, proprietary, "all rights reserved", credential, telemetry and
#: user-data markers found no additional tracked path in a restrictive scope:
#: the only hits are ``headroom/evals/datasets.py`` (already X1), the SBOM files
#: (already X2), vendored Litellm pricing data (already X4) and prose mentions
#: inside repository-authored source/docs, which are not a license scope. The
#: rule stays declared and evaluated so a future tree that does match is
#: excluded instead of silently folded into an include.
X5_PATHS: frozenset[str] = frozenset()

#: wave-1 rule X4. Vendored/third-party scope, matched on whole path
#: components so ``crates/headroom-proxy/src/bedrock/vendor.rs`` stays
#: repository source. The vendored LiteLLM price snapshot is the tracked
#: third-party data file named by the rule's "downloaded artifacts" clause
#: (refreshed by ``scripts/refresh_model_limits.sh``).
X4_EXACT_PATHS: frozenset[str] = frozenset(
    {"crates/headroom-proxy/data/model_prices_and_context_window.json"}
)
X4_PATH_COMPONENTS: frozenset[str] = frozenset(
    {"vendor", "vendored", "node_modules", "third_party", "third-party"}
)

RULE_IDS: tuple[str, ...] = (
    "X1_DATASET",
    "X2_LOCK_OR_SBOM",
    "X3_GENERATED",
    "X4_VENDOR_THIRD_PARTY",
    "X5_RESTRICTIVE",
    "X_TEXT",
    "X_EMPTY",
    "R2_DASHBOARD_ASSET",
    "R1_SCOPE",
    "D_DEFAULT",
)

RULE_DESCRIPTIONS: dict[str, str] = {
    "X1_DATASET": (
        "wave-1 X1: headroom/evals/datasets.py declares CC-BY-NC-SA-4.0, and the "
        "dataset/content paths it names or loads are excluded with it."
    ),
    "X2_LOCK_OR_SBOM": (
        "wave-1 X2: sbom/** and lock records are dependency metadata, not a grant; "
        "named Cargo.lock/uv.lock/docs/bun.lock plus the same lock-record class."
    ),
    "X3_GENERATED": (
        "wave-1 X3: release-generated changelog material, generated reports, "
        "benchmark result outputs and tracked bundled dist output."
    ),
    "X4_VENDOR_THIRD_PARTY": (
        "wave-1 X4: vendored or third-party scope without exact permissive notice; "
        "matched on whole path components. R2 is the only reviewed asset exception."
    ),
    "X5_RESTRICTIVE": (
        "wave-1 X5: proprietary, non-commercial, UNKNOWN, NOASSERTION, model-training "
        "data, credential, telemetry, user-data or secret scope."
    ),
    "X_TEXT": (
        "Safety override: only UTF-8-decodable, NUL-free text can be ingested; "
        "binary or undecodable content is excluded regardless of path scope."
    ),
    "X_EMPTY": (
        "Safety override: zero-byte files are excluded because the corpus planner "
        "requires positive bytes and the allocator rejects empty files."
    ),
    "R2_DASHBOARD_ASSET": (
        "wave-1 R2: the two dashboard assets have exact MIT evidence in NOTICE and "
        "are admitted as internal implementation inputs only."
    ),
    "R1_SCOPE": (
        "wave-1 R1: tracked repository-authored source, tests, benchmarks, docs, "
        "scripts, configuration and the named root project files."
    ),
    "D_DEFAULT": (
        "Default decision: no reviewed include rule matches this path, so it stays "
        "excluded until a rule change is reviewed."
    ),
}

RULE_DECISIONS: dict[str, str] = {
    **{rule: EXCLUDE for rule in ("X1_DATASET", "X2_LOCK_OR_SBOM", "X3_GENERATED",
                                  "X4_VENDOR_THIRD_PARTY", "X5_RESTRICTIVE", "X_TEXT",
                                  "X_EMPTY", "D_DEFAULT")},
    **{rule: ELIGIBLE for rule in ("R2_DASHBOARD_ASSET", "R1_SCOPE")},
}

LIMITATIONS: tuple[str, ...] = (
    "Eligibility metadata only: this artifact does not verify that bytes on disk match the "
    "recorded sha256/bytes/loc values. A separate independent verification check owns that.",
    "Not legal advice and not an approval: these are path-scoped internal-ingestion "
    "classifications under the existing user authorization, not a redistribution permission.",
    "Whole-file granularity: a rule that names a section (release-generated changelog "
    "sections) excludes the whole file, because the corpus ingests whole files.",
    "loc is a raw newline count for every record, by design of the corpus allocator. For "
    "excluded non-text files that number is a byte-stream newline count, not a text line count.",
    "Paths outside the wave-1 enumerated include scopes stay excluded by default even when "
    "they look repository-authored; widening that is a reviewed rule change, not an implicit "
    "evaluation decision.",
    "Rule matching is path-based, so content mentions of restrictive licenses, "
    "auto-generated markers or third-party terms do not by themselves exclude a "
    "repository-authored source file.",
)


class EligibilityError(ValueError):
    """Raised when the pinned source cannot be evaluated honestly."""


def _git(source: Path, *args: str) -> bytes:
    try:
        return subprocess.run(
            ["git", "-C", str(source), *args], check=True, capture_output=True
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise EligibilityError(f"not a usable Git source: {source}") from exc


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _path_matches(text: str) -> str | None:
    """Return the rule id deciding ``text`` from its path alone, excludes first."""
    if text in X1_PATHS or any(pattern.search(text) for pattern in X1_CONTENT_PATTERNS):
        return "X1_DATASET"
    if text.startswith(X2_SBOM_PREFIX) or text.rsplit("/", 1)[-1] in X2_LOCK_BASENAMES:
        return "X2_LOCK_OR_SBOM"
    if text in X3_EXACT_PATHS or text.startswith(X3_PREFIXES):
        return "X3_GENERATED"
    if text in X4_EXACT_PATHS or X4_PATH_COMPONENTS.intersection(text.split("/")[:-1]):
        return "X4_VENDOR_THIRD_PARTY"
    if text in X5_PATHS:
        return "X5_RESTRICTIVE"
    if text in R2_DASHBOARD_ASSETS:
        return "R2_DASHBOARD_ASSET"
    if text.startswith(R1_SCOPE_PREFIXES) or text in R1_ROOT_FILES:
        return "R1_SCOPE"
    return None


def classify(path: str, data: bytes) -> tuple[str, str]:
    """Classify one file's path and content. Exclusions precede includes.

    Returns ``(classification, rule_id)``. Content safety overrides run after
    the path-based exclusions so a file is attributed to the licensing rule
    that excludes it when both apply, and to the safety rule otherwise.
    """
    if not isinstance(path, str) or not path or path.startswith("/") or ".." in path.split("/"):
        raise EligibilityError(f"invalid repository-relative path: {path!r}")
    if not isinstance(data, bytes):
        raise EligibilityError("file content must be bytes")
    rule_id = _path_matches(path)
    if rule_id is not None and RULE_DECISIONS[rule_id] == EXCLUDE:
        return EXCLUDE, rule_id
    # Content safety overrides run before any include decision: an empty or
    # non-text file cannot be ingested whatever scope its path falls in.
    if not data:
        return EXCLUDE, "X_EMPTY"
    if _is_nontext(data):
        return EXCLUDE, "X_TEXT"
    rule_id = rule_id or "D_DEFAULT"
    return RULE_DECISIONS[rule_id], rule_id


def _is_nontext(data: bytes) -> bool:
    if b"\x00" in data:
        return True
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def pinned_tree(
    source: str | os.PathLike[str],
    pin: str = PINNED_COMMIT,
    *,
    expected_tracked_count: int | None = None,
    expected_tracked_listing_sha256: str | None = None,
) -> list[dict[str, Any]]:
    """Read every committed blob of ``pin`` and refuse on any integrity drift.

    Only the object database is read. A HEAD other than ``pin``, a dirty
    worktree, a tracked-file count or tracked-path listing hash that differs
    from the wave-1 evidence, duplicate paths, or an unreadable blob all raise
    :class:`EligibilityError` instead of producing records.
    """
    if not re.fullmatch(r"[0-9a-f]{40}", pin):
        raise EligibilityError(f"invalid commit pin: {pin!r}")
    source = Path(source).resolve()
    if not source.is_dir():
        raise EligibilityError(f"pinned source directory is missing: {source}")
    head = _git(source, "rev-parse", "HEAD").decode().strip()
    if head != pin:
        raise EligibilityError(f"pinned commit mismatch: HEAD is {head}, expected {pin}")
    if _git(source, "status", "--porcelain"):
        raise EligibilityError(f"pinned source is dirty: {source}")

    listing = _git(source, "ls-tree", "-r", "-z", pin)
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    names: list[bytes] = []
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        metadata, raw_name = entry.split(b"\t", 1)
        fields = metadata.split()
        mode, object_id = fields[0].decode("ascii"), fields[2].decode("ascii")
        if mode not in {"100644", "100755"}:
            raise EligibilityError(f"unsupported tracked object mode {mode} for {raw_name!r}")
        path = os.fsdecode(raw_name)
        if path in seen:
            raise EligibilityError(f"duplicate tracked path: {path}")
        seen.add(path)
        names.append(raw_name)
        entries.append(
            {
                "path": path,
                "git_mode": mode,
                "git_blob": object_id,
                "data": _git(source, "cat-file", "blob", object_id),
            }
        )

    listing_sha256 = _sha256(b"\0".join(names) + b"\0")
    if expected_tracked_count is not None and len(entries) != expected_tracked_count:
        raise EligibilityError(
            f"tracked file count mismatch: {len(entries)}, expected {expected_tracked_count}"
        )
    if expected_tracked_listing_sha256 is not None and listing_sha256 != expected_tracked_listing_sha256:
        raise EligibilityError(
            "tracked path listing sha256 mismatch: "
            f"{listing_sha256}, expected {expected_tracked_listing_sha256}"
        )
    return entries


def records(
    entries: Iterable[Mapping[str, Any]],
    source_id: str = SOURCE_ID,
) -> list[dict[str, Any]]:
    """Build per-file records ordered by UTF-8 path bytes.

    ``loc`` is the raw newline count (``data.count(b"\\n")``) to match the
    corpus allocator convention, never ``splitlines()``.
    """
    built = []
    for entry in entries:
        path = entry["path"]
        data = entry["data"]
        classification, rule_id = classify(path, data)
        built.append(
            {
                "source_id": source_id,
                "path": path,
                "sha256": _sha256(data),
                "bytes": len(data),
                "loc": data.count(b"\n"),
                "classification": classification,
                "rule_id": rule_id,
                "git_blob": entry["git_blob"],
                "git_mode": entry["git_mode"],
            }
        )
    built.sort(key=lambda record: record["path"].encode("utf-8"))
    paths = [record["path"] for record in built]
    if len(paths) != len(set(paths)):
        raise EligibilityError("duplicate path after record construction")
    return built


def _totals(files: Sequence[Mapping[str, Any]], field: str) -> dict[str, int]:
    totals = {ELIGIBLE: 0, EXCLUDE: 0}
    for record in files:
        totals[record["classification"]] += record[field]
    return totals


def evaluate(
    source: str | os.PathLike[str] = DEFAULT_SOURCE,
    pin: str = PINNED_COMMIT,
    *,
    expected_tracked_count: int | None = None,
    expected_tracked_listing_sha256: str | None = None,
) -> dict[str, Any]:
    """Evaluate the wave-1 Headroom rule set against the pinned tracked tree.

    The commit pin and clean-worktree refusal always apply. The wave-1
    tracked-count and tracked-listing hashes are optional integrity pins; the
    CLI supplies them for the real source, while synthetic fixtures in tests
    pass their own values or none.
    """
    source = Path(source).resolve()
    entries = pinned_tree(
        source,
        pin,
        expected_tracked_count=expected_tracked_count,
        expected_tracked_listing_sha256=expected_tracked_listing_sha256,
    )
    files = records(entries)
    counts = {ELIGIBLE: 0, EXCLUDE: 0}
    counts_by_rule = dict.fromkeys(RULE_IDS, 0)
    for record in files:
        counts[record["classification"]] += 1
        counts_by_rule[record["rule_id"]] += 1
    breakdown: dict[str, dict[str, int]] = {}
    for record in files:
        if record["rule_id"] != "D_DEFAULT":
            continue
        scope = record["path"].split("/", 1)[0] + "/" if "/" in record["path"] else "<root files>"
        entry = breakdown.setdefault(scope, {"files": 0, "bytes": 0})
        entry["files"] += 1
        entry["bytes"] += record["bytes"]
    return {
        "schema": SCHEMA,
        "artifact_kind": "internal_ingestion_eligibility_per_file",
        "source_id": SOURCE_ID,
        "source_root": str(source),
        "head": pin,
        "working_tree_clean": True,
        "tracked_file_count": len(files),
        "tracked_path_listing_sha256": _sha256(
            b"\0".join(record["path"].encode("utf-8", "surrogateescape") for record in files) + b"\0"
        ),
        "pinned": {
            "commit": PINNED_COMMIT,
            "tracked_file_count": PINNED_TRACKED_FILE_COUNT,
            "tracked_path_listing_sha256": PINNED_TRACKED_LISTING_SHA256,
            "rule_source": ".superpowers/finish-loop/wave1/headroom-eligibility.json",
        },
        "rule_order": list(RULE_IDS),
        "rule_decisions": dict(RULE_DECISIONS),
        "rules": [
            {
                "id": rule,
                "decision": RULE_DECISIONS[rule],
                "description": RULE_DESCRIPTIONS[rule],
            }
            for rule in RULE_IDS
        ],
        "counts": counts,
        "bytes_by_classification": _totals(files, "bytes"),
        "loc_by_classification": _totals(files, "loc"),
        "counts_by_rule": counts_by_rule,
        # Scope-level view of the default-excluded set, so a reviewer widening
        # R1 sees exactly what is at stake instead of re-deriving it.
        "default_exclude_breakdown": dict(sorted(breakdown.items())),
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
        description="Emit per-file Headroom internal-ingestion eligibility records."
    )
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="pinned source repository")
    parser.add_argument("--pin", default=PINNED_COMMIT, help="pinned commit (40 hex characters)")
    parser.add_argument("--json", type=Path, default=None, help="write the full record document here")
    parser.add_argument(
        "--no-integrity-pin",
        action="store_true",
        help="skip the wave-1 tracked-count/listing checks (only for synthetic test sources)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        document = evaluate(
            args.source,
            args.pin,
            expected_tracked_count=None if args.no_integrity_pin else PINNED_TRACKED_FILE_COUNT,
            expected_tracked_listing_sha256=(
                None if args.no_integrity_pin else PINNED_TRACKED_LISTING_SHA256
            ),
        )
    except EligibilityError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json is not None:
        write_json(document, args.json)
    summary = {
        "head": document["head"],
        "tracked_file_count": document["tracked_file_count"],
        "counts": document["counts"],
        "bytes_by_classification": document["bytes_by_classification"],
        "loc_by_classification": document["loc_by_classification"],
        "counts_by_rule": document["counts_by_rule"],
    }
    print(json.dumps(summary, indent=2))
    return 0


__all__ = [
    "ELIGIBLE",
    "EXCLUDE",
    "EligibilityError",
    "PINNED_COMMIT",
    "PINNED_TRACKED_FILE_COUNT",
    "PINNED_TRACKED_LISTING_SHA256",
    "RULE_IDS",
    "SCHEMA",
    "SOURCE_ID",
    "build_parser",
    "classify",
    "evaluate",
    "main",
    "pinned_tree",
    "records",
    "write_json",
]


if __name__ == "__main__":
    raise SystemExit(main())