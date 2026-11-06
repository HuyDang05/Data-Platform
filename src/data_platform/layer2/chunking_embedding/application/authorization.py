"""Fail-closed M07 authorization guards."""

from __future__ import annotations

from ..domain.errors import M07DomainError, M07ErrorCode
from ..ports.security import SecurityPort
from .models import AuthorizationContext


def require_same_organization(expected: str, actual: str) -> None:
    if expected != actual:
        raise M07DomainError(M07ErrorCode.ACCESS_DENIED)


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


def authorize_outbound(
    context: AuthorizationContext,
    security: SecurityPort,
    *,
    provider_id: str,
    external: bool,
    attestation_ref: str,
) -> None:
    authorize_current(context, security, action="embedding.dispatch")
    if not security.verify_masking_attestation(attestation_ref):
        raise M07DomainError(M07ErrorCode.ACCESS_DENIED)
    if not security.allow_provider(
        organization_id=context.organization_id,
        provider_id=provider_id,
        external=external,
        sensitivity=context.sensitivity,
    ):
        raise M07DomainError(M07ErrorCode.ACCESS_DENIED)


__all__ = ["authorize_current", "authorize_outbound", "require_same_organization"]
