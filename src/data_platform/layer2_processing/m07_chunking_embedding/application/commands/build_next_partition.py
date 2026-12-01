"""Bounded deterministic partition build."""

from __future__ import annotations

from ...domain.packing import PackedGroup, pack_units
from ...domain.policies import ChunkPolicy
from ...domain.units import AtomicUnit


def build_next_partition(
    units: tuple[AtomicUnit, ...], policy: ChunkPolicy
) -> tuple[PackedGroup, ...]:
    return pack_units(units, policy)


__all__ = ["build_next_partition"]
