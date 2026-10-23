"""Canonical technical metadata, deliberately excluding business payload."""

from dataclasses import dataclass, field
from enum import StrEnum


class TechnicalItemKind(StrEnum):
    DATABASE = "DATABASE"
    DRIVE = "DRIVE"
    FOLDER = "FOLDER"
    RELATION = "RELATION"
    COLUMN = "COLUMN"
    CONSTRAINT = "CONSTRAINT"
    INDEX = "INDEX"
    COLLECTION = "COLLECTION"
    OBJECT = "OBJECT"
    FILE = "FILE"
    API_OPERATION = "API_OPERATION"
    API_SCHEMA = "API_SCHEMA"
    MCP_RESOURCE = "MCP_RESOURCE"
    MCP_TOOL = "MCP_TOOL"
    MCP_PROMPT = "MCP_PROMPT"


@dataclass(frozen=True, slots=True)
class TechnicalItem:
    kind: TechnicalItemKind
    qualified_name: str
    parent_qualified_name: str | None = None
    attributes: dict[str, object | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.qualified_name.strip():
            raise ValueError("qualified name is required")
        if "payload" in self.attributes or "records" in self.attributes:
            raise ValueError("business payload is forbidden in discovery metadata")


def canonical_order(items: list[TechnicalItem]) -> tuple[TechnicalItem, ...]:
    return tuple(sorted(items, key=lambda item: (item.qualified_name, item.kind.value)))
