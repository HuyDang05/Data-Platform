"""Deterministic bounded packing of atomic units."""

from __future__ import annotations

from dataclasses import dataclass

from .policies import ChunkPolicy
from .units import AtomicUnit, mandatory_dependency_ids


@dataclass(frozen=True, slots=True)
class PackedGroup:
    units: tuple[AtomicUnit, ...]
    context_units: tuple[AtomicUnit, ...]
    primary_tokens: int
    context_tokens: int
    incomplete_context: bool = False

    @property
    def total_tokens(self) -> int:
        return self.primary_tokens + self.context_tokens


def _dependencies(unit: AtomicUnit, all_units: tuple[AtomicUnit, ...]) -> tuple[AtomicUnit, ...]:
    prior = all_units[: all_units.index(unit)]
    wanted = set(mandatory_dependency_ids(unit, prior))
    return tuple(candidate for candidate in all_units if candidate.unit_id in wanted)


def pack_units(units: tuple[AtomicUnit, ...], policy: ChunkPolicy) -> tuple[PackedGroup, ...]:
    """Greedy source-order packing with an earliest-boundary tie break.

    A single indivisible unit may exceed the hard maximum; callers retain it as
    oversized instead of truncating. Dependency context never displaces primary
    content and is admitted only while it fits.
    """
    if not units:
        return ()
    groups: list[PackedGroup] = []
    current: list[AtomicUnit] = []
    current_tokens = 0

    def emit() -> None:
        nonlocal current, current_tokens
        if not current:
            return
        context: list[AtomicUnit] = []
        context_tokens = 0
        incomplete = False
        primary_ids = {item.unit_id for item in current}
        for item in current:
            for dependency in _dependencies(item, units):
                if dependency.unit_id in primary_ids or dependency in context:
                    continue
                if (
                    current_tokens + context_tokens + dependency.token_count
                    <= policy.hard_max_tokens
                ):
                    context.append(dependency)
                    context_tokens += dependency.token_count
                else:
                    incomplete = True
        groups.append(
            PackedGroup(tuple(current), tuple(context), current_tokens, context_tokens, incomplete)
        )
        current, current_tokens = [], 0

    for unit in units:
        proposed = current_tokens + unit.token_count
        if current and proposed > policy.hard_max_tokens:
            emit()
        elif current and current_tokens >= policy.min_tokens and proposed > policy.target_tokens:
            # Choose the closest boundary; equality chooses the earlier boundary.
            before = abs(policy.target_tokens - current_tokens)
            after = abs(proposed - policy.target_tokens)
            if before <= after:
                emit()
        current.append(unit)
        current_tokens += unit.token_count
        if len(current) == 1 and current_tokens > policy.hard_max_tokens:
            emit()
    emit()
    return tuple(groups)


def repack_bounded(
    units: tuple[AtomicUnit, ...], policy: ChunkPolicy, exact_counts: tuple[int, ...]
) -> tuple[PackedGroup, ...]:
    if len(units) != len(exact_counts):
        raise ValueError("exact token counts must match units")
    rewritten = tuple(
        AtomicUnit(
            item.unit_id,
            item.kind,
            item.text,
            count,
            item.spans,
            item.dependency_ids,
            item.important,
        )
        for item, count in zip(units, exact_counts, strict=True)
    )
    # The caller computes exact rendered counts between passes; this function is
    # deliberately one deterministic second pass, never an unbounded loop.
    return pack_units(rewritten, policy)


__all__ = ["PackedGroup", "pack_units", "repack_bounded"]
