"""v4 index-document HTTP and Layer1OperationTaskV2 queue contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer1.contracts.v4.common import StrictLayer1V4Contract, V4ErrorEnvelope
from data_platform.layer1.domain.document_index import DocumentIndexState, DocumentRole

_SCOPED_PATTERN = r"^[a-z0-9][a-z0-9-]*$"
_IDEMPOTENCY_PATTERN = r"^[A-Za-z0-9._:-]+$"
_SHA256_PATTERN = r"^[a-f0-9]{64}$"

OperationStateName = Literal[
    "queued",
    "starting",
    "running",
    "succeeded",
    "partial_success",
    "failed",
    "cancel_requested",
    "cancelled",
    "timed_out",
]


class IndexDocumentRequest(StrictLayer1V4Contract):
    schema_version: Literal["4.0"] = "4.0"
    document_asset_version: int = Field(ge=1)
    document_role: DocumentRole | None = None
    indexing_policy_version: str = Field(
        default="indexing-policy-f004-v1",
        min_length=1,
        max_length=128,
    )


class IndexRunAccepted(StrictLayer1V4Contract):
    schema_version: Literal["4.0"] = "4.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    run_id: UUID
    reused: bool


class IndexDocumentResult(StrictLayer1V4Contract):
    result_type: Literal["INDEX_DOCUMENT"] = "INDEX_DOCUMENT"
    complete: bool
    document_version_id: UUID
    index_snapshot_id: UUID
    chunk_count: int = Field(ge=0)
    warning_count: int = Field(default=0, ge=0)
    reused_artifacts: bool = False
    parser_profile: str | None = None
    lexical_profile: str | None = None
    semantic_profile: str | None = None


class IndexRun(StrictLayer1V4Contract):
    schema_version: Literal["4.0"] = "4.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    run_id: UUID
    source_id: UUID
    document_asset_id: UUID
    document_asset_version: int = Field(ge=1)
    operation: Literal["index_document"] = "index_document"
    state: OperationStateName
    indexing_policy_version: str | None = None
    correlation_id: UUID
    created_at: datetime
    completed_at: datetime | None = None
    result: IndexDocumentResult | None = None
    error: V4ErrorEnvelope | None = None

    @field_validator("created_at", "completed_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)


class DocumentIndexStateResponse(StrictLayer1V4Contract):
    schema_version: Literal["4.0"] = "4.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    document_asset_id: UUID
    document_role: DocumentRole | None = None
    state: DocumentIndexState
    current_document_version_id: UUID | None = None
    current_index_snapshot_id: UUID | None = None
    last_index_run_id: UUID | None = None
    parser_warnings: tuple[str, ...] = ()


class Layer1OperationTaskV2(StrictLayer1V4Contract):
    schema_version: Literal["2.0"]
    producer: Literal["data-platform-api"]
    operation: Literal["index_document"]
    run_id: UUID
    source_id: UUID
    document_asset_id: UUID
    document_asset_version: int = Field(ge=1)
    content_checksum: str = Field(pattern=_SHA256_PATTERN)
    indexing_policy_version: str = Field(min_length=1, max_length=128)
    configuration_version: int = Field(ge=1)
    environment_id: str = Field(min_length=3, max_length=64, pattern=_SCOPED_PATTERN)
    tenant_id: str = Field(min_length=3, max_length=64, pattern=_SCOPED_PATTERN)
    correlation_id: UUID
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=_IDEMPOTENCY_PATTERN)
    request_checksum: str = Field(pattern=_SHA256_PATTERN)
    published_at: datetime
    deadline_at: datetime

    @field_validator("published_at", "deadline_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != UTC.utcoffset(value):
            raise ValueError("timestamp must be timezone-aware UTC")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def deadline_follows_publish(self) -> Self:
        if self.deadline_at <= self.published_at:
            raise ValueError("deadline_at must follow published_at")
        return self
