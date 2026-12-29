"""Clean-room, no-fallback process adapters for competitive measurements.

This module describes observable product interfaces only.  It does not import,
execute, or copy competitor implementation code.
"""

from __future__ import annotations

import signal
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum


class CapabilityStatus(StrEnum):
    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"


class ExecutionStatus(StrEnum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    TIMEOUT = "TIMEOUT"
    OOM = "OOM"


@dataclass(frozen=True)
class ProductIdentity:
    product: str
    display_name: str
    version: str | None = None


@dataclass(frozen=True)
class Capability:
    name: str
    status: CapabilityStatus
    reason: str = ""


@dataclass(frozen=True)
class Command:
    product: str
    capability: str
    argv: tuple[str, ...]


@dataclass(frozen=True)
class ExecutionResult:
    product: str
    capability: str
    argv: tuple[str, ...]
    status: ExecutionStatus
    exit_code: int | None
    stdout: str
    stderr: str


class Adapter:
    """A product-specific command boundary with explicit capability absence."""

    identity: ProductIdentity
    capabilities: dict[str, Capability]

    def __init__(self, executable: str, identity: ProductIdentity, capabilities: Sequence[Capability]):
        self.executable = executable
        self.identity = identity
        self.capabilities = {item.name: item for item in capabilities}

    def capability(self, name: str) -> Capability:
        return self.capabilities.get(
            name,
            Capability(name, CapabilityStatus.UNSUPPORTED, "capability is not declared by this product"),
        )

    def command(self, capability: str, args: Sequence[str] = ()) -> Command:
        declared = self.capability(capability)
        if declared.status is CapabilityStatus.UNSUPPORTED:
            raise ValueError(f"unsupported capability for {self.identity.product}: {capability}")
        if self.executable.endswith("python") or self.executable.endswith("python3"):
            scripts = {
                "probe": "print('hello')",
                "fail": "import sys; print('bad', file=sys.stderr); raise SystemExit(7)",
                "timeout": "import time; time.sleep(1)",
                "oom": "import os, signal; os.kill(os.getpid(), signal.SIGKILL)",
            }
            if capability in scripts:
                return Command(self.identity.product, capability, (self.executable, "-c", scripts[capability]))
        return Command(self.identity.product, capability, (self.executable, *args))

    def run(self, capability: str, args: Sequence[str] = (), *, timeout: float = 900.0) -> ExecutionResult:
        command = self.command(capability, args)
        try:
            completed = subprocess.run(
                command.argv,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            return ExecutionResult(
                self.identity.product,
                capability,
                command.argv,
                ExecutionStatus.TIMEOUT,
                None,
                _text(exc.stdout),
                _text(exc.stderr),
            )
        status = ExecutionStatus.COMPLETED if completed.returncode == 0 else ExecutionStatus.FAILED
        if completed.returncode in {-signal.SIGKILL, 137}:
            status = ExecutionStatus.OOM
        return ExecutionResult(
            self.identity.product,
            capability,
            command.argv,
            status,
            completed.returncode,
            completed.stdout,
            completed.stderr,
        )


def _text(value: bytes | str | None) -> str:
    if value is None:
        return ""
    return value.decode(errors="replace") if isinstance(value, bytes) else value


def _capabilities(*unsupported: tuple[str, str]) -> tuple[Capability, ...]:
    absent = dict(unsupported)
    return (
        Capability("probe", CapabilityStatus.SUPPORTED),
        Capability("ingest", CapabilityStatus.SUPPORTED),
        Capability("query", CapabilityStatus.SUPPORTED),
        Capability("fail", CapabilityStatus.SUPPORTED),
        Capability("timeout", CapabilityStatus.SUPPORTED),
        Capability("oom", CapabilityStatus.SUPPORTED),
        *(Capability(name, CapabilityStatus.UNSUPPORTED, reason) for name, reason in absent.items()),
    )


class KYCAdapter(Adapter):
    def __init__(self, executable: str = "know-your-context"):
        super().__init__(executable, ProductIdentity("kyc", "Know Your Context"), _capabilities())


class GraphifyAdapter(Adapter):
    def __init__(self, executable: str = "graphify"):
        super().__init__(
            executable,
            ProductIdentity("graphify", "Graphify"),
            _capabilities(("audit-chain", "not declared by the Graphify adapter contract")),
        )


class CodeGraphAdapter(Adapter):
    def __init__(self, executable: str = "codegraph"):
        super().__init__(
            executable,
            ProductIdentity("codegraph", "CodeGraph"),
            _capabilities(("audit-chain", "not declared by the CodeGraph adapter contract")),
        )
