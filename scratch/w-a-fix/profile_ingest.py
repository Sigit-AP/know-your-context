"""Profile the L1 ingest to root-cause the +0.76s ingest_wall_s regression.

Breaks the ingest wall into:
  - schema open / migration / validation (v7 checks)
  - extraction (parse files)
  - symbol writes
  - edge writes (the v7 WHERE NOT EXISTS probe vs v6 INSERT OR IGNORE)
  - ref writes
  - resolve pass

Run from the repo root with the venv python.
"""

from __future__ import annotations

import cProfile
import io
import json
import pstats
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

L1_INPUT = REPO / ".cache/competitive-acquisition/benchmarks/L1/run4/stores/kyc/rep1/input"
OUT = REPO / "scratch/w-a-fix"


def time_full_ingest(reps: int = 3) -> list[dict]:
    """Wall-clock the real CLI-equivalent ingest path (run_ingest_verb)."""
    from know_your_context.audit import AuditLog
    from know_your_context.http_api import run_ingest_verb
    from know_your_context.store import EventStore

    results = []
    for rep in range(reps):
        store_path = OUT / f"profile_rep{rep}.sqlite3"
        store_path.unlink(missing_ok=True)
        store = EventStore(str(store_path))
        t0 = time.perf_counter()
        payload = run_ingest_verb(
            store,
            AuditLog(store),
            "ingest_directory",
            {"path": "input", "recursive": True, "max_files": 1024},
            actor="profile",
            ingestion_root=str(L1_INPUT.parent),
        )
        wall = time.perf_counter() - t0
        store.close()
        size = store_path.stat().st_size
        results.append({"rep": rep, "wall_s": wall, "bytes": size})
        print(f"rep{rep}: wall={wall:.3f}s bytes={size}", flush=True)
    return results


def profile_ingest() -> str:
    """cProfile one full ingest, return the top-40 by cumulative time."""
    from know_your_context.audit import AuditLog
    from know_your_context.http_api import run_ingest_verb
    from know_your_context.store import EventStore

    store_path = OUT / "profile_cprofile.sqlite3"
    store_path.unlink(missing_ok=True)
    store = EventStore(str(store_path))
    profiler = cProfile.Profile()
    t0 = time.perf_counter()
    profiler.enable()
    run_ingest_verb(
        store,
        AuditLog(store),
        "ingest_directory",
        {"path": "input", "recursive": True, "max_files": 1024},
        actor="profile",
        ingestion_root=str(L1_INPUT.parent),
    )
    profiler.disable()
    wall = time.perf_counter() - t0
    store.close()
    buf = io.StringIO()
    stats = pstats.Stats(profiler, stream=buf).sort_stats("cumulative")
    stats.print_stats(40)
    print(f"cProfile ingest wall={wall:.3f}s")
    return buf.getvalue()


def microbench_edge_insert() -> dict:
    """Compare v6 INSERT OR IGNORE (with unique index) vs v7 WHERE NOT EXISTS probe
    on an identical edge workload extracted from the L1 store."""
    # Pull the real edge set from the run4 store.
    src = sqlite3.connect(
        "file:" + str(REPO / ".cache/competitive-acquisition/benchmarks/L1/run4/stores/kyc/rep1/kyc.sqlite3") + "?mode=ro",
        uri=True,
    )
    edges = src.execute("SELECT source, target, kind, line, col, metadata, provenance FROM graph_edges").fetchall()
    src.close()
    n = len(edges)
    print(f"edge workload: {n} rows")

    results = {}
    for label, use_probe in (("v6_insert_or_ignore", False), ("v7_where_not_exists", True)):
        path = OUT / f"micro_{label}.sqlite3"
        path.unlink(missing_ok=True)
        conn = sqlite3.connect(str(path))
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute(
            "CREATE TABLE graph_edges ("
            " edge_id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " source TEXT NOT NULL, target TEXT NOT NULL, kind TEXT NOT NULL,"
            " line INTEGER, col INTEGER, metadata TEXT, provenance TEXT)"
        )
        conn.execute("CREATE INDEX idx_graph_edges_source_kind ON graph_edges (source, kind)")
        conn.execute("CREATE INDEX idx_graph_edges_target_kind ON graph_edges (target, kind)")
        if not use_probe:
            conn.execute(
                "CREATE UNIQUE INDEX idx_graph_edges_identity ON graph_edges "
                "(source, target, kind, IFNULL(line, -1), IFNULL(col, -1))"
            )
        conn.commit()

        if use_probe:
            sql = (
                "INSERT INTO graph_edges (source, target, kind, line, col, metadata, provenance) "
                "SELECT ?, ?, ?, ?, ?, ?, ? "
                "WHERE NOT EXISTS ("
                "    SELECT 1 FROM graph_edges "
                "    WHERE source = ? AND target = ? AND kind = ? "
                "    AND IFNULL(line, -1) = IFNULL(?, -1) AND IFNULL(col, -1) = IFNULL(?, -1)"
                ")"
            )
            rows = [tuple(e) + (e[0], e[1], e[2], e[3], e[4]) for e in edges]
        else:
            sql = (
                "INSERT OR IGNORE INTO graph_edges (source, target, kind, line, col, metadata, provenance) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)"
            )
            rows = [tuple(e) for e in edges]

        # First pass: all inserts are new.
        t0 = time.perf_counter()
        with conn:
            conn.executemany(sql, rows)
        first_pass = time.perf_counter() - t0

        # Second pass: all inserts are duplicates (the dedup hot path).
        t0 = time.perf_counter()
        with conn:
            conn.executemany(sql, rows)
        second_pass = time.perf_counter() - t0

        count = conn.execute("SELECT COUNT(*) FROM graph_edges").fetchone()[0]
        results[label] = {
            "first_pass_s": first_pass,
            "second_pass_dedup_s": second_pass,
            "rows": count,
            "per_edge_first_us": first_pass / n * 1e6,
            "per_edge_dedup_us": second_pass / n * 1e6,
        }
        print(
            f"{label}: first={first_pass*1e3:.1f}ms dedup={second_pass*1e3:.1f}ms "
            f"({first_pass/n*1e6:.1f}us/{second_pass/n*1e6:.1f}us per edge) rows={count}",
            flush=True,
        )
        conn.close()
    return results


def microbench_open_cost(reps: int = 20) -> dict:
    """Time EventStore open on an existing v7 store (migration-check + validation cost)."""
    from know_your_context.store import EventStore

    store_path = OUT / "profile_rep0.sqlite3"
    if not store_path.exists():
        return {"error": "run time_full_ingest first"}
    times = []
    for _ in range(reps):
        t0 = time.perf_counter()
        store = EventStore(str(store_path))
        store.close()
        times.append(time.perf_counter() - t0)
    times.sort()
    return {
        "open_median_ms": times[len(times) // 2] * 1e3,
        "open_min_ms": times[0] * 1e3,
        "open_max_ms": times[-1] * 1e3,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    print("=== full-ingest wall (3 reps, v7 current) ===", flush=True)
    walls = time_full_ingest(3)
    print("\n=== edge insert microbenchmark (v6 vs v7) ===", flush=True)
    micro = microbench_edge_insert()
    print("\n=== store open/validation cost ===", flush=True)
    open_cost = microbench_open_cost()
    print(json.dumps(open_cost, indent=2))
    print("\n=== cProfile top-40 cumulative ===", flush=True)
    profile_text = profile_ingest()
    print(profile_text)
    (OUT / "cprofile.txt").write_text(profile_text)
    summary = {"walls": walls, "micro": micro, "open_cost": open_cost}
    (OUT / "profile_summary.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
