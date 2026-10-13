"""MCP descriptor-only policy; tool/resource/prompt execution is forbidden."""

from ..technical_metadata import TechnicalItem, TechnicalItemKind

PERMITTED = frozenset(
    {
        "VALIDATE_DESCRIPTOR",
        "LIST_RESOURCE_DESCRIPTORS",
        "LIST_TOOL_DESCRIPTORS",
        "LIST_PROMPT_DESCRIPTORS",
    }
)


def permits(operation: str) -> bool:
    return operation in PERMITTED


def normalize(raw: dict[str, object]) -> TechnicalItem:
    kind = TechnicalItemKind(str(raw["kind"]))
    name = str(raw["name"])
    return TechnicalItem(
        kind,
        f"mcp:{kind.value.lower()}:{name}",
        None,
        {"uri_template": raw.get("uri_template"), "description": raw.get("description")},
    )
