"""Trusted identity boundary."""

from __future__ import annotations

from typing import Protocol

from ..domain.requests import VerifiedPrincipal


class IdentityPort(Protocol):
    async def verify(self, credential: object) -> VerifiedPrincipal: ...


__all__ = ["IdentityPort"]
