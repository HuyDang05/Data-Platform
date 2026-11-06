"""Incremental affected-set and immutable successor planning."""

from __future__ import annotations

from ...domain.incremental import IncrementalPlan, affected_partitions


def rechunk_incrementally(
    *,
    ordered_partition_keys: tuple[str, ...],
    changed: frozenset[str],
    dependency_neighbors: dict[str, frozenset[str]] | None = None,
    stable_anchors: bool = True,
) -> IncrementalPlan:
    return affected_partitions(
        ordered_partition_keys=ordered_partition_keys,
        changed=changed,
        dependency_neighbors=dependency_neighbors,
        stable_anchors=stable_anchors,
    )


__all__ = ["rechunk_incrementally"]
