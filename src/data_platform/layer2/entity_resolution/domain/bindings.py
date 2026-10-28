"""Exact immutable binding helpers."""

from typing import Any

from .canonicalization import digest
from .errors import EntityResolutionError, ErrorCode


def binding_digest(kind: str, value: Any) -> str:
    return digest(f"binding:{kind}", value)


def semantic_effect_key(
    organization_id: str, input_root: str, policy_root: str, review_root: str
) -> str:
    return digest("semantic-effect", [organization_id, input_root, policy_root, review_root])


def require_binding(actual: str, expected: str) -> None:
    if actual != expected:
        raise EntityResolutionError(ErrorCode.INVALID_BINDING)


__all__ = ["binding_digest", "require_binding", "semantic_effect_key"]
