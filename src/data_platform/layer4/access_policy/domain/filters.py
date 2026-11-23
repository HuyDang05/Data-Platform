"""Non-widening filter intersection."""

from .grants import GrantSet


def _intersect(requested: tuple[str, ...], allowed: tuple[str, ...]) -> tuple[str, ...]:
    if not requested:
        return allowed
    return tuple(sorted(set(requested).intersection(allowed)))


def intersect_grants(requested: GrantSet, allowed: GrantSet) -> GrantSet:
    return GrantSet(
        scopes=_intersect(requested.scopes, allowed.scopes),
        modes=_intersect(requested.modes, allowed.modes),
        asset_ids=_intersect(requested.asset_ids, allowed.asset_ids),
        source_ids=_intersect(requested.source_ids, allowed.source_ids),
        classifications=_intersect(requested.classifications, allowed.classifications),
        field_ids=_intersect(requested.field_ids, allowed.field_ids),
        row_rule_refs=_intersect(requested.row_rule_refs, allowed.row_rule_refs),
        historical_access=requested.historical_access and allowed.historical_access,
    )
