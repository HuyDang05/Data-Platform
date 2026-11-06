"""M06 owner-side V2 review bridge aliases."""

from typing import Literal

from data_platform.layer2.quality_review.public.v2 import AppliedReviewReceiptV2, ReviewOutcomeV2


class ApplySemanticReviewRequestV2(ReviewOutcomeV2):
    owner_module: Literal["L2-M06"] = "L2-M06"


__all__ = ["AppliedReviewReceiptV2", "ApplySemanticReviewRequestV2"]
