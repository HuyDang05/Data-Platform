"""Conservative affected-set and reuse decisions."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class IncrementalPlan:
    affected_partition_keys: frozenset[str]
    reusable_chunk_keys: frozenset[str]
    full_rechunk: bool = False
    reuse_unavailable_reason: str | None = None


def affected_partitions(
    *,
    ordered_partition_keys: tuple[str, ...],
    changed: frozenset[str],
    dependency_neighbors: dict[str, frozenset[str]] | None = None,
    stable_anchors: bool = True,
) -> IncrementalPlan:
    if not stable_anchors:
        return IncrementalPlan(
            frozenset(ordered_partition_keys), frozenset(), True, "STABLE_ANCHOR_UNAVAILABLE"
        )
    known = set(ordered_partition_keys)
    if not changed <= known:
        return IncrementalPlan(
            frozenset(ordered_partition_keys), frozenset(), True, "UNKNOWN_CHANGED_PARTITION"
        )
    affected = set(changed)
    for key in tuple(changed):
        index = ordered_partition_keys.index(key)
        if index:
            affected.add(ordered_partition_keys[index - 1])
        if index + 1 < len(ordered_partition_keys):
            affected.add(ordered_partition_keys[index + 1])
        affected.update((dependency_neighbors or {}).get(key, ()))
    return IncrementalPlan(frozenset(affected), frozenset(known - affected))


def may_reuse(
    *,
    content_checksum_equal: bool,
    policy_root_equal: bool,
    access_partition_equal: bool,
    profile_root_equal: bool,
) -> bool:
    return all(
        (content_checksum_equal, policy_root_equal, access_partition_equal, profile_root_equal)
    )


__all__ = ["IncrementalPlan", "affected_partitions", "may_reuse"]
