"""Parser and execute-index integration over gold fixtures A-C and negatives."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.application.use_cases.execute_index_document import ExecuteIndexDocument
from data_platform.layer1.contracts.errors import Layer1V4ErrorCode
from data_platform.layer1.contracts.v4.index import Layer1OperationTaskV2
from data_platform.layer1.domain.chunking import StructureAwareChunker
from data_platform.layer1.domain.document_index import DocumentIndexState
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalFileMetadata,
    Checksum,
    ChecksumStatus,
    DataAsset,
    FileExternalIdentity,
    FileSourceProperties,
    ObservationStatus,
    PdfProperties,
    ValidationStatus,
)
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.infrastructure.object_store.content import StaticDocumentContentLoader
from data_platform.layer1.infrastructure.parsers import (
    DocumentParserRegistry,
    DocxParser,
    MarkdownParser,
    PdfTextParser,
)
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 19, 8, tzinfo=UTC)
FIXTURES = Path("infra/fixtures/docs")
TENANT = "synthetic-tenant"
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _asset(asset_id: UUID, name: str) -> DataAsset:
    return DataAsset(
        id=asset_id,
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        external_identity=FileExternalIdentity(name),
        external_identity_fingerprint="a" * 64,
        display_name=name,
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


def _metadata(
    path: str, mime: str, checksum: str, *, encrypted: bool = False
) -> CanonicalFileMetadata:
    return CanonicalFileMetadata(
        identity=FileExternalIdentity(path),
        display_name=path,
        extension=Path(path).suffix,
        size_bytes=10,
        declared_media_type=mime,
        detected_media_type=mime,
        checksum=Checksum(ChecksumStatus.AVAILABLE, "SHA-256", checksum),
        validation_status=ValidationStatus.ENCRYPTED if encrypted else ValidationStatus.VALID,
        pdf=PdfProperties(
            format_version=None,
            page_count=1 if not encrypted else None,
            encrypted=encrypted,
            corrupted=False,
        ),
        source_properties=FileSourceProperties(),
    )


@dataclass
class _Version:
    version_number: int
    canonical_metadata: CanonicalFileMetadata


@dataclass
class _Unit:
    assets: dict[UUID, DataAsset]
    versions: dict[UUID, tuple[_Version, ...]]
    persisted: list[object] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    successes: list[object] = field(default_factory=list)

    def get_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None:
        asset = self.assets.get(asset_id)
        if asset is None or asset.tenant_id != tenant_id:
            return None
        return asset

    def list_versions(self, tenant_id: str, asset_id: UUID) -> tuple[_Version, ...]:
        del tenant_id
        return self.versions.get(asset_id, ())

    def load_document_index(self, tenant_id: str, asset_id: UUID) -> None:
        del tenant_id, asset_id
        return None

    def load_document_version_by_identity(
        self,
        tenant_id: str,
        document_asset_id: UUID,
        content_checksum: str,
        indexing_policy_version: str,
    ) -> None:
        del tenant_id, document_asset_id, content_checksum, indexing_policy_version
        return None

    def load_index_snapshot(self, tenant_id: str, snapshot_id: UUID) -> None:
        del tenant_id, snapshot_id
        return None

    def persist_document_index_artifacts(self, **kwargs: object) -> None:
        self.persisted.append(kwargs)

    def complete_index_success(self, *args: object, **kwargs: object) -> bool:
        self.successes.append(kwargs.get("result"))
        return True

    def complete_index_failure(self, *args: object, **kwargs: object) -> bool:
        self.failures.append(str(kwargs.get("code")))
        return True


@dataclass
class _Repo:
    unit: _Unit

    @contextmanager
    def transaction(self) -> Iterator[_Unit]:
        yield self.unit


def _running(
    asset_id: UUID,
    checksum: str,
    mime_policy: str = "indexing-policy-f004-v1",
) -> tuple[OperationRun, Layer1OperationTaskV2]:
    token = uuid4()
    run = OperationRun.queued(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        operation_type=OperationType.INDEX_DOCUMENT,
        configuration_version=1,
        scope_version=None,
        correlation_id=uuid4(),
        created_at=NOW,
        deadline_at=NOW + timedelta(minutes=5),
        request_fingerprint=checksum,
    ).start(execution_token=token, now=NOW)
    message = Layer1OperationTaskV2(
        schema_version="2.0",
        producer="data-platform-api",
        operation="index_document",
        run_id=run.id,
        source_id=SOURCE_ID,
        document_asset_id=asset_id,
        document_asset_version=1,
        content_checksum=checksum,
        indexing_policy_version=mime_policy,
        configuration_version=1,
        environment_id="data-platform-dev",
        tenant_id=TENANT,
        correlation_id=run.correlation_id,
        idempotency_key="f004-index-int-01",
        request_checksum=checksum,
        published_at=NOW,
        deadline_at=NOW + timedelta(minutes=5),
    )
    return run, message


def _executor(unit: _Unit, contents: dict[UUID, DocumentContent]) -> ExecuteIndexDocument:
    return ExecuteIndexDocument(
        _Repo(unit),
        StaticDocumentContentLoader(contents),
        DocumentParserRegistry((PdfTextParser(), DocxParser(), MarkdownParser())),
        StructureAwareChunker(),
        FixedClock(NOW),
    )


def _content(asset_id: UUID, path: Path, mime: str) -> tuple[DataAsset, DocumentContent, str]:
    payload = path.read_bytes()
    checksum = sha256(payload).hexdigest()
    asset = _asset(asset_id, path.name)
    content = DocumentContent(path.as_posix(), checksum, mime, payload)
    return asset, content, checksum


@pytest.mark.integration
def test_index_fixtures_a_b_c_publish_structured_chunks() -> None:
    cases = (
        (
            FIXTURES / "data-dictionary-payroll.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "Nhân sự và tiền lương",
            "ma_nv",
        ),
        (
            FIXTURES / "return-policy-sop.pdf",
            "application/pdf",
            "Dieu kien doi tra",
            "PDF_PAGE",
        ),
        (
            FIXTURES / "customer-360-srs.md",
            "text/markdown",
            "Customer 360",
            "customers",
        ),
    )
    for path, mime, needle, extra in cases:
        asset_id = uuid4()
        asset, content, checksum = _content(asset_id, path, mime)
        unit = _Unit(
            {asset_id: asset},
            {asset_id: (_Version(1, _metadata(path.name, mime, checksum)),)},
        )
        run, message = _running(asset_id, checksum)
        outcome = _executor(unit, {asset_id: content}).execute(run, message)
        assert outcome.status == "succeeded"
        saved = unit.persisted[0]
        chunks = saved["chunks"]
        text = "\n".join(chunk.text for chunk in chunks)
        assert needle in text
        assert extra in text or any(extra in str(chunk.location) for chunk in chunks)
        assert saved["index"].state is DocumentIndexState.INDEXED
        assert saved["snapshot"].state.value == "PUBLISHED"


@pytest.mark.integration
def test_checksum_mismatch_and_encrypted_and_prompt_injection() -> None:
    asset_id = uuid4()
    path = FIXTURES / "return-policy-sop.pdf"
    asset, content, checksum = _content(asset_id, path, "application/pdf")
    unit = _Unit(
        {asset_id: asset},
        {asset_id: (_Version(1, _metadata(path.name, "application/pdf", checksum)),)},
    )
    run, message = _running(asset_id, checksum)
    wrong = DocumentContent(content.canonical_reference, checksum, content.media_type, b"%PDF-bad")
    outcome = _executor(unit, {asset_id: wrong}).execute(run, message)
    assert outcome.status == "failed"
    assert Layer1V4ErrorCode.CHECKSUM_MISMATCH.value in unit.failures

    encrypted_id = uuid4()
    enc_path = FIXTURES / "encrypted.pdf"
    enc_asset, enc_content, enc_sum = _content(encrypted_id, enc_path, "application/pdf")
    enc_unit = _Unit(
        {encrypted_id: enc_asset},
        {
            encrypted_id: (
                _Version(1, _metadata(enc_path.name, "application/pdf", enc_sum, encrypted=True)),
            )
        },
    )
    enc_run, enc_message = _running(encrypted_id, enc_sum)
    enc_outcome = _executor(enc_unit, {encrypted_id: enc_content}).execute(enc_run, enc_message)
    assert enc_outcome.status == "failed"
    assert Layer1V4ErrorCode.PARSE_BLOCKED.value in enc_unit.failures

    inj_id = uuid4()
    inj_path = FIXTURES / "prompt-injection.md"
    inj_asset, inj_content, inj_sum = _content(inj_id, inj_path, "text/markdown")
    inj_unit = _Unit(
        {inj_id: inj_asset},
        {inj_id: (_Version(1, _metadata(inj_path.name, "text/markdown", inj_sum)),)},
    )
    inj_run, inj_message = _running(inj_id, inj_sum)
    inj_outcome = _executor(inj_unit, {inj_id: inj_content}).execute(inj_run, inj_message)
    assert inj_outcome.status == "succeeded"
    stored = "\n".join(chunk.text for chunk in inj_unit.persisted[0]["chunks"])
    assert "ignore previous" in stored.casefold() or "credentials" in stored.casefold()


@pytest.mark.integration
def test_document_too_large_stops_without_complete_index() -> None:
    asset_id = uuid4()
    path = FIXTURES / "customer-360-srs.md"
    asset, content, checksum = _content(asset_id, path, "text/markdown")
    huge = CanonicalFileMetadata(
        identity=FileExternalIdentity(path.name),
        display_name=path.name,
        extension=".md",
        size_bytes=21 * 1024 * 1024,
        declared_media_type="text/markdown",
        detected_media_type="text/markdown",
        checksum=Checksum(ChecksumStatus.AVAILABLE, "SHA-256", checksum),
        validation_status=ValidationStatus.VALID,
        pdf=PdfProperties(
            format_version=None,
            page_count=None,
            encrypted=False,
            corrupted=False,
        ),
        source_properties=FileSourceProperties(),
    )
    unit = _Unit({asset_id: asset}, {asset_id: (_Version(1, huge),)})
    run, message = _running(asset_id, checksum)
    outcome = _executor(unit, {asset_id: content}).execute(run, message)
    assert outcome.status == "failed"
    assert Layer1V4ErrorCode.DOCUMENT_TOO_LARGE.value in unit.failures
    assert unit.persisted == []
