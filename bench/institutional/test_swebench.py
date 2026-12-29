"""Tests for the SWE-bench-Lite localization driver's own machinery.

The product adapters are covered by ``test_runner.py``; this file covers only
what the localization run adds: the stratified draw, the tree→docs mapping, the
MDE translation, and the fail-closed decision rule.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from bench.institutional import swebench, stats


def _rows(n_per_repo: int = 4, repos: int = 3) -> list[dict]:
    out = []
    for r in range(repos):
        for i in range(n_per_repo):
            out.append({"qid": f"repo{r}-{i}", "corpus_id": f"org/repo{r}", "query": "q", "gold_files": ["a.py"]})
    return out


def test_stratified_draw_takes_per_repo_and_is_deterministic():
    rows = _rows()
    first = swebench.stratified_ids(rows, per_repo=2, seed=7)
    second = swebench.stratified_ids(rows, per_repo=2, seed=7)
    assert first == second
    assert len(first) == 6
    for r in range(3):
        assert sum(1 for qid in first if qid.startswith(f"repo{r}-")) == 2


def test_stratified_draw_refuses_a_stratum_it_cannot_fill():
    with pytest.raises(SystemExit):
        swebench.stratified_ids(_rows(n_per_repo=1), per_repo=2, seed=1)


def test_stratified_draw_differs_by_seed():
    rows = _rows(n_per_repo=10)
    assert swebench.stratified_ids(rows, 3, 1) != swebench.stratified_ids(rows, 3, 2)


def test_tree_docs_keeps_py_only_and_respects_paths(tmp_path: Path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "mod.py").write_text("x = 1\n")
    (tmp_path / "pkg" / "notes.txt").write_text("ignore me\n")
    (tmp_path / "top.py").write_text("y = 2\n")
    (tmp_path / "latin1.py").write_bytes(b"# \xff\xfe not utf-8\n")
    docs, skipped = swebench.tree_docs(tmp_path)
    assert [doc.doc_id for doc in docs] == ["pkg/mod.py", "top.py"]
    assert skipped == ["latin1.py"]
    assert docs[0].rel_path == "pkg/mod.py"


def test_tree_digest_changes_with_content_and_is_order_independent(tmp_path: Path):
    (tmp_path / "a.py").write_text("1\n")
    (tmp_path / "b.py").write_text("2\n")
    docs, _ = swebench.tree_docs(tmp_path)
    digest = swebench.tree_digest(docs)
    assert digest == swebench.tree_digest(tuple(reversed(docs)))
    (tmp_path / "a.py").write_text("3\n")
    changed, _ = swebench.tree_docs(tmp_path)
    assert swebench.tree_digest(changed) != digest


def test_mde_translation_matches_the_normal_identity():
    dz, delta = swebench._mde_cliffs(36)
    assert dz == pytest.approx(0.4669, abs=1e-4)
    # delta = 2*Phi(dz/sqrt2) - 1, inverted independently
    from statistics import NormalDist

    assert delta == pytest.approx(2 * NormalDist().cdf(dz / math.sqrt(2)) - 1, abs=1e-9)
    assert 0.25 < delta < 0.27


def test_mde_shrinks_with_n():
    assert swebench._mde_cliffs(144)[1] < swebench._mde_cliffs(36)[1]


def _table(delta: float, p: float, n: int = 36, rejected: bool = True) -> dict:
    return {
        "paired_n": n,
        "products": ["kyc", "opponent"],
        "verdict": {"claims": {"opponent": {"delta": delta, "holm_significant": rejected, "claim": "NO CLAIM"}}},
        "comparisons": [
            {
                "opponent": "opponent",
                "metric": "mrr@10",
                "p_value": p,
                "p_holm_primary": p,
                "rejected_primary": rejected,
                "delta": delta,
            }
        ],
    }


def test_power_verdict_win_needs_size_significance_and_power():
    verdict = swebench.power_verdict(_table(0.62, 0.001), alpha=0.05)
    assert verdict["claims"]["opponent"]["verdict"] == "WIN"
    assert verdict["adequate_power"] is True


def test_power_verdict_below_mde_and_not_significant_is_indeterminate():
    verdict = swebench.power_verdict(_table(0.05, 0.4, rejected=False), alpha=0.05)
    claim = verdict["claims"]["opponent"]
    assert claim["verdict"] == "INDETERMINATE"
    assert claim["verdict"] != "WIN"


def test_power_verdict_significant_but_below_mde_is_not_a_win():
    verdict = swebench.power_verdict(_table(0.16, 0.001), alpha=0.05)
    assert verdict["claims"]["opponent"]["verdict"] == "SIGNIFICANT-BUT-SMALL"


def test_power_verdict_refuses_below_the_significance_floor():
    verdict = swebench.power_verdict(_table(0.9, 0.001, n=4), alpha=0.05)
    assert verdict["power_note"].startswith("REFUSED")
    assert verdict["claims"]["opponent"]["verdict"] == "REFUSED"


def test_declared_no_name_uses_basename_and_path():
    row = {"query": "The bug is in requests/adapters.py when proxying"}
    assert swebench.declared_no_name(row, "requests/adapters.py") is False
    assert swebench.declared_no_name({"query": "it fails on redirect"}, "requests/adapters.py") is True
    assert swebench.declared_no_name({"query": "see ADAPTERS.PY"}, "requests/adapters.py") is False


def test_stats_mde_is_the_declared_one():
    assert stats.min_detectable_effect(36, alpha=0.05, power=0.8) == pytest.approx(0.4669, abs=1e-4)