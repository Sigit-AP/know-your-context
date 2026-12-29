"""Resolution tests for the bench preflight adapters (fixture-only, no real installs).

These tests pin the two regressions that blocked a real L1 serial baseline:

* both products are installed at absolute locations that are not on ``PATH``;
* CodeGraph ships its runtime schema at ``dist/db/schema.sql`` while the
  preflight only accepted the legacy ``dist/schema.sql``.

Every test builds its own fixtures under ``tmp_path`` and controls ``PATH``
through the injected ``environ`` mapping, so nothing here depends on the real
KYC venv or the real CodeGraph npm bundle existing.
"""

from __future__ import annotations

import json
import stat
from pathlib import Path
from typing import Any

import pytest
from bench.competitive.preflight import codegraph, kyc

SCHEMA_BODY = "-- fixture schema\n"


def _env(path_dir: Path | None, **extra: str) -> dict[str, str]:
    """Minimal environment: an explicit PATH (or an empty one) plus overrides."""
    environ = {"PATH": str(path_dir) if path_dir is not None else ""}
    environ.update(extra)
    return environ


def _executable(path: Path, body: list[str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + "\n".join(body) + "\n")
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def _codegraph_executable(path: Path, *, version: str = "1.6.2", help_text: str = "init query") -> Path:
    return _executable(
        path,
        [
            'case "$1" in',
            f'  version) echo "CodeGraph {version}" ;;',
            f'  --help) echo "{help_text}" ;;',
            '  *) echo "unexpected argv" >&2; exit 3 ;;',
            "esac",
        ],
    )


def _kyc_executable(path: Path, *, version: str = "know-your-context 0.3.0") -> Path:
    return _executable(
        path,
        [
            f'if [ "$1" = "--version" ]; then echo "{version}"; exit 0; fi',
            'echo "unexpected argv" >&2',
            "exit 3",
        ],
    )


def _codegraph_root(tmp_path: Path, *, schemas: tuple[str, ...] = ("dist/db/schema.sql",)) -> Path:
    root = tmp_path / "codegraph"
    (root / "dist" / "extraction" / "wasm").mkdir(parents=True)
    for relative in schemas:
        asset = root / relative
        asset.parent.mkdir(parents=True, exist_ok=True)
        asset.write_text(SCHEMA_BODY)
    (root / "package.json").write_text(
        json.dumps(
            {
                "name": "@colbymchenry/codegraph",
                "version": "1.6.2",
                "bin": {"codegraph": "./dist/bin/codegraph.js"},
            }
        )
    )
    return root


def _no_bundle(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    absent = tmp_path / "absent-npm-bundle" / "codegraph"
    monkeypatch.setattr(codegraph, "NPM_BUNDLE_BIN", absent)
    monkeypatch.setattr(kyc, "NPM_BUNDLE_BIN", absent)
    return absent


# --- executable resolution ---------------------------------------------------


def test_explicit_argument_override_wins_over_path_and_bundle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _codegraph_root(tmp_path)
    override = _codegraph_executable(tmp_path / "opt" / "codegraph")
    path_dir = tmp_path / "path-bin"
    _codegraph_executable(path_dir / "codegraph", version="0.0.1")
    bundle = _codegraph_executable(tmp_path / "npm" / "codegraph", version="0.0.2")
    monkeypatch.setattr(codegraph, "NPM_BUNDLE_BIN", bundle)

    result = codegraph.preflight(root, executable=override, environ=_env(path_dir))

    assert result.status is codegraph.PreflightStatus.READY
    assert result.executable == override
    assert result.executable_source == "argument"
    assert result.version == "1.6.2"
    rejected = {item.source: item.reason for item in result.resolution if not item.selected}
    assert set(rejected) >= {"path", "venv", "npm-bundle", "package-bin"}
    assert all(reason for reason in rejected.values())


def test_env_override_used_when_argument_absent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _codegraph_root(tmp_path)
    override = _codegraph_executable(tmp_path / "opt" / "codegraph")
    _no_bundle(monkeypatch, tmp_path)

    result = codegraph.preflight(root, environ=_env(tmp_path / "empty", CODEGRAPH_BIN=str(override)))

    assert result.status is codegraph.PreflightStatus.READY
    assert result.executable == override
    assert result.executable_source == "env:CODEGRAPH_BIN"


def test_path_fallback_used_when_no_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _codegraph_root(tmp_path)
    path_dir = tmp_path / "path-bin"
    on_path = _codegraph_executable(path_dir / "codegraph")
    _no_bundle(monkeypatch, tmp_path)

    result = codegraph.preflight(root, environ=_env(path_dir))

    assert result.status is codegraph.PreflightStatus.READY
    assert result.executable == on_path
    assert result.executable_source == "path"


def test_npm_bundle_fallback_when_not_on_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _codegraph_root(tmp_path)
    bundle = _codegraph_executable(tmp_path / "npm" / ".bin" / "codegraph")
    monkeypatch.setattr(codegraph, "NPM_BUNDLE_BIN", bundle)

    result = codegraph.preflight(root, environ=_env(tmp_path / "empty"))

    assert result.status is codegraph.PreflightStatus.READY
    assert result.executable == bundle
    assert result.executable_source == "npm-bundle"
    path_entry = next(item for item in result.resolution if item.source == "path")
    assert "PATH" in path_entry.reason


def test_kyc_venv_console_script_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    console_script = _kyc_executable(tmp_path / ".venv" / "bin" / "know-your-context")
    _no_bundle(monkeypatch, tmp_path)

    result = kyc.probe(tmp_path, required_commands=["know-your-context"], environ=_env(tmp_path / "empty"))

    capability = result["commands"]["know-your-context"]
    assert result["status"] == "READY"
    assert capability["available"] is True
    assert capability["source"] == "venv"
    assert capability["path"] == str(console_script)
    assert "know-your-context 0.3.0" in capability["version"]


def test_kyc_env_override_and_npm_bundle_candidates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    override = _kyc_executable(tmp_path / "opt" / "know-your-context")
    from_env = kyc.probe(
        tmp_path,
        required_commands=["know-your-context"],
        environ=_env(tmp_path / "empty", KYC_BIN=str(override)),
    )
    assert from_env["status"] == "READY"
    assert from_env["commands"]["know-your-context"]["source"] == "env:KYC_BIN"

    bundle = _kyc_executable(tmp_path / "npm" / ".bin" / "codegraph")
    monkeypatch.setattr(kyc, "NPM_BUNDLE_BIN", bundle)
    from_bundle = kyc.probe(tmp_path, required_commands=["codegraph"], environ=_env(tmp_path / "empty"))
    assert from_bundle["status"] == "READY"
    assert from_bundle["commands"]["codegraph"]["source"] == "npm-bundle"
    assert from_bundle["commands"]["codegraph"]["path"] == str(bundle)


def test_kyc_command_override_argument_wins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    override = _kyc_executable(tmp_path / "opt" / "know-your-context")
    _no_bundle(monkeypatch, tmp_path)

    result = kyc.probe(
        tmp_path,
        required_commands=["know-your-context"],
        command_overrides={"know-your-context": override},
        environ=_env(tmp_path / "empty"),
    )

    assert result["status"] == "READY"
    assert result["commands"]["know-your-context"]["source"] == "argument"


def test_absolute_override_accepted_although_not_on_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The exact regression: a working absolute-path install must not be refused."""
    root = _codegraph_root(tmp_path)
    installed = _codegraph_executable(tmp_path / "tools" / "codegraph-env" / "node_modules" / ".bin" / "codegraph")
    _no_bundle(monkeypatch, tmp_path)

    # Sanity: the executable is genuinely not reachable through PATH.
    assert installed.is_absolute()
    assert str(installed.parent) not in _env(tmp_path / "empty")["PATH"]

    result = codegraph.preflight(root, executable=installed, environ=_env(tmp_path / "empty"))

    assert result.status is codegraph.PreflightStatus.READY
    assert result.executable == installed


def test_unusable_override_fails_closed_instead_of_silently_falling_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _codegraph_root(tmp_path)
    on_path = _codegraph_executable(tmp_path / "path-bin" / "codegraph")
    bogus = tmp_path / "opt" / "not-there" / "codegraph"
    _no_bundle(monkeypatch, tmp_path)

    result = codegraph.preflight(root, executable=bogus, environ=_env(on_path.parent))

    assert not result.ready
    assert result.status is codegraph.PreflightStatus.MISSING
    assert result.executable is None
    assert str(bogus) in result.reason


def test_non_executable_override_is_unavailable_not_ready(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _codegraph_root(tmp_path)
    inert = tmp_path / "opt" / "codegraph"
    inert.parent.mkdir(parents=True)
    inert.write_text("#!/bin/sh\nexit 0\n")
    inert.chmod(0o644)
    _no_bundle(monkeypatch, tmp_path)

    result = codegraph.preflight(root, environ=_env(tmp_path / "empty", CODEGRAPH_BIN=str(inert)))

    assert not result.ready
    assert result.status is codegraph.PreflightStatus.UNAVAILABLE
    assert str(inert) in result.reason


def test_no_codegraph_candidate_is_missing_not_ready(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _codegraph_root(tmp_path)
    _no_bundle(monkeypatch, tmp_path)

    result = codegraph.preflight(root, environ=_env(tmp_path / "empty"))

    assert not result.ready
    assert result.status is codegraph.PreflightStatus.MISSING
    assert result.executable is None
    assert result.resolution and all(not item.selected for item in result.resolution)
    assert "CodeGraph executable" in result.reason


def test_no_kyc_candidate_is_refused_not_ready(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _no_bundle(monkeypatch, tmp_path)

    result = kyc.probe(tmp_path, required_commands=["know-your-context"], environ=_env(tmp_path / "empty"))

    capability: dict[str, Any] = result["commands"]["know-your-context"]
    assert result["status"] == "REFUSED"
    assert result["refusal"]["code"] == "MISSING_REQUIRED_COMMAND"
    assert capability["available"] is False
    assert capability["path"] is None
    assert capability["source"] == ""
    assert all(not item["selected"] for item in capability["resolution"])


# --- CodeGraph runtime assets ------------------------------------------------


def test_legacy_schema_only_is_accepted_and_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _codegraph_root(tmp_path, schemas=("dist/schema.sql",))
    override = _codegraph_executable(tmp_path / "opt" / "codegraph")
    _no_bundle(monkeypatch, tmp_path)

    result = codegraph.preflight(root, executable=override, environ=_env(tmp_path / "empty"))

    assert result.status is codegraph.PreflightStatus.READY
    assert result.schema_source == "legacy"
    assert result.schema_path == root / "dist" / "schema.sql"


def test_canonical_schema_is_preferred_and_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _codegraph_root(tmp_path, schemas=("dist/schema.sql", "dist/db/schema.sql"))
    override = _codegraph_executable(tmp_path / "opt" / "codegraph")
    _no_bundle(monkeypatch, tmp_path)

    result = codegraph.preflight(root, executable=override, environ=_env(tmp_path / "empty"))

    assert result.status is codegraph.PreflightStatus.READY
    assert result.schema_source == "canonical"
    assert result.schema_path == root / "dist" / "db" / "schema.sql"
    assert result.assets[0] == root / "dist" / "db" / "schema.sql"


def test_missing_both_schema_paths_names_both(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _codegraph_root(tmp_path, schemas=())
    override = _codegraph_executable(tmp_path / "opt" / "codegraph")
    _no_bundle(monkeypatch, tmp_path)

    result = codegraph.preflight(root, executable=override, environ=_env(tmp_path / "empty"))

    assert not result.ready
    assert result.status is codegraph.PreflightStatus.MISSING
    assert result.schema_path is None
    assert result.schema_source == ""
    assert str(root / "dist" / "db" / "schema.sql") in result.reason
    assert str(root / "dist" / "schema.sql") in result.reason


def test_missing_wasm_asset_stays_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _codegraph_root(tmp_path)
    (root / "dist" / "extraction" / "wasm").rmdir()
    override = _codegraph_executable(tmp_path / "opt" / "codegraph")
    _no_bundle(monkeypatch, tmp_path)

    result = codegraph.preflight(root, executable=override, environ=_env(tmp_path / "empty"))

    assert result.status is codegraph.PreflightStatus.MISSING
    assert "assets" in result.reason
