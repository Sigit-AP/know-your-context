"""Fail-closed CodeGraph installation preflight.

This module only inspects an installation and runs the cheap ``version`` probe;
it never indexes a project.  Missing installations and unavailable capabilities
are distinct outcomes and are never converted to a passing result.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

DEFAULT_PATH = Path("/root/src/codegraph")
PACKAGE_NAME = "@colbymchenry/codegraph"
VERSION_RE = re.compile(r"\b(\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?)\b")

COMMAND = "codegraph"
ENV_OVERRIDE = "CODEGRAPH_BIN"
#: npm thin-installer shim.  It execs the bundle's own Node 24, which is the
#: only supported runtime on this host (declared engines are ``>=20 <25``).
NPM_BUNDLE_BIN = Path("/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph")
#: Canonical runtime schema shipped by CodeGraph >= 1.6; the legacy path is
#: still accepted because older checkouts only have it.
CANONICAL_SCHEMA = Path("dist") / "db" / "schema.sql"
LEGACY_SCHEMA = Path("dist") / "schema.sql"
WASM_ASSET = Path("dist") / "extraction" / "wasm"


class PreflightStatus(StrEnum):
    READY = "READY"
    MISSING = "MISSING"
    UNAVAILABLE = "UNAVAILABLE"
    INVALID = "INVALID"


class CapabilityStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    MISSING = "MISSING"


@dataclass(frozen=True)
class CapabilityCheck:
    name: str
    status: CapabilityStatus
    command: tuple[str, ...] | None = None
    exit_code: int | None = None
    reason: str = ""


@dataclass(frozen=True)
class Candidate:
    """One executable candidate considered during resolution.

    ``selected`` marks the candidate that won.  Every other row keeps a reason
    explaining why it did not, so a refusal is auditable rather than opaque.
    """

    source: str
    path: Path | None
    selected: bool
    reason: str


@dataclass(frozen=True)
class Resolution:
    """Outcome of walking the candidate list for one executable."""

    path: Path | None
    source: str
    candidates: tuple[Candidate, ...]
    failure: str = ""
    failure_status: PreflightStatus | None = None

    @property
    def resolved(self) -> bool:
        return self.path is not None


@dataclass(frozen=True)
class PreflightResult:
    status: PreflightStatus
    path: Path
    version: str | None
    package_version: str | None
    executable: Path | None
    assets: tuple[Path, ...]
    capabilities: tuple[CapabilityCheck, ...]
    checks: tuple[str, ...]
    reason: str = ""
    resolution: tuple[Candidate, ...] = ()
    executable_source: str = ""
    schema_path: Path | None = None
    schema_source: str = ""
    host_node: str | None = None
    runtime_node: str | None = None

    @property
    def ready(self) -> bool:
        return self.status is PreflightStatus.READY


@dataclass(frozen=True)
class _Probe:
    returncode: int
    stdout: str
    stderr: str


def _run(argv: Sequence[str], *, cwd: Path | None = None, timeout: float = 5.0) -> _Probe:
    try:
        p = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)
    except (FileNotFoundError, PermissionError) as exc:
        return _Probe(127, "", str(exc))
    except subprocess.TimeoutExpired as exc:
        return _Probe(124, _text(exc.stdout), _text(exc.stderr) or "timeout")
    return _Probe(p.returncode, p.stdout, p.stderr)


def _text(value: str | bytes | None) -> str:
    return "" if value is None else value.decode(errors="replace") if isinstance(value, bytes) else value


def _version(text: str) -> str | None:
    match = VERSION_RE.search(text)
    return match.group(1) if match else None


def _version_ok(actual: str | None, minimum: str | None) -> bool:
    if not minimum:
        return actual is not None
    if actual is None:
        return False

    def parts(value: str) -> tuple[int, ...]:
        return tuple(int(x) for x in re.match(r"^(\d+(?:\.\d+)*)", value).group(1).split("."))  # type: ignore[union-attr]

    return parts(actual) >= parts(minimum)


def _candidate_fault(path: Path | None) -> str:
    """Why ``path`` cannot be used as an executable, or ``""`` when it can."""
    if path is None:
        return "candidate is not configured"
    if not path.exists():
        return "path does not exist"
    if not path.is_file():
        return "path is not a regular file"
    if not os.access(path, os.X_OK):
        return "path exists but is not executable"
    return ""


def _usable(path: Path | None) -> bool:
    return _candidate_fault(path) == ""


def _resolve_executable(
    root: Path,
    *,
    executable: str | os.PathLike[str] | None,
    bin_name: str,
    environ: Mapping[str, str] | None = None,
) -> Resolution:
    """Evaluate the whole candidate list, pick the first usable one by precedence.

    Order: explicit argument -> ``CODEGRAPH_BIN`` -> ``PATH`` -> venv console
    script -> npm thin-installer shim -> the checkout's own ``bin`` entry.

    Every candidate is inspected even after a winner is found, and each loser
    keeps a reason (its own fault, or that a higher-precedence candidate won),
    so the resolution record is auditable rather than opaque.

    An explicit override (argument or env) is authoritative: when it is set but
    unusable the resolution fails closed instead of quietly running a different
    binary.  The npm shim outranks the checkout's ``bin`` entry because the shim
    execs CodeGraph's bundled Node 24 while the checkout entry would run under a
    host Node that CodeGraph declares unsupported.
    """
    env = os.environ if environ is None else environ

    explicit: list[tuple[str, Path]] = []
    if executable:
        supplied = Path(executable).expanduser()
        explicit.append(("argument", supplied if supplied.is_absolute() else root / supplied))
    env_value = env.get(ENV_OVERRIDE)
    if env_value:
        explicit.append((f"env:{ENV_OVERRIDE}", Path(env_value).expanduser()))

    path_dirs = env.get("PATH", "")
    on_path = shutil.which(COMMAND, path=path_dirs) if path_dirs.strip() else None
    if not path_dirs.strip():
        path_fault = "PATH is empty or unset; no PATH lookup attempted"
    else:
        path_fault = "" if on_path else f"{COMMAND} is not on PATH ({path_dirs})"

    ordered: list[tuple[str, Path | None, str]] = [(source, path, _candidate_fault(path)) for source, path in explicit]
    ordered.append(("path", Path(on_path) if on_path else None, path_fault))
    ordered.append(("venv", root / ".venv" / "bin" / COMMAND, _candidate_fault(root / ".venv" / "bin" / COMMAND)))
    ordered.append(("npm-bundle", NPM_BUNDLE_BIN, _candidate_fault(NPM_BUNDLE_BIN)))
    ordered.append(("package-bin", root / bin_name, _candidate_fault(root / bin_name)))

    winner_source, winner_path = next(
        ((source, path) for source, path, fault in ordered if not fault and path is not None),
        ("", None),
    )

    if explicit:
        source, path = explicit[0]
        fault = next(f for s, _p, f in ordered if s == source)
        if fault:
            status = PreflightStatus.UNAVAILABLE if path.exists() else PreflightStatus.MISSING
            rows = tuple(
                Candidate(
                    s,
                    p,
                    False,
                    f if s == source else f"not evaluated: explicit {source} override was supplied (fail-closed)",
                )
                for s, p, f in ordered
            )
            return Resolution(
                None,
                "",
                rows,
                failure=f"explicit {source} override {path} is unusable: {fault}",
                failure_status=status,
            )

    rows = tuple(
        Candidate(
            s,
            p,
            s == winner_source,
            "" if s == winner_source else (f or f"superseded by higher-precedence candidate {winner_source}"),
        )
        for s, p, f in ordered
    )
    if winner_path is not None:
        return Resolution(winner_path, winner_source, rows)
    return Resolution(
        None,
        "",
        rows,
        failure="CodeGraph executable is missing; no candidate resolved ("
        + "; ".join(f"{item.source}: {item.reason}" for item in rows)
        + ")",
        failure_status=PreflightStatus.MISSING,
    )


def _schema(root: Path) -> tuple[Path | None, str]:
    """Return the runtime schema path and which location supplied it."""
    for label, relative in (("canonical", CANONICAL_SCHEMA), ("legacy", LEGACY_SCHEMA)):
        candidate = root / relative
        if candidate.is_file():
            return candidate, label
    return None, ""


def _version_of(executable: Path | None) -> str | None:
    if executable is None:
        return None
    probe = _run([str(executable), "--version"], timeout=5.0)
    if probe.returncode != 0:
        return None
    return probe.stdout.strip() or probe.stderr.strip() or None


def _host_node(environ: Mapping[str, str]) -> str | None:
    """Version of the ``node`` on the inspected ``PATH``, if any.

    CodeGraph declares ``engines.node`` ``>=20 <25``; on this host ``node`` is
    newer, which is exactly why the npm shim (bundled Node 24) is preferred over
    running the checkout's ``.js`` entry with the host runtime.
    """
    found = shutil.which("node", path=environ.get("PATH", ""))
    return _version_of(Path(found)) if found else None


def _bundled_node(executable: Path) -> str | None:
    """Observe the Node runtime behind the npm shim, when it is identifiable.

    The shim resolves ``<node_modules>/@colbymchenry/codegraph-<platform>`` and
    execs that bundle's own ``node``.  We only report a version we actually ran;
    if the layout is not recognisable this returns ``None`` rather than a guess.
    """
    try:
        real = executable.resolve(strict=True)
    except OSError:
        return None
    if "node_modules" not in real.parts:
        return None
    node_modules = Path(*real.parts[: real.parts.index("node_modules") + 1])
    for bundle in sorted(node_modules.glob("@colbymchenry/codegraph-*")):
        launcher = bundle / "node"
        if _usable(launcher):
            return _version_of(launcher)
    return None


def preflight(
    install_path: str | os.PathLike[str] = DEFAULT_PATH,
    *,
    executable: str | os.PathLike[str] | None = None,
    minimum_version: str | None = None,
    required_capabilities: Sequence[str] = ("init", "query"),
    runner: Callable[..., _Probe] = _run,
    environ: Mapping[str, str] | None = None,
) -> PreflightResult:
    """Verify a CodeGraph checkout/package without indexing any project.

    ``MISSING`` means the path or required file does not exist. ``UNAVAILABLE``
    means it exists but cannot be executed/probed or a requested CLI capability
    is absent. ``INVALID`` means package metadata is malformed or inconsistent.

    The executable is resolved from an ordered candidate list (see
    :func:`_resolve_executable`) and the winning ``executable_source`` plus every
    rejected candidate is recorded in the result.  No candidate still yields a
    non-ready status; resolution never manufactures a pass.
    """
    env = os.environ if environ is None else environ
    root = Path(install_path).expanduser()
    if not root.exists() or not root.is_dir():
        return PreflightResult(PreflightStatus.MISSING, root, None, None, None, (), (), (), "install path is missing")
    package_file = root / "package.json"
    if not package_file.is_file():
        return PreflightResult(
            PreflightStatus.MISSING, root, None, None, None, (), (), ("package.json",), "package.json is missing"
        )
    try:
        package = json.loads(package_file.read_text())
    except (OSError, ValueError) as exc:
        return PreflightResult(
            PreflightStatus.INVALID, root, None, None, None, (), (), ("package.json",), f"invalid package.json: {exc}"
        )
    package_version = package.get("version") if isinstance(package.get("version"), str) else None
    if package.get("name") != PACKAGE_NAME or not package_version:
        return PreflightResult(
            PreflightStatus.INVALID,
            root,
            None,
            package_version,
            None,
            (),
            (),
            ("package.json",),
            "package identity/version is invalid",
        )
    bin_name = package.get("bin", {}).get("codegraph") if isinstance(package.get("bin"), dict) else None
    if not isinstance(bin_name, str):
        return PreflightResult(
            PreflightStatus.INVALID,
            root,
            None,
            package_version,
            None,
            (),
            (),
            ("package.json",),
            "codegraph bin entry is missing",
        )
    resolution = _resolve_executable(root, executable=executable, bin_name=bin_name, environ=env)
    candidates = resolution.candidates
    if resolution.path is None:
        return PreflightResult(
            resolution.failure_status or PreflightStatus.MISSING,
            root,
            None,
            package_version,
            None,
            (),
            (),
            (str(bin_name),),
            resolution.failure,
            candidates,
            "",
        )
    exe = resolution.path
    schema_path, schema_source = _schema(root)
    wasm = root / WASM_ASSET
    assets = tuple(p for p in (schema_path, wasm) if p is not None and p.exists())
    if schema_path is None:
        named = (str(root / CANONICAL_SCHEMA), str(root / LEGACY_SCHEMA), str(wasm))
        reason = (
            "required runtime assets are missing: no runtime schema at either "
            f"{root / CANONICAL_SCHEMA} or {root / LEGACY_SCHEMA}; {wasm} "
            f"{'present' if wasm.exists() else 'missing'}"
        )
    elif not wasm.exists():
        named = (str(wasm),)
        reason = f"required runtime assets are missing: {wasm} (schema found at {schema_path} [{schema_source}])"
    else:
        named = ()
        reason = ""
    if named:
        return PreflightResult(
            PreflightStatus.MISSING,
            root,
            None,
            package_version,
            exe,
            assets,
            (),
            named,
            reason,
            candidates,
            resolution.source,
            schema_path,
            schema_source,
        )
    command = (str(exe), "version")
    probe = runner(command, cwd=root)
    actual = _version(probe.stdout + "\n" + probe.stderr)
    if probe.returncode != 0:
        return PreflightResult(
            PreflightStatus.UNAVAILABLE,
            root,
            actual,
            package_version,
            exe,
            assets,
            (),
            (" ".join(command),),
            f"version probe failed with exit code {probe.returncode}",
            candidates,
            resolution.source,
            schema_path,
            schema_source,
        )
    if not _version_ok(actual, minimum_version):
        return PreflightResult(
            PreflightStatus.UNAVAILABLE,
            root,
            actual,
            package_version,
            exe,
            assets,
            (),
            (" ".join(command),),
            "version is missing or below minimum",
            candidates,
            resolution.source,
            schema_path,
            schema_source,
        )
    caps = []
    help_probe = runner((str(exe), "--help"), cwd=root)
    help_text = help_probe.stdout + "\n" + help_probe.stderr
    for name in required_capabilities:
        cap_command = (str(exe), name, "--help")
        present = re.search(rf"\b{re.escape(name)}(?:\s|\[|$)", help_text) is not None
        caps.append(
            CapabilityCheck(
                name,
                CapabilityStatus.AVAILABLE if present else CapabilityStatus.UNAVAILABLE,
                cap_command,
                help_probe.returncode,
                "" if present else "command is not advertised by --help",
            )
        )
    status = (
        PreflightStatus.READY
        if all(c.status is CapabilityStatus.AVAILABLE for c in caps)
        else PreflightStatus.UNAVAILABLE
    )
    return PreflightResult(
        status,
        root,
        actual,
        package_version,
        exe,
        assets,
        tuple(caps),
        (" ".join(command), " ".join((str(exe), "--help"))),
        "" if status is PreflightStatus.READY else "required capability is unavailable",
        candidates,
        resolution.source,
        schema_path,
        schema_source,
        _host_node(env),
        _bundled_node(exe),
    )


__all__ = [
    "Candidate",
    "CapabilityCheck",
    "CapabilityStatus",
    "PreflightResult",
    "PreflightStatus",
    "Resolution",
    "preflight",
]
