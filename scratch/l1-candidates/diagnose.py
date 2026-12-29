"""Classify K-1 misses using only the current store's symbol/path/edge evidence."""

from __future__ import annotations

import json
import sqlite3
import sys
from collections import deque
from pathlib import Path
from typing import Any

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from bench.institutional import swebench  # noqa: E402
from build_stores import QIDS, ROOT, WORK  # noqa: E402

from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.retrieval import normalize_term, query_terms, tokenize  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402


class Mapper:
    """The institutional adapter's symbol-path join plus basename fallback."""

    def __init__(self, store: Path, file_map: dict[str, str]) -> None:
        self.file_map = file_map
        self.by_base: dict[str, str | None] = {}
        for rel in file_map:
            base = Path(rel).name
            self.by_base[base] = rel if base not in self.by_base else None
        with sqlite3.connect(f"file:{store}?mode=ro", uri=True) as conn:
            self.sql: dict[str, str] = dict(
                conn.execute(
                    "SELECT n.node_id, p.path FROM nodes n "
                    "JOIN symbols s ON s.node_pk = n.node_pk "
                    "JOIN paths p ON p.path_id = s.path_id"
                )
            )

    def path(self, node_id: str, label: str | None = None) -> str | None:
        rel = self.sql.get(node_id)
        if rel is None and label:
            rel = self.by_base.get(str(label).strip())
        return rel if rel in self.file_map else None


def physical_bytes(conn: sqlite3.Connection) -> dict[str, int]:
    rows = conn.execute("SELECT name, COALESCE(sum(pgsize), 0) FROM dbstat GROUP BY name").fetchall()
    by_object = {str(name): int(size) for name, size in rows}

    path_indexes = {
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='paths'"
        )
    }
    edge_indexes = {
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='graph_edges'"
        )
    }
    return {
        "paths_table": by_object.get("paths", 0),
        "paths_indexes": sum(by_object.get(name, 0) for name in path_indexes),
        "paths_total": by_object.get("paths", 0)
        + sum(by_object.get(name, 0) for name in path_indexes),
        "graph_edges_table": by_object.get("graph_edges", 0),
        "graph_edges_indexes": sum(by_object.get(name, 0) for name in edge_indexes),
        "graph_edges_total": by_object.get("graph_edges", 0)
        + sum(by_object.get(name, 0) for name in edge_indexes),
        "symbols_table": by_object.get("symbols", 0),
        "store_total": sum(by_object.values()),
    }


def shortest_file_distance(
    adjacency: dict[str, set[str]], sources: set[str], gold: str
) -> tuple[int | None, list[str], list[str]]:
    """Return undirected file distance, direct source neighbours, and one witness path."""
    direct = sorted(
        source for source in sources if gold in adjacency.get(source, set())
    )
    if gold in sources:
        return 0, direct, [gold]
    queue: deque[str] = deque(sorted(sources))
    seen = set(sources)
    parent: dict[str, str] = {}
    while queue:
        current = queue.popleft()
        for neighbour in sorted(adjacency.get(current, set())):
            if neighbour in seen:
                continue
            seen.add(neighbour)
            parent[neighbour] = current
            if neighbour == gold:
                witness = [gold]
                while witness[-1] in parent:
                    witness.append(parent[witness[-1]])
                witness.reverse()
                return len(witness) - 1, direct, witness
            queue.append(neighbour)
    return None, direct, []


def diagnose_one(qid: str) -> dict[str, Any]:
    row = next(row for row in swebench.load_rows() if row["qid"] == qid)
    gold = row["gold_files"][0]
    workdir = WORK / qid
    store_path = workdir / "kyc.sqlite3"
    docs, _ = swebench.tree_docs(Path(row["repo_path"]))
    file_map = {doc.doc_id: doc.doc_id for doc in docs}
    store = EventStore(store_path)
    svc = KnowledgeService(store, GraphProjector(store, output_root=workdir / "projection"))
    snapshot = svc._snapshot(store.knowledge_high_watermark())
    mapper = Mapper(store_path, file_map)

    captured: dict[str, set[str]] = {}
    original = KnowledgeService._ordered_candidates

    def capturing(snapshot_arg, root_node_id, candidate_ids, request):
        ordered = original(snapshot_arg, root_node_id, candidate_ids, request)
        captured["nodes"] = set(candidate_ids)
        captured["ordered"] = ordered
        return ordered

    KnowledgeService._ordered_candidates = staticmethod(capturing)
    try:
        request = QueryRequest(purpose=row["query"][:512], token_budget=8192, max_nodes=128)
        response = svc.query(request)
    finally:
        KnowledgeService._ordered_candidates = staticmethod(original)

    def node_path(node_id: str) -> str | None:
        return mapper.path(node_id, snapshot.nodes.get(node_id, {}).get("label"))

    node_file = {
        node_id: path
        for node_id in snapshot.nodes
        if (path := node_path(node_id)) is not None
    }
    candidate_files = {node_file[nid] for nid in captured["nodes"] if nid in node_file}
    terms = query_terms(request.purpose)
    hits = snapshot.index.rank(terms)
    hit_files = {node_file[hit.node_id] for hit in hits if hit.node_id in node_file}

    with sqlite3.connect(f"file:{store_path}?mode=ro", uri=True) as conn:
        gold_symbol_ids = {
            str(row[0])
            for row in conn.execute(
                "SELECT n.node_id FROM nodes n JOIN symbols s ON s.node_pk=n.node_pk "
                "JOIN paths p ON p.path_id=s.path_id WHERE p.path=?",
                (gold,),
            )
        }
        gold_symbol_hits = [hit for hit in hits if hit.node_id in gold_symbol_ids]
        gold_symbol_hit_ranks = [
            position + 1 for position, hit in enumerate(hits) if hit.node_id in gold_symbol_ids
        ]
        # Recover matched terms from the actual indexed projection fields, not body text.
        gold_symbol_terms = sorted(
            {
                term
                for node_id in gold_symbol_ids
                for field_terms in [
                    set(query_terms(str(snapshot.nodes.get(node_id, {}).get("label") or node_id))),
                    set(query_terms(node_id.replace("_", " "))),
                    set(
                        tag_term
                        for tag in snapshot.nodes.get(node_id, {}).get("context_tags") or ()
                        if isinstance(tag, str)
                        for tag_term in query_terms(tag)
                    ),
                ]
                for term in terms
                if term in field_terms
            }
        )
        all_paths = [str(row[0]) for row in conn.execute("SELECT path FROM paths ORDER BY path")]
        path_terms: dict[str, list[str]] = {}
        for term in terms:
            paths = [
                path
                for path in all_paths
                if term
                in {
                    normalize_term(token)
                    for token in tokenize(path.replace("_", " "))
                }
            ]
            if paths:
                path_terms[term] = paths
        gold_path_terms = sorted(term for term, paths in path_terms.items() if gold in paths)
        path_hit_files = {path for paths in path_terms.values() for path in paths}

        adjacency: dict[str, set[str]] = {}
        edge_kinds: dict[frozenset[str], set[str]] = {}
        edge_rows = conn.execute(
            "SELECT ns.node_id, nt.node_id, k.kind FROM graph_edges e "
            "JOIN nodes ns ON ns.node_pk=e.source_pk JOIN nodes nt ON nt.node_pk=e.target_pk "
            "JOIN kinds k ON k.kind_id=e.kind_id WHERE k.kind IN ('calls','imports')"
        ).fetchall()
        for source_id, target_id, kind in edge_rows:
            source = node_file.get(str(source_id))
            target = node_file.get(str(target_id))
            if source is None or target is None or source == target:
                continue
            adjacency.setdefault(source, set()).add(target)
            adjacency.setdefault(target, set()).add(source)
            edge_kinds.setdefault(frozenset((source, target)), set()).add(str(kind))

        distance, direct_sources, witness = shortest_file_distance(adjacency, hit_files, gold)
        baseline_distance, baseline_direct, baseline_witness = shortest_file_distance(
            adjacency, candidate_files & hit_files, gold
        )
        witness_edges = []
        for source, target in zip(witness, witness[1:], strict=False):
            witness_edges.append(
                {"source": source, "target": target, "kinds": sorted(edge_kinds[frozenset((source, target))])}
            )
        baseline_witness_edges = []
        for source, target in zip(baseline_witness, baseline_witness[1:], strict=False):
            baseline_witness_edges.append(
                {"source": source, "target": target, "kinds": sorted(edge_kinds[frozenset((source, target))])}
            )
        path_payload_bytes = int(
            conn.execute("SELECT COALESCE(sum(length(path)),0) FROM paths").fetchone()[0]
        )
        graph_payload_rows = int(
            conn.execute(
                "SELECT count(*) FROM graph_edges e JOIN kinds k ON k.kind_id=e.kind_id "
                "WHERE k.kind IN ('calls','imports')"
            ).fetchone()[0]
        )
        bytes_report = physical_bytes(conn)

    # The user's predicates overlap: (a) contains (b), and structural (c) can
    # coexist with either. Keep every predicate, then choose the actionable
    # candidate-generation class. A gold already admitted is a ranking miss,
    # not a semantic gap (d).
    predicate_a = not gold_symbol_hits
    predicate_b = predicate_a and bool(gold_path_terms)
    predicate_c = baseline_distance is not None and baseline_distance > 0
    predicate_d = predicate_a and not predicate_b and not predicate_c
    if gold in candidate_files:
        failure_class = "outside-ranking"
    elif predicate_c:
        failure_class = "c"
    elif predicate_b:
        failure_class = "b"
    elif predicate_d:
        failure_class = "d"
    else:
        failure_class = "unclassified"

    result_files: list[str] = []
    for item in response.results:
        path = mapper.path(item.node_id, item.summary)
        if path and path not in result_files:
            result_files.append(path)
    return {
        "qid": qid,
        "gold": gold,
        "query_terms_n": len(terms),
        "query_terms": terms,
        "gold_symbol_nodes": len(gold_symbol_ids),
        "gold_symbol_hit_nodes": len(gold_symbol_hits),
        "gold_symbol_best_node_rank": min(gold_symbol_hit_ranks, default=None),
        "gold_symbol_terms": gold_symbol_terms,
        "gold_path_terms": gold_path_terms,
        "symbol_hit_files": len(hit_files),
        "path_hit_files": len(path_hit_files),
        "candidate_nodes": len(captured["nodes"]),
        "candidate_files": len(candidate_files),
        "gold_in_candidates": gold in candidate_files,
        "gold_in_response": gold in result_files,
        "gold_response_rank": result_files.index(gold) + 1 if gold in result_files else None,
        "response_top10": result_files[:10],
        "response_estimated_tokens": response.estimated_tokens,
        "response_truncated": response.truncated,
        "graph_import_call_rows": graph_payload_rows,
        "graph_distance_from_any_symbol_hit_file": distance,
        "graph_direct_symbol_hit_sources": direct_sources,
        "graph_witness": witness,
        "graph_witness_edges": witness_edges,
        "graph_distance_from_baseline_candidate_hit_file": baseline_distance,
        "graph_direct_baseline_sources": baseline_direct,
        "graph_baseline_witness": baseline_witness,
        "graph_baseline_witness_edges": baseline_witness_edges,
        "failure_class": failure_class,
        "predicates": {"a": predicate_a, "b": predicate_b, "c": predicate_c, "d": predicate_d},
        "path_payload_bytes": path_payload_bytes,
        "physical_bytes": bytes_report,
    }


def main() -> None:
    selected = set(sys.argv[1:] or QIDS)
    if selected - set(QIDS):
        raise SystemExit(f"outside declared subset: {sorted(selected - set(QIDS))}")
    out = ROOT / "results" / "diagnostics.jsonl"
    for qid in QIDS:
        if qid not in selected:
            continue
        record = diagnose_one(qid)
        with out.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
        print(json.dumps(record, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
