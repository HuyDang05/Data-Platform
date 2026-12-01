"""Complete-only public projections for sealed M03 roots."""

from collections.abc import Callable

from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionPageV1,
)


class SealedDocumentProjection:
    def __init__(
        self,
        loader: Callable[[DocumentExtractionBatchReadRequestV1], DocumentExtractionPageV1 | None],
    ) -> None:
        self._loader = loader

    def read_sealed_page(
        self, request: DocumentExtractionBatchReadRequestV1
    ) -> DocumentExtractionPageV1 | None:
        page = self._loader(request)
        if page is None or page.complete_document is not True:
            return None
        if (
            page.organization_id != request.organization_id
            or page.artifact_id != request.artifact_id
            or page.artifact_checksum != request.artifact_checksum
            or page.document_version_id != request.document_version_id
        ):
            return None
        return page


__all__ = ["SealedDocumentProjection"]
