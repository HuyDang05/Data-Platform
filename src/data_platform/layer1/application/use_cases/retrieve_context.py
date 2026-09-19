"""Synchronous retrieve-context: lexical search, persist RetrievalRun + ContextPackage."""

from __future__ import annotations

from uuid import UUID, uuid4

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.embedding_index import EmbeddingIndex
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.contracts.v4.context import (
    ContextPackage,
    EvidenceReference,
    HeadingBlockLocation,
    PdfLocation,
    RetrievalScores,
    RetrieveContextRequest,
    StructuredPathLocation,
    TextRangeLocation,
)
from data_platform.layer1.contracts.v4.context import (
    ExpandedTerm as WireExpandedTerm,
)
from data_platform.layer1.domain.access import apply_access_filter
from data_platform.layer1.domain.citation import (
    EXCERPT_LIMIT,
    CitationLocation,
    LocationKind,
    bound_excerpt,
    parse_chunk_location,
)
from data_platform.layer1.domain.document_index import DocumentChunk
from data_platform.layer1.domain.retrieval import (
    DEFAULT_TOP_K,
    MIN_SCORE,
    NO_RESULT_CODE,
    LexicalHit,
    RetrievalMethod,
    RetrievalStatus,
    build_retrieval_query,
    decide_retrieval,
    score_chunk,
)
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock


class RetrieveContext:
    def __init__(
        self,
        repository: CatalogRepository,
        embeddings: EmbeddingIndex,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._embeddings = embeddings
        self._clock = clock

    def execute(
        self,
        body: RetrieveContextRequest,
        *,
        context: AccessContext,
    ) -> ContextPackage:
        now = self._clock.now()
        with self._repository.transaction() as unit:
            asset = unit.get_asset(context.tenant_id, body.target_asset_id)
            versions = unit.list_versions(context.tenant_id, body.target_asset_id) if asset else ()
            snapshots = tuple(unit.list_current_index_snapshot_ids(context.tenant_id))
        if asset is None:
            raise ResourceNotFoundError("Target asset not found")
        metadata = next(
            (
                version.canonical_metadata
                for version in versions
                if version.version_number == body.target_asset_version
            ),
            None,
        )
        if metadata is None or asset.current_version_number != body.target_asset_version:
            raise ResourceNotFoundError("Target asset version not found")
        query = build_retrieval_query(
            target_asset=asset,
            target_asset_version=body.target_asset_version,
            metadata=metadata,
            user_query=body.query,
            snapshot_ids=snapshots,
            policy_version=body.retrieval_policy_version,
        )
        terms = tuple(item.term for item in query.expanded_terms)
        with self._repository.transaction() as unit:
            raw_hits = unit.list_published_index_chunks(context.tenant_id, terms)
        scored = [
            score_chunk(chunk, query, document_role=role, document_title=title)
            for chunk, role, title in raw_hits
        ]
        access = apply_access_filter(
            scored,
            tenant_id=context.tenant_id,
            principal_id=context.actor_id,
            min_score=MIN_SCORE,
        )
        top_k = body.top_k or DEFAULT_TOP_K
        decision = decide_retrieval(access.allowed, top_k=top_k, min_score=MIN_SCORE)
        ranked = decision.hits
        method = (
            RetrievalMethod.HYBRID
            if self._embeddings.is_enabled()
            else RetrievalMethod.LEXICAL_ONLY
        )
        warnings = (
            ("SEMANTIC_INDEX_UNAVAILABLE",)
            if method is RetrievalMethod.LEXICAL_ONLY
            else ()
        )
        status = decision.status
        if not ranked and access.all_relevant_denied:
            status = RetrievalStatus.ACCESS_FILTERED
        if status is RetrievalStatus.NO_RESULT and decision.error_code != NO_RESULT_CODE:
            raise RuntimeError("NO_RESULT must map to CONTEXT_NOT_FOUND")
        retrieval_id = uuid4()
        package_id = uuid4()
        evidence = tuple(_evidence(hit, retrieval_id, method) for hit in ranked)
        scores = None
        if ranked:
            scores = RetrievalScores(
                fused=ranked[0].fused_score,
                lexical=ranked[0].lexical_score,
                semantic=None,
            )
        package = ContextPackage(
            context_package_id=package_id,
            retrieval_id=retrieval_id,
            tenant_id=context.tenant_id,
            target_asset_id=body.target_asset_id,
            target_asset_version=body.target_asset_version,
            query_fingerprint=query.fingerprint,
            original_terms=query.original_terms,
            derived_terms=query.derived_terms,
            expanded_terms=tuple(
                WireExpandedTerm(term=item.term, origin=item.origin.value)  # type: ignore[arg-type]
                for item in query.expanded_terms
            ),
            retrieval_policy_version=query.retrieval_policy_version,
            retrieval_method=method.value,  # type: ignore[arg-type]
            result_status=status.value,  # type: ignore[arg-type]
            evidence=evidence,
            scores=scores,
            access_filtered_count=access.filtered_count,
            warnings=warnings,  # type: ignore[arg-type]
            created_at=now,
        )
        with self._repository.transaction() as unit:
            unit.persist_retrieval_package(
                retrieval_id=retrieval_id,
                tenant_id=context.tenant_id,
                principal_id=context.actor_id,
                target_asset_id=body.target_asset_id,
                target_asset_version=body.target_asset_version,
                retrieval_policy_version=query.retrieval_policy_version,
                query_fingerprint=query.fingerprint,
                retrieval_method=method.value,
                status=status.value,
                access_filtered_count=access.filtered_count,
                package_id=package_id,
                payload=package.model_dump(mode="json"),
                now=now,
            )
        return package


class GetContextPackage:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, package_id: UUID, context: AccessContext) -> ContextPackage:
        with self._repository.transaction() as unit:
            payload = unit.get_context_package_payload(context.tenant_id, package_id)
        if payload is None:
            raise ResourceNotFoundError("Context package not found")
        return ContextPackage.model_validate(payload)


def _evidence(
    hit: LexicalHit,
    retrieval_id: UUID,
    method: RetrievalMethod,
) -> EvidenceReference:
    chunk: DocumentChunk = hit.chunk
    excerpt = bound_excerpt(chunk.text, limit=EXCERPT_LIMIT)
    location = parse_chunk_location(
        dict(chunk.location),
        parser_profile=chunk.parser_profile,
    )
    return EvidenceReference(
        evidence_id=uuid4(),
        chunk_id=chunk.id,
        document_asset_id=chunk.source_asset_id,
        document_version_id=chunk.document_version_id,
        source_asset_id=chunk.source_asset_id,
        source_asset_version=chunk.source_asset_version,
        document_title=hit.document_title,
        document_role=hit.document_role,
        location=_wire_location(location),
        content_checksum=chunk.content_checksum,
        excerpt=excerpt,
        retrieval_score=hit.fused_score,
        retrieval_method=method.value,  # type: ignore[arg-type]
        evidence_quality="NATIVE_TEXT",
        index_snapshot_id=chunk.snapshot_id,
        retrieval_id=retrieval_id,
    )


def _wire_location(
    location: CitationLocation,
) -> PdfLocation | HeadingBlockLocation | TextRangeLocation | StructuredPathLocation:
    if location.kind is LocationKind.PDF_PAGE:
        return PdfLocation(page_start=location.page_start or 1, page_end=location.page_end)
    if location.kind is LocationKind.TEXT_RANGE:
        return TextRangeLocation(
            line_start=location.line_start or 1,
            line_end=location.line_end,
        )
    if location.kind is LocationKind.STRUCTURED_PATH:
        return StructuredPathLocation(structured_path=location.structured_path or "/")
    return HeadingBlockLocation(
        heading_path=location.heading_path,
        block_ordinal=location.block_ordinal or 0,
        table_id=location.table_id,
        row_start=location.row_start,
        row_end=location.row_end,
    )
