"""Request-scoped mark that the access matrix already authorized this request.

In ``accounts`` identity mode the middleware decides commands from the administrator's
role-to-feature matrix. The route handlers keep their static ``_actor`` role checks for the other
modes; when the matrix granted the request's feature, ``_actor`` must not reject a role the
administrator added (and it never grants anything the matrix did not).
"""

from __future__ import annotations

from contextvars import ContextVar, Token

_granted_feature: ContextVar[str | None] = ContextVar("management_granted_feature", default=None)


def grant_feature(feature: str) -> Token[str | None]:
    return _granted_feature.set(feature)


def release_feature(token: Token[str | None]) -> None:
    _granted_feature.reset(token)


def granted_feature() -> str | None:
    return _granted_feature.get()


__all__ = ["grant_feature", "granted_feature", "release_feature"]
