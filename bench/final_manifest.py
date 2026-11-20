#!/usr/bin/env python3
"""Run or validate the final L1-L4 x 3-product benchmark manifest.

This is a metadata/recording wrapper around the existing stress harness.  It
never synthesizes a result: every cell must have a captured command, stdout,
stderr, exit code, and start/end timestamps before the manifest can be marked
complete.  The default action is ``check``; use ``run`` explicitly for the
(expensive) benchmark.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
SCRATCH = Path(os.environ.get("KYS_FINAL_BENCH_DIR", "/root/.hermes/cache/scratch/stress3"))
HARNESS = Path(os.environ.get("KYS_FINAL_HARNESS", SCRATCH / "harness_final.py"))
OUT = Path(os.environ.get("KYS_FINAL_MANIFEST", SCRATCH / "final-manifest.json"))
LOCK = OUT.with_suffix(OUT.suffix + ".lock")
LEVELS = ("L1", "L2", "L3", "L4")
PRODUCTS = ("graphify", "codegraph", "kyc")
CELLS = tuple((level, product) for level in LEVELS for product in PRODUCTS)
REQUIRED_CELL_FIELDS = ("level", "product", "command", "started_at", "ended_at", "exit_code", "stdout", "stderr")
REQUIRED_METADATA_FIELDS = ("git_head", "model_route", "hardware", "corpus", "tools")


def now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def tree_hash(path: Path) -> dict[str, Any]:
    files = []
    if path.is_dir():
        for p in sorted(x for x in path.rglob("*") if x.is_file()):
            files.append({"path": str(p.relative_to(path)), "sha256": sha256_file(p), "bytes": p.stat().st_size})
    digest = hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"path": str(path), "file_count": len(files), "sha256": digest, "files": files}


def command_version(command: list[str]) -> dict[str, Any]:
    try:
        p = subprocess.run(command, capture_output=True, text=True, timeout=10)
        return {"command": command, "exit_code": p.returncode, "stdout": p.stdout.strip(), "stderr": p.stderr.strip()}
    except Exception as exc:  # version capture is evidence, not a fake value
        return {"command": command, "exit_code": None, "stdout": "", "stderr": repr(exc)}


def metadata() -> dict[str, Any]:
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    except Exception:
        head = None
    mem = None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                mem = int(line.split()[1]) * 1024
                break
    except OSError:
        pass
    return {
        "git_head": head,
        "model_route": os.environ.get("MODEL_ROUTE", os.environ.get("HERMES_MODEL", "no-model-harness")),
        "hardware": {"platform": platform.platform(), "machine": platform.machine(), "cpu_count": os.cpu_count(), "mem_total_bytes": mem},
        "tier_env": {k: v for k, v in sorted(os.environ.items()) if any(x in k for x in ("TIER", "RESOLVE", "KNOW_YOUR_CONTEXT_"))},
        "corpus": {name: tree_hash(SCRATCH / name) for name in LEVELS},
        "tools": {
            "python": command_version([sys.executable, "--version"]),
            "git": command_version(["git", "--version"]),
            "harness": {"path": str(HARNESS), "sha256": sha256_file(HARNESS)},
            "products": {
                name: (
                    command_version([str(path), "--version"]) | {"path": str(path), "exists": True}
                    if path.exists()
                    else {"path": str(path), "exists": False}
                )
                for name, path in {
                    "graphify": Path(os.environ.get("GRAPHIFY_BIN", SCRATCH / "../install/graphify/bin/graphify")),
                    "codegraph": Path(os.environ.get("CODEGRAPH_BIN", SCRATCH / "../install/codegraph/bin/codegraph")),
                    "kyc": Path(os.environ.get("KYC_BIN", REPO / ".venv/bin/know-your-context")),
                }.items()
            },
        },
    }


def benchmark_process_active() -> bool:
    """Refuse overlap without relying on a guessed process name."""
    if LOCK.exists():
        return True
    try:
        text = subprocess.check_output(["ps", "-eo", "pid=,args="], text=True)
    except Exception:
        return False
    needles = ("harness_final.py", "harness2.py", "final_manifest.py")
    me = os.getpid()
    for line in text.splitlines():
        pid, _, args = line.strip().partition(" ")
        try:
            if int(pid) == me:
                continue
        except ValueError:
            continue
        if any(n in args for n in needles):
            return True
    return False


def write_manifest(doc: dict[str, Any]) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(OUT.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(OUT)


def run() -> int:
    if benchmark_process_active():
        print("refusing run: another benchmark appears active (or lock exists)", file=sys.stderr)
        return 2
    if not HARNESS.is_file():
        print(f"refusing run: existing harness missing: {HARNESS}", file=sys.stderr)
        return 2
    LOCK.write_text(f"pid={os.getpid()} started={now()}\n", encoding="utf-8")
    started = now()
    doc: dict[str, Any] = {"schema": "final-benchmark-manifest.v1", "status": "INCOMPLETE", "started_at": started, "metadata": metadata(), "cells": []}
    write_manifest(doc)
    try:
        for level, product in CELLS:
            cell_start = now()
            cmd = [sys.executable, str(HARNESS), level, product]
            try:
                p = subprocess.run(cmd, cwd=SCRATCH, capture_output=True, text=True, timeout=int(os.environ.get("KYS_FINAL_TIMEOUT", "21600")))
                cell = {"level": level, "product": product, "command": cmd, "started_at": cell_start, "ended_at": now(), "exit_code": p.returncode, "stdout": p.stdout, "stderr": p.stderr}
            except subprocess.TimeoutExpired as exc:
                cell = {"level": level, "product": product, "command": cmd, "started_at": cell_start, "ended_at": now(), "exit_code": None, "stdout": exc.stdout or "", "stderr": (exc.stderr or "") + "\nTIMEOUT"}
            except Exception as exc:  # record the failure as evidence instead of losing the cell
                cell = {"level": level, "product": product, "command": cmd, "started_at": cell_start, "ended_at": now(), "exit_code": None, "stdout": "", "stderr": repr(exc)}
            doc["cells"].append(cell)
            doc["metadata"] = metadata()
            write_manifest(doc)
        doc["ended_at"] = now()
        doc["status"] = "COMPLETE" if validate(doc) == [] else "INCOMPLETE"
        write_manifest(doc)
        return 0 if doc["status"] == "COMPLETE" else 1
    finally:
        LOCK.unlink(missing_ok=True)


def validate(doc: dict[str, Any]) -> list[str]:
    problems = []
    metadata_doc = doc.get("metadata")
    if not isinstance(metadata_doc, dict):
        problems.append("metadata is not an object")
        metadata_doc = {}
    for field in REQUIRED_METADATA_FIELDS:
        if field not in metadata_doc or metadata_doc[field] in (None, "", {}):
            problems.append(f"metadata missing {field}")
    corpus = metadata_doc.get("corpus", {})
    if not isinstance(corpus, dict) or tuple(corpus) != LEVELS:
        problems.append("corpus metadata missing one or more L1-L4 tiers")
    else:
        for level in LEVELS:
            entry = corpus[level]
            if not isinstance(entry, dict) or not entry.get("sha256") or "file_count" not in entry:
                problems.append(f"corpus metadata missing hash for {level}")
    tools = metadata_doc.get("tools", {})
    if not isinstance(tools, dict) or not tools.get("python") or not tools.get("git") or not tools.get("harness"):
        problems.append("tool metadata missing python, git, or harness version evidence")
    cells = doc.get("cells")
    if not isinstance(cells, list):
        return ["cells is not a list"]
    seen = {(c.get("level"), c.get("product")) for c in cells if isinstance(c, dict)}
    for cell in CELLS:
        matches = [c for c in cells if isinstance(c, dict) and (c.get("level"), c.get("product")) == cell]
        if not matches:
            problems.append(f"missing cell {cell[0]} x {cell[1]}")
            continue
        c = matches[-1]
        for field in REQUIRED_CELL_FIELDS:
            if field not in c or c[field] is None or (field == "command" and c[field] == ""):
                problems.append(f"{cell[0]} x {cell[1]} missing {field}")
    if len(seen) != len(CELLS):
        problems.append(f"expected exactly {len(CELLS)} distinct cells, found {len(seen)}")
    return problems


def check() -> int:
    if not OUT.is_file():
        print(f"INCOMPLETE: manifest missing: {OUT}")
        return 1
    try:
        doc = json.loads(OUT.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"INCOMPLETE: invalid manifest: {exc}")
        return 1
    problems = validate(doc)
    if problems or doc.get("status") != "COMPLETE":
        for problem in problems or [f"status is {doc.get('status')!r}, not COMPLETE"]:
            print(f"INCOMPLETE: {problem}")
        return 1
    print(f"COMPLETE: {OUT} ({len(CELLS)} cells)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("run", "check"), nargs="?", default="check")
    args = parser.parse_args()
    return run() if args.action == "run" else check()


if __name__ == "__main__":
    raise SystemExit(main())
