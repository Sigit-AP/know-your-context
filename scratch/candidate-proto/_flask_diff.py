
import sys
from pathlib import Path
REPO = Path("/root/know-your-context")
sys.path.insert(0, str(REPO / "bench" / "institutional")); sys.path.insert(0, str(REPO / "scratch" / "candidate-proto"))
from know_your_context.contracts import QueryRequest
from know_your_context.projection import GraphProjector
from know_your_context.service import KnowledgeService
from know_your_context.store import EventStore
PRODUCT = KnowledgeService._ordered_candidates
import probe, swebench
qid = "pallets__flask-5063"
row = probe.segment_row(qid); work = probe.WORKROOT / qid
store = EventStore(work / "kyc.sqlite3")
svc = KnowledgeService(store, GraphProjector(store, output_root=work / "projection"))
snap = svc._snapshot(store.knowledge_high_watermark())
docs, _ = swebench.tree_docs(Path(row["repo_path"]))
fm = {d.doc_id: d.doc_id for d in docs}
mapper = probe.Mapper(work / "kyc.sqlite3", fm); probe.STATE["mapper"] = mapper; probe.STATE["gold"] = row["gold_files"][0]
req = QueryRequest(purpose=row["query"][:512], token_budget=8192, max_nodes=128)
out = snap.router.route(domain=None, purpose=req.purpose, context_tags=req.context_tags)
rep = snap.traversal.traverse(out.root_node_id, depth=req.depth, mode=req.mode.value, relation_allowlist=None, max_nodes=req.max_nodes, max_edges=req.max_edges)
cons = {n for n in rep.nodes if n in snap.nodes}
probe.variant(gate=True, seed_cap=True, file_dedupe=False, file_agg=True)
proto = probe._ordered_candidates_patched(snap, out.root_node_id, set(cons), req)
probe.variant(gate=True, seed_cap=True, file_dedupe=False, file_agg=True)
prod = PRODUCT(snap, out.root_node_id, set(cons), req)
def g(n):
    p,_ = KnowledgeService._code_location(snap.nodes.get(n, {}))
    return p if p in fm else None
def coll(ids, f):
    seen=set(); o=[]
    for n in ids:
        k=f(n)
        if k is None or k in seen: continue
        seen.add(k); o.append((k, n))
    return o
pc = coll(proto, lambda n: mapper.path(n, snap.nodes.get(n, {}).get("label")))
qc = coll(prod, g)
print("gold", row["gold_files"][0])
print("proto head", pc[:6])
print("prod  head", qc[:6])
for i,(a,b) in enumerate(zip(pc,qc)):
    if a[0]!=b[0]:
        print("diverge", i, a[0], "->", b[0]); break
print("prod[2] node:", snap.nodes[qc[2][1]].get("kind"), snap.nodes[qc[2][1]].get("label"), snap.nodes[qc[2][1]].get("provenance"))
