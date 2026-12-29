#!/usr/bin/env python
"""W-A index diet: measure L1 store size before/after the schema v7 index diet.

Rebuilds the L1 store from the admitted corpus (scratch/w-a/md_only +
scratch/w-a/py_only, 45 files, relative paths preserved) with the CURRENT
tree, then reports file bytes, page count, and per-object dbstat bytes for
the dieted indexes. Run before the fix (baseline) and after (dieted).

Usage: .venv/bin/python scratch/w-a/measure_diet.py <out.json>
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MD = REPO / "scratch" / "w-a" / "md_only"
PY = REPO / "scratch" / "w-a" / "py_only"
KYC = REPO / ".venv" / "bin" / "know-your-context"

DIETED = ("idx_graph_edges_identity", "idx_symbols_name", "idx_unresolved_failed_tail")


def stage_corpus(dest: Path) -> None:
    """Recreate the L1 corpus layout: md_only/* and py_only/* merged, relative
    paths preserved (verified identical to files.path in the run3 store)."""
    for src_root in (MD, PY):
        for src in sorted(src_root.rglob("*")):
            if src.is_file():
                rel = src.relative_to(src_root)
                target = dest / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, target)


def main() -> None:
    out_path = Path(sys.argv[1])
    work = Path(tempfile.mkdtemp(prefix="wa-diet-", dir=REPO / "scratch" / "w-a"))
    corpus = work / "corpus"
    corpus.mkdir()
    stage_corpus(corpus)
    staged = sorted(p for p in corpus.rglob("*") if p.is_file())
    assert len(staged) == 45, f"expected 45 staged files, got {len(staged)}"

    store_path = work / "l1.sqlite3"
    env = {"PATH": str(REPO / ".venv" / "bin"), "HOME": "/root"}
    result = subprocess.run(
        [str(KYC), "--store", str(store_path), "ingest-directory", str(corpus), "--max-files", "1024"],
        cwd=corpus,
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        raise SystemExit(f"ingest failed: {result.returncode}")

    conn = sqlite3.connect(store_path)
    try:
        page_count = conn.execute("PRAGMA page_count").fetchone()[0]
        page_size = conn.execute("PRAGMA page_size").fetchone()[0]
        freelist = conn.execute("PRAGMA freelist_count").fetchone()[0]
        objects = dict(
            conn.execute("SELECT name, SUM(pgsize) FROM dbstat GROUP BY name").fetchall()
        )
        counts = {
            "files": conn.execute("SELECT COUNT(*) FROM files").fetchone()[0],
            "symbols": conn.execute("SELECT COUNT(*) FROM symbols").fetchone()[0],
            "graph_edges": conn.execute("SELECT COUNT(*) FROM graph_edges").fetchone()[0],
            "unresolved_refs": conn.execute("SELECT COUNT(*) FROM unresolved_refs").fetchone()[0],
        }
        indexes = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index' ORDER BY name")]
    finally:
        conn.close()

    report = {
        "store_bytes": page_count * page_size,
        "file_bytes": store_path.stat().st_size,
        "page_count": page_count,
        "page_size": page_size,
        "freelist_pages": freelist,
        "counts": counts,
        "dieted_index_bytes": {name: objects.get(name, 0) for name in DIETED},
        "dieted_indexes_present": [name for name in DIETED if name in indexes],
        "top_objects": sorted(objects.items(), key=lambda kv: -kv[1])[:12],
    }
    out_path.write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
