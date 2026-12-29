"""Focused behavioral tests for the K-2 throwaway prototype."""

from __future__ import annotations

import textwrap
from pathlib import Path

import evidence
import proto
import pytest


def test_tokens_split_identifiers_and_drop_noise() -> None:
    got = evidence.tokens("Handle NaN in _oldcore.py / MissingData at line 42, self")
    assert {"handle", "nan", "oldcore", "missing", "data"}.issubset(got)
    assert "py" not in got and "42" not in got and "self" not in got


def test_doc1_is_only_first_physical_docstring_line() -> None:
    code = textwrap.dedent(
        '''
        def f():
            """First line explains concat.

            Second paragraph mentions missing variables.
            """
        '''
    )
    view = evidence.file_views(code)
    assert view["doc1"] == "First line explains concat."
    assert "Second paragraph" not in view["doc1"]


def test_signature_without_name_removes_declared_symbol_name() -> None:
    code = textwrap.dedent(
        """
        class MissingDataHandler:
            def concat(self, variables):
                pass
        """
    )
    view = evidence.file_views(code)
    assert "MissingDataHandler" in view["signature"]
    assert "MissingDataHandler" not in view["signature_without_names"]
    assert "variables" in view["signature_without_names"]


def test_rerank_cannot_add_candidates_and_is_deterministic() -> None:
    ranked = ["a.py", "b.py", "c.py"]
    texts = {"a.py": "unrelated", "b.py": "concat missing variables", "c.py": "concat"}
    query = "concat missing variables"
    first = proto.rerank_rrf(ranked, texts, query)
    second = proto.rerank_rrf(ranked, texts, query)
    assert first == second
    assert set(first) == set(ranked)
    assert first[0] == "b.py"


def test_no_evidence_leaves_baseline_order() -> None:
    ranked = ["a.py", "b.py", "c.py"]
    texts = {path: "nothing relevant" for path in ranked}
    assert proto.rerank_rrf(ranked, texts, "concat") == ranked


def test_ranked_list_must_be_top10() -> None:
    with pytest.raises(ValueError):
        proto.rerank_rrf([f"f{i}.py" for i in range(11)], {}, "x")


def test_evidence_record_has_required_classes(tmp_path: Path) -> None:
    tree = tmp_path / "tree"
    tree.mkdir()
    gold = tree / "pkg" / "concat.py"
    gold.parent.mkdir()
    gold.write_text(
        '"""Tools for concatenating datasets."""\n\n'
        "def concat(objects, missing_variables=False):\n"
        '    """Concatenate datasets while ignoring missing variables.\n\n'
        "    More detail here.\n"
        '    """\n'
        "    return objects\n"
    )
    outranker = tree / "tests" / "test_concat.py"
    outranker.parent.mkdir()
    outranker.write_text("def test_concat():\n    pass\n")
    record = evidence.instance_evidence(
        "demo-1",
        "concat missing variables fails",
        "pkg/concat.py",
        tree,
        ["tests/test_concat.py", "pkg/concat.py"],
    )
    assert record["gold_rank"] == 2
    assert record["gold"]["doc1_hits"]
    assert "concat" in record["gold"]["symbol_name_only"] or "concat" in record["gold"]["name_tokens"]
    assert record["outrankers"][0]["path"] == "tests/test_concat.py"
    assert set(record["gold"]) >= {
        "docstring_hits",
        "doc1_hits",
        "signature_hits",
        "signature_without_name_hits",
        "symbol_name_only",
        "name_tokens",
        "path_tokens",
    }
