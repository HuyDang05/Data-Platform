"""Accepted finite limits for the M01 V1 boundary."""

from __future__ import annotations

from dataclasses import dataclass

from .errors import BudgetExceeded


@dataclass(frozen=True, slots=True)
class BoundaryLimits:
    request_bytes: int = 64 * 1024
    query_bytes: int = 8 * 1024
    scope_count: int = 16
    top_k: int = 20
    page_size: int = 100
    deadline_seconds: int = 30
    response_bytes: int = 1024 * 1024
    cursor_chars: int = 4096
    cursor_lifetime_seconds: int = 15 * 60
    retry_count: int = 1

    def require_request(
        self, *, body_bytes: int, query_bytes: int, scopes: int, top_k: int, page_size: int
    ) -> None:
        if (
            body_bytes > self.request_bytes
            or query_bytes > self.query_bytes
            or not 1 <= scopes <= self.scope_count
            or not 1 <= top_k <= self.top_k
            or not 1 <= page_size <= self.page_size
        ):
            raise BudgetExceeded("request exceeds an accepted boundary")

    def require_response(self, body: bytes) -> None:
        if len(body) > self.response_bytes:
            raise BudgetExceeded("response exceeds the accepted boundary")


DEFAULT_LIMITS = BoundaryLimits()

__all__ = ["DEFAULT_LIMITS", "BoundaryLimits"]
