"""Start an asynchronous INDEX_DOCUMENT run against an existing F002 file asset."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.operation_publisher import (
    DispatchOutcome,
    OperationPublication,
    OperationPublisher,
)
from data_platform.layer1.contracts.errors import (
    DocumentationContextError,
    Layer1V4ErrorCode,
    ResourceNotFoundError,
)
from data_platform.layer1.contracts.v4.common import V4ErrorEnvelope
from data_platform.layer1.contracts.v4.index import (
    DocumentIndexStateResponse,
    IndexDocumentRequest,
    IndexDocumentResult,
    IndexRun,
    IndexRunAccepted,
)
from data_platform.layer1.domain.document_index import (
    DocumentIndex,
    DocumentIndexState,
    DocumentRole,
    index_artifacts_reusable,
    retain_published_search_target,
)
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalFileMetadata,
    ChecksumStatus,
)
from data_platform.layer1.domain.operation import (
    OperationRequest,
    OperationRun,
    OperationType,
    index_document_request_fingerprint,
)
from data_platform.layer1.infrastructure.parsers import DocumentParserRegistry
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock

INDEXING_POLICY_VERSION = "indexing-policy-f004-v1"
_SUPPORTED_ASSET = AssetType.PDF_DOCUMENT


def _media_type(metadata: CanonicalFileMetadata) -> str:
    raw = metadata.detected_media_type or metadata.declared_media_type or ""
    return raw.split(";", 1)[0].strip()


class StartIndexDocument:
    def __init__(
        self,
        repository: CatalogRepository,
        publisher: OperationPublisher,
        parsers: DocumentParserRegistry,
        clock: Clock,
        *,
        deadline_seconds: int = 120,
    ) -> None:
        self._repository = repository
        self._publisher = publisher
        self._parsers = parsers
        self._clock = clock
        self._deadline = timedelta(seconds=deadline_seconds)

    def execute(
        self,
        asset_id: UUID,
        body: IndexDocumentRequest,
        *,
        idempotency_key: str,
        context: AccessContext,
    ) -> IndexRunAccepted:
        now = self._clock.now()
        with self._repository.transaction() as unit:
            asset = unit.get_asset(context.tenant_id, asset_id)
            if asset is None or asset.asset_type is not _SUPPORTED_ASSET:
                raise ResourceNotFoundError("Document asset not found")
            if asset.current_version_number != body.document_asset_version:
                raise DocumentationContextError(
                    Layer1V4ErrorCode.DOCUMENT_VERSION_NOT_FOUND,
                    "Requested document version is not current",
                )
            versions = unit.list_versions(context.tenant_id, asset.id)
            metadata = next(
                (
                    version.canonical_metadata
                    for version in versions
                    if version.version_number == body.document_asset_version
                ),
                None,
            )
            if not isinstance(metadata, CanonicalFileMetadata):
                raise DocumentationContextError(
                    Layer1V4ErrorCode.DOCUMENT_VERSION_NOT_FOUND,
                    "Document version metadata is unavailable",
                )
            if (
                metadata.checksum.status is not ChecksumStatus.AVAILABLE
                or metadata.checksum.value is None
            ):
                raise DocumentationContextError(
                    Layer1V4ErrorCode.CHECKSUM_MISMATCH,
                    "Document checksum is unavailable",
                )
            self._parsers.resolve(_media_type(metadata))
            source = unit.lock_source(context.tenant_id, asset.source_id)
            if source is None:
                raise ResourceNotFoundError("Source not found")
            policy = body.indexing_policy_version
            fingerprint = index_document_request_fingerprint(
                asset.id,
                body.document_asset_version,
                metadata.checksum.value,
                policy,
            )
            existing_request = unit.get_operation_request(
                context.tenant_id,
                source.id,
                OperationType.INDEX_DOCUMENT,
                idempotency_key,
            )
            if existing_request is not None:
                if existing_request.request_fingerprint != fingerprint:
                    raise DocumentationContextError(
                        Layer1V4ErrorCode.INDEX_VERSION_CONFLICT,
                        "Idempotency key was used for different index input",
                    )
                return IndexRunAccepted(run_id=existing_request.run_id, reused=True)
            active = unit.find_active_index_run(context.tenant_id, fingerprint)
            if active is not None:
                alias = OperationRequest(
                    tenant_id=context.tenant_id,
                    source_id=source.id,
                    operation_type=OperationType.INDEX_DOCUMENT,
                    idempotency_key=idempotency_key,
                    request_fingerprint=fingerprint,
                    run_id=active.id,
                    created_at=now,
                )
                unit.add_operation_request(alias)
                return IndexRunAccepted(run_id=active.id, reused=True)
            reusable = unit.load_document_version_by_identity(
                context.tenant_id,
                asset.id,
                metadata.checksum.value,
                policy,
            )
            existing_index = unit.load_document_index(context.tenant_id, asset.id)
            if (
                index_artifacts_reusable(
                    reusable,
                    content_checksum=metadata.checksum.value,
                    indexing_policy_version=policy,
                )
                and retain_published_search_target(existing_index)
                and existing_index is not None
                and existing_index.last_index_run_id is not None
            ):
                return IndexRunAccepted(
                    run_id=existing_index.last_index_run_id,
                    reused=True,
                )
            run = OperationRun.queued(
                tenant_id=context.tenant_id,
                source_id=source.id,
                operation_type=OperationType.INDEX_DOCUMENT,
                configuration_version=source.current_configuration_version,
                scope_version=None,
                correlation_id=context.correlation_id,
                created_at=now,
                deadline_at=now + self._deadline,
                request_fingerprint=fingerprint,
            )
            request = OperationRequest(
                tenant_id=context.tenant_id,
                source_id=source.id,
                operation_type=OperationType.INDEX_DOCUMENT,
                idempotency_key=idempotency_key,
                request_fingerprint=fingerprint,
                run_id=run.id,
                created_at=now,
            )
            unit.add_operation(request, run)
            role = body.document_role or (
                existing_index.document_role if existing_index else DocumentRole.UNKNOWN
            )
            keep_current = retain_published_search_target(existing_index)
            unit.upsert_document_index(
                DocumentIndex(
                    tenant_id=context.tenant_id,
                    source_id=source.id,
                    document_asset_id=asset.id,
                    document_role=role,
                    state=(
                        DocumentIndexState.INDEXED
                        if keep_current
                        else DocumentIndexState.INDEXING
                    ),
                    current_document_version_id=(
                        existing_index.current_document_version_id
                        if keep_current and existing_index is not None
                        else None
                    ),
                    current_index_snapshot_id=(
                        existing_index.current_index_snapshot_id
                        if keep_current and existing_index is not None
                        else None
                    ),
                    last_index_run_id=run.id,
                    updated_at=now,
                )
            )

        try:
            outcome = self._publisher.publish(
                OperationPublication(
                    run=run,
                    environment_id=context.environment_id,
                    idempotency_key=idempotency_key,
                    document_asset_id=asset.id,
                    document_asset_version=body.document_asset_version,
                    content_checksum=metadata.checksum.value,
                    indexing_policy_version=policy,
                )
            )
        except Exception:
            outcome = DispatchOutcome(confirmed=False, attempts=1)
        with self._repository.transaction() as unit:
            unit.record_dispatch(
                context.tenant_id,
                run.id,
                confirmed=outcome.confirmed,
                attempts=outcome.attempts,
                now=self._clock.now(),
            )
        return IndexRunAccepted(run_id=run.id, reused=False)


class GetIndexRunV4:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, run_id: UUID, context: AccessContext) -> IndexRun:
        with self._repository.transaction() as unit:
            run = unit.get_operation(context.tenant_id, run_id)
            index = unit.find_document_index_by_run(context.tenant_id, run_id)
            asset = (
                unit.get_asset(context.tenant_id, index.document_asset_id)
                if index is not None
                else None
            )
        if run is None or run.operation_type is not OperationType.INDEX_DOCUMENT or index is None:
            raise ResourceNotFoundError("Index run not found")
        result = None
        error = None
        summary = run.result_summary
        if summary is not None:
            result = IndexDocumentResult.model_validate(summary)
        if run.error_code is not None and run.error_message is not None:
            error = V4ErrorEnvelope(
                code=run.error_code,
                message=run.error_message,
                retryable=bool(run.retryable),
            )
        asset_id = index.document_asset_id
        version = asset.current_version_number if asset is not None else 1
        if isinstance(summary, dict) and "document_asset_version" in summary:
            version = int(summary["document_asset_version"])
        return IndexRun(
            run_id=run.id,
            source_id=run.source_id,
            document_asset_id=asset_id,
            document_asset_version=version,
            state=run.state.value,  # type: ignore[arg-type]
            indexing_policy_version=INDEXING_POLICY_VERSION,
            correlation_id=run.correlation_id,
            created_at=run.created_at,
            completed_at=run.completed_at,
            result=result,
            error=error,
        )


class GetDocumentIndexStateV4:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, asset_id: UUID, context: AccessContext) -> DocumentIndexStateResponse:
        with self._repository.transaction() as unit:
            asset = unit.get_asset(context.tenant_id, asset_id)
            index = unit.load_document_index(context.tenant_id, asset_id)
        if asset is None:
            raise ResourceNotFoundError("Document asset not found")
        if index is None:
            return DocumentIndexStateResponse(
                document_asset_id=asset_id,
                document_role=DocumentRole.UNKNOWN,
                state=DocumentIndexState.REGISTERED,
            )
        return DocumentIndexStateResponse(
            document_asset_id=asset_id,
            document_role=index.document_role,
            state=index.state,
            current_document_version_id=index.current_document_version_id,
            current_index_snapshot_id=index.current_index_snapshot_id,
            last_index_run_id=index.last_index_run_id,
        )
