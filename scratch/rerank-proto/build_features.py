"""Step 2 — per-candidate features drawn only from what the KYC store already holds.

For every query the pool is materialised exactly as the benchmark does it
(``bench.institutional.runner.materialise``), ingested into a throwaway KYC
store with the same CLI the benchmark adapter uses, and each of the ten ranked
candidates is joined to that store's ``symbols``/``kinds``/``paths``/
``graph_edges`` rows. No new column, no new index, no new artifact: every
feature below is a pure function of (query text, candidate's rank in KYC's own
answer, rows the store already has).

Writes data/features.json — one record per (qid, candidate) with the label.
"""

from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BIN = ROOT / ".venv" / "bin" / "know-your-context"
STORES = Path("/tmp/rerank-stores")

NON_ALNUM = re.compile(r"[^0-9A-Za-z]+")
CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
IMPORT_LINE = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", re.M)

#: codegraph's kindBonus table, which KYC's own retrieval_v2/scoring.py mirrors.
KIND_BONUS = {
    "function": 10.0,
    "method": 10.0,
    "interface": 9.0,
    "type": 9.0,
    "class": 8.0,
    "section": 6.0,
    "variable": 5.0,
    "constant": 5.0,
    "document": 4.0,
    "module": 3.0,
    "file": 0.0,
}


def words(value: str) -> list[str]:
    out: list[str] = []
    for piece in NON_ALNUM.split(value):
        if piece:
            out.extend(w.lower() for w in CAMEL.split(piece) if w)
    return out


def build_store(rec: dict) -> str:
    qid = rec["qid"]
    store = STORES / f"{qid}.sqlite3"
    if store.exists():
        return qid
    store.parent.mkdir(parents=True, exist_ok=True)
    for argv in (
        [str(BIN), "--store", str(store), "--output-root", str(STORES / f"proj-{qid}"),
         "ingest-directory", str(HERE / "pool" / qid)],
        [str(BIN), "--store", str(store), "apply-ingest", "--no-rebuild"],
    ):
        proc = subprocess.run(argv, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"{qid}: {argv[4] if len(argv) > 4 else argv[-2]} exit {proc.returncode}: {proc.stderr[:300]}")
    return qid


def store_rows(qid: str) -> dict:
    con = sqlite3.connect(STORES / f"{qid}.sqlite3")
    syms = con.execute(
        "SELECT s.name, k.kind, p.path, s.line, s.node_pk FROM symbols s"
        " JOIN kinds k ON k.kind_id = s.kind_id JOIN paths p ON p.path_id = s.path_id"
    ).fetchall()
    degree = dict(
        con.execute(
            "SELECT pk, COUNT(*) FROM ("
            " SELECT source_pk AS pk FROM graph_edges UNION ALL SELECT target_pk FROM graph_edges)"
            " GROUP BY pk"
        ).fetchall()
    )
    indeg = dict(con.execute("SELECT target_pk, COUNT(*) FROM graph_edges GROUP BY target_pk").fetchall())
    pk_of = dict(con.execute("SELECT node_id, node_pk FROM nodes").fetchall())
    con.close()
    nodes: dict[tuple[str, str], dict] = {}
    for name, kind, path, line, node_pk in syms:
        nodes[(path, name)] = {"kind": kind, "line": line, "path": path, "name": name, "pk": node_pk}
    return {"nodes": nodes, "degree": degree, "indeg": indeg}


def query_view(query: str) -> dict:
    """Everything the reranker reads about the query — text KYC already receives."""
    lines = query.splitlines()
    import_lines = [ln for ln in lines if IMPORT_LINE.match(ln)]
    body = "\n".join(ln for ln in lines if not IMPORT_LINE.match(ln))
    return {
        "body": body,
        "import_lines": import_lines,
        "import_paths": {ln.split()[1].replace(".", "/") for ln in import_lines if len(ln.split()) > 1},
        "tokens": set(words(query)),
    }


def features_for(rec: dict, store: dict) -> list[dict]:
    query = rec["query"]
    query_lower = query.lower()
    gold = set(rec["gold"])
    view = query_view(query)
    body_lower = view["body"].lower()
    q_tokens = view["tokens"]
    import_paths = view["import_paths"]
    nodes = store["nodes"]
    pool = rec["kyc_top10"]
    max_deg = max(store["degree"].values(), default=1)
    per_file: dict[str, int] = {}
    for (p, _n) in nodes:
        per_file[p] = per_file.get(p, 0) + 1
    rel_of = {doc: rel for rel, doc in rec["file_map"].items()}
    out = []
    for rank, doc in enumerate(pool, start=1):
        rel = rel_of.get(doc)
        name = doc.split("::")[2] if doc.count("::") >= 2 else ""
        row = nodes.get((rel, name)) if rel else None
        kind = row["kind"] if row else ""
        path = rel or ""
        name_low = name.lower()
        n_tokens = set(words(name))
        segments = [s for s in path.split("/") if s]
        seg_tokens = set(words("/".join(segments)))
        stem = segments[-1] if segments else ""
        mod_path = "/".join(segments[:-1])
        pk = row["pk"] if row else None
        deg = store["degree"].get(pk, 0) if pk else 0
        ind = store["indeg"].get(pk, 0) if pk else 0
        guarded = re.escape(name_low) if name_low else r"(?!)"
        body_hits = len(re.findall(rf"\b{guarded}\b", body_lower)) if name_low else 0
        pos = next((i for i, ln in enumerate(view["import_lines"]) if name_low and name_low in ln.lower()), -1)
        out.append(
            {
                "qid": rec["qid"],
                "rank": rank,
                "doc": doc,
                "label": 1 if doc in gold else 0,
                "repo": rec["repo"],
                "in_pool": row is not None,
                # --- name <-> query (symbols.name vs the query KYC is given)
                "name_exact_in_query": float(bool(name) and re.search(rf"\b{re.escape(name_low)}\b", query_lower) is not None),
                "name_token_cov": (len(n_tokens & q_tokens) / len(n_tokens)) if n_tokens else 0.0,
                "name_len": float(len(name)),
                # --- name <-> query BODY (the masked file, where the removed line
                #     used to be): how often the identifier is *used* off the imports
                "body_use": float(min(body_hits, 5)) / 5.0,
                "body_call": float(bool(name_low) and re.search(rf"\b{re.escape(name_low)}\s*\(", body_lower) is not None),
                "body_attr": float(bool(name_low) and re.search(rf"\b{re.escape(name_low)}\s*\.", body_lower) is not None),
                "import_pos": 1.0 / (pos + 1) if pos >= 0 else 0.0,
                # --- path <-> query (paths.path)
                "seg_token_cov": (len(seg_tokens & q_tokens) / len(seg_tokens)) if seg_tokens else 0.0,
                "stem_in_query": float(bool(stem) and stem.lower() in query_lower),
                "module_imported": float(bool(mod_path) and mod_path in import_paths),
                "path_depth": float(len(segments)),
                "syms_in_file": float(per_file.get(path, 0)),
                # --- kind (kinds.kind)
                "kind_bonus": KIND_BONUS.get(kind, 0.0) / 10.0,
                "is_class": float(kind == "class"),
                "is_function": float(kind == "function"),
                "is_method": float(kind == "method"),
                "is_constant": float(kind == "constant"),
                # --- centrality (graph_edges)
                "degree_norm": deg / max_deg if max_deg else 0.0,
                "indeg_norm": ind / max_deg if max_deg else 0.0,
                # --- original ranking (the product's own answer, no storage)
                "rank_inv": 1.0 / rank,
            }
        )
    return out


def one(rec: dict) -> list[dict]:
    qid = build_store(rec)
    return features_for(rec, store_rows(qid))


def main() -> None:
    records = json.loads((HERE / "data/queries.json").read_text())
    rows: list[dict] = []
    with ProcessPoolExecutor(max_workers=2) as exc:
        for part in exc.map(one, records, chunksize=4):
            rows.extend(part)
    (HERE / "data/features.json").write_text(json.dumps(rows))
    print(f"{len(rows)} candidate rows over {len(records)} queries")
    print(f"label rate {sum(r['label'] for r in rows) / len(rows):.4f}")
    print(f"in_pool rate {sum(r['in_pool'] for r in rows) / len(rows):.4f}")


if __name__ == "__main__":
    main()
