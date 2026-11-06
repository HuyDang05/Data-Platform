from data_platform.layer2.quality_review.ports.owners import OwnerReviewPort
from data_platform.layer2.quality_review.public.v2 import ReviewOutcomeV2


def dispatch(port: OwnerReviewPort, outcome: ReviewOutcomeV2) -> None:
    port.dispatch_outcome(outcome)


__all__ = ["dispatch"]
