"""Application-only runtime facade for M06 commands and review outcomes."""

from collections.abc import Callable

from data_platform.layer2.quality_review.public.v1 import AppliedReviewReceiptV1
from data_platform.layer2.semantic_enrichment.application.models import WorkResult

from .runtime import ApplySemanticReviewRequestV1, SemanticStepCommandV1


class SemanticRuntimeService:
    def __init__(
        self,
        consume: Callable[[SemanticStepCommandV1], WorkResult],
        apply_review: Callable[[ApplySemanticReviewRequestV1], AppliedReviewReceiptV1],
    ) -> None:
        self._consume, self._apply_review = consume, apply_review

    def consume(self, command: SemanticStepCommandV1) -> WorkResult:
        return self._consume(command)

    def apply_review(self, request: ApplySemanticReviewRequestV1) -> AppliedReviewReceiptV1:
        return self._apply_review(request)


__all__ = ["SemanticRuntimeService"]
