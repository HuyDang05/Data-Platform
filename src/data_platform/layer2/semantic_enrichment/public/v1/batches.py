"""Sealed semantic collection and exact read contracts."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Literal, Protocol, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from .artifacts import SemanticArtifactV1
from .common import SemanticArtifactKind, Sha256, StrictContract


class ExactSemanticArtifactRefV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    artifact_id: str = Field(min_length=1, max_length=128)
    logical_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    artifact_kind: SemanticArtifactKind
    schema_version: Literal["1.0"] = "1.0"
    checksum: Sha256
    disposition: Literal["ACCEPTED", "REVIEW_REQUIRED", "REJECTED", "SUPERSEDED"]
    acceptance_basis: Literal["MACHINE", "HUMAN_REVIEWED"] | None = None

    @model_validator(mode="after")
    def accepted_basis_matches_disposition(self) -> Self:
        if self.disposition != "ACCEPTED" and self.acceptance_basis is not None:
            raise ValueError("non-accepted semantic artifacts cannot claim acceptance")
        return self


class DispositionCountsV1(StrictContract):
    accepted: int = Field(ge=0)
    review_required: int = Field(ge=0)
    rejected: int = Field(ge=0)

    @property
    def total(self) -> int:
        return self.accepted + self.review_required + self.rejected


class SemanticBatchReferenceV1(StrictContract):
    contract: Literal["data-platform.l2.m06.semantic-batch-reference.v1"] = (
        "data-platform.l2.m06.semantic-batch-reference.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1)
    run_id: UUID
    step_id: UUID
    generation: int = Field(ge=0)
    state: Literal["SEALED"] = "SEALED"
    page_count: int = Field(ge=1)
    artifact_count: int = Field(ge=0)
    counts: DispositionCountsV1
    collection_root: Sha256
    input_root: Sha256
    context_root: Sha256
    policy_root: Sha256
    schema_root: Sha256
    profile_digest: Sha256 | None = None
    sealed_at: datetime

    @field_validator("sealed_at")
    @classmethod
    def normalize_sealed_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("sealed_at must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def counts_match(self) -> Self:
        if self.counts.total != self.artifact_count:
            raise ValueError("disposition counts must equal artifact_count")
        return self


class SemanticBatchReadRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M07", "L2-M08", "L3-M01", "L3-M03", "L3-M04", "L5-MANAGEMENT"]
    batch_id: str = Field(min_length=1, max_length=128)
    batch_version: int = Field(ge=1)
    collection_root: Sha256
    view: Literal["ALL", "ACCEPTED_ONLY"] = "ACCEPTED_ONLY"
    page_number: int = Field(default=1, ge=1)
    page_size: int = Field(default=100, ge=1, le=500)

    @model_validator(mode="after")
    def curated_materializer_reads_only_accepted(self) -> Self:
        if self.consumer_module in {"L3-M01", "L3-M03", "L3-M04"} and self.view != "ACCEPTED_ONLY":
            raise ValueError(f"{self.consumer_module} may read only ACCEPTED semantic artifacts")
        return self


class SemanticBatchPageV1(StrictContract):
    contract: Literal["data-platform.l2.m06.semantic-batch-page.v1"] = (
        "data-platform.l2.m06.semantic-batch-page.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_id: str = Field(min_length=1, max_length=128)
    batch_version: int = Field(ge=1)
    page_number: int = Field(ge=1)
    view: Literal["ALL", "ACCEPTED_ONLY"]
    items: tuple[ExactSemanticArtifactRefV1, ...] = Field(max_length=500)
    next_page_number: int | None = Field(default=None, ge=2)
    page_root: Sha256

    @model_validator(mode="after")
    def valid_items(self) -> Self:
        if any(item.organization_id != self.organization_id for item in self.items):
            raise ValueError("semantic page organization mismatch")
        if self.view == "ACCEPTED_ONLY" and any(
            item.disposition != "ACCEPTED" for item in self.items
        ):
            raise ValueError("accepted-only view cannot contain non-accepted artifacts")
        return self


class SemanticArtifactReadRequestV1(StrictContract):
    organization_id: str = Field(min_length=1, max_length=64)
    reference: ExactSemanticArtifactRefV1


class SemanticArtifactReadResponseV1(StrictContract):
    contract: Literal["data-platform.l2.m06.semantic-artifact-read-response.v1"] = (
        "data-platform.l2.m06.semantic-artifact-read-response.v1"
    )
    reference: ExactSemanticArtifactRefV1
    artifact: SemanticArtifactV1

    @model_validator(mode="after")
    def exact_accepted_artifact(self) -> Self:
        artifact = self.artifact
        if self.reference.organization_id != artifact.organization_id:
            raise ValueError("semantic artifact response organization mismatch")
        if self.reference.artifact_id != artifact.artifact_id:
            raise ValueError("semantic artifact response identity mismatch")
        if self.reference.checksum != artifact.artifact_checksum:
            raise ValueError("semantic artifact response checksum mismatch")
        if self.reference.disposition != artifact.disposition.state:
            raise ValueError("semantic artifact response disposition mismatch")
        return self


class SemanticArtifactLookupRequestV1(StrictContract):
    """Exact lookup of one M08-published semantic artifact by identity and checksum.

    M08 manifests carry only ``artifact_id``/``checksum``; Layer 3 consumers use this instead of
    rebuilding the full reference. Only ACCEPTED artifacts are ever returned.
    """

    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L3-M01", "L3-M03", "L3-M04"]
    artifact_id: str = Field(min_length=1, max_length=128)
    checksum: Sha256


class SemanticArtifactLookupV1(Protocol):
    def lookup_artifact(
        self, request: SemanticArtifactLookupRequestV1
    ) -> SemanticArtifactReadResponseV1: ...

    def read_payloads(
        self, organization_id: str, payload_checksums: Sequence[str]
    ) -> dict[str, Any]: ...


class SemanticBatchReaderV1(Protocol):
    def resolve(self, request: SemanticBatchReadRequestV1) -> SemanticBatchReferenceV1: ...

    def read_page(self, request: SemanticBatchReadRequestV1) -> SemanticBatchPageV1: ...

    def read_artifact(
        self, request: SemanticArtifactReadRequestV1
    ) -> SemanticArtifactReadResponseV1: ...


__all__ = [
    "DispositionCountsV1",
    "ExactSemanticArtifactRefV1",
    "SemanticArtifactLookupRequestV1",
    "SemanticArtifactLookupV1",
    "SemanticArtifactReadRequestV1",
    "SemanticArtifactReadResponseV1",
    "SemanticBatchPageV1",
    "SemanticBatchReadRequestV1",
    "SemanticBatchReaderV1",
    "SemanticBatchReferenceV1",
]
