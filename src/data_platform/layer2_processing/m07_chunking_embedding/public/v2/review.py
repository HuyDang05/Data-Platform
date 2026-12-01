"""M07 owner-side V2 review bridge aliases."""

from typing import Literal

from data_platform.layer2_processing.m08_quality_review.public.v2 import (
    AppliedReviewReceiptV2,
    ReviewOutcomeV2,
)


class ApplyChunkReviewRequestV2(ReviewOutcomeV2):
    owner_module: Literal["L2-M07"] = "L2-M07"


__all__ = ["AppliedReviewReceiptV2", "ApplyChunkReviewRequestV2"]
