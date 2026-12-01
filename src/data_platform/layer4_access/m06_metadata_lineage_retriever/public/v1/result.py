"""DRAFT V1 normalized metadata and lineage result contract."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .common import Classification, SafeErrorV1, Sha256, StrictContract, Text, VersionedRefV1
from .execution import ClaimKind


class ExactRefV1(StrictContract):
    kind: Text
    public_id: Text
    version: int = Field(ge=1)
    checksum: Sha256


class AvailabilityValueV1(StrictContract):
    availability: Literal["PRESENT", "NOT_PROVIDED", "NOT_APPLICABLE"]
    value: str | None = Field(default=None, max_length=1024)

    @model_validator(mode="after")
    def coherent_availability(self) -> Self:
        if (self.availability == "PRESENT") != (self.value is not None):
            raise ValueError("only PRESENT availability has a value")
        return self


class SourceLocatorV1(StrictContract):
    source_kind: Literal["PDF", "GOOGLE_DRIVE", "MONGODB", "OTHER"]
    document_id: AvailabilityValueV1
    page: AvailabilityValueV1
    line: AvailabilityValueV1
    span: AvailabilityValueV1
    citation_map_ref: AvailabilityValueV1
    file_id: AvailabilityValueV1
    revision: AvailabilityValueV1
    collection: AvailabilityValueV1
    document_key: AvailabilityValueV1


class VerifiedLineageNodeV1(StrictContract):
    reference: ExactRefV1
    state: Literal["VERIFIED", "PARTIAL", "MISSING", "REVOKED"]
    producer_ref: VersionedRefV1
    classification: Classification


class VerifiedLineageEdgeV1(StrictContract):
    edge_id: Text
    kind: Text
    from_ref: ExactRefV1
    to_ref: ExactRefV1
    checksum: Sha256
    state: Literal["VERIFIED", "BROKEN", "REVOKED"]
    required: bool
    missing_reason: str | None = Field(default=None, max_length=128)


class EvidenceChainV1(StrictContract):
    chain_id: Text
    anchor: ExactRefV1
    claim_kind: ClaimKind
    completeness: Literal["COMPLETE", "PARTIAL", "MISSING"]
    rule_profile_ref: VersionedRefV1
    nodes: tuple[VerifiedLineageNodeV1, ...] = Field(default=(), max_length=100)
    edges: tuple[VerifiedLineageEdgeV1, ...] = Field(default=(), max_length=100)
    locator: SourceLocatorV1 | None
    missing_link_codes: tuple[str, ...] = Field(default=(), max_length=100)
    m07_instruction: Literal[
        "USE_COMPLETE_SUPPORT", "USE_PARTIAL_TRACE", "DO_NOT_SUPPORT_ASSERTION"
    ]

    @model_validator(mode="after")
    def coherent_completeness(self) -> Self:
        expected = {
            "COMPLETE": "USE_COMPLETE_SUPPORT",
            "PARTIAL": "USE_PARTIAL_TRACE",
            "MISSING": "DO_NOT_SUPPORT_ASSERTION",
        }[self.completeness]
        if self.m07_instruction != expected:
            raise ValueError("M07 instruction disagrees with completeness")
        if self.completeness == "COMPLETE" and self.missing_link_codes:
            raise ValueError("complete chain cannot have gaps")
        return self


class CatalogMetadataItemV1(StrictContract):
    object_ref: ExactRefV1
    organization_id: Text
    scope_key: Text
    manifest_ref: ExactRefV1
    artifact_ref: ExactRefV1
    producer_ref: VersionedRefV1
    classification: Classification
    completeness: Literal["COMPLETE", "PARTIAL"]
    safe_metadata: dict[str, str | int | float | bool | None] = Field(
        default_factory=dict, max_length=32
    )

    @model_validator(mode="after")
    def safe_metadata_values(self) -> Self:
        if any(
            isinstance(value, (dict, list, tuple, set)) for value in self.safe_metadata.values()
        ):
            raise ValueError("catalog metadata must be scalar")
        return self


ResultStatus = Literal[
    "SUCCEEDED_COMPLETE",
    "SUCCEEDED_PARTIAL",
    "NOT_FOUND",
    "DENIED",
    "POLICY_FILTER_UNSUPPORTED",
    "SNAPSHOT_MISMATCH",
    "STALE_PIN",
    "REVOKED",
    "RECEIPT_NOT_COMPLETED",
    "REFERENCE_MISSING",
    "CHECKSUM_MISMATCH",
    "STORE_UNAVAILABLE",
    "DEADLINE_EXCEEDED",
    "BUDGET_EXHAUSTED",
]


class MetadataLineageResultV1(StrictContract):
    contract: Literal["data-platform.l4.m06.metadata-lineage-result.v1"] = (
        "data-platform.l4.m06.metadata-lineage-result.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    plan_id: Text
    step_id: Text
    operation: Literal["TRACE_LINEAGE", "READ_CATALOG"]
    status: ResultStatus
    policy_ref: VersionedRefV1
    binding_ref: Text
    catalog_items: tuple[CatalogMetadataItemV1, ...] = Field(default=(), max_length=100)
    chains: tuple[EvidenceChainV1, ...] = Field(default=(), max_length=100)
    next_cursor: str | None = Field(default=None, min_length=1, max_length=4096)
    warning_code: str | None = Field(default=None, pattern=r"^L4-M06-[A-Z0-9-]+$", max_length=128)
    safe_error: SafeErrorV1 | None
    attempt_count: int = Field(ge=0, le=3)
    port_call_count: int = Field(ge=0, le=3)
    page_count: int = Field(ge=0, le=1)

    @model_validator(mode="after")
    def coherent_result(self) -> Self:
        success = self.status in {"SUCCEEDED_COMPLETE", "SUCCEEDED_PARTIAL"}
        if self.next_cursor is not None:
            raise ValueError("cursor is disabled in the initial profile")
        if self.operation == "TRACE_LINEAGE" and self.catalog_items:
            raise ValueError("lineage result cannot contain catalog items")
        if self.operation == "READ_CATALOG" and self.chains:
            raise ValueError("catalog result cannot contain chains")
        if success and self.safe_error is not None:
            raise ValueError("success cannot contain an error")
        if not success and self.safe_error is None:
            raise ValueError("failure requires a safe error")
        if self.page_count > self.port_call_count:
            raise ValueError("result counters are incoherent")
        return self


__all__ = [name for name in globals() if name.endswith("V1")]
