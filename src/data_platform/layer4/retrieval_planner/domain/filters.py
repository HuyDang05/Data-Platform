"""Authorized filter normalization and narrowing-only intersection."""

from __future__ import annotations

from dataclasses import dataclass


def _ordered(values: frozenset[str]) -> tuple[str, ...]:
    return tuple(sorted(values))


def _narrow(authorized: frozenset[str], requested: frozenset[str]) -> frozenset[str]:
    if not requested:
        return authorized
    if not authorized:
        return requested
    return authorized & requested


@dataclass(frozen=True, slots=True)
class FilterSet:
    scope_keys: frozenset[str] = frozenset()
    asset_ids: frozenset[str] = frozenset()
    source_ids: frozenset[str] = frozenset()
    document_ids: frozenset[str] = frozenset()
    document_types: frozenset[str] = frozenset()
    classifications: frozenset[str] = frozenset()
    allowed_field_ids: frozenset[str] = frozenset()
    row_policy_checksum: str | None = None

    def intersect(self, requested: FilterSet) -> FilterSet:
        row = self.row_policy_checksum
        if requested.row_policy_checksum and requested.row_policy_checksum != row:
            row = "UNSATISFIABLE"
        return FilterSet(
            scope_keys=_narrow(self.scope_keys, requested.scope_keys),
            asset_ids=_narrow(self.asset_ids, requested.asset_ids),
            source_ids=_narrow(self.source_ids, requested.source_ids),
            document_ids=_narrow(self.document_ids, requested.document_ids),
            document_types=_narrow(self.document_types, requested.document_types),
            classifications=_narrow(self.classifications, requested.classifications),
            allowed_field_ids=_narrow(self.allowed_field_ids, requested.allowed_field_ids),
            row_policy_checksum=row,
        )

    def dimensions(self) -> frozenset[str]:
        result: set[str] = set()
        for name, dimension in (
            ("scope_keys", "SCOPE"),
            ("asset_ids", "ASSET"),
            ("source_ids", "SOURCE"),
            ("document_ids", "DOCUMENT"),
            ("document_types", "DOCUMENT_TYPE"),
            ("classifications", "CLASSIFICATION"),
            ("allowed_field_ids", "FIELD"),
        ):
            if getattr(self, name):
                result.add(dimension)
        if self.row_policy_checksum:
            result.add("ROW_POLICY")
        return frozenset(result)

    def safe_mapping(self) -> dict[str, tuple[str, ...] | str | None]:
        return {
            "asset_ids": _ordered(self.asset_ids),
            "source_ids": _ordered(self.source_ids),
            "document_ids": _ordered(self.document_ids),
            "document_types": _ordered(self.document_types),
            "classifications": _ordered(self.classifications),
            "allowed_field_ids": _ordered(self.allowed_field_ids),
            "row_policy_checksum": self.row_policy_checksum,
        }


__all__ = ["FilterSet"]
