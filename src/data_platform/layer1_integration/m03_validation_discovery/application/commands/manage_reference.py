"""Atomic reference renew, revoke, and expiry decisions."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from ...domain.references import ReadReference, issue_reference


def revoke_reference(reference: ReadReference, *, reason: str) -> ReadReference:
    return reference.revoke(reason)


def expire_reference(reference: ReadReference, *, now: datetime) -> ReadReference:
    return reference.expire(now)


def renew_reference(
    reference: ReadReference,
    *,
    new_reference_id: UUID,
    now: datetime,
    allowed_capabilities: set[str],
) -> tuple[ReadReference, ReadReference]:
    terminal = reference.revoke("RENEWED")
    replacement = issue_reference(
        reference_id=new_reference_id,
        source_id=reference.source_id,
        config_version_id=reference.config_version_id,
        manifest_id=reference.manifest_id,
        capabilities=set(reference.capabilities),
        allowed_capabilities=allowed_capabilities,
        now=now,
    )
    return terminal, replacement
