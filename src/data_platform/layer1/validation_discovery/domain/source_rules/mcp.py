"""MCP descriptor-only canonical rules."""

from typing import Any

KINDS = frozenset({"MCP_RESOURCE", "MCP_TEMPLATE", "MCP_TOOL", "MCP_PROMPT"})
ALLOWED = frozenset(
    {"revision", "capabilities", "uri_template", "schema", "description_hash", "mime_type"}
)


def canonicalize(kind: str, identity: str, attributes: dict[str, Any]) -> dict[str, Any]:
    if kind not in KINDS:
        raise ValueError(f"unsupported MCP kind: {kind}")
    forbidden = {"resource_content", "tool_result", "prompt_result", "execution_result"}
    if forbidden.intersection(attributes):
        raise ValueError("MCP execution and resources/read results are forbidden")
    selected = {key: attributes[key] for key in sorted(ALLOWED) if key in attributes}
    return {"kind": kind, "identity": identity, "attributes": selected}
