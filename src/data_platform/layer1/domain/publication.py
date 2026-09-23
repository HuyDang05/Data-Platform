"""Publication identity, attempts, and lifecycle for F007."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID, uuid4

from data_platform.layer1.domain.publication_states import (
    PublicationStatus,
    apply_transition,
)


def _aware(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value


@dataclass(frozen=True, slots=True)
class PublicationAttempt:
    attempt_number: int
    started_at: datetime
    finished_at: datetime | None
    result: str | None
    error_code: str | None
    retryable: bool


@dataclass(frozen=True, slots=True)
class Publication:
    id: UUID
    tenant_id: str
    asset_id: UUID
    asset_version: int
    desired_catalog_version: int
    mapping_version: str
    projection_fingerprint: str
    status: PublicationStatus
    attempt_count: int
    catalog_ref: str | None
    external_id: str | None
    external_version: str | None
    etag: str | None
    processing_plan_id: UUID | None
    processing_plan_version: int | None
    error_code: str | None
    correlation_id: UUID
    idempotency_key: str
    expected_asset_version: int | None
    actor_id: str
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        if self.asset_version < 1:
            raise ValueError("asset_version must be >= 1")
        if self.desired_catalog_version < 1:
            raise ValueError("desired_catalog_version must be >= 1")
        if self.attempt_count < 0:
            raise ValueError("attempt_count must be >= 0")
        _aware(self.created_at, "created_at")
        _aware(self.updated_at, "updated_at")

    def transition(self, target: PublicationStatus, *, now: datetime) -> Publication:
        status = apply_transition(self.status, target)
        attempt_count = self.attempt_count
        if target is PublicationStatus.PUBLISHING:
            attempt_count = self.attempt_count + 1
        return replace(
            self,
            status=status,
            attempt_count=attempt_count,
            updated_at=_aware(now, "now"),
        )


def create_publication(
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    mapping_version: str,
    projection_fingerprint: str,
    correlation_id: UUID,
    idempotency_key: str,
    actor_id: str,
    created_at: datetime,
    publication_id: UUID | None = None,
    desired_catalog_version: int = 1,
    expected_asset_version: int | None = None,
) -> Publication:
    created = _aware(created_at, "created_at")
    return Publication(
        id=publication_id or uuid4(),
        tenant_id=tenant_id,
        asset_id=asset_id,
        asset_version=asset_version,
        desired_catalog_version=desired_catalog_version,
        mapping_version=mapping_version,
        projection_fingerprint=projection_fingerprint,
        status=PublicationStatus.PENDING,
        attempt_count=0,
        catalog_ref=None,
        external_id=None,
        external_version=None,
        etag=None,
        processing_plan_id=None,
        processing_plan_version=None,
        error_code=None,
        correlation_id=correlation_id,
        idempotency_key=idempotency_key,
        expected_asset_version=expected_asset_version,
        actor_id=actor_id,
        created_at=created,
        updated_at=created,
    )
