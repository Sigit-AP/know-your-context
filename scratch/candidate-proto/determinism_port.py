"""Two identical runs must produce byte-identical canonical payloads."""
import hashlib, json
from pathlib import Path
from know_your_context.contracts import QueryRequest
from know_your_context.projection import GraphProjector
from know_your_context.service import KnowledgeService
from know_your_context.store import EventStore

REPO = Path("/root/know-your-context")
SEGMENT = REPO / ".cache" / "institutional" / "swebench-localization" / "segment.jsonl"
WORKROOT = REPO / "scratch" / "candidate-proto" / "work"

def segment_row(qid):
    for line in SEGMENT.read_text().splitlines():
        row = json.loads(line)
        if row["qid"] == qid:
            return row
    raise SystemExit(qid)

def digest(svc, request):
    """Mask only invocation-time fields (repo precedent: test_l1_latency._mask)."""
    resp = svc.query(request)
    payload = resp.canonical_payload()
    payload.pop("audit_event_id", None)
    for key in ("best_actions", "recommendations", "unnecessary_actions"):
        for item in (payload.get("recommendations") or {}).get(key) or []:
            if isinstance(item, dict):
                item.pop("expiry", None)
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(), len(resp.results), resp.estimated_tokens

for qid in ["pallets__flask-5063", "psf__requests-2674", "pydata__xarray-4248", "sphinx-doc__sphinx-8273", "mwaskom__seaborn-2848"]:
    row = segment_row(qid)
    work = WORKROOT / qid
    if not (work / "kyc.sqlite3").exists():
        print(qid, "no store"); continue
    store = EventStore(work / "kyc.sqlite3")
    svc = KnowledgeService(store, GraphProjector(store, output_root=work / "projection"))
    req = QueryRequest(purpose=row["query"][:512], token_budget=8192, max_nodes=128)
    a = digest(svc, req); b = digest(svc, req)
    print(json.dumps({"qid": qid, "digest": a[0][:16], "stable": a[0] == b[0], "results": a[1], "tokens": a[2], "trim_builds": svc.trim_builds}))
    store.close()
