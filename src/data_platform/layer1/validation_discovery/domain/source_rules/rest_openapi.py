"""REST/OpenAPI document-only canonical rules."""

from typing import Any

KINDS = frozenset({"API_OPERATION", "API_SCHEMA"})
ALLOWED = frozenset(
    {"server", "path_template", "http_method", "operation_id", "schema", "security_schemes"}
)


def canonicalize(kind: str, identity: str, attributes: dict[str, Any]) -> dict[str, Any]:
    if kind not in KINDS:
        raise ValueError(f"unsupported OpenAPI kind: {kind}")
    if any(key in attributes for key in ("response", "response_body", "invocation_result")):
        raise ValueError("business API invocation is forbidden")
    selected = {key: attributes[key] for key in sorted(ALLOWED) if key in attributes}
    if "http_method" in selected:
        selected["http_method"] = str(selected["http_method"]).upper()
    return {"kind": kind, "identity": identity, "attributes": selected}
