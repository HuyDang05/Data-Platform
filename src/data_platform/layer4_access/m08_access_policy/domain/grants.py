"""Typed grants and obligations."""

from __future__ import annotations

from dataclasses import dataclass

from .values import MAX_OBLIGATIONS, MAX_SCOPES, normalize_values


@dataclass(frozen=True, slots=True)
class GrantSet:
    scopes: tuple[str, ...] = ()
    modes: tuple[str, ...] = ()
    asset_ids: tuple[str, ...] = ()
    source_ids: tuple[str, ...] = ()
    classifications: tuple[str, ...] = ()
    field_ids: tuple[str, ...] = ()
    row_rule_refs: tuple[str, ...] = ()
    historical_access: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "scopes", normalize_values(self.scopes, maximum=MAX_SCOPES))
        for field in (
            "modes",
            "asset_ids",
            "source_ids",
            "classifications",
            "field_ids",
            "row_rule_refs",
        ):
            object.__setattr__(self, field, normalize_values(getattr(self, field)))


@dataclass(frozen=True, slots=True)
class Obligation:
    obligation_id: str
    kind: str
    method_ref: str | None = None
    required: bool = True

    def __post_init__(self) -> None:
        if not self.obligation_id or self.kind not in {"MASK", "DROP", "AUDIT"}:
            raise ValueError("invalid obligation")
        if self.kind == "MASK" and not self.method_ref:
            raise ValueError("MASK requires a method reference")


def normalize_obligations(items: tuple[Obligation, ...]) -> tuple[Obligation, ...]:
    result = tuple(sorted(items, key=lambda item: item.obligation_id))
    if len(result) > MAX_OBLIGATIONS or len({item.obligation_id for item in result}) != len(result):
        raise ValueError("invalid obligation collection")
    return result
