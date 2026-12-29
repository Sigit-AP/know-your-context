"""Scratch-only direct file-neighbour candidate source."""

from __future__ import annotations

from collections.abc import Mapping, Sequence, Set
from decimal import Decimal

from know_your_context.retrieval import RankedHit


def augment_with_direct_neighbours(
    *,
    ranked_hits: Sequence[RankedHit],
    candidate_ids: Set[str],
    node_file: Mapping[str, str],
    representatives: Mapping[str, str],
    adjacency: Mapping[str, Set[str]],
) -> tuple[list[RankedHit], set[str], dict[str, Decimal]]:
    """Add one representative per direct neighbour of an admitted hit file.

    The new file inherits its strongest source file's summed lexical score.
    No source file without an admitted lexical hit can generate candidates.
    """
    candidates = set(candidate_ids)
    admitted_files = {node_file[node_id] for node_id in candidates if node_id in node_file}
    source_scores: dict[str, Decimal] = {}
    for hit in ranked_hits:
        if hit.node_id not in candidates or hit.node_id not in node_file:
            continue
        path = node_file[hit.node_id]
        source_scores[path] = source_scores.get(path, Decimal(0)) + Decimal(hit.score)

    added: dict[str, Decimal] = {}
    for source, score in source_scores.items():
        for neighbour in sorted(adjacency.get(source, set())):
            if neighbour in admitted_files or neighbour not in representatives:
                continue
            if score > added.get(neighbour, Decimal(-1)):
                added[neighbour] = score

    augmented = list(ranked_hits)
    for path in sorted(added, key=lambda item: (-added[item], item)):
        node_id = representatives[path]
        candidates.add(node_id)
        augmented.append(RankedHit(node_id=node_id, score=added[path]))
    return augmented, candidates, added
