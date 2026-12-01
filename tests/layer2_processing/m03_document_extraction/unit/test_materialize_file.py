import hashlib
from base64 import b64encode
from datetime import UTC, datetime
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import pytest

from data_platform.layer1_integration.contracts.v2 import (
    FileAssetReadRequestV2,
    FileByteChunkV2,
    FileReadHandleV2,
    ImmutableFileDescriptorV2,
    PublishedFileSnapshotV2,
    immutable_file_binding_digest,
)
from data_platform.layer1_integration.m03_validation_discovery.contracts.v1.common import (
    AdapterPinV1,
)
from data_platform.layer2_processing.m03_document_extraction.application import MaterializeFile
from data_platform.layer2_processing.m03_document_extraction.domain import ExtractionPolicy
from data_platform.layer2_processing.m03_document_extraction.infrastructure.content import (
    LocalExtractionContentStore,
)


def _request() -> FileAssetReadRequestV2:
    from uuid import uuid4

    return FileAssetReadRequestV2(
        organization_id="acme",
        source_id=uuid4(),
        config_version_id=uuid4(),
        manifest_id=uuid4(),
        manifest_version=1,
        reference_id=uuid4(),
        asset_id="txt",
        adapter_pin=AdapterPinV1(key="drive", version="2", checksum="a" * 64),
        read_policy_version="M03-FILE-READ-1",
    )


class Reader:
    def __init__(self, request: FileAssetReadRequestV2, body: bytes) -> None:
        self.body = body
        self.calls = 0
        snapshot = PublishedFileSnapshotV2(
            **request.model_dump(exclude={"byte_range", "read_policy_version"}),
            provider_file_id="txt",
            provider_version="1",
            provider_modified_at=datetime(2026, 10, 27, tzinfo=UTC),
            mime_type="text/plain",
            size=len(body),
            provider_checksum=hashlib.md5(body, usedforsecurity=False).hexdigest(),
        )
        digest = immutable_file_binding_digest(snapshot)
        self.handle = FileReadHandleV2(
            handle_id=uuid5(NAMESPACE_URL, f"l1-file-v2:{digest}"),
            descriptor=ImmutableFileDescriptorV2(
                snapshot=snapshot,
                immutable_binding_digest=digest,
                metadata_observed_at=datetime(2026, 10, 27, tzinfo=UTC),
                read_policy_version="M03-FILE-READ-1",
            ),
        )

    def open_file_v2(self, request: FileAssetReadRequestV2) -> FileReadHandleV2:
        self.calls += 1
        return self.handle

    def read_file_chunk_v2(
        self, request: FileAssetReadRequestV2, handle: FileReadHandleV2
    ) -> FileByteChunkV2:
        self.calls += 1
        assert request.byte_range is not None
        content = self.body[request.byte_range.start : request.byte_range.end_exclusive]
        return FileByteChunkV2(
            handle_id=handle.handle_id,
            immutable_binding_digest=handle.descriptor.immutable_binding_digest,
            byte_range=request.byte_range,
            content=b64encode(content),
            checksum_sha256=hashlib.sha256(content).hexdigest(),
            eof=request.byte_range.end_exclusive == len(self.body),
        )


@pytest.mark.unit
def test_bounded_ranges_resume_to_one_sha256_seal(tmp_path: Path) -> None:
    request = _request()
    body = b"a" * 17
    reader = Reader(request, body)
    service = MaterializeFile(reader, LocalExtractionContentStore(tmp_path))
    verified = service(request, ExtractionPolicy(range_bytes=4))
    assert verified.receipt.sealed_sha256 == hashlib.sha256(body).hexdigest()
    assert reader.calls == 6  # one open plus five separately authorized ranges


def test_retry_reuses_sealed_immutable_content_without_downloading_ranges(tmp_path: Path) -> None:
    request = _request()
    reader = Reader(request, b"bounded-file-content")
    service = MaterializeFile(reader, LocalExtractionContentStore(tmp_path))
    first = service(request, ExtractionPolicy(range_bytes=4))
    calls_after_first = reader.calls

    second = service(request, ExtractionPolicy(range_bytes=4))

    assert reader.calls == calls_after_first + 1  # binding revalidation only; no range download
    assert second.receipt.immutable_binding_digest == first.receipt.immutable_binding_digest
    assert second.receipt.expected_size == first.receipt.expected_size
    assert second.receipt.sealed_sha256 == first.receipt.sealed_sha256
    assert second.raw_reference == first.raw_reference


@pytest.mark.unit
def test_zero_and_oversize_files_fail_closed(tmp_path: Path) -> None:
    request = _request()
    with pytest.raises(ValueError):
        Reader(request, b"")
    reader = Reader(request, b"12345")
    with pytest.raises(ValueError, match="LIMIT"):
        MaterializeFile(reader, LocalExtractionContentStore(tmp_path))(
            request, ExtractionPolicy(max_file_bytes=4, range_bytes=4, max_unit_bytes=4)
        )
