"""Wave Build 0 manifest validator (stdlib only).

This validates identity and canonical cell completeness; it never scores a cell.

It also owns the four integrity primitives a manifest cannot express on its own
(docs/frameworks/LEDGER.md L-014/L-015; docs/research/l1-throughput-calibration.md §1.3,
§2.5; l1-run9-verification.md §5):

``code_identity()``
    Pins the module tree the interpreter actually loads. An editable install's
    ``executable_sha256`` hashes a launcher shim that is byte-identical in every run,
    so it is recorded for provenance and labelled as *not* the code pin.

``instrument_identity()``
    Pins the *measuring* tree (``bench/competitive``) plus its entry points as a second,
    distinct identity. run10 froze ``src/`` only, so its harness (``21798cbd…``) is
    identified but unrecoverable: the run is auditable, not re-executable. The freeze
    records both identities and names the pair a "same result" claim rests on.

``write_run_freeze()``
    Writes the freeze inside the run directory. A shared path (``L1/wave6/``) only
    ever receives a pointer, because a shared mutable target means each run overwrites
    its predecessor's evidence -- run8's tree digest is gone for exactly that reason.
    With ``instrument_root`` it also archives the executed harness and its byte cost.

``pairwise_verdict()``
    Refuses to compare two host windows. Its tolerance is a within-window band
    (``tol = max(floor, 5%, max(band_a, band_b) / 2)``); measured between-window swings
    on byte-identical inputs are 1.7x / 4.4x / 4.6x that tolerance for
    ``ingest_wall_s`` / ``query_all_p50_ms`` / ``solo_w1_p50_ms``, so a cross-window
    verdict would be decided by host state. Widening the band until it spans a window
    swing would make every comparison "equal"; the honest answer is refusal.

Plus ``validate_run_coverage()``: a cross-product metric is unreadable without the
accepted-file count each product measured on (L-015).
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import platform
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# The coverage declaration is parsed by a sibling stdlib-only module.  Resolve it both
# ways the file is executed: ``python -m bench.competitive.verifier`` (repo root on
# sys.path) and a bare ``python bench/competitive/verifier.py`` (bench/ is not).
try:  # pragma: no cover - import path depends on how the module is launched
    from bench.competitive.coverage import validate_coverage as _validate_coverage
except ImportError:  # pragma: no cover
    import sys as _sys

    _sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from bench.competitive.coverage import validate_coverage as _validate_coverage

LEVELS = tuple(f"L{i}" for i in range(1, 7))
PRODUCTS = ("kyc", "graphify", "codegraph")
EXPECTED_CELLS = tuple((level, product) for level in LEVELS for product in PRODUCTS)
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_HEAD = re.compile(r"^[0-9a-f]{40}$")
_STATUSES = {"OK", "ERROR", "FAILED", "TIMEOUT", "MISSING", "INVALID", "BELUM TERUKUR", "N/A"}

# ------------------------------------------------------------------ identity / freeze contract

CODE_DIGEST_ALGORITHM = "module-source-path-sha256-v1"
INSTRUMENT_DIGEST_ALGORITHM = "instrument-source-path-sha256-v1"
# Only what the interpreter loads or executes at runtime. .sql is read by the store
# layer at run time, so a migration edit changes behaviour and must move the digest.
CODE_SUFFIXES = (".py", ".sql")
CODE_EXCLUDED_PARTS = frozenset({"__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache"})
LAUNCHER_PINS = (
    "entry-point script bytes only: for an editable install this is a launcher shim "
    "that is byte-identical in every run and pins nothing about the code that executes"
)
CODE_CANNOT_PIN = (
    "CPython build and version (recorded as interpreter, not hashed)",
    "dependency wheels and native extensions imported from outside the module root",
    "data and configuration read from outside the module root",
)
# L-014: the instrument is the harness, not the product.  ``bench/competitive`` holds
# every module that measures; the entry points are named so a reader can see which
# files a run actually executed rather than inferring it from the tree.
INSTRUMENT_ROOT = "bench/competitive"
INSTRUMENT_ENTRY_POINTS = (
    "runners/l1_baseline.py",
    "run.py",
    "verifier.py",
)
INSTRUMENT_CANNOT_PIN = (
    "the interpreter's own version and native extensions (recorded beside it, not hashed)",
    "third-party packages the harness imports (graphify/codegraph CLIs are pinned by "
    "products.*.executable_sha256, not here)",
    "the host: CPU, memory, kernel and background load — the reason pairwise verdicts "
    "are window-scoped",
    "product binaries: this identity covers the measuring code only",
    "the harness's own self-tests (bench/competitive/test_*.py): they do not run while a "
    "window is measured, so editing one must not make two runs look different",
)
#: Self-tests live in the instrument tree but do not measure; excluding them keeps a test
#: edit from masquerading as an instrument change.
INSTRUMENT_EXCLUDE_PATTERNS = ("test_*.py",)
INSTRUMENT_ARCHIVE_SUBDIR = "instrument"
INSTRUMENT_ARCHIVE_FILENAME = "instrument-file-manifest.txt"
ARCHIVE_CANNOT_PIN = (
    "the process that ran is not reproduced by the bytes alone: argv, environment and "
    "corpus bytes are recorded elsewhere in the run manifest",
)
FREEZE_SUBDIR = "wave6"
FREEZE_FILENAME = "run-freeze.json"
FREEZE_MANIFEST_FILENAME = "code-file-manifest.txt"
POINTER_FILENAME = "run-freeze-pointer.json"
BELUM_TERUKUR = "BELUM TERUKUR"

# Mirror of l1_baseline.METRICS. Duplicated deliberately: the verifier must not import
# the module it verifies, and test_verifier_integrity.py fails if the two drift.
PAIRWISE_TOLERANCE: dict[str, dict[str, float | str]] = {
    "ingest_wall_s": {"direction": "lower", "floor": 1.0},
    "ingest_peak_rss_mb": {"direction": "lower", "floor": 10.0},
    # Deterministic byte metric: a 1.0 MB absolute floor exceeded the whole L1
    # artifact (0.695-0.905 MB), so every pair reported SETARA and run10's
    # 44,275 B (5.72 %) win could not appear (l1-run10-report.md finding 04).
    # A relative band with a 20,971 B cap, clamped below the measured value.
    "ingest_artifact_mb": {"direction": "lower", "floor": 0.0,
                           "rel": 0.02, "abs_cap": 0.02},
    "query_all_p50_ms": {"direction": "lower", "floor": 100.0},
    "solo_w1_p50_ms": {"direction": "lower", "floor": 100.0},
    "query_peak_agg_rss_mb": {"direction": "lower", "floor": 10.0},
    "w1_hit_rate": {"direction": "higher", "floor": 0.0},  # exact-fraction, zero tol
    "w2_hit_rate": {"direction": "higher", "floor": 0.0},  # exact-fraction, zero tol
    "query_error_rate": {"direction": "lower", "floor": 0.01},
    "query_sigkill": {"direction": "lower", "floor": 1.0},
}


class ValidationError(ValueError):
    """Raised when a manifest cannot support an honest verdict."""


class IntegrityError(ValueError):
    """Raised when evidence cannot support the identity claim it records."""


class CrossWindowComparison(ValueError):
    """Raised when a pairwise verdict would compare two host windows."""


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _within(path: Path, parent: Path) -> bool:
    """True when ``path`` resolves inside ``parent``."""
    try:
        path.resolve().relative_to(parent.resolve())
    except ValueError:
        return False
    return True


def module_tree_digest(module_root: Path, *,
                       suffixes: tuple[str, ...] = CODE_SUFFIXES,
                       exclude: tuple[str, ...] = ()) -> tuple[str, dict[str, str]]:
    """Content digest over every source file the interpreter loads from ``module_root``.

    Paths are module-relative and sorted, so the same bytes on another host produce the
    same digest; nothing outside the module root, no mtime and no absolute path enters
    the hash. Returns ``(digest, {relative_path: sha256})``.
    """
    root = Path(module_root).resolve()
    if not root.is_dir():
        raise IntegrityError(f"module root is not a directory: {root}")
    files: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in suffixes:
            continue
        if CODE_EXCLUDED_PARTS.intersection(path.parts):
            continue
        if any(fnmatch.fnmatch(path.name, pattern) for pattern in exclude):
            continue
        files[path.relative_to(root).as_posix()] = _sha256_file(path)
    if not files:
        raise IntegrityError(f"no {suffixes} files under {root}: nothing to pin")
    digest = hashlib.sha256()
    for rel, sha in files.items():
        digest.update(rel.encode())
        digest.update(b"\0")
        digest.update(sha.encode())
        digest.update(b"\n")
    return digest.hexdigest(), files


def instrument_identity(instrument_root: Path, *,
                        entry_points: tuple[str, ...] = INSTRUMENT_ENTRY_POINTS) -> dict[str, Any]:
    """Pin the harness that measures, as a distinct identity from the product (L-014).

    run10's freeze recorded ``src/`` only (0 ``bench/`` entries) while the harness that
    ran (``21798cbd…``, 71 772 B) was rewritten minutes later. The run was then
    auditable but not re-executable. This identity covers every ``.py`` under
    ``instrument_root`` plus the named entry points, which must exist.
    """
    root = Path(instrument_root).resolve()
    digest, files = module_tree_digest(root, suffixes=(".py",),
                                       exclude=INSTRUMENT_EXCLUDE_PATTERNS)
    missing = [rel for rel in entry_points if rel not in files]
    if missing:
        raise IntegrityError(
            f"declared entry point(s) {missing} are not under {root}: the freeze would pin "
            "a tree this run did not execute")
    total_bytes = sum((root / rel).stat().st_size for rel in files)
    return {
        "kind": "bench-instrument-tree",
        "instrument_root": str(root),
        "digest_algorithm": INSTRUMENT_DIGEST_ALGORITHM,
        "instrument_sha256": digest,
        "instrument_file_count": len(files),
        "instrument_bytes": total_bytes,
        "instrument_files": files,
        "entry_points": {rel: files[rel] for rel in entry_points},
        "pins": (
            f"every .py file under {INSTRUMENT_ROOT}, by instrument-relative path and "
            "content, plus the named entry points; self-tests (test_*.py) are excluded"
        ),
        "cannot_pin": list(INSTRUMENT_CANNOT_PIN),
    }


def _result_digest(product_sha: str, instrument_sha: str | None) -> str:
    """The identity a 'same result' claim rests on: product **and** instrument."""
    material = f"product:{product_sha}\ninstrument:{instrument_sha or 'UNPINNED'}\n"
    return hashlib.sha256(material.encode()).hexdigest()


def code_identity(module_root: Path, *, launcher: Path | None = None,
                  instrument_root: Path | None = None,
                  entry_points: tuple[str, ...] = INSTRUMENT_ENTRY_POINTS) -> dict[str, Any]:
    """Record what executes, not what launches it.

    ``code_sha256`` covers the product module tree. ``instrument_root`` adds the
    measuring harness as a *separate* identity: ``instrument.instrument_sha256`` is the
    harness, ``result_sha256`` is the pair. A product-identical rerun under a different
    instrument is a different experiment, so the pair — not ``code_sha256`` — is what a
    reproduced result rests on. ``launcher`` is recorded beside them and labelled with
    what it does and does not pin, so no reader can mistake the shim hash for a code pin.
    """
    digest, files = module_tree_digest(module_root)
    identity: dict[str, Any] = {
        "kind": "python-module-tree",
        "module_root": str(Path(module_root).resolve()),
        "digest_algorithm": CODE_DIGEST_ALGORITHM,
        "code_sha256": digest,
        "code_file_count": len(files),
        "code_files": files,
        "interpreter": platform.python_version(),
        "pins": "every .py/.sql file under module_root, by module-relative path and content",
        "cannot_pin": list(CODE_CANNOT_PIN),
    }
    instrument: dict[str, Any] | None = None
    if instrument_root is not None:
        instrument = instrument_identity(instrument_root, entry_points=entry_points)
        identity["instrument"] = instrument
    instrument_sha = instrument["instrument_sha256"] if instrument is not None else None
    identity["result_sha256"] = _result_digest(digest, instrument_sha)
    if launcher is not None:
        launcher_path = Path(launcher)
        identity["launcher"] = {
            "path": str(launcher_path),
            "sha256": _sha256_file(launcher_path) if launcher_path.is_file() else None,
            "pins": LAUNCHER_PINS,
        }
    return identity


def code_identity_diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """File-level comparison of two recorded identities. Fails closed when incomparable.

    Covers both halves: a ``bench/`` edit appears in ``instrument_changed`` even though
    ``code_sha256`` (the product) is untouched — the L-014 blindness, made visible.
    """
    if (before.get("digest_algorithm") != after.get("digest_algorithm")
            or before.get("module_root") != after.get("module_root")):
        return {"comparable": False, "same": False, "changed": [], "added": [], "removed": [],
                "instrument_changed": [], "instrument_added": [], "instrument_removed": [],
                "reason": "different digest algorithm or module root: digests are not comparable"}
    files_before = before.get("code_files") or {}
    files_after = after.get("code_files") or {}
    changed = sorted(rel for rel in files_before.keys() & files_after.keys()
                     if files_before[rel] != files_after[rel])
    added = sorted(files_after.keys() - files_before.keys())
    removed = sorted(files_before.keys() - files_after.keys())

    instrument_before = (before.get("instrument") or {}).get("instrument_files") or {}
    instrument_after = (after.get("instrument") or {}).get("instrument_files") or {}
    instrument_changed = sorted(rel for rel in instrument_before.keys() & instrument_after.keys()
                                if instrument_before[rel] != instrument_after[rel])
    instrument_added = sorted(instrument_after.keys() - instrument_before.keys())
    instrument_removed = sorted(instrument_before.keys() - instrument_after.keys())
    instrument_same = (not (instrument_changed or instrument_added or instrument_removed)
                       and (before.get("instrument") or {}).get("instrument_sha256")
                       == (after.get("instrument") or {}).get("instrument_sha256"))

    return {
        "comparable": True,
        "same": not (changed or added or removed) and instrument_same
        and before.get("code_sha256") == after.get("code_sha256"),
        "changed": changed,
        "added": added,
        "removed": removed,
        "instrument_changed": instrument_changed,
        "instrument_added": instrument_added,
        "instrument_removed": instrument_removed,
    }


def run_freeze_dir(run_dir: Path) -> Path:
    """Freeze location for one run: ``<run_dir>/wave6/``. Never a shared directory."""
    return Path(run_dir).resolve() / FREEZE_SUBDIR


def write_run_freeze(run_dir: Path, *, run_id: str, module_root: Path,
                     launcher: Path | None = None,
                     repo_tree: dict[str, Any] | None = None,
                     shared_root: Path | None = None,
                     instrument_root: Path | None = None,
                     entry_points: tuple[str, ...] = INSTRUMENT_ENTRY_POINTS,
                     archive_instrument: bool = True) -> dict[str, Any]:
    """Write the freeze into its own run directory.

    Two identities are recorded (L-014): the **product** (``module_root``) and the
    **instrument** (``instrument_root``, every module of the harness), plus
    ``identities.same_result_rests_on`` naming both — a product-identical rerun under a
    different harness is a different experiment.  When ``instrument_root`` is given and
    ``archive_instrument`` is true the executed harness is copied into
    ``<run_dir>/wave6/instrument/`` and its cost recorded, which turns *auditable* into
    *re-executable*: run10 kept the harness sha (``21798cbd…``) but lost the bytes.

    ``shared_root`` receives a pointer only: the artifact that proves what code ran must
    live with the run that ran it, or the next run overwrites it (run8 -> run9).
    ``repo_tree`` is recorded verbatim when the caller already has a repo-wide digest.
    """
    if not run_id:
        raise IntegrityError("run_id is required: an unattributed freeze cannot be evidence")
    run_dir = Path(run_dir).resolve()
    freeze_dir = run_freeze_dir(run_dir)
    freeze_dir.mkdir(parents=True, exist_ok=True)
    identity = code_identity(module_root, launcher=launcher,
                             instrument_root=instrument_root, entry_points=entry_points)
    instrument = identity.get("instrument")
    freeze_path = freeze_dir / FREEZE_FILENAME
    freeze: dict[str, Any] = {
        "schema": "l1-run-freeze.v3",
        "run_id": run_id,
        "run_dir": str(run_dir),
        "freeze_path": str(freeze_path),
        "frozen_at_utc": _utcnow(),
        "digest_algorithm": CODE_DIGEST_ALGORITHM,
        "code_sha256": identity["code_sha256"],
        "code_file_count": identity["code_file_count"],
        "code_identity": identity,
        "identities": {
            "product": {
                "kind": "product",
                "digest_algorithm": CODE_DIGEST_ALGORITHM,
                "sha256": identity["code_sha256"],
                "claim": "this product's own behaviour: what the code under module_root does",
            },
            "instrument": None if instrument is None else {
                "kind": "instrument",
                "digest_algorithm": INSTRUMENT_DIGEST_ALGORITHM,
                "sha256": instrument["instrument_sha256"],
                "claim": "the measurement that produced the numbers, not the product measured",
            },
            "same_result_rests_on": "product + instrument",
            "result_sha256": identity["result_sha256"],
            "claim": (
                "a 'same result' claim rests on identities.product.sha256 AND "
                "identities.instrument.sha256: product-identical bytes measured by a "
                "different instrument are a different experiment"
                + ("" if instrument is not None
                   else "; the instrument was NOT recorded for this run, so only the product "
                        "half is pinned and the run is auditable but not re-executable")
            ),
        },
        "single_shot": True,
        "limitations": list(CODE_CANNOT_PIN),
    }
    if instrument is not None:
        freeze["instrument_identity"] = instrument
        freeze["identities"]["instrument"]["archive"] = (
            "not archived (archive_instrument=False)" if not archive_instrument
            else f"archived under {FREEZE_SUBDIR}/{INSTRUMENT_ARCHIVE_SUBDIR}/")
    if repo_tree is not None:
        freeze["repo_tree"] = dict(repo_tree)
    if instrument is not None and archive_instrument:
        freeze["instrument_archive"] = _archive_instrument(instrument, freeze_dir)
    freeze_path.write_text(json.dumps(freeze, indent=2, sort_keys=True))
    (freeze_dir / FREEZE_MANIFEST_FILENAME).write_text(
        "".join(f"{rel}\n" for rel in identity["code_files"]))
    if instrument is not None and archive_instrument:
        (freeze_dir / INSTRUMENT_ARCHIVE_FILENAME).write_text(
            "".join(f"{rel}\n" for rel in sorted(instrument["instrument_files"])))
    if shared_root is not None:
        _write_freeze_pointer(Path(shared_root), freeze)
    return freeze


def _archive_instrument(instrument: dict[str, Any], freeze_dir: Path) -> dict[str, Any]:
    """Copy the executed harness inside the run dir so the run can be re-executed.

    Bytes are counted, not estimated: the archive's stated cost is the sum of the file
    sizes actually written.  The copies are verified against the recorded digests, so an
    archive that does not reproduce ``instrument_sha256`` fails here rather than later.
    """
    source_root = Path(instrument["instrument_root"])
    target_root = freeze_dir / INSTRUMENT_ARCHIVE_SUBDIR
    if target_root.exists():
        shutil.rmtree(target_root)
    written: dict[str, int] = {}
    for rel, expected in sorted(instrument["instrument_files"].items()):
        source = source_root / rel
        target = target_root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        digest = _sha256_file(target)
        if digest != expected:
            raise IntegrityError(
                f"archived instrument file {rel} has sha256 {digest}, recorded {expected}: "
                "the freeze would not reproduce the bytes that ran")
        written[rel] = target.stat().st_size
    total = sum(written.values())
    return {
        "path": str(target_root),
        "files": len(written),
        "bytes": total,
        "bytes_per_file": written,
        "digest_algorithm": INSTRUMENT_DIGEST_ALGORITHM,
        "instrument_sha256": instrument["instrument_sha256"],
        "reproduces": (
            "every archived file matches its recorded sha256, so the harness can be run "
            "again from this run directory"),
        "cannot_pin": list(ARCHIVE_CANNOT_PIN),
    }


def _write_freeze_pointer(shared_root: Path, freeze: dict[str, Any]) -> Path:
    shared_root.mkdir(parents=True, exist_ok=True)
    pointer_path = shared_root / POINTER_FILENAME
    pointer_path.write_text(json.dumps({
        "schema": "l1-run-freeze-pointer.v1",
        "run_id": freeze["run_id"],
        "run_dir": freeze["run_dir"],
        "freeze_path": freeze["freeze_path"],
        "code_sha256": freeze["code_sha256"],
        "note": "pointer only: the freeze lives with its run and is replaced here by the "
                "next run; this file is not the evidence",
    }, indent=2, sort_keys=True))
    return pointer_path


def assert_per_run_freeze(freeze: dict[str, Any], run_dir: Path) -> None:
    """Refuse a freeze that cannot be attributed to, and located inside, one run."""
    if not freeze.get("run_id"):
        raise IntegrityError(
            "run freeze carries no run_id: this is the shared L1/wave6/ shape, where the last "
            "run to finish owns the only copy and earlier runs' evidence is gone")
    if not freeze.get("freeze_path"):
        raise IntegrityError("run freeze carries no freeze_path: it is not bound to a run directory")
    recorded_run_dir = freeze.get("run_dir")
    if recorded_run_dir and not _within(Path(recorded_run_dir), Path(run_dir)):
        raise IntegrityError(
            f"run freeze records run_dir {recorded_run_dir}, not {Path(run_dir).resolve()}")
    if not _within(Path(freeze["freeze_path"]), Path(run_dir)):
        raise IntegrityError(
            f"run freeze is not per-run: {freeze['freeze_path']} is outside {run_dir} "
            "(a shared mutable freeze target is overwritten by the next run)")


def read_run_freeze(run_dir: Path) -> dict[str, Any]:
    """Read and validate one run's freeze. Missing or shared-target evidence fails closed."""
    freeze_path = run_freeze_dir(run_dir) / FREEZE_FILENAME
    if not freeze_path.is_file():
        raise IntegrityError(f"no run freeze at {freeze_path}: this run has no code freeze")
    try:
        freeze = json.loads(freeze_path.read_text())
    except json.JSONDecodeError as exc:
        raise IntegrityError(f"unreadable run freeze at {freeze_path}: {exc}") from exc
    assert_per_run_freeze(freeze, Path(run_dir))
    return freeze


def assess_run_manifest(manifest: dict[str, Any], *, run_dir: Path | None = None) -> dict[str, Any]:
    """Classify one L1 run manifest's identity claims. Findings, never a score.

    A run is claimable only when it records (a) the product's module-tree digest,
    (b) the *instrument's* digest — L-014: a run whose harness is not pinned is
    auditable but not re-executable — (c) a freeze inside its own run directory, and
    (d) the accepted-file count each product measured on (L-015). Anything else is
    reported, not crashed on: the legacy manifests are the evidence the defects existed.

    Legacy run7-run10 manifests carry none of (b) and (d); they load and are classified,
    never rejected at parse time (additive only).
    """
    findings: list[dict[str, str]] = []
    kyc = (manifest.get("products") or {}).get("kyc") or {}
    identity = kyc.get("code_identity")
    code_sha: str | None = None
    if not isinstance(identity, dict) or not identity:
        findings.append({
            "code": "UNPINNED_EXECUTABLE",
            "detail": f"products.kyc records executable_sha256={kyc.get('executable_sha256')} "
                      "only; for an editable install that is a launcher shim, not the code pin"})
    elif identity.get("digest_algorithm") != CODE_DIGEST_ALGORITHM:
        findings.append({
            "code": "UNKNOWN_CODE_DIGEST",
            "detail": f"digest_algorithm={identity.get('digest_algorithm')!r} is not "
                      f"{CODE_DIGEST_ALGORITHM!r}: digests across runs are not comparable"})
    elif not _SHA256.fullmatch(str(identity.get("code_sha256"))):
        findings.append({"code": "BAD_CODE_DIGEST",
                         "detail": f"code_sha256={identity.get('code_sha256')!r} is not a sha256"})
    else:
        code_sha = str(identity["code_sha256"])

    instrument = manifest.get("instrument_identity")
    if not isinstance(instrument, dict) and isinstance(identity, dict):
        instrument = identity.get("instrument")
    instrument_sha: str | None = None
    if not isinstance(instrument, dict) or not instrument:
        findings.append({
            "code": "UNPINNED_INSTRUMENT",
            "detail": "the manifest records no instrument identity: the harness that measured "
                      "this run is unidentified, so the run is auditable but not re-executable "
                      "(run10's harness 21798cbd… was rewritten and no copy survived)"})
    elif instrument.get("digest_algorithm") != INSTRUMENT_DIGEST_ALGORITHM:
        findings.append({
            "code": "UNKNOWN_INSTRUMENT_DIGEST",
            "detail": f"instrument digest_algorithm={instrument.get('digest_algorithm')!r} is "
                      f"not {INSTRUMENT_DIGEST_ALGORITHM!r}"})
    elif not _SHA256.fullmatch(str(instrument.get("instrument_sha256"))):
        findings.append({"code": "BAD_INSTRUMENT_DIGEST",
                         "detail": f"instrument_sha256={instrument.get('instrument_sha256')!r} "
                                   "is not a sha256"})
    else:
        instrument_sha = str(instrument["instrument_sha256"])

    freeze = manifest.get("freeze")
    if not isinstance(freeze, dict) or not freeze.get("path"):
        findings.append({
            "code": "FREEZE_NOT_RECORDED",
            "detail": "the manifest names no freeze artifact, so nothing ties this run to a "
                      "module-tree digest that a later run cannot overwrite"})
    else:
        if freeze.get("run_id") != manifest.get("run_id"):
            findings.append({
                "code": "FREEZE_WRONG_RUN",
                "detail": f"freeze.run_id={freeze.get('run_id')!r} belongs to another run"})
        if run_dir is not None and not _within(Path(str(freeze["path"])), Path(run_dir)):
            findings.append({
                "code": "FREEZE_NOT_PER_RUN",
                "detail": f"freeze.path={freeze['path']} is outside {Path(run_dir).resolve()}"})

    coverage = manifest.get("coverage") if isinstance(manifest.get("coverage"), dict) else None
    coverage_errors = _coverage_errors(manifest)
    if coverage_errors:
        findings.append({
            "code": "COVERAGE_UNDECLARED",
            "detail": "; ".join(coverage_errors)})

    return {"claimable": not findings, "findings": findings, "code_sha256": code_sha,
            "instrument_sha256": instrument_sha,
            "result_sha256": (identity or {}).get("result_sha256") if isinstance(identity, dict) else None,
            "coverage": coverage,
            "recorded_executable_sha256": kyc.get("executable_sha256")}


def validate_run_coverage(manifest: dict[str, Any]) -> list[str]:
    """Refuse a run whose cross-product metrics have no declared input split (L-015).

    Raises :class:`ValidationError` when any product's accepted/corpus counts or reject
    reason is missing; returns ``[]`` when the coverage block is complete.  Reading a
    legacy manifest is not a validation of it — :func:`assess_run_manifest` classifies
    those as a finding instead of raising, so run7-run10 stay loadable.
    """
    errors = _coverage_errors(manifest)
    if errors:
        raise ValidationError("coverage undeclared: " + "; ".join(errors))
    return []


def _coverage_errors(manifest: dict[str, Any]) -> list[str]:
    """Coverage errors for a run manifest, legacy manifests included (never raises)."""
    if not isinstance(manifest, dict):
        return ["coverage: manifest is not an object"]
    return _validate_coverage(manifest)


def pair_tolerance(metric: str, a: float, b: float, *,
                   band_a: float = 0.0, band_b: float = 0.0) -> float:
    """The within-window tolerance for one pairwise cell.

    Two shapes, both within-window only:

    * absolute-floor metrics: ``max(floor, 5 % of the larger value, band/2)``;
    * metrics with a ``rel`` term (the deterministic byte metric):
      ``min(max(rel * larger, band/2), abs_cap, smaller/2)``.

    The second shape exists because an absolute floor can be *larger than the
    quantity it judges*: on L1 the artifact is 0.695-0.905 MB, so the old 1.0 MB
    floor made every artifact pair SETARA and hid a real 44,275 B (5.72 %) win
    (l1-run10-report.md finding 04).  A relative band cannot exceed the value,
    the absolute cap keeps it meaningful on large artifacts, and the
    ``smaller/2`` clamp guarantees the tolerance never reaches the measured
    value even when the two sides differ by orders of magnitude.
    """
    spec = PAIRWISE_TOLERANCE[metric]
    if spec["direction"] == "higher" and spec["floor"] == 0.0 and spec.get("rel") is None:
        # hit rates are exact fractions: pairwise_verdict short-circuits them, so
        # the advertised tolerance is zero rather than "5 % of a hit rate".
        return 0.0
    noise = max(band_a, band_b) / 2.0
    rel = spec.get("rel")
    if rel is None:
        return max(float(spec["floor"]), 0.05 * max(abs(a), abs(b)), noise)
    larger, smaller = max(abs(a), abs(b)), min(abs(a), abs(b))
    tol = max(float(rel) * larger, noise)
    tol = min(tol, float(spec["abs_cap"]))
    if smaller > 0:
        tol = min(tol, 0.5 * smaller)
    return tol


def pairwise_verdict(metric: str, a: float | None, b: float | None, *,
                     window_a: str | None, window_b: str | None,
                     band_a: float = 0.0, band_b: float = 0.0) -> str:
    """MENANG/SETARA/KALAH for kyc(a) vs opponent(b) inside one host window.

    The tolerance comes from :func:`pair_tolerance` and every term in it is
    within-window: the band is the spread of reps that share one host state, and
    the floor/rel terms assume the host is the same on both sides.

    A between-window swing is larger than that tolerance by 1.7x to 4.6x on
    byte-identical inputs (ingest_wall_s 1.746 s swing vs 1.0 s tolerance;
    query_all_p50_ms 438.5 ms vs 100 ms; solo_w1_p50_ms 456.6 ms vs 100 ms), so
    ``tol`` would be exceeded by host drift alone. Widening it to span the swing
    makes every comparison SETARA, which is not a verdict. A missing window id is
    also refused: an unidentified window cannot be shown to be the same window.
    The only legitimate cross-window comparison is a normalization against an
    in-window calibration factor, which is a separate contract.
    """
    if not window_a or not window_b:
        raise CrossWindowComparison(
            f"{metric}: window id missing (a={window_a!r}, b={window_b!r}); an unidentified "
            "window cannot be assumed to match the other side")
    if window_a != window_b:
        raise CrossWindowComparison(
            f"{metric}: cross-window comparison refused ({window_a} vs {window_b}); tolerance "
            "is a within-window band and between-window swings are 1.7-4.6x it")
    if a is None or b is None:
        return BELUM_TERUKUR
    spec = PAIRWISE_TOLERANCE[metric]
    if spec["direction"] == "higher" and spec["floor"] == 0.0:
        # hit rates: exact-fraction zero-tolerance
        if a == b:
            return "SETARA"
        return "MENANG" if a > b else "KALAH"
    tol = pair_tolerance(metric, a, b, band_a=band_a, band_b=band_b)
    if abs(a - b) <= tol:
        return "SETARA"
    if spec["direction"] == "lower":
        return "MENANG" if a < b else "KALAH"
    return "MENANG" if a > b else "KALAH"


# ------------------------------------------------------------------ manifest validator

def _require(obj: dict[str, Any], key: str, where: str) -> Any:
    if key not in obj:
        raise ValidationError(f"{where}: missing {key}")
    return obj[key]


def _digest(value: Any, name: str) -> None:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValidationError(f"{name}: expected lowercase sha256")


def _code_identity(value: Any, where: str) -> None:
    """Optional block; when present it must state what it pins and be comparable."""
    if not isinstance(value, dict):
        raise ValidationError(f"{where}.code_identity: expected object")
    _digest(_require(value, "code_sha256", f"{where}.code_identity"),
            f"{where}.code_identity.code_sha256")
    for key in ("digest_algorithm", "module_root"):
        if not isinstance(_require(value, key, f"{where}.code_identity"), str) or not value[key]:
            raise ValidationError(f"{where}.code_identity.{key}: expected non-empty string")
    count = _require(value, "code_file_count", f"{where}.code_identity")
    if not isinstance(count, int) or count < 1:
        raise ValidationError(f"{where}.code_identity.code_file_count: expected positive integer")
    if value.get("instrument") is not None:
        _instrument_identity(value["instrument"], f"{where}.code_identity.instrument")


def _instrument_identity(value: Any, where: str) -> None:
    """Optional block: the harness that measured, distinct from the product (L-014)."""
    if not isinstance(value, dict):
        raise ValidationError(f"{where}.instrument_identity: expected object")
    _digest(_require(value, "instrument_sha256", f"{where}.instrument_identity"),
            f"{where}.instrument_identity.instrument_sha256")
    if value.get("digest_algorithm") != INSTRUMENT_DIGEST_ALGORITHM:
        raise ValidationError(
            f"{where}.instrument_identity.digest_algorithm: expected "
            f"{INSTRUMENT_DIGEST_ALGORITHM!r}, got {value.get('digest_algorithm')!r}")
    root = _require(value, "instrument_root", f"{where}.instrument_identity")
    if not isinstance(root, str) or not root:
        raise ValidationError(f"{where}.instrument_identity.instrument_root: expected non-empty string")
    count = _require(value, "instrument_file_count", f"{where}.instrument_identity")
    if not isinstance(count, int) or count < 1:
        raise ValidationError(
            f"{where}.instrument_identity.instrument_file_count: expected positive integer")


def _coverage_block(value: Any, where: str) -> None:
    """Optional block: per-product accepted-file counts, so no metric floats free (L-015)."""
    if not isinstance(value, dict):
        raise ValidationError(f"{where}.coverage: expected object")
    errors = _validate_coverage({"coverage": value})
    if errors:
        raise ValidationError(f"{where}.coverage: " + "; ".join(errors))


def _identity(identity: Any, where: str) -> tuple[Any, ...]:
    if not isinstance(identity, dict):
        raise ValidationError(f"{where}: missing identity")
    head = _require(identity, "head", where)
    if not isinstance(head, str) or not _HEAD.fullmatch(head):
        raise ValidationError(f"{where}.head: expected 40-char commit")
    corpus = _require(identity, "corpus_sha256", where)
    harness = _require(identity, "harness_sha256", where)
    _digest(corpus, f"{where}.corpus_sha256")
    _digest(harness, f"{where}.harness_sha256")
    for key in ("hardware", "started_at", "ended_at"):
        if not isinstance(_require(identity, key, where), str) or not identity[key]:
            raise ValidationError(f"{where}.{key}: expected non-empty string")
    command = _require(identity, "command", where)
    if not isinstance(command, list) or not command or not all(isinstance(x, str) for x in command):
        raise ValidationError(f"{where}.command: expected argv list")
    if not isinstance(_require(identity, "exit_code", where), int):
        raise ValidationError(f"{where}.exit_code: expected integer")
    code_sha = None
    if identity.get("code_identity") is not None:
        _code_identity(identity["code_identity"], where)
        code_sha = identity["code_identity"]["code_sha256"]
    return (head, corpus, harness, identity["hardware"], tuple(command), identity["started_at"],
            identity["ended_at"], code_sha)


def validate_manifest(data: Any, *, allow_incomplete: bool = False) -> list[str]:
    """Return non-fatal missing-cell diagnostics, or raise on invalid structure.

    ``allow_incomplete`` is for RUNNING/PLANNED snapshots only. COMPLETE always
    requires all 18 canonical cells and therefore cannot hide missing evidence.
    """
    if not isinstance(data, dict) or data.get("schema") != "wave0-competitive-manifest.v1":
        raise ValidationError("schema: expected wave0-competitive-manifest.v1")
    if data.get("status") not in {"PLANNED", "RUNNING", "COMPLETE", "INVALID"}:
        raise ValidationError("status: invalid")
    run_id = _require(data, "run_id", "manifest")
    if not isinstance(run_id, str) or not run_id:
        raise ValidationError("run_id: expected non-empty string")
    root_identity = _identity(_require(data, "identity", "manifest"), "identity")
    ledgers = _require(data, "ledgers", "manifest")
    if not isinstance(ledgers, dict) or set(ledgers) != {"graphify", "codegraph"}:
        raise ValidationError("ledgers: Graphify and CodeGraph require separate ledgers")
    if not all(isinstance(v, str) and v for v in ledgers.values()):
        raise ValidationError("ledgers: paths must be non-empty strings")
    if len(set(ledgers.values())) != len(ledgers):
        raise ValidationError("ledgers: every product ledger path must be unique")
    freeze = data.get("freeze")
    if freeze is not None:
        if not isinstance(freeze, dict):
            raise ValidationError("freeze: expected object")
        if freeze.get("run_id") != run_id:
            raise ValidationError("freeze.run_id: mismatch with manifest run_id")
        if not isinstance(freeze.get("path"), str) or not freeze["path"]:
            raise ValidationError("freeze.path: expected non-empty string")
        _digest(_require(freeze, "code_sha256", "freeze"), "freeze.code_sha256")
    if data.get("instrument_identity") is not None:
        _instrument_identity(data["instrument_identity"], "manifest")
    if data.get("coverage") is not None:
        _coverage_block(data["coverage"], "manifest")
    cells = _require(data, "cells", "manifest")
    if not isinstance(cells, list):
        raise ValidationError("cells: expected list")
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    errors: list[str] = []
    for i, cell in enumerate(cells):
        where = f"cells[{i}]"
        if not isinstance(cell, dict):
            raise ValidationError(f"{where}: expected object")
        pair = (_require(cell, "level", where), _require(cell, "product", where))
        if pair not in EXPECTED_CELLS:
            raise ValidationError(f"{where}: unknown level/product")
        if pair in seen:
            raise ValidationError(f"{where}: duplicate cell")
        seen[pair] = cell
        if cell.get("run_id") != run_id:
            raise ValidationError(f"{where}: run_id mismatch")
        status = cell.get("status")
        if status not in _STATUSES:
            raise ValidationError(f"{where}: invalid status")
        if status == "OK":
            if _identity(_require(cell, "identity", where), where) != root_identity:
                raise ValidationError(f"{where}: mixed-window identity")
            if cell["identity"]["exit_code"] != 0:
                raise ValidationError(f"{where}: non-zero exit code cannot be an OK cell")
            _digest(_require(cell, "raw_sha256", where), f"{where}.raw_sha256")
            if not isinstance(_require(cell, "raw_output", where), str) or not cell["raw_output"]:
                raise ValidationError(f"{where}.raw_output: required")
            metrics = _require(cell, "metrics", where)
            if (
                not isinstance(metrics, dict)
                or not isinstance(metrics.get("query_count"), int)
                or metrics["query_count"] < 1
            ):
                raise ValidationError(f"{where}.metrics: query denominator required")
            if not isinstance(metrics.get("error_count"), int) or metrics["error_count"] < 0:
                raise ValidationError(f"{where}.metrics: error count required")
            if metrics["error_count"] > metrics["query_count"]:
                raise ValidationError(f"{where}.metrics: error count cannot exceed query count")
        else:
            errors.append(f"{pair[0]}/{pair[1]}: {status.lower()} cell")
    missing = sorted(set(EXPECTED_CELLS) - set(seen))
    if missing:
        errors.append(
            "missing cells: " + ", ".join(f"{level}/{product}" for level, product in missing)
        )
    if data["status"] == "COMPLETE":
        if errors:
            raise ValidationError("not canonical: " + "; ".join(errors))
        if set(seen) != set(EXPECTED_CELLS):
            raise ValidationError("not canonical: incomplete matrix")
    elif not allow_incomplete and errors:
        raise ValidationError("not canonical: " + "; ".join(errors))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a wave0 competitive manifest.")
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        validate_manifest(json.loads(args.manifest.read_text()))
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        print(f"INVALID: {exc}")
        return 1
    print("OK: 18 canonical cells")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())