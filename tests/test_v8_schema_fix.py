"""RED tests for v8 schema compatibility in retrieval_v2 FTS + webview.

These tests reproduce the exact failures from Run8:
- FTS5 external-content index over symbols(name,kind,path) fails with
  "no such column: T.kind" because v8 interned kind→kind_id, path→path_id.
- Webview /api/search and /api/refs return HTTP 500.
"""

from __future__ import annotations

import http.client
import json
import socket
from pathlib import Path
from typing import Any

import pytest

from know_your_context import runtime_guard
from know_your_context.serve.webview import WebviewServer
from know_your_context.store import EventStore


def _suspend_socket_guard() -> dict[str, Any] | None:
    if runtime_guard._SOCKET_GUARD_DEPTH == 0:  # noqa: SLF001
        return None
    state: dict[str, Any] = {
        "depth": runtime_guard._SOCKET_GUARD_DEPTH,  # noqa: SLF001
        "originals": dict(runtime_guard._SOCKET_ORIGINALS),  # noqa: SLF001
        "connect": socket.socket.connect,
        "connect_ex": socket.socket.connect_ex,
        "sendto": socket.socket.sendto,
        "sendmsg": socket.socket.sendmsg,
        "create_connection": socket.create_connection,
    }
    originals = state["originals"]
    if originals:
        socket.socket.connect = originals["connect"]  # type: ignore[method-assign]
        socket.socket.connect_ex = originals["connect_ex"]  # type: ignore[method-assign]
        socket.socket.sendto = originals["sendto"]  # type: ignore[method-assign]
        socket.socket.sendmsg = originals["sendmsg"]  # type: ignore[method-assign]
        socket.create_connection = originals["create_connection"]  # type: ignore[assignment]
    runtime_guard._SOCKET_GUARD_DEPTH = 0  # noqa: SLF001
    runtime_guard._SOCKET_ORIGINALS.clear()  # noqa: SLF001
    return state


def _resume_socket_guard(state: dict[str, Any]) -> None:
    socket.socket.connect = state["connect"]  # type: ignore[method-assign]
    socket.socket.connect_ex = state["connect_ex"]  # type: ignore[method-assign]
    socket.socket.sendto = state["sendto"]  # type: ignore[method-assign]
    socket.socket.sendmsg = state["sendmsg"]  # type: ignore[method-assign]
    socket.create_connection = state["create_connection"]  # type: ignore[assignment]
    runtime_guard._SOCKET_ORIGINALS.update(state["originals"])  # noqa: SLF001
    runtime_guard._SOCKET_GUARD_DEPTH = state["depth"]  # noqa: SLF001


@pytest.fixture(autouse=True)
def _loopback_sockets() -> Any:
    state = _suspend_socket_guard()
    try:
        yield
    finally:
        if state is not None:
            _resume_socket_guard(state)


def _http(
    server: WebviewServer,
    path: str,
    *,
    token: str | None = "test-token-0000000000",
) -> tuple[int, dict[str, str], bytes]:
    query = f"token={token}" if token is not None else None
    full_path = f"{path}{'&' if '?' in path else '?'}{query}" if query else path
    connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    try:
        connection.request("GET", full_path)
        response = connection.getresponse()
        body = response.read()
        return response.status, {key.lower(): value for key, value in response.getheaders()}, body
    finally:
        connection.close()


def _json(body: bytes) -> Any:
    return json.loads(body.decode("utf-8"))


@pytest.fixture
def store(tmp_path: Path) -> Any:
    instance = EventStore(tmp_path / "soul.sqlite3")
    instance.upsert_file(
        path="a.py", sha256="a" * 64, size=10, mtime=1, language="python", generated_hint=False, extraction_version=1
    )
    instance.upsert_symbol(node_id="function:aaa", name="alpha_fn", kind="function", path="a.py", line=1)
    instance.upsert_symbol(node_id="function:bbb", name="beta_fn", kind="function", path="a.py", line=2)
    instance.insert_unresolved_ref(source_node_id="function:aaa", target_name="gamma_fn", kind="calls")
    try:
        yield instance
    finally:
        instance.close()


@pytest.fixture
def server(store: EventStore, tmp_path: Path) -> Any:
    store.close()  # close the direct connection so the server can open it
    instance = WebviewServer(tmp_path / "soul.sqlite3", port=0, token="test-token-0000000000")
    instance.start()
    yield instance
    instance.shutdown()


class TestFtsV8Schema:
    """FTS5 index must build over the v8 interned schema."""

    def test_rebuild_fts_index_succeeds(self, store: EventStore) -> None:
        from know_your_context.retrieval_v2.fts import rebuild_fts_index

        count = rebuild_fts_index(store)
        assert count == 2

    def test_ensure_fts_index_succeeds(self, store: EventStore) -> None:
        from know_your_context.retrieval_v2.fts import ensure_fts_index

        assert ensure_fts_index(store) is True

    def test_fts_match_returns_results(self, store: EventStore) -> None:
        from know_your_context.retrieval_v2.fts import FTS_TABLE, build_fts_query, ensure_fts_index

        ensure_fts_index(store)
        with store.read() as conn:
            rows = conn.execute(
                f"SELECT s.name FROM {FTS_TABLE} CROSS JOIN symbols s ON s.node_pk = {FTS_TABLE}.rowid "
                f"WHERE {FTS_TABLE} MATCH ?",
                (build_fts_query(("alpha",)),),
            ).fetchall()
        assert len(rows) == 1
        assert rows[0][0] == "alpha_fn"

    def test_symbols_watch_counter_moves_on_insert(self, store: EventStore) -> None:
        """v8 must recreate the symbols_watch triggers dropped with the old table."""
        with store.read() as conn:
            before = conn.execute("SELECT seq FROM symbols_watch WHERE id = 1").fetchone()[0]
        store.upsert_symbol(node_id="function:ccc", name="gamma_fn", kind="function", path="a.py", line=3)
        with store.read() as conn:
            after = conn.execute("SELECT seq FROM symbols_watch WHERE id = 1").fetchone()[0]
        assert after > before


class TestWebviewV8Schema:
    """Webview /api/search and /api/refs must return 200 on v8 stores."""

    def test_api_search_returns_200(self, server: WebviewServer) -> None:
        status, _, body = _http(server, "/api/search?q=alpha")
        assert status == 200
        payload = _json(body)
        assert payload["count"] >= 1
        assert any(r["name"] == "alpha_fn" for r in payload["results"])

    def test_api_refs_returns_200(self, server: WebviewServer) -> None:
        status, _, body = _http(server, "/api/refs")
        assert status == 200
        payload = _json(body)
        assert payload["pending"] == 1
        assert payload["total"] == 1
