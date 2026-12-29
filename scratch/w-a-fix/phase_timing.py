"""Targeted phase timing for the L1 ingest — isolates the v7 regression.

Instruments:
  - store open (schema check / migration)
  - _write_batch total, and within it symbols / edges / refs
  - _retry_failed_refs (the failed_unresolved_refs sweep)
  - resolve_pending
"""

from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

L1_INPUT = REPO / ".cache/competitive-acquisition/benchmarks/L1/run4/stores/kyc/rep1/input"
OUT = REPO / "scratch/w-a-fix"

TIMINGS: dict[str, float] = defaultdict(float)
COUNTS: dict[str, int] = defaultdict(int)


def install_hooks() -> None:
    from know_your_context.ingest import pipeline as pl
    from know_your_context.store import EventStore

    orig_write_batch = pl.IngestionPipeline._write_batch
    orig_write_symbols = pl.IngestionPipeline._write_symbol_rows
    orig_retry = pl.IngestionPipeline._retry_failed_refs
    orig_failed_refs = EventStore.failed_unresolved_refs
    orig_open = EventStore.__init__

    def timed_open(self, *a, **kw):
        t0 = time.perf_counter()
        orig_open(self, *a, **kw)
        TIMINGS["store_open"] += time.perf_counter() - t0
        COUNTS["store_open"] += 1

    def timed_write_symbols(conn, *, relpath, nodes):
        t0 = time.perf_counter()
        orig_write_symbols(conn, relpath=relpath, nodes=nodes)
        TIMINGS["write_symbols"] += time.perf_counter() - t0
        COUNTS["symbols"] += len(nodes)

    def timed_write_batch(self, conn, *, relpath, nodes, edges, refs, **kw):
        t0 = time.perf_counter()
        orig_write_batch(self, conn, relpath=relpath, nodes=nodes, edges=edges, refs=refs, **kw)
        TIMINGS["write_batch_total"] += time.perf_counter() - t0
        COUNTS["edges"] += len(edges)
        COUNTS["refs"] += len(refs)
        COUNTS["batches"] += 1

    def timed_retry(self, state):
        t0 = time.perf_counter()
        orig_retry(self, state)
        TIMINGS["retry_failed_refs"] += time.perf_counter() - t0
        COUNTS["introduced_tails"] = len(state.introduced_tails)

    def timed_failed_refs(self, *, name_tail=None):
        t0 = time.perf_counter()
        rows = orig_failed_refs(self, name_tail=name_tail)
        TIMINGS["failed_unresolved_refs"] += time.perf_counter() - t0
        COUNTS["failed_unresolved_refs_calls"] += 1
        return rows

    pl.IngestionPipeline._write_batch = timed_write_batch
    pl.IngestionPipeline._write_symbol_rows = staticmethod(timed_write_symbols)
    pl.IngestionPipeline._retry_failed_refs = timed_retry
    EventStore.failed_unresolved_refs = timed_failed_refs
    EventStore.__init__ = timed_open

    # Time the resolve pass
    orig_resolve = pl.IngestionPipeline.resolve_pending

    def timed_resolve(self):
        t0 = time.perf_counter()
        out = orig_resolve(self)
        TIMINGS["resolve_pending"] += time.perf_counter() - t0
        return out

    pl.IngestionPipeline.resolve_pending = timed_resolve


def main() -> None:
    from know_your_context.audit import AuditLog
    from know_your_context.http_api import run_ingest_verb
    from know_your_context.store import EventStore

    install_hooks()

    results = []
    for rep in range(3):
        TIMINGS.clear()
        COUNTS.clear()
        store_path = OUT / f"phase_rep{rep}.sqlite3"
        store_path.unlink(missing_ok=True)
        t_open0 = time.perf_counter()
        store = EventStore(str(store_path))
        t_open = time.perf_counter() - t_open0
        t0 = time.perf_counter()
        run_ingest_verb(
            store,
            AuditLog(store),
            "ingest_directory",
            {"path": "input", "recursive": True, "max_files": 1024},
            actor="profile",
            ingestion_root=str(L1_INPUT.parent),
        )
        wall = time.perf_counter() - t0
        store.close()
        row = {
            "rep": rep,
            "wall_s": round(wall, 4),
            "open_s": round(t_open, 4),
            **{k: round(v, 4) for k, v in sorted(TIMINGS.items())},
            **{f"n_{k}": v for k, v in sorted(COUNTS.items())},
        }
        results.append(row)
        print(json.dumps(row, indent=2), flush=True)

    (OUT / "phase_timings.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
