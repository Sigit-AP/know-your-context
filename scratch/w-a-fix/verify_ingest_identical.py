"""W-A-fix: prove the batched retry sweep leaves ingest output byte-identical.

Ingests the L1 corpus with the fixed pipeline and diffs every table's full
content against the run4 store (which was ingested with the per-tail probe
version). Same rows, same order => the fix changed no observable behaviour.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

L1_INPUT = REPO / ".cache/competitive-acquisition/benchmarks/L1/run4/stores/kyc/rep1/input"
RUN4_STORE = REPO / ".cache/competitive-acquisition/benchmarks/L1/run4/stores/kyc/rep1/kyc.sqlite3"
OUT = REPO / "scratch/w-a-fix"

TABLES = ("files", "symbols", "graph_edges", "unresolved_refs")


def dump(path: Path) -> dict[str, list[tuple]]:
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    out = {}
    for table in TABLE:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
        out[table] = conn.execute(f"SELECT * FROM {table} ORDER BY {cols[0]}").fetchall()
    conn.close()
    return out


def main() -> None:
    from know_your_context.audit import AuditLog
    from know_your_context.http_api import run_ingest_verb
    from know_your_context.store import EventStore

    store_path = OUT / "l1_fixed.sqlite3"
    store_path.unlink(missing_ok=True)
    store = EventStore(str(store_path))
    run_ingest_verb(
        store,
        AuditLog(store),
        "ingest_directory",
        {"path": "input", "recursive": True, "max_files": 1024},
        actor="verify",
        ingestion_root=str(L1_INPUT.parent),
    )
    store.close()

    fixed = dump(store_path)
    run4 = dump(RUN4_STORE)
    report = {}
    ok = True
    for table in TABLES:
        same = fixed[table] == run4[table]
        report[table] = {"rows_fixed": len(fixed[table]), "rows_run4": len(run4[table]), "identical": same}
        ok = ok and same
    report["verdict"] = "IDENTICAL" if ok else "DIVERGED"
    report["bytes_fixed"] = store_path.stat().st_size
    report["bytes_run4"] = RUN4_STORE.stat().st_size
    print(json.dumps(report, indent=1))
    (OUT / "verify_ingest_identical.json").write_text(json.dumps(report, indent=1))
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
