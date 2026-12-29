"""Fail-closed orchestration skeleton for future L1-L6 benchmark waves.

This module runs no benchmark scoring.  It only coordinates admitted, equal-level
product executions and preserves raw evidence in one append-only ledger per product.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..adapters import Adapter, ExecutionStatus
from ..levels import get_level

PRODUCTS = ("kyc", "graphify", "codegraph")


class AdmissionError(RuntimeError):
    """The corpus or level admission record is incomplete."""


class ProductUnavailableError(RuntimeError):
    """A required product cannot be executed."""


class ReviewRequiredError(RuntimeError):
    """Independent review has not approved the raw wave."""


@dataclass
class WaveResult:
    level: str
    run_id: str
    ledgers: dict[str, Path]
    rows: list[dict[str, Any]]
    status: str = "AWAITING_REVIEW"
    reason: str | None = None
    reviewed: bool = False
    findings: list[dict[str, Any]] = field(default_factory=list)


class WaveRunner:
    """Coordinate real product commands without inventing missing evidence."""

    def __init__(self, root: Path, adapters: dict[str, Adapter], admission: dict[str, Any], *, repetitions: int = 3):
        self.root = Path(root)
        self.adapters = adapters
        self.admission = admission
        self.repetitions = repetitions
        self.findings: list[dict[str, Any]] = []
        if repetitions != 3:
            raise ValueError("exactly three clean repetitions are required")

    def _check_admission(self, level: str) -> None:
        get_level(level)
        if self.admission.get("admitted") is not True:
            raise AdmissionError("corpus is not admitted")
        for key in ("corpus_sha256", "manifest_sha256"):
            value = self.admission.get(key)
            if not isinstance(value, str) or len(value) != 64:
                raise AdmissionError(f"missing valid {key}")

    def _check_products(self) -> None:
        missing = [name for name in PRODUCTS if name not in self.adapters]
        missing += [
            name
            for name in PRODUCTS
            if name in self.adapters and not self._available(self.adapters[name].executable)
        ]
        if missing:
            raise ProductUnavailableError("unavailable product(s): " + ", ".join(sorted(set(missing))))

    @staticmethod
    def _available(executable: str) -> bool:
        return Path(executable).exists() or shutil.which(executable) is not None

    def run_level(self, level: str) -> WaveResult:
        self._check_admission(level)
        self._check_products()
        run_id = f"wave-{level.lower()}"
        ledger_dir = self.root / run_id
        ledger_dir.mkdir(parents=True, exist_ok=True)
        ledgers = {name: ledger_dir / f"{name}.ledger.jsonl" for name in PRODUCTS}
        rows: list[dict[str, Any]] = []
        for repetition in range(1, 4):
            for product in PRODUCTS:
                adapter = self.adapters[product]
                result = adapter.run("probe", [], timeout=120)
                raw = result.stdout + result.stderr
                row = {
                    "run_id": run_id,
                    "level": level,
                    "product": product,
                    "repetition": repetition,
                    "corpus_sha256": self.admission["corpus_sha256"],
                    "manifest_sha256": self.admission["manifest_sha256"],
                    "argv": list(result.argv),
                    "status": result.status.value,
                    "exit_code": result.exit_code,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "raw_sha256": hashlib.sha256(raw.encode()).hexdigest(),
                }
                with ledgers[product].open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(row, sort_keys=True) + "\n")
                rows.append(row)
                if result.status is not ExecutionStatus.COMPLETED or result.exit_code != 0:
                    raise ProductUnavailableError(f"{product} failed at {level} repetition {repetition}")
        return WaveResult(level, run_id, ledgers, rows)

    def review(
        self,
        result: WaveResult,
        *,
        findings: list[dict[str, Any]] | None = None,
        approved: bool = True,
    ) -> None:
        if not approved:
            raise ReviewRequiredError("independent review rejected the wave")
        if len(result.rows) != 9 or len({row["product"] for row in result.rows}) != 3:
            raise ReviewRequiredError("review requires three clean repetitions per product")
        result.reviewed = True
        result.findings = list(findings or [])
        self.findings.extend(result.findings)
        result.status = "REVIEWED"

    def retest(self, result: WaveResult) -> str:
        if not result.reviewed:
            raise ReviewRequiredError("independent review is required before retest")
        result.status = "ADVANCED"
        return "advance"

    @staticmethod
    def stop(result: WaveResult, reason: str) -> None:
        result.status = "ROLLED_BACK"
        result.reason = reason
