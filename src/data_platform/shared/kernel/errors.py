"""Typed, transport-independent platform errors."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

ErrorDetail = str | int | float | bool | None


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
