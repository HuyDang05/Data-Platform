"""M06 exact V2 review apply/query bridge."""

from data_platform.layer2.quality_review.public.v2 import AppliedReviewReceiptV2, ReviewOutcomeV2


class SemanticReviewBridgeV2:
    def __init__(self) -> None:
        self.receipts: dict[tuple[str, str], AppliedReviewReceiptV2] = {}

    def query(self, organization_id: str, outcome_id: str) -> AppliedReviewReceiptV2 | None:
        return self.receipts.get((organization_id, outcome_id))

    def remember(
        self, outcome: ReviewOutcomeV2, receipt: AppliedReviewReceiptV2
    ) -> AppliedReviewReceiptV2:
        if outcome.owner_module != "L2-M06" or receipt.outcome_id != outcome.outcome_id:
            raise ValueError("semantic review binding mismatch")
        self.receipts[(outcome.organization_id, outcome.outcome_id)] = receipt
        return receipt


__all__ = ["SemanticReviewBridgeV2"]
