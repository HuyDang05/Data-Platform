"""Tenant-authorized exact semantic batch, page and artifact facade."""

from data_platform.layer2.semantic_enrichment.application.queries.read_semantics import (
    ReadSemantics,
)

from .batches import (
    SemanticArtifactReadRequestV1,
    SemanticArtifactReadResponseV1,
    SemanticBatchPageV1,
    SemanticBatchReadRequestV1,
    SemanticBatchReferenceV1,
)


class SemanticBatchReader:
    def __init__(self, queries: ReadSemantics) -> None:
        self._queries = queries

    def resolve(self, request: SemanticBatchReadRequestV1) -> SemanticBatchReferenceV1:
        value = self._queries.get("batches", request.organization_id, request.batch_id)
        if not isinstance(value, SemanticBatchReferenceV1):
            raise ValueError("semantic batch not found")
        if (
            value.version != request.batch_version
            or value.collection_root != request.collection_root
        ):
            raise ValueError("semantic batch binding mismatch")
        return value

    def read_page(self, request: SemanticBatchReadRequestV1) -> SemanticBatchPageV1:
        self.resolve(request)
        identity = (
            f"{request.batch_id}:{request.batch_version}:{request.view}:{request.page_number}"
        )
        value = self._queries.get("batch_pages", request.organization_id, identity)
        if not isinstance(value, SemanticBatchPageV1):
            raise ValueError("semantic batch page not found")
        if value.view != request.view or len(value.items) > request.page_size:
            raise ValueError("semantic page binding mismatch")
        return value

    def read_artifact(
        self, request: SemanticArtifactReadRequestV1
    ) -> SemanticArtifactReadResponseV1:
        reference = request.reference
        if reference.organization_id != request.organization_id:
            raise PermissionError("semantic artifact organization mismatch")
        value = self._queries.get("artifacts", request.organization_id, reference.artifact_id)
        if not isinstance(value, SemanticArtifactReadResponseV1):
            raise ValueError("semantic artifact not found")
        if value.reference != reference:
            raise ValueError("semantic artifact binding mismatch")
        return value


__all__ = ["SemanticBatchReader"]
