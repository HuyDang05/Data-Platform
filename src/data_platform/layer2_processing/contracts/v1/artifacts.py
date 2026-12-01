"""Layer 2 to Layer 3 development-boundary contracts."""

from __future__ import annotations

from hashlib import sha256
from typing import Literal

from pydantic import Field, model_validator

from data_platform.layer2_processing.contracts.v1.common import (
    ProcessingContextV1,
    Sha256,
    StrictContract,
)
from data_platform.layer2_processing.contracts.v1.references import (
    ImmutableArtifactReferenceV1,
    ProvenanceReferenceV1,
)


def artifact_idempotency_key(organization_id: str, artifact: ImmutableArtifactReferenceV1) -> str:
    material = (
        f"layer2-artifact-v1\n{organization_id}\n{artifact.artifact_id}\n"
        f"{artifact.artifact_version}\n{artifact.checksum_sha256}"
    )
    return sha256(material.encode("utf-8")).hexdigest()


class StageArtifactRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    context: ProcessingContextV1
    artifact: ImmutableArtifactReferenceV1
    provenance: ProvenanceReferenceV1
    media_type: str = Field(min_length=1, max_length=255)
    size_bytes: int = Field(ge=0)
    idempotency_key: Sha256

    @model_validator(mode="after")
    def deterministic_key(self) -> StageArtifactRequestV1:
        if self.idempotency_key != artifact_idempotency_key(
            self.context.organization_id, self.artifact
        ):
            raise ValueError("idempotency_key does not match the immutable artifact identity")
        return self


class CommitArtifactRequestV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    context: ProcessingContextV1
    artifact: ImmutableArtifactReferenceV1
    stage_receipt_id: Sha256
    idempotency_key: Sha256

    @model_validator(mode="after")
    def deterministic_key(self) -> CommitArtifactRequestV1:
        if self.idempotency_key != artifact_idempotency_key(
            self.context.organization_id, self.artifact
        ):
            raise ValueError("idempotency_key does not match the immutable artifact identity")
        return self


class ArtifactReceiptV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    receipt_id: Sha256
    state: Literal["STAGED", "COMMITTED"]
    organization_id: str = Field(min_length=1, max_length=64)
    artifact: ImmutableArtifactReferenceV1
    idempotency_key: Sha256
    storage_uri: str = Field(min_length=1, max_length=2048)


__all__ = [
    "ArtifactReceiptV1",
    "CommitArtifactRequestV1",
    "StageArtifactRequestV1",
    "artifact_idempotency_key",
]
