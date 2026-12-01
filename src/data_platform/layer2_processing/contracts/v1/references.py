"""Immutable artifact/provenance references; payload bytes are deliberately excluded."""

from typing import Literal
from uuid import UUID

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract


class ImmutableArtifactReferenceV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    artifact_id: UUID
    artifact_kind: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,63}$")
    artifact_version: int = Field(ge=1)
    checksum_sha256: Sha256


class EvidenceReferenceV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    evidence_id: UUID
    evidence_kind: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,63}$")
    checksum_sha256: Sha256
    uri: str = Field(min_length=1, max_length=2048)


class ProvenanceReferenceV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    source_artifacts: tuple[ImmutableArtifactReferenceV1, ...] = Field(min_length=1)
    evidence: tuple[EvidenceReferenceV1, ...] = ()


__all__ = ["EvidenceReferenceV1", "ImmutableArtifactReferenceV1", "ProvenanceReferenceV1"]
