"""Fail-closed M07 authorization guards."""

from __future__ import annotations

from ..domain.errors import M07DomainError, M07ErrorCode
from ..ports.security import SecurityPort
from .models import AuthorizationContext


def authorize_current(
    context: AuthorizationContext, security: SecurityPort, *, action: str
) -> None:
    if security.is_revoked(
        organization_id=context.organization_id, access_partition=context.access_partition
    ):
        raise M07DomainError(M07ErrorCode.ACCESS_DENIED)
    if not security.authorize(
        organization_id=context.organization_id,
        access_partition=context.access_partition,
        subject_id=context.subject_id,
        action=action,
    ):
        raise M07DomainError(M07ErrorCode.ACCESS_DENIED)


__all__ = ["authorize_current"]
