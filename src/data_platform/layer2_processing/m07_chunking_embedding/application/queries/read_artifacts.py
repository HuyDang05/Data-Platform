"""Authorized M07 artifact metadata queries."""

from __future__ import annotations

from typing import Any

from ...ports.persistence import Repository
from ...ports.security import SecurityPort
from ..authorization import authorize_current
from ..models import AuthorizationContext


class ArtifactQueries:
    def __init__(self, repository: Repository, security: SecurityPort) -> None:
        self._repository = repository
        self._security = security

    def read(self, context: AuthorizationContext, artifact_id: str) -> Any:
        authorize_current(context, self._security, action="m07.artifact.read")
        value = self._repository.get(context.organization_id, artifact_id)
        if value is None:
            raise KeyError("artifact unavailable")
        return value


__all__ = ["ArtifactQueries"]
