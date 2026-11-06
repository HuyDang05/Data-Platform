"""Thin worker entry points calling only the public M06 application facade."""

from data_platform.layer2.semantic_enrichment.public.v1 import (
    ApplySemanticReviewRequestV1,
    SemanticStepCommandV1,
)
from data_platform.layer2.semantic_enrichment.public.v1.service import SemanticRuntimeService


class SemanticTasks:
    def __init__(self, service: SemanticRuntimeService) -> None:
        self._service = service

    def consume(self, payload: dict[str, object]) -> object:
        return self._service.consume(SemanticStepCommandV1.model_validate(payload))

    def apply_review(self, payload: dict[str, object]) -> object:
        return self._service.apply_review(ApplySemanticReviewRequestV1.model_validate(payload))


__all__ = ["SemanticTasks"]
