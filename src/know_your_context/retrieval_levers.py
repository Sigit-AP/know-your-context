"""Narrow, deterministic retrieval levers pre-registered for L1 cycle 4.

Both functions operate on evidence already present in a snapshot.  Neither
writes to a store nor reads source bodies.  They are kept independent so each
can be selected, measured, or rejected without enabling the other.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from know_your_context.retrieval import RankedHit, query_terms


@dataclass(frozen=True)
class NeighbourReplacement:
    """Audit trail for one bounded file-candidate replacement."""

    added_paths: tuple[str, ...]
    removed_paths: tuple[str, ...]


def _code_path(node: Mapping[str, Any]) -> str:
    for item in node.get("provenance") or ():
        if isinstance(item, str) and item.startswith("code://"):
            return item[len("code://") :].partition("#L")[0]
    return ""


def _representative(paths_to_nodes: Mapping[str, list[str]], nodes: Mapping[str, dict[str, Any]], path: str) -> str:
    """Choose one existing non-branch symbol, then earliest line and stable id."""

    def key(node_id: str) -> tuple[int, int, str]:
        node = nodes[node_id]
        line = 0
        for item in node.get("provenance") or ():
            if isinstance(item, str) and "#L" in item:
                suffix = item.rpartition("#L")[2]
                line = int(suffix) if suffix.isdigit() else 0
                break
        return (1 if node.get("kind") == "branch" else 0, line, node_id)

    return min(paths_to_nodes[path], key=key)


def replace_with_direct_neighbours(
    *,
    ranked_hits: Sequence[RankedHit],
    candidate_ids: Set[str],
    nodes: Mapping[str, dict[str, Any]],
    adjacency: Mapping[str, Set[str]],
    baseline_order: Sequence[str],
    limit: int = 8,
) -> tuple[list[RankedHit], set[str], NeighbourReplacement]:
    """Replace low-scoring candidate files with at most ``limit`` neighbours.

    Candidate-file cardinality never grows.  A direct neighbour inherits the
    strongest summed lexical score of an already admitted source file.  Every
    ordering has a path or node-id tie-break, so set iteration cannot leak into
    the response.
    """
    if limit < 0:
        raise ValueError("neighbour limit must be non-negative")
    paths_to_nodes: dict[str, list[str]] = {}
    for node_id, node in nodes.items():
        if path := _code_path(node):
            paths_to_nodes.setdefault(path, []).append(node_id)
    node_path = {node_id: path for node_id, node in nodes.items() if (path := _code_path(node))}
    admitted = set(candidate_ids)
    admitted_files = {node_path[node_id] for node_id in admitted if node_id in node_path}

    source_scores: dict[str, Decimal] = {}
    for hit in ranked_hits:
        if hit.node_id not in admitted or hit.node_id not in node_path:
            continue
        path = node_path[hit.node_id]
        source_scores[path] = source_scores.get(path, Decimal(0)) + Decimal(hit.score)

    possible: dict[str, Decimal] = {}
    for source, score in source_scores.items():
        for neighbour in adjacency.get(source, set()):
            if neighbour in admitted_files or neighbour not in paths_to_nodes:
                continue
            if score > possible.get(neighbour, Decimal(-1)):
                possible[neighbour] = score
    selected = sorted(possible, key=lambda path: (-possible[path], path))[:limit]
    if not selected:
        return list(ranked_hits), admitted, NeighbourReplacement((), ())

    # Removal candidates are existing files, ordered by lowest summed evidence,
    # then latest baseline position.  Path is the final content-stable tie-break.
    baseline_rank = {node_path[node_id]: rank for rank, node_id in enumerate(baseline_order) if node_id in node_path}
    file_scores = {path: Decimal(0) for path in admitted_files}
    for path, score in source_scores.items():
        file_scores[path] = score
    removal_order = sorted(
        admitted_files,
        key=lambda path: (
            file_scores.get(path, Decimal(0)),
            -baseline_rank.get(path, len(baseline_order)),
            path,
        ),
    )
    removed = removal_order[: len(selected)]
    removed_set = set(removed)
    kept = {node_id for node_id in admitted if node_id not in node_path or node_path[node_id] not in removed_set}
    representatives = {path: _representative(paths_to_nodes, nodes, path) for path in selected}
    representative_ids = set(representatives.values())
    changed_hits = [hit for hit in ranked_hits if hit.node_id not in representative_ids]
    for path in selected:
        node_id = representatives[path]
        kept.add(node_id)
        changed_hits.append(RankedHit(node_id=node_id, score=possible[path]))
    return changed_hits, kept, NeighbourReplacement(tuple(selected), tuple(removed))


def _path_terms(path: str) -> list[str]:
    suffixless = Path(path).with_suffix("").as_posix()
    return query_terms(suffixless.replace("_", " "))


def _contains_sequence(haystack: Sequence[str], needle: Sequence[str]) -> bool:
    if not needle or len(needle) > len(haystack):
        return False
    return any(
        haystack[start : start + len(needle)] == list(needle) for start in range(len(haystack) - len(needle) + 1)
    )


def rerank_weak_symbol_paths(
    ranked_paths: Sequence[str],
    purpose: str,
    symbol_terms: Mapping[str, Set[str]],
) -> list[str]:
    """Use path/name evidence only where it exceeds existing symbol evidence.

    Rank 1 is structurally pinned.  An explicit basename/path mention of any
    current candidate freezes the instance, preventing the named-query subset
    from being silently retuned.  Only positions 2..n are reordered.
    """
    ranked = list(ranked_paths)
    if len(ranked) < 2:
        return ranked
    issue_sequence = query_terms(purpose)
    issue = set(issue_sequence)
    path_terms = {path: set(_path_terms(path)) for path in ranked}
    for path in ranked:
        stem_terms = set(query_terms(Path(path).stem.replace("_", " ")))
        if stem_terms & issue or _contains_sequence(issue_sequence, _path_terms(path)):
            return ranked

    scores: dict[str, int] = {}
    for path in ranked[1:]:
        path_hits = len(issue & path_terms[path])
        existing_symbols = set(query_terms(" ".join(sorted(symbol_terms.get(path, set())))))
        symbol_hits = len(issue & existing_symbols)
        scores[path] = path_hits if path_hits > symbol_hits else 0
    tail = sorted(
        enumerate(ranked[1:], start=1),
        key=lambda item: (-scores[item[1]], item[0]),
    )
    return ranked[:1] + [path for _, path in tail]
