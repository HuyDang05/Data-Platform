"""Bounded reference-only M08 event envelope."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract

ManifestEventTypeV1 = Literal[
    "layer2.artifact-manifest.published.v1",
    "layer2.artifact-manifest.superseded.v1",
    "layer2.artifact-manifest.revoked.v1",
]


def normalize_manifest_event_type(event_type: str) -> str:
    """Normalize the one historical M08 spelling at the public boundary."""
    if event_type == "layer2.m08.manifest.published.v1":
        return "layer2.artifact-manifest.published.v1"
    return event_type


class M08EventEnvelopeV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    event_id: UUID
    event_type: Literal[
        "layer2.review.required.v1",
        "layer2.review.decision-accepted.v1",
        "layer2.review.outcome-applied.v1",
        "layer2.review.reevaluation-ready.v1",
        "layer2.review.wait-set-resolved.v1",
        "layer2.rework.requested.v1",
        "layer2.quality.evaluated.v1",
        "layer2.artifact-manifest.published.v1",
        "layer2.artifact-manifest.superseded.v1",
        "layer2.artifact-manifest.revoked.v1",
        "layer2.m08.manifest.published.v1",
        "layer2.publication.completed.v1",
    ]
    organization_id: str = Field(min_length=1, max_length=64)
    aggregate_id: str = Field(min_length=1, max_length=256)
    aggregate_version: int = Field(ge=1)
    occurred_at: datetime
    correlation_id: str = Field(min_length=1, max_length=128)
    causation_id: str = Field(min_length=1, max_length=128)
    payload_ref: str = Field(min_length=1, max_length=1024)
    payload_checksum: Sha256


__all__ = ["M08EventEnvelopeV1", "ManifestEventTypeV1", "normalize_manifest_event_type"]
