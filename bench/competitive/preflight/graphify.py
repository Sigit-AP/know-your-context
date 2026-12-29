"""Graphify-only preflight discovery.

Preflight is deliberately not a benchmark: it runs metadata commands only, and
never searches PATH or substitutes a guessed installation/repository location.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

_METADATA_TIMEOUT = 10.0


def _verified_executable(value: str | os.PathLike[str]) -> Path | None:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    try:
        path = path.resolve(strict=True)
    except OSError:
        return None
    if not path.is_file() or not os.access(path, os.X_OK):
        return None
    return path


def _verified_repo(value: str | os.PathLike[str] | None) -> Path | None:
    if value is None:
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    try:
        path = path.resolve(strict=True)
    except OSError:
        return None
    return path if path.is_dir() else None


def _run(command: list[str], *, cwd: Path | None = None) -> dict[str, Any]:
    """Run one metadata command and retain its exact invocation and outcome."""
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=_METADATA_TIMEOUT,
            check=False,
        )
        return {
            "command": command,
            "exit_code": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        stdout = getattr(exc, "stdout", None) or ""
        stderr = getattr(exc, "stderr", None) or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode(errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode(errors="replace")
        return {
            "command": command,
            "exit_code": None,
            "stdout": stdout,
            "stderr": stderr or f"{type(exc).__name__}: {exc}",
        }


def preflight_graphify(
    *,
    repo_path: str | os.PathLike[str] | None = None,
    executable: str | os.PathLike[str] = "graphify",
) -> dict[str, Any]:
    """Collect honest Graphify metadata from explicitly supplied local paths.

    ``executable`` is intentionally treated as a path, not a command name:
    callers must provide an existing executable file.  ``repo_path`` is used
    only when it resolves to an existing directory.  Missing metadata remains
    ``None`` and every command actually attempted is recorded verbatim.
    """
    exe = _verified_executable(executable)
    repo = _verified_repo(repo_path)
    commands: list[dict[str, Any]] = []
    result: dict[str, Any] = {
        "available": exe is not None,
        "executable": str(exe) if exe else None,
        "repo_path": str(repo) if repo else None,
        "version": None,
        "help": None,
        "commit": None,
        "commands": commands,
    }
    if exe is None:
        result["reason"] = "executable path not found or is not executable"
        if repo_path is not None and repo is None:
            result["repo_reason"] = "repository path not found or is not a directory"
        return result

    version = _run([str(exe), "--version"])
    commands.append(version)
    if version["exit_code"] != 0:
        result["available"] = False
        result["reason"] = "required metadata probe refused"
        return result
    result["version"] = (version["stdout"] or version["stderr"]).strip() or None

    help_result = _run([str(exe), "--help"])
    commands.append(help_result)
    if help_result["exit_code"] == 0:
        result["help"] = (help_result["stdout"] or help_result["stderr"]).strip() or None

    if repo is not None and (repo / ".git").exists():
        commit = _run(["git", "-C", str(repo), "rev-parse", "HEAD"])
        commands.append(commit)
        if commit["exit_code"] == 0:
            result["commit"] = commit["stdout"].strip() or None
    elif repo_path is not None:
        result["repo_reason"] = "repository is not a verified Git worktree"

    if result["version"] is None and result["help"] is None:
        result["reason"] = "metadata commands unavailable"
    return result
