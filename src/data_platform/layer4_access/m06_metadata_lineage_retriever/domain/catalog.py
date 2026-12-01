"""Safe catalog directives and items."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from .references import ExactReference

SAFE_FIELDS = frozenset(
    {
        "name",
        "kind",
        "quality_state",
        "review_state",
        "classification",
        "source_kind",
        "modified_at",
    }
)


@dataclass(frozen=True, slots=True)
class CatalogDirective:
    object_kinds: tuple[str, ...]
    field_projection: tuple[str, ...]
    limit: int
    cursor: str | None = None

    def __post_init__(self) -> None:
        if not self.object_kinds or not self.field_projection or not 1 <= self.limit <= 100:
            raise ValueError("catalog directive is invalid")
        if self.cursor is not None:
            raise ValueError("catalog continuation is disabled")
        if not set(self.field_projection) <= SAFE_FIELDS:
            raise ValueError("catalog projection includes a protected field")


@dataclass(frozen=True, slots=True)
class CatalogMetadataItem:
    object_ref: ExactReference
    organization_id: str
    scope_key: str
    manifest_ref: ExactReference
    artifact_ref: ExactReference
    classification: str
    completeness: str
    safe_metadata: Mapping[str, str | int | float | bool | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        values = dict(self.safe_metadata)
        if len(values) > 32 or not set(values) <= SAFE_FIELDS:
            raise ValueError("catalog metadata is not minimized")
        if any(isinstance(value, (dict, list, tuple, set)) for value in values.values()):
            raise ValueError("catalog metadata must be scalar")
        object.__setattr__(self, "safe_metadata", MappingProxyType(values))


__all__ = ["SAFE_FIELDS", "CatalogDirective", "CatalogMetadataItem"]
