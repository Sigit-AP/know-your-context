"""W-C: the first ``query`` after ``ingest-directory`` must not pay the rebuild transient.

Measured (docs/research/wc-query-rss-diagnosis.md, run3 ledger): on a freshly
ingested L1 store the FIRST ``query`` subprocess peaked at 51.6 MB while every
later query ran at 39.0 MB — KYC's warm steady state, 8 MB below graphify's
47.0 MB flat. The transient is order-dependent, not content-dependent: whichever
query runs first pays it.

Mechanism: ``ingest-directory`` is proposal-only (contract v3), so the knowledge
projection is unpublished until the first reader's ``repair_if_stale``. The
rebuild itself is already the SUB-215 empty fast path (no graphify import), but
the reader-side snapshot then runs the deep read-model validation, whose pinned
Graphify loader round trip (``graphify.affected.load_graph``) imports networkx
(286 submodules, ~13 MB RSS) — over a generation that is PROVABLY empty
(``node_count == 0``, ``links == []``). Every content-level check the loader
round trip feeds (direction restore, node/edge count agreement) is vacuous over
zero nodes, exactly like the build-side fast path.

Fix: the validator skips the pinned-loader round trip for a generation whose
manifest and graph.json both declare zero nodes and zero links — the canonical
empty generation always round-trips to a directed 0-node/0-edge graph. The
first query after a plain ingest then stays at the warm 39 MB steady state.

These tests pin the reader-side behavior in a fresh subprocess (the harness
shape): the first query after ``ingest`` must not import networkx, and the
answer still comes from the code-index fallback.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from know_your_context.ingest.pipeline import IngestionBudget, IngestionPipeline
from know_your_context.store import EventStore

CORPUS = {
    "alpha.py": (
        "class Widget:\n"
        "    def render(self):\n"
        "        return 'widget'\n"
        "\n"
        "def build_widget(rows):\n"
        "    return [Widget() for _ in rows]\n"
    ),
    "beta.py": "from alpha import Widget\n\ndef summarise(items):\n    return [Widget().render() for item in items]\n",
    "gamma.py": "def helper():\n    return 42\n",
}


def _write_corpus(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for name, source in CORPUS.items():
        (root / name).write_text(source, encoding="utf-8")
    return root


def _ingest(tmp_path: Path, corpus: Path) -> Path:
    store_path = tmp_path / "store.sqlite3"
    store = EventStore(store_path)
    pipeline = IngestionPipeline(
        store,
        budget=IngestionBudget(max_files=65536, max_nodes=100_000, max_edges=100_000, max_refs=100_000),
        actor="test",
    )
    report = pipeline.ingest_path(corpus, incremental=True, recursive=True, resolve=True)
    assert report.stats["proposed"] == len(CORPUS)
    store.close()
    return store_path


#: The first-query probe: one ``query`` against the ingested store, reporting
#: whether networkx was imported and which routing lane answered. Runs in a
#: fresh interpreter so the module set is exactly what the query path pulls.
_FIRST_QUERY_PROBE = """
import json, sys
from know_your_context.contracts import QueryRequest
from know_your_context.projection import GraphProjector
from know_your_context.service import KnowledgeService
from know_your_context.store import EventStore

store_path, output_root = sys.argv[1], sys.argv[2]
store = EventStore(store_path)
service = KnowledgeService(store, GraphProjector(store, output_root=output_root))
response = service.query(QueryRequest(purpose="Widget", token_budget=1024))
print(json.dumps({
    "networkx_loaded": any(m == "networkx" or m.startswith("networkx.") for m in sys.modules),
    "routing": response.routing,
    "results": len(response.results),
    "stale": response.stale,
}))
store.close()
"""


def test_first_query_after_ingest_imports_no_networkx(tmp_path: Path) -> None:
    """RED: the first query on a freshly ingested store loads networkx (~13 MB).

    The harness runs every query as a fresh subprocess, so the probe runs in a
    fresh interpreter: the module set after one query is exactly what the read
    path paid for. Post-fix the empty-generation validation must skip the
    pinned Graphify loader round trip, so networkx never loads and the first
    query runs at the warm steady state.
    """
    corpus = _write_corpus(tmp_path / "corpus")
    store_path = _ingest(tmp_path, corpus)
    output_root = tmp_path / "out"

    result = subprocess.run(
        [sys.executable, "-c", _FIRST_QUERY_PROBE, str(store_path), str(output_root)],
        capture_output=True,
        text=True,
        check=True,
    )
    probe = json.loads(result.stdout.strip().splitlines()[-1])
    assert probe["routing"] == "code_index_fallback", f"the code index must answer pre-apply: {probe}"
    assert probe["results"] > 0, "the ingested corpus must be visible to the first query"
    assert probe["stale"] is False
    assert probe["networkx_loaded"] is False, (
        "the first query after a plain ingest paid the projection-validation transient "
        "(networkx import, ~13 MB RSS) over a provably empty generation"
    )


def test_first_query_after_ingest_publishes_a_current_projection(tmp_path: Path) -> None:
    """The first query leaves a published, validated generation behind.

    The repair path must still publish (the empty fast path) and the persisted
    verdict must let the SECOND query skip the deep validation too — the
    steady-state behavior the warm 39 MB number is measured on.
    """
    corpus = _write_corpus(tmp_path / "corpus")
    store_path = _ingest(tmp_path, corpus)
    output_root = tmp_path / "out"

    for _ in range(2):
        result = subprocess.run(
            [sys.executable, "-c", _FIRST_QUERY_PROBE, str(store_path), str(output_root)],
            capture_output=True,
            text=True,
            check=True,
        )
        probe = json.loads(result.stdout.strip().splitlines()[-1])
        assert probe["networkx_loaded"] is False, f"query run paid the networkx transient: {probe}"
        assert probe["results"] > 0
