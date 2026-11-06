"""Ordered unit filtering and access partition planning."""

from __future__ import annotations

from dataclasses import dataclass

from ...domain.chunks import is_low_value
from ...domain.structure import partition_by_access
from ...domain.units import AtomicUnit


@dataclass(frozen=True, slots=True)
class PartitionPlan:
    groups: tuple[tuple[str, tuple[str, ...]], ...]
    eligible_units: tuple[AtomicUnit, ...]
    exclusions: tuple[tuple[str, str], ...]


def plan_partitions(units: tuple[AtomicUnit, ...], access_roots: dict[str, str]) -> PartitionPlan:
    eligible: list[AtomicUnit] = []
    exclusions: list[tuple[str, str]] = []
    for unit in units:
        reason = is_low_value(unit.text, token_count=unit.token_count, important=unit.important)
        if reason:
            exclusions.append((unit.unit_id, reason))
        else:
            eligible.append(unit)
    groups = partition_by_access(
        tuple((unit.unit_id, access_roots[unit.unit_id]) for unit in eligible)
    )
    return PartitionPlan(groups, tuple(eligible), tuple(exclusions))


__all__ = ["PartitionPlan", "plan_partitions"]
