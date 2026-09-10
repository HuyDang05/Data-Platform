"""Central recursive redaction before data reaches an observability sink."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

REDACTED = "[REDACTED]"

_SENSITIVE_KEYS = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "api-key",
        "password",
        "passwd",
        "secret",
        "token",
        "access-token",
        "refresh-token",
    }
)
_DSN_PASSWORD = re.compile(r"(?P<prefix>[a-zA-Z][a-zA-Z0-9+.-]*://[^:/@\s]+:)[^@\s]+@")
_BEARER_TOKEN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")


def _normalized_key(value: object) -> str:
    return str(value).strip().lower().replace("_", "-")


def _is_sensitive_key(value: object) -> bool:
    normalized = _normalized_key(value)
    return normalized in _SENSITIVE_KEYS or any(
        normalized.endswith(f"-{suffix}") for suffix in ("password", "secret", "token")
    )


def _redact_text(value: str) -> str:
    value = _DSN_PASSWORD.sub(r"\g<prefix>***@", value)
    return _BEARER_TOKEN.sub(f"Bearer {REDACTED}", value)


def redact(value: object, *, key: object | None = None) -> object:
    """Return a recursively sanitized representation suitable for logs."""
    if key is not None and _is_sensitive_key(key):
        return REDACTED
    if isinstance(value, BaseException):
        return {"error_type": type(value).__name__, "message": "Internal error"}
    if isinstance(value, str):
        return _redact_text(value)
    if isinstance(value, Mapping):
        return {
            str(item_key): redact(item_value, key=item_key)
            for item_key, item_value in value.items()
        }
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [redact(item) for item in value]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)
