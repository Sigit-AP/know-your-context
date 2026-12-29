"""W-A-fix: ingest_wall_s regression tests (RED before the fix, GREEN after).

Run4 root cause (``scratch/w-a-fix/phase_timings.json``): schema v7 dropped
``idx_unresolved_failed_tail``, and ``IngestionPipeline._retry_failed_refs``
issues one ``failed_unresolved_refs(name_tail=...)`` query per introduced
symbol name — 2,434 full scans of the 1,121-row ``unresolved_refs`` table on
the L1 corpus, 0.46–0.59 s of the +0.76 s ingest_wall_s regression. The edge
``WHERE NOT EXISTS`` probe costs ~27 ms per 2,750 edges (microbenchmark,
``scratch/w-a-fix/profile_summary.json``) and the v7 open-time validation is
~3 ms — neither explains the regression.

Fix: one ``failed_unresolved_refs()`` scan grouped by ``name_tail`` in Python
— identical retry set and identical retry order (tails sorted, ``ref_id``
order within a tail), O(1) store queries instead of O(introduced names).

These tests pin:
1. the query-count shape (deterministic, not wall-clock-flaky): the retry
   sweep must issue a bounded number of ``failed_unresolved_refs`` calls
   regardless of how many symbol names the ingest introduced;
2. retry correctness: the exact set and order of retried ref_ids is
   unchanged vs the per-tail probe semantics;
3. the L1 ingest wall gate (skipped when the benchmark corpus is absent):
   median ingest wall <= 3.29 s and artifact bytes <= 1,941,504 B (the v7
   dieted size — the index diet must not be regressed).
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from know_your_context.ingest.pipeline import IngestionPipeline
from know_your_context.store import EventStore

REPO = Path(__file__).resolve().parents[1]
L1_INPUT = REPO / ".cache/competitive-acquisition/benchmarks/L1/run4/stores/kyc/rep1/input"

# The run4 gate thresholds (docs/research/l1-run4-report.md).
INGEST_WALL_GATE_S = 3.29
ARTIFACT_BYTES_GATE = 1_941_504  # 1.852 MB — the v7 dieted artifact


def _write_retry_corpus(root: Path, n_files: int = 12) -> None:
    """Deterministic corpus: many introduced symbol names + refs that fail.

    Each module defines unique functions/classes (introduced tails) and
    references names that do not exist (failed refs), so the retry sweep has
    both a large ``introduced_tails`` set and a populated failed-ref table.
    """
    root.mkdir(parents=True, exist_ok=True)
    for i in range(n_files):
        parts = [f'"""Module {i} of the retry-sweep corpus."""\n']
        for k in range(6):
            parts.append(
                f"def fn_{i}_{k}(rows):\n"
                f'    """Handle variant {k}."""\n'
                f"    return missing_helper_{i}_{k}(rows)\n\n"
            )
        parts.append(
            f"class Cls{i}:\n"
            f"    def run(self):\n"
            f"        return absent_dep_{i}()\n"
        )
        (root / f"mod{i}.py").write_text("".join(parts))


def _ingest(store: EventStore, corpus: Path) -> None:
    pipeline = IngestionPipeline(store)
    pipeline.ingest_path(corpus, recursive=True)


@pytest.fixture
def retry_store(tmp_path: Path) -> EventStore:
    store = EventStore(tmp_path / "retry.sqlite3")
    corpus = tmp_path / "corpus"
    _write_retry_corpus(corpus)
    _ingest(store, corpus)
    return store


# ------------------------------------------------------------- query shape


def test_retry_sweep_query_count_is_bounded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The failed-ref retry sweep must not scale with introduced symbol names.

    RED: v7 issues one ``failed_unresolved_refs(name_tail=...)`` per
    introduced symbol name (2,434 calls on L1). GREEN: one batched scan.
    """
    store = EventStore(tmp_path / "qcount.sqlite3")
    try:
        corpus = tmp_path / "corpus"
        _write_retry_corpus(corpus)

        calls: list[str | None] = []
        original = EventStore.failed_unresolved_refs

        def counting(self: EventStore, *, name_tail: str | None = None):
            calls.append(name_tail)
            return original(self, name_tail=name_tail)

        monkeypatch.setattr(EventStore, "failed_unresolved_refs", counting)
        _ingest(store, corpus)

        # The sweep must be O(1) store round-trips, not O(introduced names).
        # (The resolve pass may make its own calls; the bound is generous
        # enough to allow those while failing the per-tail fan-out.)
        assert len(calls) <= 8, (
            f"failed_unresolved_refs was called {len(calls)} times during ingest; "
            "the retry sweep must batch the failed-ref scan, not probe per introduced tail"
        )
    finally:
        store.close()


def test_retry_sweep_retries_exactly_the_matching_refs(tmp_path: Path) -> None:
    """Retry set and order identical to per-tail probe semantics.

    Reference implementation: the pre-fix behaviour — for each introduced
    tail in sorted order, retry failed refs whose ``name_tail`` equals it in
    ``ref_id`` order.
    """
    store = EventStore(tmp_path / "refs.sqlite3")
    try:
        corpus = tmp_path / "corpus"
        corpus.mkdir()
        # First ingest: refs to names that do not exist yet -> they fail.
        (corpus / "a_first.py").write_text(
            '"""First pass: references land as failed refs."""\n'
            "def user_alpha():\n"
            "    return alpha_target(1)\n\n"
            "def user_beta():\n"
            "    return beta_target(2)\n"
        )
        pipeline = IngestionPipeline(store)
        pipeline.ingest_path(corpus, recursive=True)
        failed_before = store.failed_unresolved_refs()
        assert failed_before, "first ingest must park failed refs for the sweep to retry"

        # Second ingest: introduce symbols whose names match the failed
        # tails, plus fresh failing refs that must NOT be retried (they were
        # not failed at sweep time... they are parked this run, so they are
        # 'pending', not 'failed' — the sweep only touches 'failed' rows).
        (corpus / "b_second.py").write_text(
            '"""Second pass: defines the names the first pass missed."""\n'
            "def alpha_target(x):\n"
            "    return x\n\n"
            "def beta_target(x):\n"
            "    return x\n"
        )

        # Expected order, from the pre-fix semantics: for each introduced
        # tail in sorted order, the failed refs with that tail in ref_id
        # order.
        failed = store.failed_unresolved_refs()  # ORDER BY name_tail, ref_id
        by_tail: dict[str, list[int]] = {}
        for ref in failed:
            by_tail.setdefault(ref.name_tail, []).append(ref.ref_id)
        introduced = {"alpha_target", "beta_target"}  # names defined by b_second.py
        expected: list[int] = []
        for tail in sorted(introduced):
            expected.extend(by_tail.get(tail, []))
        assert expected, "the second ingest must retry at least one failed ref"

        retried: list[int] = []
        original_retry = store.retry_failed_ref

        def recording_retry(ref_id: int):
            retried.append(int(ref_id))
            return original_retry(ref_id)

        store.retry_failed_ref = recording_retry  # type: ignore[assignment]
        try:
            pipeline.ingest_path(corpus, recursive=True)
        finally:
            store.retry_failed_ref = original_retry  # type: ignore[assignment]

        assert retried == expected
    finally:
        store.close()


# --------------------------------------------------------------- L1 gates


@pytest.mark.skipif(not L1_INPUT.is_dir(), reason="L1 benchmark corpus not materialized on this host")
def test_l1_ingest_wall_and_artifact_gates(tmp_path: Path) -> None:
    """The run4 P5 gate: median ingest wall <= 3.29 s, artifact <= 1.852 MB.

    Runs the same ingest the harness runs (``ingest-directory`` over the
    frozen L1 input) three times and takes the median, matching the harness
    convention.
    """
    from know_your_context.audit import AuditLog
    from know_your_context.http_api import run_ingest_verb

    walls: list[float] = []
    sizes: list[int] = []
    for rep in range(3):
        store_path = tmp_path / f"l1_{rep}.sqlite3"
        store = EventStore(str(store_path))
        t0 = time.perf_counter()
        run_ingest_verb(
            store,
            AuditLog(store),
            "ingest_directory",
            {"path": "input", "recursive": True, "max_files": 1024},
            actor="gate",
            ingestion_root=str(L1_INPUT.parent),
        )
        walls.append(time.perf_counter() - t0)
        store.close()
        sizes.append(store_path.stat().st_size)
    median_wall = sorted(walls)[1]
    assert median_wall <= INGEST_WALL_GATE_S, f"ingest wall median {median_wall:.3f}s > {INGEST_WALL_GATE_S}s gate"
    assert max(sizes) <= ARTIFACT_BYTES_GATE, f"artifact {max(sizes)} B > {ARTIFACT_BYTES_GATE} B (v7 diet regressed)"
