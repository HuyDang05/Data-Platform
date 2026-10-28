"""Within-source annotate-only duplicate assessment."""

from dataclasses import dataclass

from .canonicalization import checksum
from .errors import BindingMismatch


@dataclass(frozen=True, slots=True)
class DuplicateCandidate:
    organization_id: str
    source_id: str
    asset_id: str
    member_id: str
    key_checksum: str


@dataclass(frozen=True, slots=True)
class DuplicateGroup:
    group_id: str
    member_ids: tuple[str, ...]


def group_candidates(candidates: tuple[DuplicateCandidate, ...]) -> tuple[DuplicateGroup, ...]:
    if not candidates:
        return ()
    scopes = {(item.organization_id, item.source_id, item.asset_id) for item in candidates}
    if len(scopes) != 1:
        raise BindingMismatch()
    groups: dict[str, list[str]] = {}
    for candidate in candidates:
        groups.setdefault(candidate.key_checksum, []).append(candidate.member_id)
    return tuple(
        DuplicateGroup(
            checksum("L2-M04-DUPLICATE-GROUP-V1", {"scope": next(iter(scopes)), "key": key}),
            tuple(sorted(members)),
        )
        for key, members in sorted(groups.items())
        if len(members) > 1
    )


__all__ = ["DuplicateCandidate", "DuplicateGroup", "group_candidates"]
