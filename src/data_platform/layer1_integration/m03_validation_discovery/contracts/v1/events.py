"""Strict, secret-free M03 integration event contracts."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from .common import AdapterPinV1, StrictContract
from .health import ObservedHealthStatus
from .manifests import SourceManifestV1
from .references import ConnectorReadReferenceV1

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
    manifest: SourceManifestV1
    read_reference: ConnectorReadReferenceV1
    published_assets: tuple["PublishedAssetV1", ...] = Field(min_length=1)

    @model_validator(mode="after")
    def bindings_match(self) -> "ManifestPublishedPayloadV1":
        manifest = self.manifest
        reference = self.read_reference
        expected = (
            manifest.organization_id,
            manifest.source_id,
            manifest.config_version_id,
            manifest.manifest_id,
            manifest.manifest_version,
            manifest.adapter_pin,
        )
        actual = (
            reference.organization_id,
            reference.source_id,
            reference.config_version_id,
            reference.manifest_id,
            reference.manifest_version,
            reference.adapter_pin,
        )
        if actual != expected:
            raise ValueError("manifest and read reference bindings do not match")
        if "READ_PUBLISHED_ASSET" not in reference.capabilities:
            raise ValueError("read reference lacks READ_PUBLISHED_ASSET")
        for asset in self.published_assets:
            if asset.binding_key != expected:
                raise ValueError("published asset binding does not match manifest")
        return self


class PublishedAssetV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    asset_id: str = Field(min_length=1, max_length=128)
    organization_id: str = Field(min_length=1, max_length=64)
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    adapter_pin: AdapterPinV1
    provider_asset_id: str = Field(min_length=1, max_length=2048)
    data_kind: Literal[
        "MONGODB_DOCUMENTS",
        "POSTGRESQL_ROWS",
        "REST_API_ITEMS",
        "MCP_READ_RESULTS",
        "FILE_BYTES",
    ]
    provider_version: str = Field(min_length=1, max_length=512)
    mime_type: str | None = Field(default=None, max_length=256)
    size: int | None = Field(default=None, ge=0)
    checksum: str | None = Field(default=None, max_length=512)
    etag: str | None = Field(default=None, max_length=512)
    eligibility_decision: Literal["ELIGIBLE"]
    provenance: dict[str, str]

    @property
    def binding_key(self) -> tuple[object, ...]:
        return (
            self.organization_id,
            self.source_id,
            self.config_version_id,
            self.manifest_id,
            self.manifest_version,
            self.adapter_pin,
        )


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


class EventEnvelopeV1(StrictContract):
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
    def payload_matches_event(self) -> "EventEnvelopeV1":
        if EVENT_KINDS[self.event_type] != self.payload.kind:
            raise ValueError("event type and payload kind do not match")
        return self


# Deprecated import alias. It is the same runtime type, not a second representation.
M03EventEnvelopeV1 = EventEnvelopeV1
