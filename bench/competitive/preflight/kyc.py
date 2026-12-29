"""Preflight evidence for reproducible KYC benchmark windows.

This module only answers whether a measurement window is admissible.  It does
not run a benchmark and deliberately does not emit performance claims.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

SCHEMA = "kyc.preflight.v1"
_DEFAULT_TOOLS = ("python", "pytest", "ruff", "pyright")

#: The product's own console script (``know_your_context.cli:main``).  It is
#: installed into the repo venv and therefore never on ``PATH``.
PRODUCT_COMMAND = "know-your-context"
ENV_OVERRIDES = {PRODUCT_COMMAND: "KYC_BIN"}
#: CodeGraph is a required comparison product but only reachable through its
#: npm thin-installer shim (which execs the bundle's bundled Node 24).
NPM_BUNDLE_BIN = Path("/root/.hermes/tools/codegraph-env/node_modules/.bin/codegraph")
COMPANION_COMMANDS = frozenset({"codegraph"})


def _run_rc(argv: list[str], cwd: Path) -> tuple[int, str]:
    """Run one metadata command, returning its real exit code and first output line."""
    try:
        completed = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, str(exc)
    output = (completed.stdout or completed.stderr).strip().splitlines()
    return completed.returncode, (output[0] if output else "")


def _run(argv: list[str], cwd: Path) -> tuple[bool, str]:
    try:
        completed = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    output = (completed.stdout or completed.stderr).strip().splitlines()
    return completed.returncode == 0, (output[0] if output else "")


def _repo_head(root: Path) -> str | None:
    ok, value = _run(["git", "rev-parse", "HEAD"], root)
    return value if ok else None


def _repo_dirty(root: Path) -> bool | None:
    ok, value = _run(["git", "status", "--porcelain"], root)
    return None if not ok else bool(value)


def _venv_tool(root: Path, name: str) -> dict[str, Any]:
    executable = root / ".venv" / "bin" / name
    if name == "python":
        executable = root / ".venv" / "bin" / "python"
    if not executable.exists():
        return {"path": str(executable), "available": False, "version": None}
    ok, version = _run([str(executable), "--version"], root)
    return {"path": str(executable), "available": ok, "version": version or None}


def _fault(path: Path | None) -> str:
    """Why ``path`` cannot be executed, or ``""`` when it can."""
    if path is None:
        return "candidate is not configured"
    if not path.exists():
        return "path does not exist"
    if not path.is_file():
        return "path is not a regular file"
    if not os.access(path, os.X_OK):
        return "path exists but is not executable"
    return ""


def _resolve_command(
    name: str,
    root: Path,
    *,
    override: str | os.PathLike[str] | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Resolve ``name`` from an explicit override, ``PATH``, then known locations.

    The candidate order is: argument override -> ``KYC_BIN``/companion env var ->
    ``PATH`` -> the repo venv console script -> the CodeGraph npm bundle.  Every
    candidate considered is recorded with the reason it was rejected so a
    refusal names what was actually tried.  Anything unresolved stays
    ``available: False``.
    """
    env = os.environ if environ is None else environ
    rows: list[dict[str, Any]] = []

    explicit: list[tuple[str, Path]] = []
    if override:
        supplied = Path(override).expanduser()
        explicit.append(("argument", supplied if supplied.is_absolute() else root / supplied))
    env_name = ENV_OVERRIDES.get(name)
    if env_name and env.get(env_name):
        explicit.append((f"env:{env_name}", Path(env[env_name]).expanduser()))
    for source, path in explicit:
        fault = _fault(path)
        rows.append({"source": source, "path": str(path), "selected": not fault, "reason": fault})
        if fault:
            return {
                "available": False,
                "path": None,
                "version": None,
                "source": "",
                "reason": f"explicit {source} override {path} is unusable: {fault}",
                "resolution": rows,
            }
        return {
            "available": True,
            "path": str(path),
            "source": source,
            "reason": "",
            "resolution": rows,
        }

    path_dirs = env.get("PATH", "")
    found = shutil.which(name, path=path_dirs) if path_dirs.strip() else None
    if not path_dirs.strip():
        path_reason = f"PATH is empty or unset; no PATH lookup attempted for {name}"
    else:
        path_reason = "" if found else f"{name} is not on PATH ({path_dirs})"
    venue_candidates: list[tuple[str, Path | None, str]] = [
        ("path", Path(found) if found else None, path_reason),
        ("venv", root / ".venv" / "bin" / name, _fault(root / ".venv" / "bin" / name)),
    ]
    if name in COMPANION_COMMANDS:
        venue_candidates.append(("npm-bundle", NPM_BUNDLE_BIN, _fault(NPM_BUNDLE_BIN)))
    else:
        venue_candidates.append(("npm-bundle", None, f"no npm bundle is configured for {name}"))
    winner_source, winner_path = next(
        ((source, path) for source, path, fault in venue_candidates if not fault and path is not None),
        ("", None),
    )
    rows.extend(
        {
            "source": source,
            "path": str(path) if path is not None else None,
            "selected": source == winner_source,
            "reason": ""
            if source == winner_source
            else (fault or f"superseded by higher-precedence candidate {winner_source}"),
        }
        for source, path, fault in venue_candidates
    )
    if winner_path is not None:
        return {"available": True, "path": str(winner_path), "source": winner_source, "reason": "", "resolution": rows}

    return {
        "available": False,
        "path": None,
        "version": None,
        "source": "",
        "reason": f"{name} is not resolvable from any candidate",
        "resolution": rows,
    }


def _command_capability(
    name: str,
    root: Path,
    *,
    override: str | os.PathLike[str] | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    resolution = _resolve_command(name, root, override=override, environ=environ)
    if not resolution["available"]:
        return {
            "available": False,
            "path": None,
            "version": None,
            "source": "",
            "exit_code": None,
            "reason": resolution["reason"],
            "resolution": resolution["resolution"],
        }
    exit_code, version = _run_rc([str(resolution["path"]), "--version"], root)
    return {
        "available": exit_code == 0,
        "path": resolution["path"],
        "version": version or None,
        "source": resolution["source"],
        "exit_code": exit_code,
        "reason": "" if exit_code == 0 else f"{name} --version refused with exit code {exit_code}",
        "resolution": resolution["resolution"],
    }


def _hardware(root: Path) -> dict[str, Any]:
    usage = shutil.disk_usage(root)
    page = os.sysconf("SC_PAGE_SIZE")
    pages = os.sysconf("SC_PHYS_PAGES")
    return {
        "cpu_count": os.cpu_count(),
        "ram_bytes": page * pages if isinstance(page, int) and isinstance(pages, int) else None,
        "disk_free_bytes": usage.free,
        "platform": platform.platform(),
        "kernel": platform.release(),
        "python": platform.python_version(),
    }


def _file_record(path: Path, root: Path) -> dict[str, Any]:
    try:
        relative = str(path.relative_to(root))
    except ValueError:
        relative = str(path)
    record: dict[str, Any] = {"path": relative, "available": path.exists()}
    if path.is_file():
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        record["sha256"] = digest.hexdigest()
        record["bytes"] = path.stat().st_size
    elif path.is_dir():
        record["entries"] = sum(1 for item in path.iterdir())
    return record


def _refusal(missing_artifacts: list[str], missing_commands: list[str]) -> dict[str, Any] | None:
    if missing_artifacts:
        return {
            "code": "MISSING_REQUIRED_ARTIFACT",
            "message": "Refusing preflight: a required artifact is missing.",
            "missing": missing_artifacts,
        }
    if missing_commands:
        return {
            "code": "MISSING_REQUIRED_COMMAND",
            "message": "Refusing preflight: a required command is unavailable.",
            "missing": missing_commands,
        }
    return None


def probe(
    root: Path | str = ".",
    *,
    required_artifacts: Iterable[Path | str] = (),
    corpus_paths: Iterable[Path | str] = (),
    required_commands: Iterable[str] = (),
    command_overrides: Mapping[str, Path | str] | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Return JSON-compatible preflight evidence without executing a benchmark."""
    repo = Path(root).resolve()
    artifacts = [Path(item).resolve() if not Path(item).is_absolute() else Path(item) for item in required_artifacts]
    corpora = [Path(item).resolve() if not Path(item).is_absolute() else Path(item) for item in corpus_paths]
    overrides = dict(command_overrides or {})
    commands = {
        name: _command_capability(name, repo, override=overrides.get(name), environ=environ)
        for name in required_commands
    }
    missing_artifacts = [str(path) for path in artifacts if not path.exists()]
    missing_commands = [name for name, capability in commands.items() if not capability["available"]]
    refusal = _refusal(missing_artifacts, missing_commands)
    result: dict[str, Any] = {
        "schema": SCHEMA,
        "status": "REFUSED" if refusal else "READY",
        "head": _repo_head(repo),
        "repo": {"root": str(repo), "dirty": _repo_dirty(repo)},
        "tools": {name: _venv_tool(repo, name) for name in _DEFAULT_TOOLS},
        "hardware": _hardware(repo),
        "corpora": [_file_record(path, repo) for path in corpora],
        "artifacts": [_file_record(path, repo) for path in artifacts],
        "commands": commands,
        "refusal": refusal,
    }
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Emit KYC preflight JSON; never runs a benchmark.")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--artifact", action="append", default=[])
    parser.add_argument("--corpus", action="append", default=[])
    parser.add_argument("--require-command", action="append", default=[])
    parser.add_argument(
        "--command-path",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="Explicit executable override, e.g. --command-path know-your-context=/abs/path",
    )
    args = parser.parse_args(argv)
    overrides: dict[str, str] = {}
    for item in args.command_path:
        name, _, value = item.partition("=")
        if not name or not value:
            parser.error(f"--command-path expects NAME=PATH, got {item!r}")
        overrides[name] = value
    result = probe(
        args.root,
        required_artifacts=args.artifact,
        corpus_paths=args.corpus,
        required_commands=args.require_command,
        command_overrides=overrides,
    )
    print(json.dumps(result, sort_keys=True))
    return 2 if result["status"] == "REFUSED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
