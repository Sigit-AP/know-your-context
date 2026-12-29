"""The refs budget must scale with the input it guards, and stay fail-closed.

The historical cap was the constant 65,536 — exactly the value of
``max_files``, i.e. one unresolved ref per walked file.  A 1,000-file corpus of
ordinary code parks ~47,000-66,000 refs, so the constant refused the contract's
own L2 corpus while a pathological input was still allowed 65,536 refs no
matter how small the walk was.  These tests pin the replacement contract:

* the allowance derives from the bytes actually walked,
* it never drops below the historical 65,536 (no regression for small inputs),
* it never exceeds a hard ceiling (a pathological input still fails closed),
* an explicit ``max_refs`` is honored exactly, and the failure stays typed.
"""

from __future__ import annotations

import pytest

from _ingest_fakes import ToyExtractor, ToyResolver, write_fixture
from know_your_context.ingest.pipeline import (
    DEFAULT_MAX_REFS,
    MAX_REFS_CEILING,
    IngestionBudget,
    IngestionBudgetError,
    IngestionPipeline,
    refs_budget_for,
)
from know_your_context.store import EventStore


def make_pipeline(store, *, extractor=None, budget=None):
    return IngestionPipeline(
        store,
        extractor=extractor if extractor is not None else ToyExtractor(),
        resolver=ToyResolver(),
        budget=budget if budget is not None else IngestionBudget(),
    )


class TestRefsBudgetDerivation:
    def test_small_walks_keep_the_historical_floor(self):
        # 1 KiB cannot buy fewer refs than the pre-existing constant.
        assert refs_budget_for(1024) == DEFAULT_MAX_REFS
        assert DEFAULT_MAX_REFS == 65536

    def test_allowance_scales_with_walked_bytes(self):
        # 10 MiB of input (the fair-share L2 corpus) must clear its ~47k refs.
        assert refs_budget_for(10 * 1024 * 1024) > 100_000
        assert refs_budget_for(10 * 1024 * 1024) > refs_budget_for(1024)

    def test_allowance_is_capped_not_unbounded(self):
        # A 4 GiB walk does not get a 64 Mi-ref allowance.
        assert refs_budget_for(4 * 1024 * 1024 * 1024) == MAX_REFS_CEILING
        assert MAX_REFS_CEILING == 2_097_152

    def test_default_budget_asks_for_derivation(self):
        # 0 = "derive from the walk"; every other cap stays explicit.
        assert IngestionBudget().max_refs == 0
        assert IngestionBudget(max_files=1024).max_refs == 0

    def test_explicit_cap_is_preserved(self):
        assert IngestionBudget(max_refs=7).max_refs == 7
        with pytest.raises(ValueError):
            IngestionBudget(max_refs=-1)


class TestFailClosed:
    def test_pathological_ref_density_still_fails_closed(self, tmp_path):
        """One small file, far more refs than the derived allowance."""
        write_fixture(tmp_path, {"a.py": "".join("-> x.y\n" for _ in range(70_000))})
        with EventStore() as store:
            with pytest.raises(IngestionBudgetError) as excinfo:
                make_pipeline(store, budget=IngestionBudget()).ingest_path(tmp_path)
        assert excinfo.value.code == "INGESTION_BUDGET_EXCEEDED"
        assert "refs" in str(excinfo.value)

    def test_ordinary_density_is_admitted(self, tmp_path):
        write_fixture(tmp_path, {"a.py": "".join("-> x.y\n" for _ in range(200))})
        with EventStore() as store:
            report = make_pipeline(store, budget=IngestionBudget()).ingest_path(tmp_path)
        assert report.status == "proposal"
        assert report.totals["refs_parked"] == 200

    def test_explicit_tight_cap_still_refuses(self, tmp_path):
        write_fixture(tmp_path, {"a.py": "".join("-> x.y\n" for _ in range(200))})
        with EventStore() as store:
            with pytest.raises(IngestionBudgetError):
                make_pipeline(store, budget=IngestionBudget(max_refs=1)).ingest_path(tmp_path)
