"""Idempotent M01 revoke-intent application."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from ...contracts.v1 import ReferenceRevokeOutcomeV2
from ...domain.references import ReadReference


def consume_revoke_intent(
    *,
    outcome_id: UUID,
    intent_id: UUID,
    organization_id: str,
    source_id: UUID,
    config_version_id: UUID | None,
    references: tuple[ReadReference, ...],
    request_id: UUID,
    correlation_id: UUID,
    occurred_at: datetime,
) -> tuple[tuple[ReadReference, ...], ReferenceRevokeOutcomeV2]:
    matching = tuple(
        reference
        for reference in references
        if reference.source_id == source_id
        and (config_version_id is None or reference.config_version_id == config_version_id)
    )
    revoked = tuple(reference.revoke("M01_LIFECYCLE") for reference in matching)
    outcome = ReferenceRevokeOutcomeV2(
        outcome_id=outcome_id,
        intent_id=intent_id,
        organization_id=organization_id,
        source_id=source_id,
        config_version_id=config_version_id,
        status="REVOKED",
        affected_reference_ids=tuple(item.reference_id for item in revoked),
        affected_reference_count=len(revoked),
        remaining_active_count=0,
        aggregate_version=max((item.aggregate_version for item in revoked), default=1),
        error_code=None,
        request_id=request_id,
        correlation_id=correlation_id,
        occurred_at=occurred_at,
    )
    return revoked, outcome
