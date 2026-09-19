"""Concurrent index, atomic publish, superseded-after-commit, failed reindex."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from hashlib import sha256
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.application.ports.operation_publisher import (
    DispatchOutcome,
    OperationPublication,
)
from data_platform.layer1.application.use_cases.start_index_document import StartIndexDocument
from data_platform.layer1.contracts.errors import Layer1V4ErrorCode
from data_platform.layer1.contracts.v4.index import IndexDocumentRequest
from data_platform.layer1.domain.document_index import (
    ChunkLifecycleState,
    DocumentChunk,
    DocumentIndex,
    DocumentIndexState,
    DocumentVersion,
    IndexSnapshot,
)
from data_platform.layer1.domain.operation import OperationRequest, OperationRun
from data_platform.layer1.infrastructure.parsers import (
    DocumentParserRegistry,
    DocxParser,
    MarkdownParser,
    PdfTextParser,
)
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f004_indexing import (
    FIXTURES,
    NOW,
    SOURCE_ID,
    TENANT,
    _content,
    _executor,
    _metadata,
    _running,
    _Version,
)

CONTEXT = AccessContext("f001-test", TENANT, "local-developer", uuid4())
PAYROLL = FIXTURES / "data-dictionary-payroll.docx"
PAYROLL_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@dataclass
class _Publisher:
    publications: list[OperationPublication] = field(default_factory=list)

    def publish(self, publication: OperationPublication) -> DispatchOutcome:
        self.publications.append(publication)
        return DispatchOutcome(True, 1)


@dataclass
class _Catalog:
    assets: dict[UUID, object]
    versions: dict[UUID, tuple[_Version, ...]]
    source: object = field(
        default_factory=lambda: SimpleNamespace(id=SOURCE_ID, current_configuration_version=1)
    )
    requests: dict[str, OperationRequest] = field(default_factory=dict)
    runs: dict[UUID, OperationRun] = field(default_factory=dict)
    index: DocumentIndex | None = None
    doc_versions: list[DocumentVersion] = field(default_factory=list)
    snapshots: dict[UUID, IndexSnapshot] = field(default_factory=dict)
    chunks: list[DocumentChunk] = field(default_factory=list)
    persisted: list[object] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    successes: list[object] = field(default_factory=list)

    def get_asset(self, tenant_id: str, asset_id: UUID) -> object | None:
        del tenant_id
        return self.assets.get(asset_id)

    def list_versions(self, tenant_id: str, asset_id: UUID) -> tuple[_Version, ...]:
        del tenant_id
        return self.versions.get(asset_id, ())

    def lock_source(self, tenant_id: str, source_id: UUID) -> object | None:
        del tenant_id
        return self.source if source_id == SOURCE_ID else None

    def get_operation_request(
        self,
        tenant_id: str,
        source_id: UUID,
        operation_type: object,
        idempotency_key: str,
    ) -> OperationRequest | None:
        del tenant_id, source_id, operation_type
        return self.requests.get(idempotency_key)

    def find_active_index_run(
        self, tenant_id: str, request_fingerprint: str
    ) -> OperationRun | None:
        del tenant_id
        for run in self.runs.values():
            if run.request_fingerprint == request_fingerprint and not run.terminal:
                return run
        return None

    def load_document_index(self, tenant_id: str, asset_id: UUID) -> DocumentIndex | None:
        del tenant_id, asset_id
        return self.index

    def load_document_version_by_identity(
        self,
        tenant_id: str,
        document_asset_id: UUID,
        content_checksum: str,
        indexing_policy_version: str,
    ) -> DocumentVersion | None:
        del tenant_id
        for version in self.doc_versions:
            if (
                version.document_asset_id == document_asset_id
                and version.content_checksum == content_checksum
                and version.indexing_policy_version == indexing_policy_version
            ):
                return version
        return None

    def load_index_snapshot(self, tenant_id: str, snapshot_id: UUID) -> IndexSnapshot | None:
        del tenant_id
        return self.snapshots.get(snapshot_id)

    def add_operation(self, request: OperationRequest, run: OperationRun) -> None:
        self.requests[request.idempotency_key] = request
        self.runs[run.id] = run

    def add_operation_request(self, request: OperationRequest) -> None:
        self.requests[request.idempotency_key] = request

    def upsert_document_index(self, index: DocumentIndex) -> None:
        self.index = index

    def record_dispatch(self, *args: object, **kwargs: object) -> None:
        del args, kwargs

    def persist_document_index_artifacts(
        self,
        *,
        index: DocumentIndex,
        version: DocumentVersion,
        snapshot: IndexSnapshot,
        chunks: tuple[DocumentChunk, ...] | list[DocumentChunk],
        previous_snapshot_id: UUID | None = None,
    ) -> None:
        if previous_snapshot_id is not None:
            self.chunks = [
                replace(chunk, state=ChunkLifecycleState.SUPERSEDED)
                if chunk.snapshot_id == previous_snapshot_id
                else chunk
                for chunk in self.chunks
            ]
        self.doc_versions.append(version)
        self.snapshots[snapshot.id] = snapshot
        self.chunks.extend(chunks)
        self.index = index
        self.persisted.append(
            {
                "index": index,
                "version": version,
                "snapshot": snapshot,
                "chunks": chunks,
                "previous_snapshot_id": previous_snapshot_id,
            }
        )

    def complete_index_success(self, *args: object, **kwargs: object) -> bool:
        del args
        self.successes.append(kwargs.get("result"))
        return True

    def complete_index_failure(self, *args: object, **kwargs: object) -> bool:
        del args
        self.failures.append(str(kwargs.get("code")))
        return True


@dataclass
class _CatalogRepo:
    unit: _Catalog

    @contextmanager
    def transaction(self) -> Iterator[_Catalog]:
        yield self.unit


def _parsers() -> DocumentParserRegistry:
    return DocumentParserRegistry((PdfTextParser(), DocxParser(), MarkdownParser()))


def _starter(unit: _Catalog, publisher: _Publisher) -> StartIndexDocument:
    return StartIndexDocument(_CatalogRepo(unit), publisher, _parsers(), FixedClock(NOW))


@pytest.mark.integration
def test_concurrent_index_is_one_effective_run() -> None:
    asset_id = uuid4()
    asset, _content_doc, checksum = _content(asset_id, PAYROLL, PAYROLL_MIME)
    unit = _Catalog(
        {asset_id: asset},
        {asset_id: (_Version(1, _metadata(PAYROLL.name, PAYROLL_MIME, checksum)),)},
    )
    publisher = _Publisher()
    start = _starter(unit, publisher)
    body = IndexDocumentRequest(document_asset_version=1)
    first = start.execute(asset_id, body, idempotency_key="f004-a-1", context=CONTEXT)
    second = start.execute(asset_id, body, idempotency_key="f004-a-2", context=CONTEXT)
    assert first.reused is False
    assert second.reused is True
    assert first.run_id == second.run_id
    assert len(publisher.publications) == 1


@pytest.mark.integration
def test_filename_change_same_checksum_reuses_published_artifacts() -> None:
    asset_id = uuid4()
    asset, content, checksum = _content(asset_id, PAYROLL, PAYROLL_MIME)
    unit = _Catalog(
        {asset_id: asset},
        {asset_id: (_Version(1, _metadata(PAYROLL.name, PAYROLL_MIME, checksum)),)},
    )
    run, message = _running(asset_id, checksum)
    assert _executor(unit, {asset_id: content}).execute(run, message).status == "succeeded"
    chunk_count = len(unit.chunks)
    unit.versions[asset_id] = (
        _Version(1, _metadata("payroll-renamed.docx", PAYROLL_MIME, checksum)),
    )
    accepted = _starter(unit, _Publisher()).execute(
        asset_id,
        IndexDocumentRequest(document_asset_version=1),
        idempotency_key="f004-rename",
        context=CONTEXT,
    )
    assert accepted.reused is True
    assert len(unit.chunks) == chunk_count
    assert unit.index is not None
    assert unit.index.state is DocumentIndexState.INDEXED


@pytest.mark.integration
def test_atomic_publish_supersedes_only_after_commit() -> None:
    asset_id = uuid4()
    asset, content, checksum = _content(asset_id, PAYROLL, PAYROLL_MIME)
    unit = _Catalog(
        {asset_id: asset},
        {asset_id: (_Version(1, _metadata(PAYROLL.name, PAYROLL_MIME, checksum)),)},
    )
    run, message = _running(asset_id, checksum)
    assert _executor(unit, {asset_id: content}).execute(run, message).status == "succeeded"
    original_snapshot = unit.index.current_index_snapshot_id if unit.index else None
    assert original_snapshot is not None
    assert all(chunk.state is ChunkLifecycleState.ACTIVE for chunk in unit.chunks)

    mutated_payload = content.payload + b"\n"
    new_checksum = sha256(mutated_payload).hexdigest()
    unit.versions[asset_id] = (
        _Version(1, _metadata(PAYROLL.name, PAYROLL_MIME, new_checksum)),
    )
    started = _starter(unit, _Publisher()).execute(
        asset_id,
        IndexDocumentRequest(document_asset_version=1),
        idempotency_key="f004-reindex",
        context=CONTEXT,
    )
    assert started.reused is False
    assert unit.index is not None
    assert unit.index.state is DocumentIndexState.INDEXED
    assert unit.index.current_index_snapshot_id == original_snapshot
    assert all(chunk.state is ChunkLifecycleState.ACTIVE for chunk in unit.chunks)

    mutated = DocumentContent(
        content.canonical_reference,
        new_checksum,
        content.media_type,
        mutated_payload,
    )
    reindex_run, reindex_message = _running(asset_id, new_checksum)
    second = _executor(unit, {asset_id: mutated}).execute(reindex_run, reindex_message)
    assert second.status == "succeeded"
    current = unit.index.current_index_snapshot_id if unit.index else None
    assert current is not None and current != original_snapshot
    old = [chunk for chunk in unit.chunks if chunk.snapshot_id == original_snapshot]
    new = [chunk for chunk in unit.chunks if chunk.snapshot_id == current]
    assert old and all(chunk.state is ChunkLifecycleState.SUPERSEDED for chunk in old)
    assert new and all(chunk.state is ChunkLifecycleState.ACTIVE for chunk in new)
    assert len(unit.doc_versions) == 2


@pytest.mark.integration
def test_failed_reindex_keeps_last_known_good() -> None:
    asset_id = uuid4()
    asset, content, checksum = _content(asset_id, PAYROLL, PAYROLL_MIME)
    unit = _Catalog(
        {asset_id: asset},
        {asset_id: (_Version(1, _metadata(PAYROLL.name, PAYROLL_MIME, checksum)),)},
    )
    run, message = _running(asset_id, checksum)
    assert _executor(unit, {asset_id: content}).execute(run, message).status == "succeeded"
    good_snapshot = unit.index.current_index_snapshot_id if unit.index else None
    good_version = unit.index.current_document_version_id if unit.index else None
    enc_path = FIXTURES / "encrypted.pdf"
    enc_asset, enc_content, enc_sum = _content(asset_id, enc_path, "application/pdf")
    unit.assets[asset_id] = enc_asset
    unit.versions[asset_id] = (
        _Version(1, _metadata(enc_path.name, "application/pdf", enc_sum, encrypted=True)),
    )
    fail_run, fail_message = _running(asset_id, enc_sum)
    failed = _executor(unit, {asset_id: enc_content}).execute(fail_run, fail_message)
    assert failed.status == "failed"
    assert Layer1V4ErrorCode.PARSE_BLOCKED.value in unit.failures
    assert unit.index is not None
    assert unit.index.state is DocumentIndexState.INDEXED
    assert unit.index.current_index_snapshot_id == good_snapshot
    assert unit.index.current_document_version_id == good_version
    assert all(
        chunk.state is ChunkLifecycleState.ACTIVE
        for chunk in unit.chunks
        if chunk.snapshot_id == good_snapshot
    )
    assert len(unit.persisted) == 1
