"""Step A probe: do RepoBench pool stores carry `imports` edges?

Builds real pool stores with the benchmark's own adapter (keeping workdirs) and
counts edges by kind plus unresolved refs by reason.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from bench.institutional import runner  # noqa: E402
from bench.institutional.runner import Doc  # noqa: E402

DATASET = REPO_ROOT / ".cache" / "institutional" / "normalized" / "repobench-v1.1-python"
OUT = REPO_ROOT / "scratch" / "ordering-proto"
STORES = OUT / "stores"


def load_sample() -> tuple[list[str], dict[str, dict], dict[str, dict]]:
    rows = [json.loads(line) for line in (DATASET / "test.jsonl").open()]
    ids = runner.sample_ids(rows, 500, 20261129)
    by_qid = {row["qid"]: row for row in rows}
    needed = {doc for qid in ids for doc in by_qid[qid]["candidates"]}
    cands: dict[str, dict] = {}
    with (DATASET / "candidates.jsonl").open() as handle:
        for line in handle:
            row = json.loads(line)
            if row["doc_id"] in needed:
                cands[row["doc_id"]] = row
    return ids, cands, by_qid  # type: ignore[return-value]


def build(qids: list[str], by_qid: dict[str, dict], cands: dict[str, dict]) -> list[dict]:
    STORES.mkdir(parents=True, exist_ok=True)
    adapter = runner.KycAdapter()
    out = []
    for qid in qids:
        row = by_qid[qid]
        docs = tuple(Doc(doc_id, cands[doc_id]["path"], cands[doc_id]["code"]) for doc_id in row["candidates"])
        workdir = STORES / qid
        workdir.mkdir(parents=True, exist_ok=True)
        corpus = runner.materialise(docs, workdir / "corpus")
        handle = adapter.index(corpus, workdir)
        db = Path(handle.extra["store"])
        out.append(
            {
                "qid": qid,
                "db": str(db),
                "docs": len(docs),
                "accepted": handle.accepted,
                "gold": row["gold_ids"],
                "query": row["query"],
                "file_map": handle.file_map,
            }
        )
    return out


def counts(db: Path) -> dict:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        edges = {
            kind: n
            for kind, n in con.execute(
                "SELECT k.kind, COUNT(*) FROM graph_edges e "
                "JOIN kinds k ON k.kind_id = e.kind_id GROUP BY k.kind ORDER BY 2 DESC"
            )
        }
        unresolved = [
            {"kind": kind, "status": status, "reason": reason, "n": n}
            for kind, status, reason, n in con.execute(
                "SELECT k.kind, u.status, COALESCE(u.failure_reason, ''), COUNT(*) "
                "FROM unresolved_refs u JOIN kinds k ON k.kind_id = u.kind_id "
                "GROUP BY k.kind, u.status, u.failure_reason ORDER BY 4 DESC"
            )
        ]
        symbols = {
            kind: n
            for kind, n in con.execute(
                "SELECT k.kind, COUNT(*) FROM symbols s JOIN kinds k ON k.kind_id = s.kind_id GROUP BY k.kind"
            )
        }
        nodes = con.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
    finally:
        con.close()
    return {"edges": edges, "symbols": symbols, "nodes": nodes, "unresolved": unresolved}


def main() -> None:
    ids, cands, by_qid = load_sample()
    probe = ids[:12]
    built = build(probe, by_qid, cands)
    report = []
    for item in built:
        c = counts(Path(item["db"]))
        gold_paths = {doc.split("::")[1] for doc in item["gold"]}
        total_unres = sum(u["n"] for u in c["unresolved"])
        import_unres = sum(u["n"] for u in c["unresolved"] if u["kind"] == "imports")
        report.append(
            {
                "qid": item["qid"],
                "docs": item["docs"],
                "accepted": item["accepted"],
                "nodes": c["nodes"],
                "edges": c["edges"],
                "symbols": c["symbols"],
                "unresolved_total": total_unres,
                "unresolved_imports": import_unres,
                "unresolved": c["unresolved"],
                "gold_in_pool": bool(gold_paths & {p for p in item["file_map"]}),
            }
        )
        print(json.dumps({k: v for k, v in report[-1].items() if k != "unresolved"}, sort_keys=True))
        for u in c["unresolved"][:6]:
            print("   unresolved", u)
    (OUT / "step_a.json").write_text(json.dumps(report, indent=2))

    total_edges: dict[str, int] = {}
    for r in report:
        for kind, n in r["edges"].items():
            total_edges[kind] = total_edges.get(kind, 0) + n
    print("\n=== TOTAL edges by kind over", len(report), "pools ===")
    print(json.dumps(total_edges, indent=2))
    print("total unresolved refs:", sum(r["unresolved_total"] for r in report))
    print("total unresolved imports:", sum(r["unresolved_imports"] for r in report))


if __name__ == "__main__":
    main()
