"""Typed, transport-independent platform errors."""

from __future__ import annotations

import re
from collections.abc import Mapping
from types import MappingProxyType

ErrorDetail = str | int | float | bool | None

_SECRET_ASSIGNMENT = re.compile(
    r"(?i)\b(password|secret|token|api[_-]?key|credential(?:_ref)?)\s*[:=]\s*\S+"
)


def redact_public_text(message: str) -> str:
    """Replace credential-like assignments before a public error or run payload."""
    return _SECRET_ASSIGNMENT.sub(lambda match: f"{match.group(1)}=[REDACTED]", message)[:256]


class PlatformError(Exception):
    """Safe application error mapped by an inbound adapter."""

    __slots__ = ("code", "details", "message", "retryable")

    def __init__(
        self,
        *,
        code: str,
        message: str,
        retryable: bool = False,
        details: Mapping[str, ErrorDetail] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.details = MappingProxyType(dict(details or {}))
