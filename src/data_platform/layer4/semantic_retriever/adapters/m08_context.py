"""Fail-closed authorization/filter helpers for the M08 PRE boundary."""

from ..domain.bindings import EffectiveFilter, FilterCapabilityDecision, FilterProof


def narrow_effective_filter(
    planned: EffectiveFilter, permitted: EffectiveFilter
) -> EffectiveFilter:
    return EffectiveFilter(
        _narrow(planned.asset_ids, permitted.asset_ids),
        _narrow(planned.document_ids, permitted.document_ids),
        _narrow(planned.document_types, permitted.document_types),
        _narrow(planned.classifications, permitted.classifications),
    )


def require_pre_rank_proof(proofs: tuple[FilterProof, ...]) -> FilterCapabilityDecision:
    return FilterCapabilityDecision.evaluate(proofs)


def _narrow[T](planned: tuple[T, ...], permitted: tuple[T, ...]) -> tuple[T, ...]:
    if not permitted:
        return planned
    if not planned:
        return permitted
    permitted_set = set(permitted)
    return tuple(item for item in planned if item in permitted_set)


__all__ = ["narrow_effective_filter", "require_pre_rank_proof"]
