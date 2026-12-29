"""Cycle-2 candidate-generation funnel + variant prototype, in-process.

Read-only on src. The service is instantiated from the store/projection the
institutional adapter built, and ``KnowledgeService._ordered_candidates`` is
replaced at runtime by an *instrumented copy* of the shipped function, so the
ranking code under test is the shipped code plus counters.

Node→file is resolved exactly like ``runner.KycAdapter.query``: the store's
``nodes ⋈ symbols ⋈ paths`` join, then a basename fallback from the node label
for file-branch nodes that carry no symbol row. Variant A must reproduce run
1's recorded ranked list; ``check_fidelity.py`` asserts that.

Variant flags (each isolates one shipped constraint):
  gate      : the `primary_root_of(node_id) != root_node_id` admission skip
  seed_cap  : `seeded >= request.max_nodes` break in the lexical seed loop
  max_nodes : the window handed to `traversal.traverse`
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO / "bench" / "institutional"))

from know_your_context import service as service_mod  # noqa: E402
from know_your_context.contracts import QueryRequest  # noqa: E402
from know_your_context.projection import GraphProjector  # noqa: E402
from know_your_context.service import KnowledgeService  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

SEGMENT = REPO / ".cache" / "institutional" / "swebench-localization" / "segment.jsonl"
WORKROOT = REPO / "scratch" / "candidate-proto" / "work"
OUT = REPO / "scratch" / "candidate-proto" / "results"
INGEST_LOG = REPO / "scratch" / "candidate-proto" / "ingest-log.jsonl"
QUERY_PREFIX_CHARS = 512
TOKEN_BUDGET = 8192  # adapter: "8192 is the service's configured maximum"
K = 10

STATE: dict[str, Any] = {"variant": {}, "rec": {}}


def variant(**kw: Any) -> None:
    base = {"gate": True, "seed_cap": True, "seed_all": False}
    base.update(kw)
    STATE["variant"] = base
    STATE["rec"] = {}


def _ordered_candidates_patched(snapshot, root_node_id, candidate_ids, request):
    """The shipped function, instrumented, with three independent flags."""
    flags = STATE["variant"]
    rec: dict[str, Any] = STATE["rec"]
    mapper = STATE["mapper"]

    candidate_ids = set(candidate_ids)
    window_paths = {p for p in (mapper.path(n, snapshot.nodes.get(n, {}).get("label")) for n in candidate_ids) if p}
    rec["window_nodes"] = len(candidate_ids)
    rec["window_files"] = len(window_paths)
    rec["window_paths"] = window_paths

    terms = service_mod.query_terms(request.purpose)
    for tag in request.context_tags:
        terms.extend(service_mod.query_terms(tag))
    hit_list = snapshot.index.rank(terms)
    rank_order = {hit.node_id: position for position, hit in enumerate(hit_list)}
    hits_by_id = {hit.node_id: float(hit.score) for hit in hit_list}
    rec["lexical_hits"] = len(rank_order)
    gold = STATE["gold"]
    gold_ranks = [
        pos for nid, pos in rank_order.items() if mapper.path(nid, snapshot.nodes.get(nid, {}).get("label")) == gold
    ]
    rec["gold_lex_rank"] = (min(gold_ranks) + 1) if gold_ranks else None
    rec["gold_hit_nodes"] = len(gold_ranks)
    rec["hits_in_window"] = sum(1 for nid in rank_order if nid in candidate_ids)
    rec["hit_files_total"] = len(
        {p for p in (mapper.path(n, snapshot.nodes.get(n, {}).get("label")) for n in rank_order) if p}
    )

    gate_pass = gate_block = seeded = 0
    seeded_paths: set[str] = set()
    file_cap = int(flags.get("file_cap", 0))
    for node_id in rank_order:
        if flags["seed_cap"] and seeded >= request.max_nodes:
            break
        if node_id in candidate_ids or node_id not in snapshot.nodes:
            continue
        if flags["gate"] and snapshot.router.primary_root_of(node_id) != root_node_id:
            gate_block += 1
            continue
        p = mapper.path(node_id, snapshot.nodes.get(node_id, {}).get("label"))
        if flags.get("file_dedupe"):
            # one node per file: the file's best-ranked node is the only one the
            # file-level collapse can ever use, so seeding more of them buys
            # nothing and costs response metadata (node_versions is O(candidates)).
            if p is not None and p in seeded_paths:
                continue
            if file_cap and len(seeded_paths) >= file_cap:
                break
        gate_pass += 1
        candidate_ids.add(node_id)
        seeded += 1
        if p:
            seeded_paths.add(p)

    if flags.get("all_files"):
        # Ceiling test: candidate set = every file in the projection (one node per file).
        seen_files = {p for p in (mapper.path(n, snapshot.nodes.get(n, {}).get("label")) for n in candidate_ids) if p}
        for node_id in snapshot.nodes:
            if len(seen_files) >= file_cap:
                break
            if node_id in candidate_ids:
                continue
            fp = mapper.path(node_id, snapshot.nodes.get(node_id, {}).get("label"))
            if fp is None or fp in seen_files:
                continue
            seen_files.add(fp)
            candidate_ids.add(node_id)
        rec["all_files_admitted"] = len(seen_files)

    cand_paths = {p for p in (mapper.path(n, snapshot.nodes.get(n, {}).get("label")) for n in candidate_ids) if p}
    rec.update(
        {
            "gate_pass": gate_pass,
            "gate_block": gate_block,
            "seeded": seeded,
            "seeded_files": len(seeded_paths),
            "cand_nodes": len(candidate_ids),
            "cand_files": len(cand_paths),
            "seeded_paths": seeded_paths,
            "cand_paths": cand_paths,
        }
    )

    names, modules = KnowledgeService._import_evidence(request)
    unranked = [node_id for node_id in candidate_ids if node_id not in rank_order]
    unranked.sort(
        key=lambda node_id: KnowledgeService._candidate_sort_key(snapshot.nodes.get(node_id, {}), names, modules)
    )
    if flags.get("file_agg"):
        # G: order the response by the file's *aggregated* lexical evidence and
        # emit the file's best-scoring node first. One node per file, so the
        # adapter's collapse reproduces exactly this file order.
        scores: dict[str, float] = {}
        best: dict[str, tuple[float, str]] = {}
        for node_id, pos in rank_order.items():
            if node_id not in candidate_ids:
                continue  # only the admitted set — otherwise the cap is not tested
            fp = mapper.path(node_id, snapshot.nodes.get(node_id, {}).get("label"))
            if fp is None:
                continue
            value = float(hits_by_id.get(node_id, 0.0))
            scores[fp] = scores.get(fp, 0.0) + value
            if fp not in best or value > best[fp][0]:
                best[fp] = (value, node_id)
        ordered = sorted(scores, key=lambda fp: (-scores[fp], fp))
        emitted = [best[fp][1] for fp in ordered if fp in best]
        emitted_set = set(emitted)
        rest = [n for n in unranked if n not in emitted_set]
        rec["file_agg_files"] = len(ordered)
        return emitted + rest
    ranked = sorted(
        (node_id for node_id in candidate_ids if node_id in rank_order),
        key=lambda node_id: rank_order[node_id],
    )
    rec["ranked_cand"] = len(ranked)
    return ranked + unranked


service_mod.KnowledgeService._ordered_candidates = staticmethod(_ordered_candidates_patched)


class Mapper:
    """node → tree-relative path, the adapter's own two-step resolution."""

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


def segment_row(qid: str) -> dict:
    for line in SEGMENT.read_text().splitlines():
        row = json.loads(line)
        if row["qid"] == qid:
            return row
    raise SystemExit(f"unknown qid {qid}")


def ingest_meta(qid: str) -> dict:
    if INGEST_LOG.exists():
        for line in INGEST_LOG.read_text().splitlines():
            rec = json.loads(line)
            if rec["qid"] == qid:
                return rec
    return {}


def to_files(file_map: dict[str, str], results: list[dict], mapper: Mapper) -> list[str]:
    ranked: list[str] = []
    seen: set[str] = set()
    for item in results:
        rel = mapper.path(item["node_id"], item.get("summary"))
        doc_id = file_map.get(rel) if rel else None
        if doc_id and doc_id not in seen:
            seen.add(doc_id)
            ranked.append(doc_id)
    return ranked


VARIANTS: dict[str, dict] = {
    "A_baseline": dict(gate=True, seed_cap=True, file_dedupe=False, max_nodes=128),
    "B_window1024": dict(gate=True, seed_cap=True, file_dedupe=False, max_nodes=1024),
    "C_gateoff": dict(gate=False, seed_cap=True, file_dedupe=False, max_nodes=128),
    # D: every lexical hit, gate off, window 1024 — the naive global pass.
    "D_global_nodes": dict(gate=False, seed_cap=False, file_dedupe=False, max_nodes=1024),
    # E: the prototype — global lexical pass, one node per file, window unchanged.
    "E_filepass": dict(gate=False, seed_cap=False, file_dedupe=True, file_cap=1024, max_nodes=128),
    # F: ceiling test — candidate set is *every* file, ordering unchanged.
    "F_allfiles": dict(gate=False, seed_cap=False, file_dedupe=True, file_cap=4096, all_files=True, max_nodes=128),
    # G: the prototype — global lexical pass, one node per file, ordered by the
    # file's aggregated idf score instead of first-occurrence node order.
    "G_filescore": dict(gate=False, seed_cap=False, file_dedupe=True, file_cap=4096, file_agg=True, max_nodes=128),
    # H: aggregation only, shipped 128-node seed budget kept — separates
    # "aggregate the file's evidence" from "widen the candidate set".
    "H_agg_cap128": dict(gate=True, seed_cap=True, file_dedupe=False, file_agg=True, max_nodes=128),
}


def main(qid: str) -> None:
    row = segment_row(qid)
    gold = row["gold_files"][0]
    work = WORKROOT / qid
    store_path = work / "kyc.sqlite3"
    projection = work / "projection"
    meta = ingest_meta(qid)

    import swebench  # noqa: PLC0415

    docs, _ = swebench.tree_docs(Path(row["repo_path"]))
    file_map = {doc.doc_id: doc.doc_id for doc in docs}

    store = EventStore(store_path)
    projector = GraphProjector(store, output_root=projection)
    svc = KnowledgeService(store, projector)
    snapshot = svc._snapshot(store.knowledge_high_watermark())
    mapper = Mapper(store_path, file_map)
    STATE["mapper"] = mapper
    STATE["gold"] = gold

    out: dict[str, Any] = {
        "base": {
            "qid": qid,
            "corpus_id": row["corpus_id"],
            "gold": gold,
            "files_in_pool": len(file_map),
            "nodes_total": len(snapshot.nodes),
            "nodes_with_symbol": len(mapper.sql),
            "files_in_projection": len({p for p in mapper.sql.values() if p}),
            "ingest_s": meta.get("ingest_s"),
            "accepted": meta.get("accepted"),
            "note": meta.get("note"),
        },
        "variants": {},
    }
    per_variant: dict[str, Any] = {}
    for name, flags in VARIANTS.items():
        flags = dict(flags)
        max_nodes = int(flags.pop("max_nodes"))
        request = QueryRequest(
            purpose=row["query"][:QUERY_PREFIX_CHARS],
            token_budget=TOKEN_BUDGET,
            max_nodes=max_nodes,
        )
        variant(**flags)
        try:
            svc.query(request)  # warm-up: snapshot + projection read
            variant(**flags)
            started = time.monotonic()
            resp = svc.query(request)
            elapsed_ms = (time.monotonic() - started) * 1000.0
        except Exception as error:  # noqa: BLE001
            per_variant[name] = {"error": f"{type(error).__name__}: {error}"}
            print(json.dumps({"qid": qid, "variant": name, "error": str(error)[:200]}), flush=True)
            continue
        rec = dict(STATE["rec"])
        results = [r.model_dump() for r in resp.results]
        collapsed = to_files(file_map, results, mapper)
        position = collapsed.index(gold) + 1 if gold in collapsed else None
        in_top = gold in collapsed[:K]
        rec.update(
            {
                "max_nodes": max_nodes,
                "gate": flags["gate"],
                "seed_cap": flags["seed_cap"],
                "file_dedupe": bool(flags.get("file_dedupe")),
                "gold_lex_rank": rec.pop("gold_lex_rank", None),
                "gold_hit_nodes": rec.pop("gold_hit_nodes", 0),
                "all_files_admitted": rec.pop("all_files_admitted", None),
                "gold_in_window": gold in rec.pop("window_paths", set()),
                "gold_in_seeded": gold in rec.pop("seeded_paths", set()),
                "gold_in_candidates": gold in rec.pop("cand_paths", set()),
                "results_nodes": len(results),
                "files_collapsed": len(collapsed),
                "truncated": resp.truncated,
                "estimated_tokens": resp.estimated_tokens,
                "gold_position": position,
                "rank": position if in_top else None,
                "recall10": 1.0 if in_top else 0.0,
                "rr": round(1.0 / position, 4) if in_top else 0.0,
                "latency_ms": round(elapsed_ms, 1),
                "ranked_files": collapsed,
            }
        )
        per_variant[name] = rec
        print(
            json.dumps({"qid": qid, "variant": name, **{k: v for k, v in rec.items() if k != "ranked_files"}}),
            flush=True,
        )
    out["variants"] = per_variant
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{qid}.json").write_text(json.dumps(out, indent=2, default=str))
    store.close()


if __name__ == "__main__":
    main(sys.argv[1])