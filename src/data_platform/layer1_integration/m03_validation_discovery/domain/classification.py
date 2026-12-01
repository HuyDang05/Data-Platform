"""Safe structural diff and change precedence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .values import ChangeType


@dataclass(frozen=True, slots=True)
class StructuralDiff:
    change_type: ChangeType
    added: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()
    changed: tuple[str, ...] = ()
    informational: tuple[str, ...] = ()


def classify(
    previous: list[dict[str, Any]] | None,
    current: list[dict[str, Any]],
    *,
    config_changed: bool = False,
) -> StructuralDiff:
    if previous is None:
        return StructuralDiff(ChangeType.INITIAL, added=_identities(current))
    before = {str(item["identity"]): item for item in previous}
    after = {str(item["identity"]): item for item in current}
    added = tuple(sorted(after.keys() - before.keys()))
    removed = tuple(sorted(before.keys() - after.keys()))
    changed = tuple(
        sorted(key for key in before.keys() & after.keys() if before[key] != after[key])
    )
    if removed:
        return StructuralDiff(ChangeType.BREAKING, added, removed, changed)
    if any(_breaking_edit(before[key], after[key]) for key in changed):
        return StructuralDiff(ChangeType.BREAKING, added, removed, changed)
    if added or changed:
        return StructuralDiff(ChangeType.NON_BREAKING, added, removed, changed)
    if config_changed:
        return StructuralDiff(ChangeType.CONFIG_ONLY)
    return StructuralDiff(ChangeType.NO_CHANGE)


def _identities(items: list[dict[str, Any]]) -> tuple[str, ...]:
    return tuple(sorted(str(item["identity"]) for item in items))


def _breaking_edit(before: dict[str, Any], after: dict[str, Any]) -> bool:
    before_attributes = before.get("attributes", before.get("technical_metadata", {}))
    after_attributes = after.get("attributes", after.get("technical_metadata", {}))
    return (
        before.get("kind") != after.get("kind")
        or before_attributes.get("native_type") != after_attributes.get("native_type")
        or (before_attributes.get("nullable") is True and after_attributes.get("nullable") is False)
    )
