import sys
from pathlib import Path

REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO / "bench" / "institutional"))
sys.path.insert(0, str(REPO / "scratch" / "candidate-proto"))

from know_your_context.contracts import QueryRequest
from know_your_context.projection import GraphProjector
from know_your_context.service import KnowledgeService
from know_your_context.store import EventStore

PRODUCT = KnowledgeService._ordered_candidates
import probe  # noqa: E402
import swebench  # noqa: E402

qid = sys.argv[1] if len(sys.argv) > 1 else "psf__requests-2674"
row = probe.segment_row(qid)
work = probe.WORKROOT / qid
store = EventStore(work / "kyc.sqlite3")
svc = KnowledgeService(store, GraphProjector(store, output_root=work / "projection"))
snap = svc._snapshot(store.knowledge_high_watermark())
docs, _ = swebench.tree_docs(Path(row["repo_path"]))
file_map = {d.doc_id: d.doc_id for d in docs}
mapper = probe.Mapper(work / "kyc.sqlite3", file_map)
probe.STATE["mapper"] = mapper
probe.STATE["gold"] = row["gold_files"][0]
req = QueryRequest(purpose=row["query"][:512], token_budget=8192, max_nodes=128)
out = snap.router.route(domain=None, purpose=req.purpose, context_tags=req.context_tags)
root = out.root_node_id
assert root is not None
rep = snap.traversal.traverse(
    root,
    depth=req.depth,
    mode=req.mode.value,
    relation_allowlist=None,
    max_nodes=req.max_nodes,
    max_edges=req.max_edges,
)
cons = {n for n in rep.nodes if n in snap.nodes}
probe.variant(gate=True, seed_cap=True, file_dedupe=False, file_agg=True)
proto = list(probe._ordered_candidates_patched(snap, root, set(cons), req))
probe.variant(gate=True, seed_cap=True, file_dedupe=False, file_agg=True)
prod = PRODUCT(snap, root, set(cons), req)


def group(nid: str) -> str | None:
    p, _ = KnowledgeService._code_location(snap.nodes.get(nid, {}))
    return p if p in file_map else None


def collapse(ids, keyfn):
    seen, out_ = set(), []
    for n in ids:
        g = keyfn(n)
        if g is None or g in seen:
            continue
        seen.add(g)
        out_.append(g)
    return out_


pf = collapse(proto, lambda n: mapper.path(n, snap.nodes.get(n, {}).get("label")))
qf = collapse(prod, group)
print("qid", qid, "consulted", len(cons))
print("proto files", len(pf), "product files", len(qf))
print("file order equal:", pf == qf)
print("one node per product file:", len({group(n) for n in prod if group(n)}) == len([g for g in (group(n) for n in prod) if g]))
gold = row["gold_files"][0]
print("gold proto", pf.index(gold) + 1 if gold in pf else None, "gold prod", qf.index(gold) + 1 if gold in qf else None)
for i, (a, b) in enumerate(zip(pf, qf)):
    if a != b:
        print("first divergence at", i, a, b)
        break
print("proto head", pf[:8])
print("prod  head", qf[:8])
# product emit-nodes per file
seen = set()
dupes = []
for n in prod:
    g = group(n)
    if g is None:
        continue
    if g in seen:
        dupes.append((n, g))
    seen.add(g)
print("duplicate files in product emission:", dupes)