"""W-C measurement: real RSS (getrusage + /proc VmHWM) + tracemalloc per verb.

Runs one KYC query verb in-process, measures:
- peak RSS of the process (resource.getrusage ru_maxrss, Linux = KiB)
- VmHWM / VmRSS from /proc/self/status at end
- tracemalloc top allocations by lineno and by traceback
- whether pydantic is in sys.modules, and total module count

Usage: .venv/bin/python scratch/w-c/measure.py <w1|w2|noop>
"""
from __future__ import annotations

import json
import resource
import sys
import tracemalloc
from pathlib import Path

STORE = "scratch/w-c/probe.sqlite3"


def read_status() -> dict:
    out = {}
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmHWM", "VmRSS", "VmSize", "VmData")):
            k, v = line.split(":", 1)
            out[k] = v.strip()
    return out


def main() -> None:
    which = sys.argv[1]
    tracemalloc.start(25)
    before = read_status()

    if which == "w1":
        argv = ["k", "--store", STORE, "codeintel", "callers-of", "run_test", "--depth", "1"]
    elif which == "w2":
        argv = ["k", "--store", STORE, "query",
                json.dumps({"purpose": "agent cost benchmark report", "token_budget": 1024})]
    elif which == "noop":
        argv = None
    else:
        raise SystemExit(which)

    if argv is not None:
        from know_your_context.cli import main as cli_main
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli_main(argv[1:])
        out_bytes = len(buf.getvalue())
    else:
        out_bytes = 0

    after = read_status()
    ru = resource.getrusage(resource.RUSAGE_SELF)
    snap = tracemalloc.take_snapshot()
    tm_current, tm_peak = tracemalloc.get_traced_memory()

    top_lineno = [
        {"frame": str(s.traceback[0]), "size_kb": round(s.size / 1024, 1), "count": s.count}
        for s in snap.statistics("lineno")[:20]
    ]
    # aggregate by module file
    by_file: dict[str, int] = {}
    for s in snap.statistics("lineno"):
        f = s.traceback[0].filename
        by_file[f] = by_file.get(f, 0) + s.size
    top_files = sorted(by_file.items(), key=lambda kv: -kv[1])[:20]

    mods = sorted(m for m in sys.modules if not m.startswith("_"))
    report = {
        "verb": which,
        "stdout_bytes": out_bytes,
        "ru_maxrss_kb": ru.ru_maxrss,
        "status_before": before,
        "status_after": after,
        "tracemalloc_current_mb": round(tm_current / 1e6, 2),
        "tracemalloc_peak_mb": round(tm_peak / 1e6, 2),
        "pydantic_loaded": "pydantic" in sys.modules,
        "pydantic_core_loaded": "pydantic_core" in sys.modules,
        "module_count": len(sys.modules),
        "kyc_modules": sorted(m for m in sys.modules if m.startswith("know_your_context")),
        "top_lineno": top_lineno,
        "top_files_kb": [(f, round(b / 1024, 1)) for f, b in top_files],
        "heavy_modules_present": [m for m in mods if any(
            k in m for k in ("pydantic", "uvicorn", "fastapi", "starlette", "httpx", "yaml", "numpy"))],
    }
    print("JSON_REPORT_BEGIN")
    print(json.dumps(report, indent=1))
    print("JSON_REPORT_END")


if __name__ == "__main__":
    main()
