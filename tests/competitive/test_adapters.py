"""Focused contract tests for clean-room competitor adapters."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "bench" / "competitive"))

_adapters = importlib.import_module("adapters")
Adapter = _adapters.Adapter
Capability = _adapters.Capability
CapabilityStatus = _adapters.CapabilityStatus
CodeGraphAdapter = _adapters.CodeGraphAdapter
ExecutionStatus = _adapters.ExecutionStatus
GraphifyAdapter = _adapters.GraphifyAdapter
KYCAdapter = _adapters.KYCAdapter
ProductIdentity = _adapters.ProductIdentity


@pytest.mark.parametrize(
    ("adapter_type", "name"),
    [(KYCAdapter, "kyc"), (GraphifyAdapter, "graphify"), (CodeGraphAdapter, "codegraph")],
)
def test_products_have_separate_identity_and_explicit_commands(adapter_type, name):
    adapter = adapter_type(executable=sys.executable)
    assert isinstance(adapter.identity, ProductIdentity)
    assert adapter.identity.product == name
    spec = adapter.command("probe", ["hello"])
    assert spec.argv == (sys.executable, "-c", "print('hello')")
    assert spec.product == name
    assert spec.capability == "probe"


def test_command_construction_has_no_fallback():
    adapter = GraphifyAdapter(executable="graphify")
    with pytest.raises(ValueError, match="unsupported capability"):
        adapter.command("missing", [])


def test_capabilities_report_supported_and_unsupported_explicitly():
    adapter = CodeGraphAdapter(executable=sys.executable)
    assert adapter.capability("probe").status is CapabilityStatus.SUPPORTED
    unsupported = adapter.capability("audit-chain")
    assert unsupported.status is CapabilityStatus.UNSUPPORTED
    assert unsupported.reason
    assert adapter.capabilities["audit-chain"] == unsupported


def test_execution_captures_stdout_stderr_exit_code():
    adapter = KYCAdapter(executable=sys.executable)
    result = adapter.run("probe", ["ignored"])
    assert result.status is ExecutionStatus.COMPLETED
    assert result.exit_code == 0
    assert result.stdout == "hello\n"
    assert result.stderr == ""
    assert result.argv == (sys.executable, "-c", "print('hello')")


def test_execution_classifies_nonzero_without_fallback():
    adapter = KYCAdapter(executable=sys.executable)
    result = adapter.run("fail", [])
    assert result.status is ExecutionStatus.FAILED
    assert result.exit_code == 7
    assert result.stderr == "bad\n"


def test_execution_classifies_timeout_and_oom():
    adapter = KYCAdapter(executable=sys.executable)
    timeout = adapter.run("timeout", [], timeout=0.02)
    assert timeout.status is ExecutionStatus.TIMEOUT
    assert timeout.exit_code is None
    oom = adapter.run("oom", [])
    assert oom.status is ExecutionStatus.OOM
    assert oom.exit_code == -9


def test_adapter_is_abstract_over_product_identity_and_capability_contract():
    assert issubclass(KYCAdapter, Adapter)
    assert Capability("x", CapabilityStatus.UNSUPPORTED, "not implemented").reason
