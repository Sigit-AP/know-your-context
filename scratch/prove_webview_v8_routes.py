"""Prove the four v8 routes return real rows over loopback HTTP (not empty 200s)."""

from __future__ import annotations

import http.client
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/root/know-your-context/tests")
sys.path.insert(0, "/root/know-your-context/src")

import test_webview_api_v3 as harness  # noqa: E402

from know_your_context.serve.webview import WebviewServer  # noqa: E402
from know_your_context.store import EventStore  # noqa: E402

tmp = Path(tempfile.mkdtemp()) / "proof.sqlite3"
store = EventStore(tmp)
harness._seed(store)
store.close()

server = WebviewServer(tmp, port=0, token=harness.TOKEN)
server.start()
try:
    for path in (
        "/api/symbols",
        "/api/graph/edges",
        "/api/search/symbols?q=alpha",
        "/api/refs",
        "/api/refs/pending",
    ):
        query = f"token={harness.TOKEN}"
        full = f"{path}{'&' if '?' in path else '?'}{query}"
        conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
        conn.request("GET", full)
        resp = conn.getresponse()
        body = json.loads(resp.read())
        conn.close()
        key = "symbols" if "symbols" in body else ("edges" if "edges" in body else ("results" if "results" in body else ("refs" if "refs" in body else "counts")))
        payload = body.get(key)
        print(f"{path:38s} status={resp.status} total={body.get('total')} count={body.get('count')} rows={len(payload) if isinstance(payload, list) else '-'}")
        if isinstance(payload, list) and payload:
            print("    first:", json.dumps(payload[0], sort_keys=True))
        elif key == "counts":
            print("    stats:", {k: body[k] for k in ("pending", "resolved", "failed", "total")})
finally:
    server.shutdown()