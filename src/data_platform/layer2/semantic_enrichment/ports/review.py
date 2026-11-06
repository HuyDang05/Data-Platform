"""M08 review intake/outcome boundary."""

from typing import Protocol

from data_platform.layer2.quality_review.public.v1 import (
    AppliedReviewReceiptV1,
    ReviewOutcomeV1,
    ReviewRequirementV1,
)


class ReviewPort(Protocol):
    def submit(self, requirement: ReviewRequirementV1) -> None: ...
    def get_outcome(self, organization_id: str, requirement_id: str) -> ReviewOutcomeV1 | None: ...
    def record_receipt(self, receipt: AppliedReviewReceiptV1) -> None: ...


__all__ = ["ReviewPort"]
