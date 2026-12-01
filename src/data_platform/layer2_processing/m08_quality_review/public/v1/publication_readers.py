from typing import Literal
from uuid import UUID

from pydantic import Field

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2_processing.m08_quality_review.application.queries.read_publication import (
    serving_eligible,
)

from .common import ExactRefV1


class PublishedManifestBindingV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    root_run_id: UUID
    generation: int = Field(ge=0)
    manifest_ref: ExactRefV1
    publication_key: Sha256
    receipt_set_root: Sha256
    receipt_count: int = Field(ge=1)
    completeness: Literal["COMPLETE", "PARTIAL"]
    lifecycle: Literal["PUBLISHED"] = "PUBLISHED"


class PublicationReaderV1:
    def is_serving_eligible(self, manifest: object, revocation: object | None = None) -> bool:
        return serving_eligible(manifest, revocation)  # type: ignore[arg-type]


__all__ = ["PublicationReaderV1", "PublishedManifestBindingV1"]
