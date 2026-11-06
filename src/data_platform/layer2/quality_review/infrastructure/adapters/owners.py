from data_platform.layer2.quality_review.public.v2 import AppliedReviewReceiptV2, ReviewOutcomeV2


class OwnerReviewAdapter:
    def __init__(self) -> None:
        self.outcomes: dict[tuple[str, str], ReviewOutcomeV2] = {}
        self.receipts: dict[tuple[str, str], AppliedReviewReceiptV2] = {}

    def dispatch_outcome(self, outcome: ReviewOutcomeV2) -> None:
        self.outcomes.setdefault((outcome.organization_id, outcome.outcome_id), outcome)

    def get_applied_receipt(
        self, organization_id: str, outcome_id: str
    ) -> AppliedReviewReceiptV2 | None:
        return self.receipts.get((organization_id, outcome_id))


__all__ = ["OwnerReviewAdapter"]
