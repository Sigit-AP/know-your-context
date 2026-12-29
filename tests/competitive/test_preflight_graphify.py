"""Harmless Graphify preflight checks using only temporary fake paths."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from bench.competitive.preflight.graphify import preflight_graphify


def _fake_cli(tmp_path: Path, *, version: str = "graphify 9.1.0") -> Path:
    cli = tmp_path / "graphify"
    cli.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        f"if '--version' in sys.argv: print({version!r})\n"
        "elif '--help' in sys.argv: print('usage: graphify [OPTIONS]')\n"
        "else: raise SystemExit(4)\n"
    )
    cli.chmod(0o755)
    return cli


def test_preflight_uses_verified_paths_and_records_commands(tmp_path: Path) -> None:
    repo = tmp_path / "graphify-repo"
    repo.mkdir()
    cli = _fake_cli(tmp_path)

    result = preflight_graphify(repo_path=repo, executable=cli)

    assert result["available"] is True
    assert result["repo_path"] == str(repo.resolve())
    assert result["executable"] == str(cli.resolve())
    assert result["version"] == "graphify 9.1.0"
    assert result["help"].startswith("usage: graphify")
    assert result["commit"] is None
    assert result["commands"][0]["command"] == [str(cli.resolve()), "--version"]
    assert result["commands"][0]["exit_code"] == 0
    assert result["commands"][1]["command"] == [str(cli.resolve()), "--help"]
    assert all("exit_code" in command for command in result["commands"])


def test_preflight_marks_missing_paths_unavailable_without_running_them(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"

    result = preflight_graphify(repo_path=missing, executable=missing)

    assert result["available"] is False
    assert result["version"] is None
    assert result["help"] is None
    assert result["commit"] is None
    assert result["commands"] == []
    assert "not found" in result["reason"]


def test_preflight_records_nonzero_exit_without_inventing_metadata(tmp_path: Path) -> None:
    cli = tmp_path / "graphify"
    cli.write_text(
        "#!/usr/bin/env python3\n"
        "import sys; print('no version', file=sys.stderr); raise SystemExit(17)\n"
    )
    cli.chmod(0o755)

    result = preflight_graphify(executable=cli)

    assert result["available"] is False
    assert result["version"] is None
    assert result["commands"][0]["command"] == [str(cli.resolve()), "--version"]
    assert result["commands"][0]["exit_code"] == 17
    assert result["commands"][0]["stderr"] == "no version\n"
