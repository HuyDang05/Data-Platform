"""Verify and atomically commit one bounded vector page (BR01/BR02/BR04/BR05/BR06)."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime
from hashlib import sha256
from typing import Literal, cast

from data_platform.layer3_storage.m02_vector_index.application.reconcile_artifact import (
    ReconcileArtifact,
)
from data_platform.layer3_storage.m02_vector_index.domain.canonicalization import (
    item_tuple,
    page_root,
)
from data_platform.layer3_storage.m02_vector_index.domain.chunks import ChunkVersion, CitationMap
from data_platform.layer3_storage.m02_vector_index.domain.dense import DenseProfile, DenseRow
from data_platform.layer3_storage.m02_vector_index.domain.errors import (
    WRITE_ERROR_CODES,
    IntegrityConflict,
    ProfileMismatch,
    ReferenceGap,
    TenantMismatch,
    VectorIndexError,
    safe_code,
)
from data_platform.layer3_storage.m02_vector_index.domain.identities import (
    ArtifactKey,
    ChunkKey,
    PageKey,
)
from data_platform.layer3_storage.m02_vector_index.domain.lexical import (
    LexicalProfile,
    LexicalVector,
    VocabularyTerm,
)
from data_platform.layer3_storage.m02_vector_index.domain.materialization import (
    ArtifactState,
    PageReceipt,
    VectorArtifactVersion,
    resolve_replay,
)
from data_platform.layer3_storage.m02_vector_index.domain.membership import ManifestBinding
from data_platform.layer3_storage.m02_vector_index.ports import (
    ArtifactItem,
    AuditEvent,
    AuditSink,
    PageContent,
    ReferenceValidationPort,
    StoredProfile,
    VectorWriteRepository,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    DenseVectorItemV1,
    EmbeddingProfileItemV1,
    LexicalVectorItemV1,
    VectorChunkItemV1,
    VectorWriteErrorV1,
    VectorWriteRequestV1,
    VectorWriteResultV1,
    VocabularyTermItemV1,
)
from data_platform.layer3_storage.m02_vector_index.public.v1.write import WriteErrorCode

#: Integrity failures make the artifact terminally FAILED_INTEGRITY (never current).
_TERMINAL = frozenset(
    {
        "L3-M02-INTEGRITY-CONFLICT",
        "L3-M02-PROFILE-MISMATCH",
        "L3-M02-DIMENSION-MISMATCH",
        "L3-M02-NONFINITE-VECTOR",
    }
)


def _item_tuples(request: VectorWriteRequestV1) -> list[tuple[str, str, int, str, str]]:
    tuples = []
    for item in request.items:
        if isinstance(item, VectorChunkItemV1):
            tuples.append(
                item_tuple(
                    "CHUNK",
                    item.chunk_id,
                    item.chunk_version,
                    item.chunk_checksum,
                    item.text_checksum,
                )
            )
        elif isinstance(item, EmbeddingProfileItemV1):
            tuples.append(
                item_tuple(
                    "PROFILE", item.profile_root, 1, item.profile_checksum, item.profile_root
                )
            )
        elif isinstance(item, DenseVectorItemV1):
            tuples.append(
                item_tuple(
                    "DENSE",
                    item.chunk_id,
                    item.chunk_version,
                    item.row_checksum,
                    item.vector_checksum,
                )
            )
        elif isinstance(item, LexicalVectorItemV1):
            tuples.append(
                item_tuple(
                    "LEXICAL",
                    item.chunk_id,
                    item.chunk_version,
                    item.vector_checksum,
                    item.vector_checksum,
                )
            )
        else:
            tuples.append(
                item_tuple("TERM", str(item.term_id), 1, item.term_checksum, item.vocabulary_root)
            )
    return tuples


def _stored_profile(organization_id: str, item: EmbeddingProfileItemV1) -> StoredProfile:
    dense = lexical = None
    if item.kind == "DENSE":
        dense = DenseProfile(item.profile_root, item.dimension)
    else:
        lexical = LexicalProfile(
            item.profile_root,
            str(item.analyzer_root),
            str(item.vocabulary_root),
            str(item.corpus_constants_root),
            float(cast(float, item.k1)),
            float(cast(float, item.b)),
            int(cast(int, item.document_count)),
            float(cast(float, item.average_length)),
            item.dimension,
        )
    return StoredProfile(
        organization_id,
        item.profile_root,
        item.profile_id,
        item.kind,
        item.profile_checksum,
        item.tokenizer_root,
        item.preprocessing_root,
        item.masking_root,
        dense,
        lexical,
        item.model_id,
        item.model_revision,
        item.execution_kind,
    )


class WriteVectorPage:
    def __init__(
        self,
        repository: VectorWriteRepository,
        references: ReferenceValidationPort,
        audit: AuditSink,
        reconcile: ReconcileArtifact,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._repository = repository
        self._references = references
        self._audit = audit
        self._reconcile = reconcile
        self._now = now or (lambda: datetime.now(UTC))

    # -- validation -----------------------------------------------------------------
    def _content(
        self, request: VectorWriteRequestV1, manifest: ManifestBinding
    ) -> tuple[PageContent, tuple[str, ...]]:
        organization_id = request.organization_id
        profile: StoredProfile | None = None
        profile_items = [item for item in request.items if isinstance(item, EmbeddingProfileItemV1)]
        if len(profile_items) > 1:
            raise IntegrityConflict("one page may carry at most one profile")
        if request.group_kind == "EMBEDDING_SETS":
            stored = self._repository.get_profile(organization_id, str(request.profile_root))
            if profile_items:
                candidate = _stored_profile(organization_id, profile_items[0])
                if candidate.profile_root != request.profile_root:
                    raise ProfileMismatch()
                if stored is not None and stored != candidate:
                    raise IntegrityConflict("profile root already bound to other content")
                profile = candidate
            elif stored is None:
                raise ProfileMismatch("profile must be materialized before its rows")
            else:
                profile = stored
        chunks: list[ChunkVersion] = []
        vocabulary: list[VocabularyTerm] = []
        dense_rows: list[DenseRow] = []
        lexical_rows: list[LexicalVector] = []
        items: list[ArtifactItem] = []
        reference_ids: set[str] = set()
        for item in request.items:
            if isinstance(item, VectorChunkItemV1):
                if item.chunk_set_id != request.artifact_id:
                    raise IntegrityConflict("chunk is bound to another chunk set")
                chunk = ChunkVersion(
                    ChunkKey(organization_id, item.chunk_id, item.chunk_version),
                    item.chunk_checksum,
                    item.chunk_set_id,
                    item.ordinal,
                    item.text_masked,
                    item.text_checksum,
                    CitationMap.from_owner(item.citation_map),
                    item.classification,
                    item.evidence_reference_ids,
                    item.source_reference_ids,
                    item.asset_id,
                    item.document_id,
                    item.document_type,
                )
                if (
                    chunk.citation.citation_map_id,
                    chunk.citation.version,
                    chunk.citation.checksum,
                ) != (
                    item.citation_map_id,
                    item.citation_map_version,
                    item.citation_checksum,
                ):
                    raise IntegrityConflict("citation pointer differs from the citation map")
                chunks.append(chunk)
                reference_ids.update(item.evidence_reference_ids, item.source_reference_ids)
                items.append(
                    ArtifactItem(
                        "CHUNK",
                        item.chunk_id,
                        item.chunk_version,
                        item.ordinal,
                        item.chunk_checksum,
                    )
                )
            elif isinstance(item, DenseVectorItemV1):
                if profile is None or profile.dense is None:
                    raise ProfileMismatch()
                row = DenseRow(
                    ChunkKey(organization_id, item.chunk_id, item.chunk_version),
                    item.profile_root,
                    item.ordinal,
                    item.row_checksum,
                    item.vector_checksum,
                    tuple(item.values),
                )
                row.validate(profile.dense)
                dense_rows.append(row)
                items.append(
                    ArtifactItem(
                        "DENSE", item.chunk_id, item.chunk_version, item.ordinal, item.row_checksum
                    )
                )
            elif isinstance(item, LexicalVectorItemV1):
                if profile is None or profile.lexical is None:
                    raise ProfileMismatch()
                if item.dimension != profile.lexical.dimension:
                    raise ProfileMismatch("lexical dimension differs from the pinned vocabulary")
                vector = LexicalVector(
                    ChunkKey(organization_id, item.chunk_id, item.chunk_version),
                    item.profile_root,
                    item.vocabulary_root,
                    item.ordinal,
                    item.vector_checksum,
                    tuple((weight.term_id, weight.weight) for weight in item.weights),
                )
                vector.validate(profile.lexical)
                lexical_rows.append(vector)
                items.append(
                    ArtifactItem(
                        "LEXICAL",
                        item.chunk_id,
                        item.chunk_version,
                        item.ordinal,
                        item.vector_checksum,
                    )
                )
            elif isinstance(item, VocabularyTermItemV1):
                if profile is None or profile.lexical is None:
                    raise ProfileMismatch()
                term = VocabularyTerm(
                    item.profile_root,
                    item.vocabulary_root,
                    item.term_id,
                    item.token,
                    item.document_frequency,
                    item.term_checksum,
                )
                term.validate(profile.lexical)
                vocabulary.append(term)
                items.append(
                    ArtifactItem("TERM", str(item.term_id), 1, item.term_id, item.term_checksum)
                )
            else:
                items.append(
                    ArtifactItem("PROFILE", item.profile_root, 1, -1, item.profile_checksum)
                )
        vector_chunks = tuple(
            [row.chunk for row in dense_rows] + [row.chunk for row in lexical_rows]
        )
        if vector_chunks:
            present = self._repository.existing_chunks(organization_id, vector_chunks)
            if set(vector_chunks) - present:
                raise ReferenceGap("vector row refers to a chunk that is not materialized")
        content = PageContent(
            manifest,
            tuple(chunks),
            profile if profile_items else None,
            tuple(vocabulary),
            tuple(dense_rows),
            tuple(lexical_rows),
            tuple(items),
        )
        return content, tuple(sorted(reference_ids))

    # -- command --------------------------------------------------------------------
    def execute(self, request: VectorWriteRequestV1) -> VectorWriteResultV1:
        tuples = _item_tuples(request)
        item_root = page_root(
            organization_id=request.organization_id,
            manifest_id=request.manifest_id,
            manifest_version=request.manifest_version,
            scope_key=request.scope_key,
            group_kind=request.group_kind,
            artifact_id=request.artifact_id,
            artifact_version=request.artifact_version,
            artifact_checksum=request.artifact_checksum,
            collection_root=request.collection_root,
            profile_roots={"profile_root": request.profile_root},
            page_key=request.page_key,
            page_number=request.page_number,
            owner_page_checksum=request.page_checksum,
            items=tuples,
        )
        key = PageKey(
            request.organization_id,
            request.manifest_id,
            request.manifest_version,
            request.group_kind,
            request.artifact_id,
            request.artifact_version,
            request.page_key,
        )
        committed_at = self._now()
        receipt = PageReceipt(
            key,
            request.page_number,
            request.page_checksum,
            len(request.items),
            item_root,
            len(request.items),
            0,
            request.reference_validation_receipt.receipt_id,
            request.reference_validation_receipt.receipt_checksum,
            sha256(request.idempotency_key.encode("utf-8")).hexdigest(),
            committed_at,
            request.correlation_id,
        )
        artifact: VectorArtifactVersion | None = None
        try:
            prior = resolve_replay(self._repository.get_page(key), receipt)
            if prior is not None:
                existing = self._repository.get_artifact(
                    request.organization_id, request.artifact_id, request.artifact_version
                )
                state = existing.state.value if existing else "MATERIALIZING"
                self._append_audit(request, "UNCHANGED", 0, prior.item_count)
                return self._result(
                    request,
                    "UNCHANGED",
                    prior.item_root,
                    unchanged=prior.item_count,
                    committed_at=prior.committed_at,
                    artifact_state=state,
                )
            artifact = self._repository.get_artifact(
                request.organization_id, request.artifact_id, request.artifact_version
            )
            if artifact is None:
                artifact = VectorArtifactVersion(
                    ArtifactKey(
                        request.organization_id,
                        request.artifact_id,
                        request.artifact_version,
                        request.artifact_checksum,
                    ),
                    request.group_kind,
                    request.producer_module,
                    request.artifact_item_count,
                    request.collection_root,
                    request.profile_root,
                )
            else:
                artifact.bind(
                    request.artifact_checksum,
                    request.collection_root,
                    request.artifact_item_count,
                    request.profile_root,
                )
                if artifact.group_kind != request.group_kind:
                    raise IntegrityConflict("artifact group differs")
                if artifact.state is ArtifactState.FAILED_INTEGRITY:
                    raise IntegrityConflict("artifact already failed integrity")
            manifest = ManifestBinding(
                request.organization_id,
                request.scope_key,
                request.manifest_id,
                request.manifest_version,
                request.manifest_checksum,
                committed_at,
                request.correlation_id,
            )
            content, reference_ids = self._content(request, manifest)
            validation = self._references.validate(
                organization_id=request.organization_id,
                receipt_id=request.reference_validation_receipt.receipt_id,
                receipt_checksum=request.reference_validation_receipt.receipt_checksum,
                reference_set_root=request.reference_validation_receipt.reference_set_root,
                reference_ids=reference_ids,
            )
            if validation.organization_id != request.organization_id:
                raise TenantMismatch()
            if not validation.valid or not set(reference_ids).issubset(
                validation.resolved_reference_ids
            ):
                raise ReferenceGap()
            committed = self._repository.commit_page(artifact, receipt, content)
            outcome = self._reconcile.execute(artifact.key)
            self._append_audit(
                request, "COMMITTED", committed.inserted_count, committed.unchanged_count
            )
            return self._result(
                request,
                "COMMITTED",
                item_root,
                inserted=committed.inserted_count,
                unchanged=committed.unchanged_count,
                committed_at=committed_at,
                artifact_state=outcome.state,
            )
        except Exception as error:
            code = safe_code(error, WRITE_ERROR_CODES)
            state = "MATERIALIZING"
            if code in _TERMINAL and artifact is not None and isinstance(error, VectorIndexError):
                with suppress(Exception):  # the safe failure result is still returned
                    if artifact.state is not ArtifactState.VERIFIED:
                        self._repository.record_artifact_failure(
                            artifact.fail_integrity(code),
                            ManifestBinding(
                                request.organization_id,
                                request.scope_key,
                                request.manifest_id,
                                request.manifest_version,
                                request.manifest_checksum,
                                committed_at,
                                request.correlation_id,
                            ),
                        )
                        state = "FAILED_INTEGRITY"
                    else:
                        state = artifact.state.value
            return self._failed(request, item_root, code, state)

    # -- results --------------------------------------------------------------------
    def _result(
        self,
        request: VectorWriteRequestV1,
        status: Literal["COMMITTED", "UNCHANGED", "FAILED"],
        item_root: str,
        *,
        inserted: int = 0,
        unchanged: int = 0,
        rejected: int = 0,
        error: VectorWriteErrorV1 | None = None,
        committed_at: datetime | None = None,
        artifact_state: str = "MATERIALIZING",
    ) -> VectorWriteResultV1:
        return VectorWriteResultV1(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            manifest_id=request.manifest_id,
            manifest_version=request.manifest_version,
            artifact_id=request.artifact_id,
            artifact_version=request.artifact_version,
            page_key=request.page_key,
            status=status,
            accepted_count=inserted + unchanged,
            inserted_count=inserted,
            unchanged_count=unchanged,
            rejected_count=rejected,
            item_root=item_root,
            page_checksum=request.page_checksum,
            artifact_state=cast(
                Literal["MATERIALIZING", "VERIFIED", "FAILED_INTEGRITY"], artifact_state
            ),
            error=error,
            committed_at=committed_at or self._now(),
        )

    def _failed(
        self, request: VectorWriteRequestV1, item_root: str, code: str, state: str
    ) -> VectorWriteResultV1:
        error = VectorWriteErrorV1(
            code=cast(WriteErrorCode, code),
            retryable=code == "L3-M02-RETRYABLE-STORE",
            safe_message="vector page rejected",
        )
        self._append_audit(request, code, 0, 0)
        return self._result(
            request,
            "FAILED",
            item_root,
            rejected=len(request.items),
            error=error,
            artifact_state=state,
        )

    def _append_audit(
        self, request: VectorWriteRequestV1, outcome: str, inserted: int, unchanged: int
    ) -> None:
        with suppress(Exception):  # audit failure never changes the page outcome
            self._audit.append(
                AuditEvent(
                    "VECTOR_PAGE_WRITE",
                    request.organization_id,
                    request.correlation_id,
                    outcome,
                    self._now(),
                    (
                        ("manifest_id", request.manifest_id),
                        ("artifact_id", request.artifact_id),
                        ("page_key", request.page_key),
                        ("group_kind", request.group_kind),
                    ),
                    (("inserted", inserted), ("unchanged", unchanged)),
                )
            )


__all__ = ["WriteVectorPage"]
