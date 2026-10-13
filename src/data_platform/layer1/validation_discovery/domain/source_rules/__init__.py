"""Exact six-source canonical rule registry."""

from collections.abc import Callable
from typing import Any

from . import mcp, mongodb, object_storage, postgresql, rest_openapi

CanonicalRule = Callable[[str, str, dict[str, Any]], dict[str, Any]]

RULES: dict[str, CanonicalRule] = {
    "POSTGRESQL": postgresql.canonicalize,
    "MONGODB": mongodb.canonicalize,
    "S3_COMPATIBLE": object_storage.canonicalize,
    "GOOGLE_DRIVE": object_storage.canonicalize,
    "REST_OPENAPI": rest_openapi.canonicalize,
    "MCP_SERVER": mcp.canonicalize,
}


def canonicalize(
    source_type: str, kind: str, identity: str, attributes: dict[str, Any]
) -> dict[str, Any]:
    try:
        rule = RULES[source_type]
    except KeyError as error:
        raise ValueError(f"unsupported source type: {source_type}") from error
    return rule(kind, identity, attributes)


__all__ = ["RULES", "canonicalize"]
