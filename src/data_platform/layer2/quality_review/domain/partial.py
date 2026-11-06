"""Partial publication closure rules."""

from .artifacts import ArtifactGroup, Omission


def validate_partial(
    groups: tuple[ArtifactGroup, ...], omissions: tuple[Omission, ...], allow_partial: bool
) -> str:
    missing_required = [g.kind for g in groups if g.applicable and g.required and not g.entries]
    if missing_required:
        raise ValueError(f"required groups missing: {','.join(missing_required)}")
    if omissions and not allow_partial:
        raise ValueError("partial publication is disabled")
    declared = {g.kind for g in groups if g.applicable and not g.required}
    if any(item.group_kind not in declared for item in omissions):
        raise ValueError("omission is not explicitly optional")
    return "PARTIAL" if omissions else "COMPLETE"


__all__ = ["validate_partial"]
