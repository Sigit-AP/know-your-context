
import json
from pathlib import Path
from know_your_context.contracts import QueryRequest
from know_your_context.projection import GraphProjector
from know_your_context.service import KnowledgeService
from know_your_context.store import EventStore
REPO = Path("/root/know-your-context")
SEGMENT = REPO / ".cache" / "institutional" / "swebench-localization" / "segment.jsonl"
row = next(json.loads(l) for l in SEGMENT.read_text().splitlines() if json.loads(l)["qid"] == "pallets__flask-5063")
work = REPO / "scratch" / "candidate-proto" / "work" / "pallets__flask-5063"
store = EventStore(work / "kyc.sqlite3")
svc = KnowledgeService(store, GraphProjector(store, output_root=work / "projection"))
req = QueryRequest(purpose=row["query"][:512], token_budget=8192, max_nodes=128)
a = svc.query(req).canonical_payload(); b = svc.query(req).canonical_payload()
for k in a:
    if a[k] != b[k]:
        print("DIFF", k, str(a[k])[:200], "||", str(b[k])[:200])
print("keys", sorted(a))
