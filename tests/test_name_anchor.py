"""Tests for the name anchor (lever H) — docs/institutional/lever-h-results.md."""

from __future__ import annotations

import pytest

from know_your_context import name_anchor


def _node(node_id: str, label: str, path: str) -> dict[str, str]:
    return {"id": node_id, "label": label, "source_file": path}


def test_query_identifiers_keeps_exact_case_and_min_length() -> None:
    text = "DurationField fails on 14:00 with a bad value; see django.db"
    found = name_anchor.query_identifiers(text)
    assert "DurationField" in found
    assert "value" in found
    # case is preserved, so a lowercased form must not be produced
    assert "durationfield" not in found
    # 3-character words are not identifiers
    assert "see" not in found


def test_is_specific_requires_camel_case_or_underscore() -> None:
    assert name_anchor.is_specific("DurationField")
    assert name_anchor.is_specific("_plot")
    assert name_anchor.is_specific("from_file")
    assert not name_anchor.is_specific("duration")
    assert not name_anchor.is_specific("Base")


def test_is_test_path_covers_root_and_nested_forms() -> None:
    for path in ("tests/a.py", "testing/b.py", "pkg/tests/c.py", "test_x.py", "conftest.py"):
        assert name_anchor.is_test_path(path), path
    for path in ("seaborn/_core/plot.py", "django/db/models/fields/__init__.py", "pkg/testing.py"):
        assert not name_anchor.is_test_path(path), path


def test_label_is_eligible_only_when_it_identifies_one_file() -> None:
    nodes = [
        _node("a", "_plot", "seaborn/_marks/area.py"),
        _node("b", "_plot", "seaborn/_core/plot.py"),
        _node("c", "DurationField", "django/db/models/fields/__init__.py"),
    ]
    eligible = name_anchor.eligible_labels("_plot and DurationField", nodes)
    # _plot matches two files so it cannot name one; DurationField names exactly one
    assert eligible == {"DurationField"}


def test_label_common_in_english_is_not_eligible() -> None:
    nodes = [_node("a", "duration", "django/utils/duration.py")]
    # "duration" is not specific (no CamelCase, no underscore)
    assert name_anchor.eligible_labels("duration error", nodes) == set()


def test_promote_moves_at_most_one_node_and_keeps_the_rest_in_order() -> None:
    nodes = {
        "a": _node("a", "other", "x/one.py"),
        "b": _node("b", "DurationField", "django/db/models/fields/__init__.py"),
        "c": _node("c", "other", "x/two.py"),
    }
    order = ["a", "b", "c"]
    assert name_anchor.promote(order, nodes, {"DurationField"}) == ["b", "a", "c"]


def test_promote_never_uses_a_test_file() -> None:
    nodes = {
        "a": _node("a", "other", "x/one.py"),
        "b": _node("b", "DurationField", "tests/test_duration.py"),
    }
    assert name_anchor.promote(["a", "b"], nodes, {"DurationField"}) == ["a", "b"]


def test_promote_with_no_eligible_label_returns_the_same_order() -> None:
    nodes = {"a": _node("a", "other", "x/one.py")}
    assert name_anchor.promote(["a"], nodes, set()) == ["a"]


def test_candidate_set_is_untouched_by_promotion() -> None:
    nodes = {
        "a": _node("a", "one", "x/one.py"),
        "b": _node("b", "DurationField", "django/db/models/fields/__init__.py"),
    }
    order = ["a", "b"]
    out = name_anchor.promote(order, nodes, {"DurationField"})
    assert sorted(out) == sorted(order)
    assert len(out) == len(order)


@pytest.mark.parametrize("text", ["", "   ", "a b c"])
def test_query_identifiers_on_trivial_input(text: str) -> None:
    assert name_anchor.query_identifiers(text) == set()
