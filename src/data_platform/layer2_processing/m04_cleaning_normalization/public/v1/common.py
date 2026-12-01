"""Shared strict primitives for the L2-M04 public boundary."""

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1


class InputKind(StrEnum):
    RAW_ENVELOPE_BATCH = "RAW_ENVELOPE_BATCH"
    RAW_ENVELOPE_COLLECTION = "RAW_ENVELOPE_COLLECTION"
    DOCUMENT_EXTRACTION_BATCH = "DOCUMENT_EXTRACTION_BATCH"


class OutputKind(StrEnum):
    NORMALIZED_RECORD = "NORMALIZED_RECORD"
    NORMALIZED_ARTIFACT = "NORMALIZED_ARTIFACT"


class Completeness(StrEnum):
    COMPLETE = "COMPLETE"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class SourceBindingV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    reference_id: UUID
    asset_id: str = Field(min_length=1, max_length=128)


class PolicyBindingV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    normalization_policy_id: str = Field(min_length=1, max_length=128)
    normalization_policy_version: str = Field(min_length=1, max_length=64)
    normalization_policy_checksum: Sha256
    mapping_policy_id: str = Field(min_length=1, max_length=128)
    mapping_policy_version: str = Field(min_length=1, max_length=64)
    mapping_policy_checksum: Sha256
    canonicalization_version: Literal["L2-M04-CANONICAL-JSON-V1"] = "L2-M04-CANONICAL-JSON-V1"
    binding_digest: Sha256


class NormalizationInputBindingV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    input_kind: InputKind
    artifact: ImmutableArtifactReferenceV1
    source: SourceBindingV1
    upstream_batch_checksum: Sha256
    document_version_id: Sha256 | None = None
    parser_lineage_root: Sha256 | None = None
    input_binding_digest: Sha256

    @model_validator(mode="after")
    def exact_kind(self) -> "NormalizationInputBindingV1":
        if self.artifact.artifact_kind != self.input_kind.value:
            raise ValueError("artifact kind and input kind differ")
        if self.artifact.checksum_sha256 != self.upstream_batch_checksum:
            raise ValueError("artifact and upstream checksum differ")
        if self.input_kind == InputKind.DOCUMENT_EXTRACTION_BATCH:
            if self.document_version_id is None or self.parser_lineage_root is None:
                raise ValueError("document input requires document and parser lineage identity")
        elif self.document_version_id is not None or self.parser_lineage_root is not None:
            raise ValueError("raw input cannot carry document identity")
        return self


__all__ = [
    "Completeness",
    "InputKind",
    "NormalizationInputBindingV1",
    "OutputKind",
    "PolicyBindingV1",
    "SourceBindingV1",
]
