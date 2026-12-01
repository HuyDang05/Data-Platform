from collections.abc import Callable

from data_platform.layer2_processing.m08_quality_review.public.v2 import (
    AppliedReviewReceiptV2,
    ReviewOutcomeV2,
)

OwnerHandler = Callable[[ReviewOutcomeV2], AppliedReviewReceiptV2]


class OwnerReviewAdapter:
    """Route exact V2 commands to explicitly supplied public owner handlers."""

    def __init__(self, handlers: dict[str, OwnerHandler] | None = None) -> None:
        self._handlers = dict(handlers or {})
        self.receipts: dict[tuple[str, str], AppliedReviewReceiptV2] = {}

    def dispatch_outcome(self, outcome: ReviewOutcomeV2) -> None:
        key = (outcome.organization_id, outcome.outcome_id)
        if key in self.receipts:
            return
        handler = self._handlers.get(outcome.owner_module)
        if handler is None:
            raise RuntimeError(f"{outcome.owner_module} review handler is not configured")
        receipt = handler(outcome)
        if (
            receipt.organization_id != outcome.organization_id
            or receipt.owner_module != outcome.owner_module
            or receipt.outcome_id != outcome.outcome_id
        ):
            raise ValueError("owner receipt binding mismatch")
        self.receipts[key] = receipt

    def get_applied_receipt(
        self, organization_id: str, outcome_id: str
    ) -> AppliedReviewReceiptV2 | None:
        return self.receipts.get((organization_id, outcome_id))


__all__ = ["OwnerHandler", "OwnerReviewAdapter"]
