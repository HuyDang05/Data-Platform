"""Durable, exact evidence locator contracts."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2.processing_workflow.public.v2.references import ExactRefV1


class EvidenceSupportRole(StrEnum):
    PRIMARY = "PRIMARY"
    CORROBORATING = "CORROBORATING"
    CONTRADICTING = "CONTRADICTING"
    CONTEXT = "CONTEXT"


class RecordEvidenceLocatorV1(StrictContract):
    locator_kind: Literal["RECORD"] = "RECORD"
    source_path: str = Field(min_length=1, max_length=512)


class DocumentEvidenceLocatorV1(StrictContract):
    locator_kind: Literal["DOCUMENT"] = "DOCUMENT"
    source_element_id: str = Field(min_length=1, max_length=128)
    citation_id: str | None = Field(default=None, min_length=1, max_length=128)
    codepoint_start: int | None = Field(default=None, ge=0)
    codepoint_end: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def valid_codepoint_range(self) -> Self:
        if (self.codepoint_start is None) != (self.codepoint_end is None):
            raise ValueError("code-point offsets must be provided together")
        if (
            self.codepoint_start is not None
            and self.codepoint_end is not None
            and self.codepoint_end <= self.codepoint_start
        ):
            raise ValueError("codepoint_end must be greater than codepoint_start")
        return self


EvidenceLocatorV1 = Annotated[
    RecordEvidenceLocatorV1 | DocumentEvidenceLocatorV1,
    Field(discriminator="locator_kind"),
]


class EvidenceSliceV1(StrictContract):
    contract: Literal["data-platform.l2.evidence-slice.v1"] = "data-platform.l2.evidence-slice.v1"
    organization_id: str = Field(min_length=1, max_length=64)
    evidence_id: str = Field(min_length=1, max_length=128)
    source_reference: ExactRefV1
    support_role: EvidenceSupportRole
    locator: EvidenceLocatorV1
    slice_checksum: Sha256

    @model_validator(mode="after")
    def tenant_matches(self) -> Self:
        if self.source_reference.organization_id != self.organization_id:
            raise ValueError("evidence source organization mismatch")
        return self


class EvidenceReadRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["READ_EVIDENCE"] = "READ_EVIDENCE"
    organization_id: str = Field(min_length=1, max_length=64)
    consumer_module: Literal["L2-M06", "L2-M07", "L2-M08", "L3-M01"]
    evidence_refs: tuple[ExactRefV1, ...] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def tenants_match(self) -> Self:
        if any(ref.organization_id != self.organization_id for ref in self.evidence_refs):
            raise ValueError("evidence reference organization mismatch")
        return self


class EvidenceReadResponseV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    message_type: Literal["EVIDENCE_RESPONSE"] = "EVIDENCE_RESPONSE"
    organization_id: str = Field(min_length=1, max_length=64)
    slices: tuple[EvidenceSliceV1, ...] = Field(max_length=100)
    response_root: Sha256


__all__ = [
    "DocumentEvidenceLocatorV1",
    "EvidenceLocatorV1",
    "EvidenceReadRequestV1",
    "EvidenceReadResponseV1",
    "EvidenceSliceV1",
    "EvidenceSupportRole",
    "RecordEvidenceLocatorV1",
]
