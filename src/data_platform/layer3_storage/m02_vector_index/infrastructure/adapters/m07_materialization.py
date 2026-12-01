"""Public M07 V2 → ``VectorWriteRequestV1`` page adapter and owner-root verifier.

Only ``data_platform.layer2_processing.m07_chunking_embedding.public.v2`` is imported: no M07 internals, private
stores or Layer 2 SQL. Every request pins tenant + artifact id/version/checksum; the M08 entry
checksum of a CHUNK_SETS/EMBEDDING_SETS artifact is the M07 collection root.
"""

from __future__ import annotations

import base64
from collections.abc import Iterator
from hashlib import sha256
from typing import Any

from data_platform.layer2_processing.m07_chunking_embedding.public.v2 import (
    ChunkEmbeddingMaterializationReaderV2,
    EmbeddingSetMaterializationV2,
    MaterializationAuthorizationV2,
    MaterializationReadError,
    MaterializationRequestV2,
    dense_collection_root,
    dense_row_checksum,
    lexical_collection_root,
)
from data_platform.layer3_storage.m02_vector_index.domain.canonicalization import canonical_root
from data_platform.layer3_storage.m02_vector_index.domain.errors import (
    DimensionMismatch,
    IntegrityConflict,
    ReferenceGap,
    RetryableStoreError,
    TenantMismatch,
    VectorIndexError,
)
from data_platform.layer3_storage.m02_vector_index.ports import MaterializationRoute
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    DENSE_DIMENSION,
    DenseVectorItemV1,
    EmbeddingProfileItemV1,
    LexicalVectorItemV1,
    TermWeightV1,
    VectorChunkItemV1,
    VectorWriteRequestV1,
    VocabularyTermItemV1,
)

_ERRORS: dict[str, type[VectorIndexError]] = {
    "L2-M07-MATERIALIZATION-TENANT-MISMATCH": TenantMismatch,
    "L2-M07-MATERIALIZATION-NOT-FOUND": ReferenceGap,
    "L2-M07-MATERIALIZATION-FORBIDDEN": ReferenceGap,
    "L2-M07-MATERIALIZATION-BINDING-MISMATCH": IntegrityConflict,
    "L2-M07-MATERIALIZATION-ROOT-MISMATCH": IntegrityConflict,
    "L2-M07-MATERIALIZATION-CURSOR-INVALID": IntegrityConflict,
    "L2-M07-MATERIALIZATION-UNAVAILABLE": RetryableStoreError,
}


def _translate(error: MaterializationReadError) -> VectorIndexError:
    return _ERRORS.get(error.code, RetryableStoreError)()


def _evidence_ids(citation_map: dict[str, Any]) -> tuple[str, ...]:
    ids = [
        str(segment["source_span_ref"]["object_id"])
        for segment in citation_map.get("segments", ())
        if segment.get("source_span_ref")
    ]
    return tuple(dict.fromkeys(ids))


class M07MaterializationPageSource:
    """Stream exact, bounded write pages for one M04-routed artifact (resumable by page)."""

    def __init__(
        self,
        reader: ChunkEmbeddingMaterializationReaderV2,
        *,
        principal_id: str,
        policy_revision: str,
        page_limit: int = 500,
    ) -> None:
        if not 100 <= page_limit <= 500:
            raise ValueError("M02 materialization pages must hold 100-500 items")
        self._reader = reader
        self._principal_id = principal_id
        self._policy_revision = policy_revision
        self._page_limit = page_limit

    # -- reader calls ---------------------------------------------------------------
    def _request(
        self, route: MaterializationRoute, operation: str, **extra: Any
    ) -> MaterializationRequestV2:
        return MaterializationRequestV2(
            operation=operation,  # type: ignore[arg-type]
            organization_id=route.organization_id,
            artifact_id=route.artifact_id,
            artifact_version=route.artifact_version,
            expected_artifact_checksum=route.artifact_checksum,
            authorization=MaterializationAuthorizationV2(
                principal_id=self._principal_id,
                organization_id=route.organization_id,
                policy_revision=self._policy_revision,
            ),
            **extra,
        )

    def _call(self, method: Any, request: MaterializationRequestV2) -> Any:
        try:
            result = method(request)
        except MaterializationReadError as error:
            raise _translate(error) from error
        if getattr(result, "organization_id", request.organization_id) != request.organization_id:
            raise TenantMismatch()
        return result

    # -- page assembly --------------------------------------------------------------
    def _write_request(
        self,
        route: MaterializationRoute,
        *,
        page_number: int,
        items: list[Any],
        artifact_item_count: int,
        collection_root: str,
        profile_root: str | None,
    ) -> VectorWriteRequestV1:
        page_key = f"{route.artifact_id}:v{route.artifact_version}:p{page_number}"
        page_checksum = canonical_root(
            {"owner_items": [item.model_dump(mode="json") for item in items]}
        )
        idempotency = sha256(
            f"{route.route_id}\x1f{page_key}\x1f{page_checksum}".encode()
        ).hexdigest()
        return VectorWriteRequestV1(
            organization_id=route.organization_id,
            correlation_id=route.correlation_id,
            manifest_id=route.manifest_id,
            manifest_version=route.manifest_version,
            manifest_checksum=route.manifest_checksum,
            scope_key=route.scope_key,
            group_kind=route.group_kind,  # type: ignore[arg-type]
            artifact_id=route.artifact_id,
            artifact_version=route.artifact_version,
            artifact_checksum=route.artifact_checksum,
            collection_root=collection_root,
            profile_root=profile_root,
            artifact_item_count=artifact_item_count,
            page_key=page_key,
            page_number=page_number,
            page_checksum=page_checksum,
            expected_item_count=len(items),
            idempotency_key=idempotency,
            reference_validation_receipt=route.reference_validation_receipt,
            items=tuple(items),
        )

    def pages(
        self, route: MaterializationRoute, *, start_page: int = 1
    ) -> Iterator[VectorWriteRequestV1]:
        if route.group_kind == "CHUNK_SETS":
            yield from self._chunk_pages(route, start_page)
        else:
            yield from self._embedding_pages(route, start_page)

    def _chunk_pages(
        self, route: MaterializationRoute, start_page: int
    ) -> Iterator[VectorWriteRequestV1]:
        def owner_pages() -> Iterator[Any]:
            cursor: str | None = None
            while True:
                page = self._call(
                    self._reader.read_chunk_page,
                    self._request(
                        route,
                        "READ_CHUNK_PAGE",
                        expected_collection_root=route.artifact_checksum,
                        cursor=cursor,
                        limit=self._page_limit,
                    ),
                )
                yield page
                cursor = page.next_cursor
                if cursor is None:
                    return

        total = sum(len(page.items) for page in owner_pages())
        if total < 1:
            raise IntegrityConflict("an empty chunk set cannot be materialized")
        for number, page in enumerate(owner_pages(), start=1):
            if number < start_page:
                continue
            items = []
            for owner in page.items:
                payload = self._call(
                    self._reader.open_masked_text,
                    self._request(
                        route,
                        "OPEN_MASKED_TEXT",
                        chunk_id=owner.chunk_id,
                        payload_ref=owner.masked_text_ref,
                    ),
                )
                if payload.payload_checksum != owner.text_checksum:
                    raise IntegrityConflict("masked text does not match its checksum")
                citation = dict(owner.citation_map)
                source = owner.asset_id or owner.document_id
                if source is None:
                    raise ReferenceGap("chunk has no source asset/document reference")
                items.append(
                    VectorChunkItemV1(
                        chunk_id=owner.chunk_id,
                        chunk_version=owner.chunk_version,
                        chunk_checksum=owner.chunk_checksum,
                        chunk_set_id=route.artifact_id,
                        ordinal=owner.ordinal,
                        asset_id=owner.asset_id,
                        document_id=owner.document_id,
                        document_type=owner.document_type,
                        text_masked=payload.text(),
                        text_checksum=owner.text_checksum,
                        citation_map_id=owner.citation_map_id,
                        citation_map_version=int(citation.get("version", 1)),
                        citation_checksum=owner.citation_checksum,
                        citation_map=citation,
                        classification=owner.classification,
                        evidence_reference_ids=_evidence_ids(citation),
                        source_reference_ids=(source,),
                    )
                )
            yield self._write_request(
                route,
                page_number=number,
                items=items,
                artifact_item_count=total,
                collection_root=page.collection_root,
                profile_root=None,
            )

    def _embedding_pages(
        self, route: MaterializationRoute, start_page: int
    ) -> Iterator[VectorWriteRequestV1]:
        embedding_set: EmbeddingSetMaterializationV2 = self._call(
            self._reader.resolve_embedding_set,
            self._request(
                route, "RESOLVE_EMBEDDING_SET", expected_collection_root=route.artifact_checksum
            ),
        )
        lexical = embedding_set.kind == "LEXICAL"
        if not lexical and embedding_set.dimension != DENSE_DIMENSION:
            raise DimensionMismatch()
        profile_item, terms = self._profile(route, embedding_set)
        total = 1 + len(terms) + embedding_set.vector_count
        stream = self._embedding_items(route, embedding_set, profile_item, terms)
        page: list[Any] = []
        number = 1
        for item in stream(start_index=(start_page - 1) * self._page_limit):
            page.append(item)
            if len(page) == self._page_limit:
                yield self._write_request(
                    route,
                    page_number=start_page + number - 1,
                    items=page,
                    artifact_item_count=total,
                    collection_root=embedding_set.collection_root,
                    profile_root=embedding_set.profile_root,
                )
                page, number = [], number + 1
        if page:
            yield self._write_request(
                route,
                page_number=start_page + number - 1,
                items=page,
                artifact_item_count=total,
                collection_root=embedding_set.collection_root,
                profile_root=embedding_set.profile_root,
            )

    def _profile(
        self, route: MaterializationRoute, embedding_set: EmbeddingSetMaterializationV2
    ) -> tuple[EmbeddingProfileItemV1, list[VocabularyTermItemV1]]:
        if embedding_set.kind == "DENSE":
            checksum = canonical_root(
                {
                    "owner_embedding_set": embedding_set.model_dump(
                        mode="json", exclude={"organization_id"}
                    )
                }
            )
            return (
                EmbeddingProfileItemV1(
                    profile_id=embedding_set.profile_id or embedding_set.profile_root,
                    profile_root=embedding_set.profile_root,
                    kind="DENSE",
                    representation="DENSE_FLOAT32_L2",
                    dimension=embedding_set.dimension,
                    model_id=embedding_set.profile_id,
                    execution_kind=embedding_set.execution_kind,
                    profile_checksum=checksum,
                ),
                [],
            )
        profile = self._call(
            self._reader.read_lexical_profile,
            self._request(
                route, "READ_LEXICAL_PROFILE", expected_profile_root=embedding_set.profile_root
            ),
        )
        if len(profile.terms) != embedding_set.dimension:
            raise IntegrityConflict("vocabulary size differs from the embedding-set dimension")
        item = EmbeddingProfileItemV1(
            profile_id=embedding_set.profile_id or profile.profile_root,
            profile_root=profile.profile_root,
            kind="LEXICAL",
            representation="SPARSE_BM25",
            dimension=len(profile.terms),
            execution_kind=embedding_set.execution_kind,
            tokenizer_root=profile.analyzer_root,
            analyzer_root=profile.analyzer_root,
            vocabulary_root=profile.vocabulary_root,
            corpus_constants_root=profile.corpus_constants_root,
            k1=profile.k1,
            b=profile.b,
            document_count=profile.document_count,
            average_length=profile.average_length,
            profile_checksum=profile.profile_checksum,
        )
        terms = [
            VocabularyTermItemV1(
                profile_root=profile.profile_root,
                vocabulary_root=profile.vocabulary_root,
                term_id=term.term_id,
                token=term.token,
                document_frequency=term.document_frequency,
                term_checksum=term.term_checksum,
            )
            for term in profile.terms
        ]
        return item, terms

    def _embedding_items(
        self,
        route: MaterializationRoute,
        embedding_set: EmbeddingSetMaterializationV2,
        profile_item: EmbeddingProfileItemV1,
        terms: list[VocabularyTermItemV1],
    ) -> Any:
        def stream(*, start_index: int) -> Iterator[Any]:
            head = [profile_item, *terms]
            yield from head[start_index:]
            row_start = max(0, start_index - len(head))
            ordinal = 0
            cursor: str | None = None
            while True:
                page = self._call(
                    self._reader.read_embedding_page,
                    self._request(
                        route,
                        "READ_EMBEDDING_PAGE",
                        expected_collection_root=embedding_set.collection_root,
                        expected_profile_root=embedding_set.profile_root,
                        cursor=cursor,
                        limit=self._page_limit,
                    ),
                )
                for row in page.items:
                    if ordinal >= row_start:
                        yield self._row_item(route, embedding_set, profile_item, row, ordinal)
                    ordinal += 1
                cursor = page.next_cursor
                if cursor is None:
                    break
            if ordinal != embedding_set.vector_count:
                raise IntegrityConflict("embedding rows differ from the declared vector count")

        return stream

    def _row_item(
        self,
        route: MaterializationRoute,
        embedding_set: EmbeddingSetMaterializationV2,
        profile_item: EmbeddingProfileItemV1,
        row: Any,
        ordinal: int,
    ) -> DenseVectorItemV1 | LexicalVectorItemV1:
        if embedding_set.kind == "LEXICAL":
            return LexicalVectorItemV1(
                chunk_id=row.chunk_id,
                chunk_version=row.chunk_version,
                ordinal=ordinal,
                profile_root=embedding_set.profile_root,
                vocabulary_root=str(profile_item.vocabulary_root),
                vector_checksum=row.vector_checksum,
                dimension=embedding_set.dimension,
                weights=tuple(
                    TermWeightV1(term_id=weight.term_id, weight=weight.weight)
                    for weight in row.term_weights or ()
                ),
            )
        payload = self._call(
            self._reader.open_dense_payload,
            self._request(
                route,
                "OPEN_DENSE_PAYLOAD",
                expected_profile_root=embedding_set.profile_root,
                chunk_id=row.chunk_id,
                payload_ref=row.payload_ref,
            ),
        )
        if payload.dimension != DENSE_DIMENSION:
            raise DimensionMismatch()
        raw = payload.raw_bytes()
        if (
            dense_row_checksum(row.chunk_id, base64.b64encode(raw).decode("ascii"))
            != row.row_checksum
        ):
            raise IntegrityConflict("dense payload differs from its owner row checksum")
        return DenseVectorItemV1(
            chunk_id=row.chunk_id,
            chunk_version=row.chunk_version,
            ordinal=ordinal,
            profile_root=embedding_set.profile_root,
            descriptor_checksum=row.descriptor_checksum,
            row_checksum=row.row_checksum,
            vector_checksum=payload.payload_checksum,
            values=payload.dense_values(),
        )


class M07OwnerRootVerifier:
    """Re-derive published M07 collection roots from ordered owner row checksums."""

    def verify(
        self,
        *,
        group_kind: str,
        profile_kind: str | None,
        ordered_owner_checksums: tuple[str, ...],
        collection_root: str,
    ) -> bool | None:
        if group_kind == "CHUNK_SETS":
            return None  # includes M07 exclusions; verified by the V2 reader before paging
        if profile_kind == "DENSE":
            return dense_collection_root(list(ordered_owner_checksums)) == collection_root
        if profile_kind == "LEXICAL":
            return lexical_collection_root(list(ordered_owner_checksums)) == collection_root
        return False


__all__ = ["M07MaterializationPageSource", "M07OwnerRootVerifier"]
