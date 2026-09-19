"""Index worker, content loader, and parser registry branches."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.application.use_cases.execute_index_document import (
    ExecuteIndexDocument,
    IndexExecutionOutcome,
)
from data_platform.layer1.application.use_cases.retrieve_context import GetContextPackage
from data_platform.layer1.application.use_cases.start_index_document import GetDocumentIndexStateV4
from data_platform.layer1.contracts.errors import (
    DocumentationContextError,
    Layer1V4ErrorCode,
    ResourceNotFoundError,
)
from data_platform.layer1.contracts.v4.index import Layer1OperationTaskV2
from data_platform.layer1.domain.chunking import StructureAwareChunker
from data_platform.layer1.domain.document_index import DocumentIndexState, DocumentRole
from data_platform.layer1.domain.metadata import (
    AssetType,
    DataAsset,
    FileExternalIdentity,
    ObservationStatus,
    ValidationStatus,
)
from data_platform.layer1.domain.operation import OperationRun, OperationType, as_legacy_operation
from data_platform.layer1.infrastructure.object_store.content import (
    ObjectStoreDocumentContentLoader,
    StaticDocumentContentLoader,
)
from data_platform.layer1.infrastructure.parsers import DocumentParserRegistry, MarkdownParser
from data_platform.layer1.workers.index_document_task import IndexDocumentTaskHandler
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 19, 8, tzinfo=UTC)
TENANT = "synthetic-tenant"
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _asset(asset_id: UUID) -> DataAsset:
    return DataAsset(
        id=asset_id,
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        external_identity=FileExternalIdentity("doc.md"),
        external_identity_fingerprint="a" * 64,
        display_name="doc.md",
        asset_type=AssetType.PDF_DOCUMENT,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=uuid4(),
        current_version_number=1,
        current_fingerprint="b" * 64,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=uuid4(),
        row_version=1,
        current_validation_status=ValidationStatus.VALID,
    )


def _queued() -> OperationRun:
    return OperationRun.queued(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        operation_type=OperationType.INDEX_DOCUMENT,
        configuration_version=1,
        scope_version=None,
        correlation_id=uuid4(),
        created_at=NOW,
        deadline_at=NOW + timedelta(minutes=5),
        request_fingerprint="c" * 64,
    )


def _message(run: OperationRun, asset_id: UUID, checksum: str) -> Layer1OperationTaskV2:
    return Layer1OperationTaskV2(
        schema_version="2.0",
        producer="data-platform-api",
        operation="index_document",
        run_id=run.id,
        source_id=SOURCE_ID,
        document_asset_id=asset_id,
        document_asset_version=1,
        content_checksum=checksum,
        indexing_policy_version="indexing-policy-f004-v1",
        configuration_version=1,
        environment_id="data-platform-dev",
        tenant_id=TENANT,
        correlation_id=run.correlation_id,
        idempotency_key="f004-index-unit-01",
        request_checksum=checksum,
        published_at=NOW,
        deadline_at=NOW + timedelta(minutes=5),
    )


class _EmptyCatalog:
    def get_asset(self, tenant_id: str, asset_id: UUID) -> None:
        del tenant_id, asset_id
        return None

    def list_versions(self, tenant_id: str, asset_id: UUID) -> tuple[object, ...]:
        del tenant_id, asset_id
        return ()

    def load_document_index(self, tenant_id: str, asset_id: UUID) -> None:
        del tenant_id, asset_id
        return None

    def load_document_version_by_identity(
        self,
        tenant_id: str,
        asset_id: UUID,
        checksum: str,
        policy: str,
    ) -> None:
        del tenant_id, asset_id, checksum, policy
        return None

    def complete_index_failure(self, *args: object, **kwargs: object) -> None:
        del args, kwargs

    def get_source(self, tenant_id: str, source_id: UUID) -> None:
        del tenant_id, source_id
        return None

    def get_configuration(self, tenant_id: str, source_id: UUID, version: int) -> None:
        del tenant_id, source_id, version
        return None

    def get_context_package_payload(self, tenant_id: str, package_id: UUID) -> None:
        del tenant_id, package_id
        return None

    def load_document_index_state(self, tenant_id: str, asset_id: UUID) -> None:
        del tenant_id, asset_id
        return None

    def get_operation(self, tenant_id: str, run_id: UUID) -> None:
        del tenant_id, run_id
        return None

    def find_document_index_by_run(self, tenant_id: str, run_id: UUID) -> None:
        del tenant_id, run_id
        return None


class _Repo:
    def __init__(self, unit: _EmptyCatalog) -> None:
        self.unit = unit

    @contextmanager
    def transaction(self) -> Iterator[_EmptyCatalog]:
        yield self.unit


def test_as_legacy_operation_rejects_index_document() -> None:
    with pytest.raises(ValueError, match="not a v1/v2/v3"):
        as_legacy_operation(OperationType.INDEX_DOCUMENT)
    assert as_legacy_operation(OperationType.DISCOVERY) == "discovery"
    assert as_legacy_operation(OperationType.CONNECTION_TEST) == "connection_test"


def test_parser_registry_rejects_unsupported_media() -> None:
    registry = DocumentParserRegistry((MarkdownParser(),))
    with pytest.raises(DocumentationContextError) as raised:
        registry.resolve("application/pdf")
    assert raised.value.code == Layer1V4ErrorCode.DOCUMENT_FORMAT_UNSUPPORTED.value


def test_static_loader_missing_and_checksum_mismatch() -> None:
    asset = _asset(uuid4())
    payload = b"# hi\n"
    digest = sha256(payload).hexdigest()
    loader = StaticDocumentContentLoader({})
    with pytest.raises(DocumentationContextError) as missing:
        loader.load(asset, tenant_id=TENANT, expected_checksum=digest, expected_version=1)
    assert missing.value.code == Layer1V4ErrorCode.CONTENT_REFERENCE_UNAVAILABLE.value
    present = StaticDocumentContentLoader(
        {asset.id: DocumentContent("ref", digest, "text/markdown", payload)}
    )
    with pytest.raises(DocumentationContextError) as mismatch:
        present.load(asset, tenant_id=TENANT, expected_checksum="d" * 64, expected_version=1)
    assert mismatch.value.code == Layer1V4ErrorCode.CHECKSUM_MISMATCH.value


def test_object_store_loader_requires_pdf_collection_source() -> None:
    loader = ObjectStoreDocumentContentLoader(_Repo(_EmptyCatalog()), object(), object())
    with pytest.raises(DocumentationContextError) as raised:
        loader.load(
            _asset(uuid4()), tenant_id=TENANT, expected_checksum="e" * 64, expected_version=1
        )
    assert raised.value.code == Layer1V4ErrorCode.CONTENT_REFERENCE_UNAVAILABLE.value


def test_index_task_handler_without_executor_is_claimed() -> None:
    run = _queued()
    outcome = IndexDocumentTaskHandler().execute(run, _message(run, uuid4(), "f" * 64))
    assert outcome.status == "claimed"
    assert outcome.effective_result is True


class _StubExecutor:
    def execute(self, run: OperationRun, message: Layer1OperationTaskV2) -> IndexExecutionOutcome:
        del message
        return IndexExecutionOutcome("succeeded", run.id, run.execution_attempt_count, True)


def test_index_task_handler_maps_executor_outcome() -> None:
    run = _queued()
    outcome = IndexDocumentTaskHandler(_StubExecutor()).execute(
        run, _message(run, uuid4(), "f" * 64)
    )
    assert outcome.status == "succeeded"


def test_execute_index_fails_without_claim_token() -> None:
    run = _queued()
    outcome = ExecuteIndexDocument(
        _Repo(_EmptyCatalog()),
        StaticDocumentContentLoader({}),
        DocumentParserRegistry((MarkdownParser(),)),
        StructureAwareChunker(),
        FixedClock(NOW),
    ).execute(run, _message(run, uuid4(), "f" * 64))
    assert outcome.status == "failed"
    assert outcome.effective_result is False


def test_execute_index_maps_missing_asset_to_failure() -> None:
    token = uuid4()
    run = _queued().start(execution_token=token, now=NOW)
    outcome = ExecuteIndexDocument(
        _Repo(_EmptyCatalog()),
        StaticDocumentContentLoader({}),
        DocumentParserRegistry((MarkdownParser(),)),
        StructureAwareChunker(),
        FixedClock(NOW),
    ).execute(run, _message(run, uuid4(), "f" * 64))
    assert outcome.status == "failed"
    assert outcome.effective_result is True


def test_get_context_package_and_index_state_not_found() -> None:
    context = AccessContext("f001-test", TENANT, "local-developer", uuid4())
    with pytest.raises(ResourceNotFoundError, match="Context package not found"):
        GetContextPackage(_Repo(_EmptyCatalog())).execute(uuid4(), context)
    with pytest.raises(ResourceNotFoundError, match="Document asset not found"):
        GetDocumentIndexStateV4(_Repo(_EmptyCatalog())).execute(uuid4(), context)


class _AssetCatalog(_EmptyCatalog):
    def __init__(self, asset: DataAsset) -> None:
        self._asset = asset

    def get_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None:
        del tenant_id
        return self._asset if asset_id == self._asset.id else None


def test_get_document_index_state_registered_without_index() -> None:
    asset = _asset(uuid4())
    context = AccessContext("f001-test", TENANT, "local-developer", uuid4())
    response = GetDocumentIndexStateV4(_Repo(_AssetCatalog(asset))).execute(asset.id, context)
    assert response.state is DocumentIndexState.REGISTERED
    assert response.document_role is DocumentRole.UNKNOWN
