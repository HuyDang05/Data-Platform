"""Typed atomic units and mandatory dependency rules."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from .spans import SourceSpan


class UnitKind(StrEnum):
    HEADING = "HEADING"
    LIST_ITEM = "LIST_ITEM"
    PARAGRAPH = "PARAGRAPH"
    TABLE_HEADER = "TABLE_HEADER"
    TABLE_ROW = "TABLE_ROW"
    CODE = "CODE"
    JSON = "JSON"
    CONDITION = "CONDITION"
    EXCEPTION = "EXCEPTION"


@dataclass(frozen=True, slots=True)
class AtomicUnit:
    unit_id: str
    kind: UnitKind
    text: str
    token_count: int
    spans: tuple[SourceSpan, ...]
    dependency_ids: tuple[str, ...] = ()
    important: bool = False

    def __post_init__(self) -> None:
        if not self.unit_id or not self.text or self.token_count <= 0 or not self.spans:
            raise ValueError("atomic unit requires identity, content, tokens and evidence")


def mandatory_dependency_ids(unit: AtomicUnit, prior: tuple[AtomicUnit, ...]) -> tuple[str, ...]:
    ids = list(unit.dependency_ids)
    if unit.kind == UnitKind.TABLE_ROW:
        header = next(
            (item for item in reversed(prior) if item.kind == UnitKind.TABLE_HEADER), None
        )
        if header is not None:
            ids.insert(0, header.unit_id)
    if unit.kind in {UnitKind.EXCEPTION, UnitKind.CONDITION}:
        condition = next(
            (item for item in reversed(prior) if item.kind == UnitKind.CONDITION), None
        )
        if condition is not None and condition.unit_id != unit.unit_id:
            ids.insert(0, condition.unit_id)
    return tuple(dict.fromkeys(ids))


__all__ = ["AtomicUnit", "UnitKind", "mandatory_dependency_ids"]
