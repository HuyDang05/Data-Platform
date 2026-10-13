"""Strict, secret-free M03 integration event contracts."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from .common import StrictContract
from .health import ObservedHealthStatus

EVENT_KINDS = {
    "layer1.connection.validation-completed.v1": "VALIDATION_COMPLETED",
    "layer1.source.discovery-completed.v1": "DISCOVERY_COMPLETED",
    "layer1.source-manifest.published.v1": "MANIFEST_PUBLISHED",
    "layer1.source-manifest.change-detected.v1": "CHANGE_DETECTED",
    "layer1.connector-read-reference.revoked.v1": "REFERENCE_REVOKED",
    "layer1.source.status-changed.v1": "STATUS_CHANGED",
}


class ValidationCompletedPayloadV1(StrictContract):
    kind: Literal["VALIDATION_COMPLETED"]
    source_id: UUID
    config_version_id: UUID
    validation_run_id: UUID
    status: Literal["SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED"]
    observed_health: ObservedHealthStatus


class DiscoveryCompletedPayloadV1(StrictContract):
    kind: Literal["DISCOVERY_COMPLETED"]
    source_id: UUID
    config_version_id: UUID
    discovery_run_id: UUID
    status: Literal["SUCCEEDED", "FAILED", "PARTIAL", "CANCELLED", "EXPIRED"]
    candidate_id: UUID | None = None
    change_type: (
        Literal["INITIAL", "NO_CHANGE", "CONFIG_ONLY", "NON_BREAKING", "BREAKING"] | None
    ) = None


class ManifestPublishedPayloadV1(StrictContract):
    kind: Literal["MANIFEST_PUBLISHED"]
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    reference_id: UUID
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    change_type: Literal["INITIAL", "CONFIG_ONLY", "NON_BREAKING", "BREAKING"]


class ChangeDetectedPayloadV1(StrictContract):
    kind: Literal["CHANGE_DETECTED"]
    source_id: UUID
    candidate_id: UUID
    change_type: Literal["INITIAL", "CONFIG_ONLY", "NON_BREAKING", "BREAKING"]
    changed_paths: list[str] = Field(max_length=128)


class ReferenceRevokedPayloadV1(StrictContract):
    kind: Literal["REFERENCE_REVOKED"]
    source_id: UUID
    config_version_id: UUID
    reference_id: UUID
    reason_code: str = Field(min_length=1, max_length=64)
    revoked_at: datetime


class StatusChangedPayloadV1(StrictContract):
    kind: Literal["STATUS_CHANGED"]
    source_id: UUID
    config_version_id: UUID
    observed_health: ObservedHealthStatus
    upstream_revision: int = Field(ge=1)
    observed_at: datetime


EventPayloadV1 = Annotated[
    ValidationCompletedPayloadV1
    | DiscoveryCompletedPayloadV1
    | ManifestPublishedPayloadV1
    | ChangeDetectedPayloadV1
    | ReferenceRevokedPayloadV1
    | StatusChangedPayloadV1,
    Field(discriminator="kind"),
]


class M03EventEnvelopeV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    event_id: UUID
    event_type: Literal[
        "layer1.connection.validation-completed.v1",
        "layer1.source.discovery-completed.v1",
        "layer1.source-manifest.published.v1",
        "layer1.source-manifest.change-detected.v1",
        "layer1.connector-read-reference.revoked.v1",
        "layer1.source.status-changed.v1",
    ]
    event_version: Literal["1.0"] = "1.0"
    occurred_at: datetime
    producer: Literal["L1-M03"] = "L1-M03"
    organization_id: str = Field(min_length=1, max_length=64)
    aggregate_id: UUID
    aggregate_version: int = Field(ge=1)
    correlation_id: UUID
    causation_id: UUID | None
    payload: EventPayloadV1

    @model_validator(mode="after")
    def payload_matches_event(self) -> "M03EventEnvelopeV1":
        if EVENT_KINDS[self.event_type] != self.payload.kind:
            raise ValueError("event type and payload kind do not match")
        return self
