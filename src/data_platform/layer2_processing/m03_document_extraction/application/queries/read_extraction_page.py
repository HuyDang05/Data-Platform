"""Authorized complete-only extraction page retrieval."""

from typing import Protocol

from data_platform.layer2_processing.m03_document_extraction.application.authorization import (
    require_consumer,
    require_organization,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionPageV1,
)


class SealedPageProjection(Protocol):
    def read_sealed_page(
        self, request: DocumentExtractionBatchReadRequestV1
    ) -> DocumentExtractionPageV1 | None: ...


class ReadExtractionPage:
    def __init__(self, projection: SealedPageProjection) -> None:
        self._projection = projection

    def __call__(self, request: DocumentExtractionBatchReadRequestV1) -> DocumentExtractionPageV1:
        require_consumer(request.consumer_module)
        page = self._projection.read_sealed_page(request)
        if page is None:
            require_organization(request.organization_id, "")
            raise RuntimeError("unreachable authorization guard")
        require_organization(request.organization_id, page.organization_id)
        if page.artifact_checksum != request.artifact_checksum:
            raise ValueError("sealed root checksum mismatch")
        return page


__all__ = ["ReadExtractionPage", "SealedPageProjection"]
