"""Throwaway prototype: what a body-text channel costs in artifact bytes.

Two measurements, both on real corpora:

1. **L1 — exact.** The published L1 artifact is the run11 rep1 store
   (729,088 B, ``.cache/competitive-acquisition/benchmarks/L1/run11``). A copy of
   that store gains one contentless FTS5 table, built the way
   ``retrieval_v2/fts.py`` builds its own (``content='', contentless_delete=1``),
   over the *same* files the store accepted. The byte delta is therefore the
   artifact cost of the change on the corpus the artifact cell is measured on,
   not an extrapolation.

2. **RepoBench — per file.** The 4,309 candidate snippets the 500-query sample
   indexes, with the same three text views the retrieval prototype used, to give
   bytes per document and bytes per byte-of-text.

    .venv/bin/python -W ignore scratch/body-index-proto/artifacts.py
"""

from __future__ import annotations

import ast
import json
import shutil
import sqlite3
import sys
import textwrap
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from bench.institutional.runner import id_list_digest, sample_ids  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
STORE = (
    REPO_ROOT
    / ".cache/competitive-acquisition/benchmarks/L1/run11/stores/kyc/rep1/kyc.sqlite3"
)
L1_ROOT = REPO_ROOT / ".cache/competitive-acquisition/admitted/L1"
SEGMENT = REPO_ROOT / ".cache/institutional/normalized/repobench-v1.1-python"

N = 500
SEED = 20261129
EXPECTED_DIGEST = "fb91791e711a421dceff06cc40b4802cbc4d71259df7083845c842c813a2d513"
BASELINE = 729_088
GRAPHIFY = 773_363
CODEGRAPH = 905_445
#: the artifact cell's band: min(max(2% * larger, 0), 0.02 MiB, smaller/2)
ABS_CAP = int(0.02 * 1024 * 1024)


def symbol_texts(code: str) -> list[tuple[str, str]]:
    """(docstring+signature, body) for every def/class in a python file."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return []
    out: list[tuple[str, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        body = ast.get_source_segment(code, node) or ""
        doc = ast.get_docstring(node, clean=False) or ""
        signature = body.split("\n", 1)[0]
        out.append((f"{signature}\n{doc}".strip(), body))
    return out


def measure(store: Path, texts: list[tuple[int, str]]) -> int:
    """Add one contentless FTS5 table to ``store``, VACUUM, return the new size."""
    connection = sqlite3.connect(store)
    try:
        connection.execute("CREATE VIRTUAL TABLE proto_body USING fts5(text, content='', contentless_delete=1)")
        connection.executemany(
            "INSERT INTO proto_body(rowid, text) VALUES (?, ?)", texts
        )
        connection.commit()
        connection.execute("VACUUM")
    finally:
        connection.close()
    return store.stat().st_size


def variant_bytes(name: str, texts: list[tuple[int, str]], text_bytes: int) -> dict:
    target = HERE / f"_store_{name}.sqlite3"
    shutil.copyfile(STORE, target)
    assert target.stat().st_size == BASELINE, target.stat().st_size
    size = measure(target, texts)
    target.unlink()
    return {
        "variant": name,
        "rows": len(texts),
        "text_bytes": text_bytes,
        "store_bytes": size,
        "delta_bytes": size - BASELINE,
        "index_per_text_byte": round((size - BASELINE) / text_bytes, 4) if text_bytes else 0.0,
    }


def l1() -> tuple[list[dict], dict]:
    connection = sqlite3.connect(f"file:{STORE}?mode=ro", uri=True)
    try:
        paths = [row[0] for row in connection.execute("SELECT path FROM paths ORDER BY path")]
        file_bytes = connection.execute("SELECT SUM(size) FROM files").fetchone()[0]
    finally:
        connection.close()

    doc_rows: list[tuple[str, str]] = []          # (path, text)
    sig_rows: list[tuple[str, str]] = []
    body_rows: list[tuple[str, str]] = []
    file_rows: list[tuple[str, str]] = []
    missing = 0
    for path in paths:
        source = L1_ROOT / path
        if not source.exists():
            missing += 1
            continue
        code = source.read_text(encoding="utf-8", errors="replace")
        file_rows.append((path, code))
        if source.suffix == ".py":
            for signature, body in symbol_texts(code):
                sig_rows.append((path, signature))
                body_rows.append((path, body))
    if missing:
        raise SystemExit(f"{missing} accepted paths are missing from {L1_ROOT}")

    # rowid must be unique integers; the symbol rows carry no node_pk here, so
    # the row number stands in. FTS page layout does not depend on the value.
    def numbered(rows: list[tuple[str, str]]) -> list[tuple[int, str]]:
        return [(index + 1, text) for index, (_, text) in enumerate(rows)]

    results = {
        "accepted_files": len(paths),
        "accepted_file_bytes": file_bytes,
        "python_files": sum(1 for path in paths if path.endswith(".py")),
        "symbols": len(body_rows),
        "variants": [
            variant_bytes("l1_symbol_docstring", numbered(sig_rows), sum(len(t) for t in (s for _, s in sig_rows))),
            variant_bytes("l1_symbol_body", numbered(body_rows), sum(len(t) for _, t in body_rows)),
            variant_bytes("l1_file_body", numbered(file_rows), sum(len(t) for _, t in file_rows)),
        ],
    }
    return results["variants"], results


def repobench() -> dict:
    rows = [json.loads(line) for line in (SEGMENT / "test.jsonl").open()]
    ids = sample_ids(rows, N, SEED)
    if id_list_digest(ids) != EXPECTED_DIGEST:
        raise SystemExit("sample digest mismatch")
    by_qid = {row["qid"]: row for row in rows}
    needed = {doc for qid in ids for doc in by_qid[qid]["candidates"]}
    snippets: dict[str, dict] = {}
    with (SEGMENT / "candidates.jsonl").open() as handle:
        for line in handle:
            row = json.loads(line)
            if row["doc_id"] in needed:
                snippets[row["doc_id"]] = row

    views = {"docstring": [], "body": []}
    for doc_id, row in snippets.items():
        code = row["code"]
        views["docstring"].append("\n".join(sig for sig, _ in symbol_texts(code)))
        views["body"].append(code)

    out = {"documents": len(snippets), "variants": []}
    for name, texts in views.items():
        target = HERE / f"_rb_{name}.sqlite3"
        target.unlink(missing_ok=True)
        connection = sqlite3.connect(target)
        try:
            connection.execute("CREATE VIRTUAL TABLE proto_body USING fts5(text, content='', contentless_delete=1)")
            connection.executemany(
                "INSERT INTO proto_body(rowid, text) VALUES (?, ?)",
                [(index + 1, text) for index, text in enumerate(texts)],
            )
            connection.commit()
            connection.execute("VACUUM")
        finally:
            connection.close()
        size = target.stat().st_size
        target.unlink()
        out["variants"].append(
            {
                "variant": f"repobench_{name}",
                "documents": len(texts),
                "text_bytes": sum(len(t) for t in texts),
                "index_bytes": size,
                "bytes_per_doc": round(size / len(texts), 1),
                "index_per_text_byte": round(size / sum(len(t) for t in texts), 4),
            }
        )
    out["mean_snippet_bytes"] = round(sum(len(t) for t in views["body"]) / len(views["body"]), 1)
    return out


def cell(kyc_bytes: int, opponent: int) -> dict:
    """Reproduce verifier.pair_tolerance / pairwise_verdict for the byte cell."""
    a, b = kyc_bytes / 1048576, opponent / 1048576
    larger, smaller = max(a, b), min(a, b)
    tol_mib = min(max(0.02 * larger, 0.0), 0.02, 0.5 * smaller)
    tol = tol_mib * 1048576
    verdict = "SETARA" if abs(a - b) <= tol_mib else ("MENANG" if a < b else "KALAH")
    return {"kyc_bytes": kyc_bytes, "opponent": opponent, "tolerance_bytes": round(tol),
            "delta_bytes": kyc_bytes - opponent, "verdict": verdict}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    variants, l1_meta = l1()
    rb = repobench()
    result = {"l1": {"meta": l1_meta, "variants": variants}, "repobench": rb,
              "cells": {}, "projections": []}
    for variant in variants:
        size = variant["store_bytes"]
        result["cells"][variant["variant"]] = {
            "kyc_vs_graphify": cell(size, GRAPHIFY),
            "kyc_vs_codegraph": cell(size, CODEGRAPH),
        }
    result["cells"]["current"] = {
        "kyc_vs_graphify": cell(BASELINE, GRAPHIFY),
        "kyc_vs_codegraph": cell(BASELINE, CODEGRAPH),
    }
    # L2 scale: 845 accepted files (LOOP-V3-STATE L2 entry), same per-file delta.
    per_file = {v["variant"]: v["delta_bytes"] / l1_meta["accepted_files"] for v in variants}
    for variant, value in per_file.items():
        result["projections"].append(
            {"variant": variant, "bytes_per_file": round(value, 1),
             "l1_100_files": round(BASELINE + value * 100),
             "l2_845_files": round(BASELINE + value * 845),
             "l2_measured_baseline_plus_delta": round(9.26 * 1048576 + value * 845)}
        )
    (OUT / "artifacts.json").write_text(json.dumps(result, indent=1))

    print(f"L1: accepted_files={l1_meta['accepted_files']} file_bytes={l1_meta['accepted_file_bytes']} "
          f"py_files={l1_meta['python_files']} symbols={l1_meta['symbols']}")
    print(f"{'variant':<22}{'rows':>7}{'text_B':>10}{'index_B':>10}{'delta_B':>10}{'B/text':>9}")
    for v in variants:
        print(f"{v['variant']:<22}{v['rows']:>7}{v['text_bytes']:>10}{v['store_bytes']:>10}"
              f"{v['delta_bytes']:>10}{v['index_per_text_byte']:>9.3f}")
    print(f"\nRepoBench: docs={rb['documents']} mean_snippet={rb['mean_snippet_bytes']} B")
    for v in rb["variants"]:
        print(f"  {v['variant']:<22}{v['text_bytes']:>10}{v['index_bytes']:>10}"
              f"{v['bytes_per_doc']:>9.1f} B/doc {v['index_per_text_byte']:.3f} B/text")
    print("\ncells vs graphify / codegraph:")
    for name, pair in result["cells"].items():
        print(f"  {name:<22}{pair['kyc_vs_graphify']['verdict']:<8}{pair['kyc_vs_graphify']['delta_bytes']:>+9} B"
              f"   {pair['kyc_vs_codegraph']['verdict']:<8}{pair['kyc_vs_codegraph']['delta_bytes']:>+9} B")
    print("\nprojections:")
    for row in result["projections"]:
        print(f"  {row['variant']:<22}{row['bytes_per_file']:>9.0f} B/file  L1(100)={row['l1_100_files']:,}"
              f"  L2(845)={row['l2_845_files']:,}")


if __name__ == "__main__":
    main()