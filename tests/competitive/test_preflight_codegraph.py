"""Cheap, fixture-only tests for the CodeGraph preflight adapter."""

from __future__ import annotations

import json
import stat
import sys
from pathlib import Path

from bench.competitive.preflight.codegraph import (
    CapabilityStatus,
    PreflightStatus,
    _Probe,
    preflight,
)


def _fixture(tmp_path: Path, *, version: str = "1.6.2", help_text: str = "init query") -> Path:
    root = tmp_path / "codegraph"
    (root / "dist" / "extraction" / "wasm").mkdir(parents=True)
    (root / "dist" / "schema.sql").write_text("-- fixture asset\n")
    (root / "package.json").write_text(
        json.dumps(
            {
                "name": "@colbymchenry/codegraph",
                "version": version,
                "bin": {"codegraph": "dist/bin/codegraph"},
            }
        )
    )
    exe = root / "dist" / "bin" / "codegraph"
    exe.parent.mkdir()
    script = root / "probe.py"
    script.write_text(
        "import sys\n"
        f"if sys.argv[1:] == ['version']: print('CodeGraph {version}')\n"
        f"elif sys.argv[1:] == ['--help']: print('{help_text}')\n"
        "else: raise SystemExit(2)\n"
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    exe.symlink_to(Path(sys.executable))
    # The fixture executable is Python; inject the script through the runner.
    return root


def _runner(root: Path):
    script = root / "probe.py"

    def run(argv, **kwargs):
        return __import__("subprocess").run(
            [sys.executable, str(script), *argv[1:]], capture_output=True, text=True, check=False
        )

    return run


def test_missing_install_is_distinct(tmp_path):
    result = preflight(tmp_path / "absent")
    assert result.status is PreflightStatus.MISSING
    assert not result.ready


def test_fixture_checks_exact_path_assets_version_and_capabilities(tmp_path):
    root = _fixture(tmp_path)
    result = preflight(root, executable=root / "probe.py", runner=_runner(root))
    assert result.status is PreflightStatus.READY
    assert result.version == "1.6.2"
    assert result.package_version == "1.6.2"
    assert {cap.name for cap in result.capabilities} == {"init", "query"}
    assert all(cap.status is CapabilityStatus.AVAILABLE for cap in result.capabilities)
    assert result.checks == (f"{root / 'probe.py'} version", f"{root / 'probe.py'} --help")


def test_missing_asset_is_not_unavailable_or_ready(tmp_path):
    root = _fixture(tmp_path)
    (root / "dist" / "schema.sql").unlink()
    result = preflight(root, executable=root / "probe.py", runner=_runner(root))
    assert result.status is PreflightStatus.MISSING
    assert "assets" in result.reason


def test_unadvertised_capability_is_explicitly_unavailable(tmp_path):
    root = _fixture(tmp_path, help_text="init")
    result = preflight(
        root, executable=root / "probe.py", required_capabilities=("init", "query"), runner=_runner(root)
    )
    assert result.status is PreflightStatus.UNAVAILABLE
    assert next(cap for cap in result.capabilities if cap.name == "query").status is CapabilityStatus.UNAVAILABLE


def test_version_probe_failure_preserves_exact_exit_code(tmp_path):
    root = _fixture(tmp_path)

    def runner(argv: list[str], **kwargs: object) -> _Probe:
        return _Probe(7, "", "version unavailable")

    result = preflight(root, executable=root / "probe.py", runner=runner)
    assert result.status is PreflightStatus.UNAVAILABLE
    assert "exit code 7" in result.reason


def test_below_minimum_version_is_unavailable(tmp_path):
    root = _fixture(tmp_path, version="1.2.0")
    result = preflight(root, executable=root / "probe.py", minimum_version="1.6.0", runner=_runner(root))
    assert result.status is PreflightStatus.UNAVAILABLE
    assert "minimum" in result.reason
