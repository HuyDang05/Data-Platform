"""L4-M08 PRE, POST, and authority revalidation boundary."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from ..domain.requests import TrustedQueryContext


@dataclass(frozen=True, slots=True)
class AuthorizedContext:
    decision_id: str
    policy_id: str
    policy_version: str
    policy_checksum: str
    scopes: tuple[str, ...]
    opaque: object | None = None


@dataclass(frozen=True, slots=True)
class PostAuthorizedProjection:
    payload: dict[str, Any]
    masked_fields: tuple[str, ...] = ()


class PolicyPort(Protocol):
    async def pre_authorize(self, context: TrustedQueryContext) -> AuthorizedContext: ...

    async def post_authorize(
        self, context: AuthorizedContext, payload: dict[str, Any]
    ) -> PostAuthorizedProjection: ...

    async def revalidate(self, context: AuthorizedContext) -> None: ...


__all__ = ["AuthorizedContext", "PolicyPort", "PostAuthorizedProjection"]
