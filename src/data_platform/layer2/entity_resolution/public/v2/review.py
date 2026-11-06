"""M05 owner-side review application contracts."""

from typing import Literal, Self

from pydantic import Field, model_validator

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract
from data_platform.layer2.quality_review.public.v1 import (
    AppliedReviewReceiptV1,
    ReviewOutcomeV1,
)
from data_platform.layer2.quality_review.public.v2 import (
    AppliedReviewReceiptV2,
    ReviewOutcomeV2,
)


class ApplyEntityReviewRequestV2(StrictContract):
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["APPLY_ENTITY_REVIEW"] = "APPLY_ENTITY_REVIEW"
    organization_id: str = Field(min_length=1, max_length=64)
    outcome: ReviewOutcomeV1
    expected_entity_root: Sha256

    @model_validator(mode="after")
    def valid_owner_and_tenant(self) -> Self:
        if self.outcome.organization_id != self.organization_id:
            raise ValueError("review outcome organization mismatch")
        if self.outcome.target.owner != "L2-M05":
            raise ValueError("M05 may apply only M05-owned review outcomes")
        return self


class ApplyEntityReviewRequestV3(ReviewOutcomeV2):
    """Exact V2 M08 bridge, separately versioned from the existing request wrapper."""

    owner_module: Literal["L2-M05"] = "L2-M05"


__all__ = [
    "AppliedReviewReceiptV1",
    "AppliedReviewReceiptV2",
    "ApplyEntityReviewRequestV2",
    "ApplyEntityReviewRequestV3",
]
