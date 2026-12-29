"""Focused tests for the ingest probe.

Unit tests drive fake product CLIs (shell scripts in tmp_path) so the probe's
recording and classification logic is tested without touching real installs.
One integration test runs the real CLIs when they are resolvable and skips
otherwise; it is the honest bridge to the L1 baseline.
"""

from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from bench.competitive.adapters import ingest_probe
from bench.competitive.adapters.ingest_probe import (
    DEFAULT_SPECS,
    ProbeStatus,
    ProductSpec,
    probe_all,
    probe_product,
    write_corpus,
)


def _fake_cli(path: Path, body: str) -> Path:
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def _spec(product: str, exe: Path, ingest_body_marker: str = "greet") -> ProductSpec:
    return ProductSpec(
        product=product,
        env_var=f"{product.upper()}_BIN",
        default_executable=str(exe),
        ingest_argv=lambda e, c, d: (str(e), "ingest", str(c)),
        query_argv=lambda e, c, d: (str(e), "query", str(c)),
    )


def test_corpus_is_two_real_source_files(tmp_path: Path) -> None:
    corpus = write_corpus(tmp_path)
    assert sorted(p.name for p in corpus.iterdir()) == ["hello.py", "math.js"]
    assert "def greet" in (corpus / "hello.py").read_text()
    assert "function add" in (corpus / "math.js").read_text()


def test_ready_when_ingest_and_query_succeed_with_marker(tmp_path: Path) -> None:
    exe = _fake_cli(
        tmp_path / "fakeprod",
        'if [ "$1" = "query" ]; then echo "NODE greet() [src=hello.py loc=L4]"; fi\nexit 0',
    )
    result = probe_product(_spec("fakeprod", exe), tmp_path / "work")
    assert result.status == ProbeStatus.READY
    assert result.marker_found is True
    assert [c.step for c in result.commands] == ["ingest", "query"]
    assert all(c.exit_code == 0 for c in result.commands)
    ingest = result.commands[0]
    assert ingest.argv[1:] == ("ingest", str(tmp_path / "work" / "fakeprod" / "corpus"))
    assert ingest.duration_ms >= 0


def test_error_when_ingest_fails_and_query_never_runs(tmp_path: Path) -> None:
    exe = _fake_cli(tmp_path / "fakeprod", 'echo "boom" >&2\nexit 3')
    result = probe_product(_spec("fakeprod", exe), tmp_path / "work")
    assert result.status == ProbeStatus.ERROR
    assert "ingest failed" in result.reason
    assert "exit_code=3" in result.reason
    assert [c.step for c in result.commands] == ["ingest"]
    assert result.commands[0].stderr_tail.strip() == "boom"


def test_error_when_query_fails(tmp_path: Path) -> None:
    exe = _fake_cli(
        tmp_path / "fakeprod",
        'if [ "$1" = "query" ]; then exit 1; fi\nexit 0',
    )
    result = probe_product(_spec("fakeprod", exe), tmp_path / "work")
    assert result.status == ProbeStatus.ERROR
    assert "query failed" in result.reason
    assert [c.step for c in result.commands] == ["ingest", "query"]


def test_error_when_query_lacks_deterministic_marker(tmp_path: Path) -> None:
    exe = _fake_cli(tmp_path / "fakeprod", 'if [ "$1" = "query" ]; then echo "nothing found"; fi\nexit 0')
    result = probe_product(_spec("fakeprod", exe), tmp_path / "work")
    assert result.status == ProbeStatus.ERROR
    assert "lacks the deterministic marker" in result.reason
    assert result.marker_found is False


def test_unsupported_when_executable_missing_and_nothing_runs(tmp_path: Path) -> None:
    spec = ProductSpec(
        product="ghost",
        env_var="GHOST_BIN",
        default_executable=str(tmp_path / "no-such-binary"),
        ingest_argv=lambda e, c, d: (str(e),),
        query_argv=lambda e, c, d: (str(e),),
    )
    result = probe_product(spec, tmp_path / "work", environ={})
    assert result.status == ProbeStatus.UNSUPPORTED
    assert result.commands == ()
    assert "GHOST_BIN" in result.reason
    assert not (tmp_path / "work" / "ghost").exists() or not any((tmp_path / "work" / "ghost").rglob("*"))


def test_explicit_env_override_wins_and_fails_closed(tmp_path: Path) -> None:
    good = _fake_cli(tmp_path / "good", 'if [ "$1" = "query" ]; then echo greet; fi\nexit 0')
    bad = tmp_path / "bad"  # never created
    spec = _spec("fakeprod", good)
    result = probe_product(spec, tmp_path / "work", environ={"FAKEPROD_BIN": str(bad)})
    assert result.status == ProbeStatus.UNSUPPORTED
    assert "explicit FAKEPROD_BIN override" in result.reason
    assert result.commands == ()


def test_timeout_is_recorded_not_raised(tmp_path: Path) -> None:
    exe = _fake_cli(tmp_path / "slow", "sleep 5")
    result = probe_product(_spec("slow", exe), tmp_path / "work", timeout=0.2)
    assert result.status == ProbeStatus.ERROR
    assert result.commands[0].timed_out is True
    assert result.commands[0].exit_code is None
    assert "timed_out=True" in result.reason


def test_probe_all_emits_json_compatible_schema(tmp_path: Path) -> None:
    exe = _fake_cli(tmp_path / "fakeprod", 'if [ "$1" = "query" ]; then echo greet; fi\nexit 0')
    report = probe_all(tmp_path / "work", specs=[_spec("fakeprod", exe)], environ={})
    assert report["schema"] == ingest_probe.SCHEMA
    assert report["corpus_files"] == ["hello.py", "math.js"]
    assert report["results"][0]["status"] == ProbeStatus.READY
    json.dumps(report)  # must round-trip without custom encoders


def test_default_specs_cover_the_three_products() -> None:
    assert [s.product for s in DEFAULT_SPECS] == ["kyc", "graphify", "codegraph"]
    assert all(s.env_var for s in DEFAULT_SPECS)


@pytest.mark.parametrize("spec", DEFAULT_SPECS, ids=lambda s: s.product)
def test_real_products_ingest_and_query_tiny_corpus(tmp_path: Path, spec: ProductSpec) -> None:
    """Integration: run the real CLI when resolvable; skip honestly otherwise."""
    exe, fault = ingest_probe._resolve_executable(spec, os.environ)
    if exe is None:
        pytest.skip(fault)
    result = probe_product(spec, tmp_path / "work", timeout=600.0)
    assert result.status == ProbeStatus.READY, (
        f"{spec.product} probe failed: {result.reason}\n"
        + "\n".join(
            f"[{c.step}] argv={c.argv} exit={c.exit_code} timed_out={c.timed_out}\n"
            f"stdout: {c.stdout_tail[-500:]}\nstderr: {c.stderr_tail[-500:]}"
            for c in result.commands
        )
    )
    assert result.marker_found is True
    assert [c.step for c in result.commands] == ["ingest", "query"]
    assert all(c.exit_code == 0 for c in result.commands)
    assert all(c.duration_ms > 0 for c in result.commands)
