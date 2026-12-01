"""Explicit merge/split transitions with membership conservation."""

from dataclasses import dataclass

from .canonicalization import digest


@dataclass(frozen=True, slots=True)
class Transition:
    kind: str
    sources: tuple[str, ...]
    successors: tuple[tuple[str, ...], ...]
    anchor: str
    checksum: str


def build_transition(
    kind: str,
    source_clusters: tuple[tuple[str, ...], ...],
    successor_clusters: tuple[tuple[str, ...], ...],
    *,
    reviewed: bool,
) -> Transition:
    if kind in {"MERGE", "SPLIT"} and not reviewed:
        raise ValueError("cluster restructure requires review")
    before = sorted(member for cluster in source_clusters for member in cluster)
    after = sorted(member for cluster in successor_clusters for member in cluster)
    if before != after or len(before) != len(set(before)):
        raise ValueError("membership conservation failed")
    anchor = min(before)
    normalized = tuple(tuple(sorted(cluster)) for cluster in successor_clusters)
    return Transition(
        kind,
        tuple(digest("source-cluster", sorted(cluster)) for cluster in source_clusters),
        normalized,
        anchor,
        digest("transition", [kind, before, normalized, anchor]),
    )


__all__ = ["Transition", "build_transition"]
