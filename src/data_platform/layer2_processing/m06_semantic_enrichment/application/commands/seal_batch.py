"""Seal exact semantic pages after terminal-count verification."""

from datetime import datetime
from uuid import UUID

from data_platform.layer2_processing.m06_semantic_enrichment.domain.canonicalization import (
    collection_root,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    DispositionCountsV1,
    ExactSemanticArtifactRefV1,
    SemanticBatchReferenceV1,
)


class SealBatch:
    def __call__(
        self,
        *,
        organization_id: str,
        batch_id: str,
        run_id: UUID,
        step_id: UUID,
        generation: int,
        input_root: str,
        context_root: str,
        policy_root: str,
        schema_root: str,
        profile_digest: str | None,
        pages: tuple[tuple[ExactSemanticArtifactRefV1, ...], ...],
        sealed_at: datetime,
    ) -> SemanticBatchReferenceV1:
        if not pages:
            raise ValueError("sealed batch requires at least one page")
        if any(len(page) > 500 for page in pages):
            raise ValueError("semantic page exceeds 500 items")
        items = tuple(item for page in pages for item in page)
        if any(item.organization_id != organization_id for item in items):
            raise ValueError("semantic batch organization mismatch")
        counts = DispositionCountsV1(
            accepted=sum(item.disposition == "ACCEPTED" for item in items),
            review_required=sum(item.disposition == "REVIEW_REQUIRED" for item in items),
            rejected=sum(item.disposition == "REJECTED" for item in items),
        )
        roots = tuple(
            collection_root("semantic-page", tuple(item.checksum for item in page))
            for page in pages
        )
        return SemanticBatchReferenceV1(
            organization_id=organization_id,
            batch_id=batch_id,
            version=1,
            run_id=run_id,
            step_id=step_id,
            generation=generation,
            page_count=len(pages),
            artifact_count=len(items),
            counts=counts,
            collection_root=collection_root("semantic-batch", roots),
            input_root=input_root,
            context_root=context_root,
            policy_root=policy_root,
            schema_root=schema_root,
            profile_digest=profile_digest,
            sealed_at=sealed_at,
        )


__all__ = ["SealBatch"]
