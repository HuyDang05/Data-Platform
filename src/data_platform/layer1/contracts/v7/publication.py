"""v7 catalog publication HTTP contracts. No Layer1OperationTaskV4."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from data_platform.layer1.contracts.v7.common import StrictLayer1V7Contract
from data_platform.layer1.domain.publication import Publication
from data_platform.layer1.domain.publication_states import PublicationStatus

_SCOPED_PATTERN = r"^[a-z0-9][a-z0-9-]*$"


class PublishAssetRequest(StrictLayer1V7Contract):
    schema_version: Literal["7.0"] = "7.0"
    asset_version: int = Field(ge=1)
    expected_catalog_version: int | None = Field(default=None, ge=1)


class PublicationRef(StrictLayer1V7Contract):
    schema_version: Literal["7.0"] = "7.0"
    publication_id: UUID
    asset_id: UUID
    asset_version: int = Field(ge=1)
    status: PublicationStatus
    desired_catalog_version: int = Field(ge=1)
    catalog_ref: str | None = None
    processing_plan_id: UUID | None = None


class PublicationStatusView(PublicationRef):
    attempt_count: int = Field(ge=0)
    error_code: str | None = None
    reconciliation_state: str | None = None
    processing_plan_version: int | None = Field(default=None, ge=1)
    correlation_id: UUID
    updated_at: datetime

    @field_validator("updated_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)


def publication_ref(publication: Publication) -> PublicationRef:
    return PublicationRef(
        publication_id=publication.id,
        asset_id=publication.asset_id,
        asset_version=publication.asset_version,
        status=publication.status,
        desired_catalog_version=publication.desired_catalog_version,
        catalog_ref=publication.catalog_ref,
        processing_plan_id=publication.processing_plan_id,
    )


def publication_status_view(publication: Publication) -> PublicationStatusView:
    return PublicationStatusView(
        publication_id=publication.id,
        asset_id=publication.asset_id,
        asset_version=publication.asset_version,
        status=publication.status,
        desired_catalog_version=publication.desired_catalog_version,
        catalog_ref=publication.catalog_ref,
        processing_plan_id=publication.processing_plan_id,
        attempt_count=publication.attempt_count,
        error_code=publication.error_code,
        reconciliation_state=(
            "ETAG_CONFLICT"
            if publication.status is PublicationStatus.CONFLICT
            else None
        ),
        processing_plan_version=publication.processing_plan_version,
        correlation_id=publication.correlation_id,
        updated_at=publication.updated_at,
    )


class CatalogPublicationTaskV7(StrictLayer1V7Contract):
    schema_version: Literal["7.0"] = "7.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    operation: Literal["catalog_publish"] = "catalog_publish"
    publication_id: UUID
    tenant_id: str = Field(pattern=_SCOPED_PATTERN)
    asset_id: UUID
    asset_version: int = Field(ge=1)
    environment_id: str = Field(pattern=_SCOPED_PATTERN)
    correlation_id: UUID
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$")
    published_at: datetime
