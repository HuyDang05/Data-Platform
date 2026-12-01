from typing import Protocol

from data_platform.layer2_processing.m08_quality_review.public.v2 import (
    AppliedReviewReceiptV2,
    ReviewOutcomeV2,
)


class OwnerReviewPort(Protocol):
    def dispatch_outcome(self, outcome: ReviewOutcomeV2) -> None: ...
    def get_applied_receipt(
        self, organization_id: str, outcome_id: str
    ) -> AppliedReviewReceiptV2 | None: ...


__all__ = ["OwnerReviewPort"]
