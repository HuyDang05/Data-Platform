"""Trusted management V2 projections for L2-M08."""

from typing import Literal

from pydantic import Field

from data_platform.layer2.contracts.v1.common import StrictContract
from data_platform.layer2.quality_review.public.v1 import (
    ArtifactManifestV1,
    QualityReportV1,
    ReviewEffectV1,
    ReviewTaskV1,
)


class M08CapabilityProjectionV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    quality_bundle_configured: bool
    critic_execution_kind: Literal["DISABLED", "TEST_FAKE", "PRODUCTION_LIKE", "LAYER3"]
    publication_environment_kind: Literal[
        "UNCONFIGURED", "DEVELOPMENT", "PRODUCTION_LIKE", "LAYER3"
    ]
    blocking_reasons: tuple[str, ...] = ()


class ProblemDetailsV2(StrictContract):
    type: str
    title: str
    status: int = Field(ge=400, le=599)
    detail: str
    instance: str
    code: str
    retryable: bool
    incident_id: str
    current_version: int | None = None


__all__ = [
    "ArtifactManifestV1",
    "M08CapabilityProjectionV2",
    "ProblemDetailsV2",
    "QualityReportV1",
    "ReviewEffectV1",
    "ReviewTaskV1",
]
