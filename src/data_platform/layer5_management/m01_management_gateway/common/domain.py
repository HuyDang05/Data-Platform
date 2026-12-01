"""Framework-free gateway invariants."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "secret",
        "token",
        "access_token",
        "refresh_token",
        "authorization",
        "credential_material",
        "service_account_json",
        "private_key",
        "private_key_id",
        "raw_payload",
        "content",
        "file_content",
        "document_content",
        "sample",
        "sample_document",
    }
)


def require_page_size(value: int) -> int:
    if not 1 <= value <= 200:
        raise ValueError("page_size must be within 1..200")
    return value


def sanitize_projection(value: Any, field: str = "") -> Any:
    if field.lower() in SENSITIVE_KEYS:
        return "[REDACTED]"
    if isinstance(value, Mapping):
        return {str(key): sanitize_projection(item, str(key)) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_projection(item) for item in value]
    return value
