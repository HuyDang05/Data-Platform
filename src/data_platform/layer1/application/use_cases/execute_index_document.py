"""Execute a claimed INDEX_DOCUMENT run: parse, chunk, FTS persist, atomic publish."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from hashlib import sha256
from typing import Literal
from uuid import UUID, uuid4

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.document_content import DocumentContentLoader
from data_platform.layer1.contracts.errors import (
    DocumentationContextError,
    Layer1Error,
    Layer1V4ErrorCode,
)
from data_platform.layer1.contracts.v4.index import Layer1OperationTaskV2
from data_platform.layer1.domain.chunking import StructureAwareChunker, StructureBlock
from data_platform.layer1.domain.document_index import (
    DocumentIndex,
    DocumentIndexState,
    DocumentRole,
    DocumentVersion,
    IndexSnapshot,
    IndexSnapshotState,
    index_artifacts_reusable,
    mark_indexed,
    retain_published_search_target,
)
from data_platform.layer1.domain.metadata import CanonicalFileMetadata, DataAsset, ValidationStatus
from data_platform.layer1.domain.operation import OperationRun
from data_platform.layer1.infrastructure.parsers import DocumentParserRegistry
from data_platform.shared.kernel.clock import Clock

MAX_DOCUMENT_BYTES = 20 * 1024 * 1024
MAX_CHUNKS = 5_000
LEXICAL_PROFILE = "lexical.postgres-fts-simple.v1"
SEMANTIC_PROFILE = "embedding.disabled.v1"


@dataclass(frozen=True, slots=True)
class IndexExecutionOutcome:
    status: Literal["succeeded", "failed"]
    run_id: UUID
    attempt: int
    effective_result: bool = False


class ExecuteIndexDocument:
    def __init__(
        self,
        repository: CatalogRepository,
        loader: DocumentContentLoader,
        parsers: DocumentParserRegistry,
        chunker: StructureAwareChunker,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._loader = loader
        self._parsers = parsers
        self._chunker = chunker
        self._clock = clock

    def execute(self, run: OperationRun, message: Layer1OperationTaskV2) -> IndexExecutionOutcome:
        token = run.execution_token
        if token is None:
            return IndexExecutionOutcome("failed", run.id, run.execution_attempt_count, False)
        try:
            result = self._index(run, message, token)
        except DocumentationContextError as error:
            with self._repository.transaction() as unit:
                unit.complete_index_failure(
                    run.tenant_id,
                    run.id,
                    execution_token=token,
                    expected_row_version=run.row_version,
                    code=error.code,
                    message=error.message,
                    retryable=error.retryable,
                    now=self._clock.now(),
                )
            return IndexExecutionOutcome("failed", run.id, run.execution_attempt_count, True)
        except Layer1Error as error:
            with self._repository.transaction() as unit:
                unit.complete_index_failure(
                    run.tenant_id,
                    run.id,
                    execution_token=token,
                    expected_row_version=run.row_version,
                    code=error.code,
                    message=error.message,
                    retryable=error.retryable,
                    now=self._clock.now(),
                )
            return IndexExecutionOutcome("failed", run.id, run.execution_attempt_count, True)
        with self._repository.transaction() as unit:
            unit.complete_index_success(
                run.tenant_id,
                run.id,
                execution_token=token,
                expected_row_version=run.row_version,
                result=result,
                now=self._clock.now(),
            )
        return IndexExecutionOutcome("succeeded", run.id, run.execution_attempt_count, True)

    def _index(
        self, run: OperationRun, message: Layer1OperationTaskV2, token: UUID
    ) -> dict[str, object]:
        del token
        now = self._clock.now()
        with self._repository.transaction() as unit:
            asset = unit.get_asset(run.tenant_id, message.document_asset_id)
            versions = unit.list_versions(run.tenant_id, message.document_asset_id) if asset else ()
            index = unit.load_document_index(run.tenant_id, message.document_asset_id)
            reusable = unit.load_document_version_by_identity(
                run.tenant_id,
                message.document_asset_id,
                message.content_checksum,
                message.indexing_policy_version,
            )
            published = (
                unit.load_index_snapshot(run.tenant_id, index.current_index_snapshot_id)
                if index is not None and index.current_index_snapshot_id is not None
                else None
            )
        if asset is None:
            raise DocumentationContextError(
                Layer1V4ErrorCode.DOCUMENT_NOT_FOUND, "Document asset not found"
            )
        metadata = next(
            (
                version.canonical_metadata
                for version in versions
                if version.version_number == message.document_asset_version
            ),
            None,
        )
        if not isinstance(metadata, CanonicalFileMetadata):
            raise DocumentationContextError(
                Layer1V4ErrorCode.DOCUMENT_VERSION_NOT_FOUND,
                "Document version metadata is unavailable",
            )
        if metadata.validation_status is ValidationStatus.ENCRYPTED:
            raise DocumentationContextError(
                Layer1V4ErrorCode.PARSE_BLOCKED, "Encrypted PDF cannot be parsed"
            )
        if metadata.size_bytes > MAX_DOCUMENT_BYTES:
            raise DocumentationContextError(
                Layer1V4ErrorCode.DOCUMENT_TOO_LARGE, "Document exceeds indexing budget"
            )
        if (
            index_artifacts_reusable(
                reusable,
                content_checksum=message.content_checksum,
                indexing_policy_version=message.indexing_policy_version,
            )
            and reusable is not None
            and published is not None
            and published.document_version_id == reusable.id
            and published.state is IndexSnapshotState.PUBLISHED
            and retain_published_search_target(index)
        ):
            return {
                "result_type": "INDEX_DOCUMENT",
                "complete": True,
                "document_version_id": str(reusable.id),
                "index_snapshot_id": str(published.id),
                "chunk_count": published.chunk_count,
                "warning_count": published.warning_count,
                "reused_artifacts": True,
                "parser_profile": reusable.parser_profile,
                "lexical_profile": published.lexical_profile,
                "semantic_profile": published.semantic_profile,
            }
        content = self._loader.load(
            asset,
            tenant_id=run.tenant_id,
            expected_checksum=message.content_checksum,
            expected_version=message.document_asset_version,
        )
        if sha256(content.payload).hexdigest() != message.content_checksum:
            raise DocumentationContextError(
                Layer1V4ErrorCode.CHECKSUM_MISMATCH,
                "Document content checksum does not match the catalog",
            )
        if len(content.payload) > MAX_DOCUMENT_BYTES:
            raise DocumentationContextError(
                Layer1V4ErrorCode.DOCUMENT_TOO_LARGE, "Document exceeds indexing budget"
            )
        parser = self._parsers.resolve(content.media_type)
        blocks = parser.parse(content)
        structure = tuple(
            StructureBlock(
                ordinal=block.ordinal,
                kind=block.kind,
                heading_path=block.heading_path,
                location=block.location,
                text=block.text,
                text_checksum=block.text_checksum,
            )
            for block in blocks
        )
        document_version_id = uuid4()
        snapshot_id = uuid4()
        chunks = self._chunker.chunk(
            document_version_id=document_version_id,
            source_asset_id=asset.id,
            source_asset_version=message.document_asset_version,
            blocks=structure,
            parser_profile=parser.profile_id,
            tenant_id=run.tenant_id,
            snapshot_id=snapshot_id,
        )
        if not chunks:
            raise DocumentationContextError(
                Layer1V4ErrorCode.CHUNKING_FAILED, "No chunks were produced"
            )
        if len(chunks) > MAX_CHUNKS:
            raise DocumentationContextError(
                Layer1V4ErrorCode.DOCUMENT_TOO_LARGE, "Chunk budget was exceeded"
            )
        version = DocumentVersion(
            id=document_version_id,
            tenant_id=run.tenant_id,
            document_asset_id=asset.id,
            source_id=asset.source_id,
            asset_version_number=message.document_asset_version,
            content_checksum=message.content_checksum,
            mime_type=content.media_type,
            indexing_policy_version=message.indexing_policy_version,
            parser_profile=parser.profile_id,
            created_at=now,
        )
        snapshot = IndexSnapshot(
            id=snapshot_id,
            tenant_id=run.tenant_id,
            document_version_id=document_version_id,
            state=IndexSnapshotState.PUBLISHED,
            chunk_count=len(chunks),
            warning_count=0,
            lexical_profile=LEXICAL_PROFILE,
            semantic_profile=SEMANTIC_PROFILE,
            published_at=now,
            created_at=now,
        )
        base_index = index or _empty_index(asset, now)
        indexed = replace(
            mark_indexed(base_index, snapshot),
            last_index_run_id=run.id,
            updated_at=now,
        )
        with self._repository.transaction() as unit:
            unit.persist_document_index_artifacts(
                index=indexed,
                version=version,
                snapshot=snapshot,
                chunks=chunks,
                previous_snapshot_id=(
                    base_index.current_index_snapshot_id
                    if retain_published_search_target(base_index)
                    else None
                ),
            )
        return {
            "result_type": "INDEX_DOCUMENT",
            "complete": True,
            "document_version_id": str(document_version_id),
            "index_snapshot_id": str(snapshot_id),
            "chunk_count": len(chunks),
            "warning_count": 0,
            "reused_artifacts": False,
            "parser_profile": parser.profile_id,
            "lexical_profile": LEXICAL_PROFILE,
            "semantic_profile": SEMANTIC_PROFILE,
        }


def _empty_index(asset: DataAsset, now: datetime) -> DocumentIndex:
    return DocumentIndex(
        tenant_id=asset.tenant_id,
        source_id=asset.source_id,
        document_asset_id=asset.id,
        document_role=DocumentRole.UNKNOWN,
        state=DocumentIndexState.INDEXING,
        current_document_version_id=None,
        current_index_snapshot_id=None,
        last_index_run_id=None,
        updated_at=now,
    )
