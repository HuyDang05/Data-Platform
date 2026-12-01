"""Resolve a generic M01 artifact through an M03-owned sealed reference projection."""

from typing import Protocol

from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentExtractionBatchReferenceV1,
    DocumentExtractionBatchResolveRequestV1,
)


class ExtractionReferenceProjection(Protocol):
    def resolve_sealed_reference(
        self, request: DocumentExtractionBatchResolveRequestV1
    ) -> DocumentExtractionBatchReferenceV1 | None: ...


class ResolveExtractionBatchReference:
    def __init__(self, projection: ExtractionReferenceProjection) -> None:
        self._projection = projection

    def __call__(
        self, request: DocumentExtractionBatchResolveRequestV1
    ) -> DocumentExtractionBatchReferenceV1:
        reference = self._projection.resolve_sealed_reference(request)
        if reference is None or reference.organization_id != request.organization_id:
            raise ValueError("L2-M03-NOT-FOUND")
        if reference.artifact != request.artifact:
            raise ValueError("L2-M03-NOT-FOUND")
        return reference


__all__ = ["ExtractionReferenceProjection", "ResolveExtractionBatchReference"]
