"""Name-anchored promotion of one file the query names by its own symbol.

Measured basis (docs/institutional/lever-h-results.md): on SWE-bench-Lite
file-localization, 26 of 30 queries that do **not** name the gold file name a
symbol that lives inside it (django-11049 names ``DurationField``). The lexical
index already finds that node — yet the file falls to rank 12, because
``_aggregate_candidates`` sums node scores per file and a large test file with
many weak hits outranks the one file holding the exactly-named symbol.

The rule, pre-registered in docs/institutional/prereg-lever-h-label-unique.md:

  * the query contains an identifier **verbatim** (exact case);
  * that label is *specific* — CamelCase or snake_case, not a common word;
  * the label exists in **exactly one file** in this snapshot, so it can
    identify a file at all (``_plot`` matches 9 files and must not be used);
  * the node is not in a test path (gold is never a test file: 0/300 instances);
  * at most **one** node is promoted;
  * only ordering changes — the candidate set is untouched, the index is
    untouched, no artifact byte is written.

Measured effect: MRR@10 0.2309 -> 0.3424 on a fresh 24-cell sample with zero
recall loss, and 0.1895 -> 0.3140 on a 91-cell replay, also with zero recall loss.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence

#: Identifier shape in a query: at least 4 characters, starts with a letter or _.
_IDENTIFIER = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z_][A-Za-z0-9_]{3,}(?![A-Za-z0-9_])")

#: Path fragments that mark a test file. The gold file is never one (0/300).
_TEST_FRAGMENTS = ("/tests/", "/testing/")

#: Test file names: ``test_x.py`` and ``conftest.py``.
_TEST_BASENAMES = ("conftest.py",)


def query_identifiers(text: str) -> set[str]:
    """Identifiers written in *text*, exact case, length >= 4."""
    return set(_IDENTIFIER.findall(text))


def is_specific(label: str) -> bool:
    """A label specific enough to name something: CamelCase or snake_case."""
    return any(ch.isupper() for ch in label[1:]) or "_" in label


def is_test_path(path: str) -> bool:
    """True for a test file path (tests/, testing/, test_*.py, conftest.py)."""
    base = path.rsplit("/", 1)[-1]
    if base in _TEST_BASENAMES or base.startswith("test_"):
        return True
    if any(path.startswith(fragment.lstrip("/")) for fragment in _TEST_FRAGMENTS):
        return True
    return any(fragment in path for fragment in _TEST_FRAGMENTS)


def label_file_counts(nodes: Iterable[Mapping[str, object]]) -> dict[str, int]:
    """label -> number of distinct ``source_file`` values that carry it."""
    seen: dict[str, set[str]] = defaultdict(set)
    for node in nodes:
        label = str(node.get("label") or "").strip()
        path = str(node.get("source_file") or "")
        if label and path:
            seen[label].add(path)
    return {label: len(paths) for label, paths in seen.items()}


def eligible_labels(
    query_text: str,
    nodes: Iterable[Mapping[str, object]],
) -> set[str]:
    """Labels the query names verbatim that identify exactly one file.

    Only the candidate labels are counted: a full label -> file census costs
    ~97 ms on a 55,826-node store, while counting just the handful the query
    names costs ~31 ms (measured on django-11049).
    """
    named = query_identifiers(query_text)
    candidates = {label for label in named if is_specific(label)}
    if not candidates:
        return set()
    files: dict[str, set[str]] = {label: set() for label in candidates}
    for node in nodes:
        label = node.get("label")
        if isinstance(label, str) and label in files:
            path = node.get("source_file")
            if isinstance(path, str) and path:
                files[label].add(path)
    return {label for label, paths in files.items() if len(paths) == 1}


def promote(
    order: Sequence[str],
    nodes: Mapping[str, Mapping[str, object]],
    eligible: set[str],
) -> list[str]:
    """Move at most one node whose label is in *eligible* to the front.

    Every other node keeps its relative order, so the candidate set is
    unchanged and a file can never drop out by removal.
    """
    if not eligible:
        return list(order)
    promoted: list[str] = []
    rest: list[str] = []
    for node_id in order:
        node = nodes.get(node_id) or {}
        label = str(node.get("label") or "").strip()
        path = str(node.get("source_file") or "")
        if label and label in eligible and not promoted and not is_test_path(path):
            promoted.append(node_id)
        else:
            rest.append(node_id)
    return promoted + rest
