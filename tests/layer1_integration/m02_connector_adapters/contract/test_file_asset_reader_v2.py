import hashlib
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from data_platform.layer1_integration.contracts.v1 import AssetReadDenied
from data_platform.layer1_integration.contracts.v2 import (
    FileAssetReadRequestV2,
    PublishedFileSnapshotV2,
)
from data_platform.layer1_integration.m02_connector_adapters.infrastructure.asset_readers import (
    GoogleDriveContentClient,
    GoogleDrivePublishedAssetReader,
)
from data_platform.layer1_integration.m03_validation_discovery.contracts.v1.common import (
    AdapterPinV1,
)


class Vault:
    def resolve_service_account(self, credential_id: object, organization_id: str) -> object:
        return object()


class Client:
    def __init__(self, body: bytes, snapshot: PublishedFileSnapshotV2) -> None:
        self.body = body
        self.snapshot = snapshot

    def file_metadata(self, file_id: str) -> dict[str, object]:
        return {
            "id": file_id,
            "version": self.snapshot.provider_version,
            "modifiedTime": "2026-10-27T00:00:00Z",
            "mimeType": self.snapshot.mime_type,
            "size": len(self.body),
            "md5Checksum": self.snapshot.provider_checksum,
            "etag": None,
            "trashed": False,
            "capabilities": {"canDownload": True},
        }

    def read_range(self, file_id: str, start: int, end_exclusive: int) -> bytes:
        return self.body[start:end_exclusive]

    def close(self) -> None:
        return None


@pytest.mark.contract
def test_drive_v3_metadata_request_does_not_select_removed_etag_field() -> None:
    class Request:
        def execute(self, *, num_retries: int) -> dict[str, object]:
            assert num_retries == 0
            return {"id": "file-1"}

    class Files:
        fields = ""

        def get(self, **kwargs: object) -> Request:
            self.fields = str(kwargs["fields"])
            return Request()

    files = Files()
    service = type("Service", (), {"files": lambda self: files})()

    assert GoogleDriveContentClient(service).file_metadata("file-1") == {"id": "file-1"}
    assert "etag" not in files.fields


@pytest.mark.contract
def test_v2_reauthorizes_between_open_and_chunk_and_fails_on_revoke() -> None:
    body = b"test"
    common = {
        "organization_id": "acme",
        "source_id": uuid4(),
        "config_version_id": uuid4(),
        "manifest_id": uuid4(),
        "manifest_version": 1,
        "reference_id": uuid4(),
        "asset_id": "txt",
        "adapter_pin": AdapterPinV1(key="drive", version="2", checksum="a" * 64),
    }
    request = FileAssetReadRequestV2(**common, read_policy_version="M03-FILE-READ-1")
    snapshot = PublishedFileSnapshotV2(
        **common,
        provider_file_id="txt",
        provider_version="1",
        provider_modified_at=datetime(2026, 10, 27, tzinfo=UTC),
        mime_type="text/plain",
        size=4,
        provider_checksum=hashlib.md5(body, usedforsecurity=False).hexdigest(),
    )
    calls = 0

    def authorize(value: object) -> tuple[object, PublishedFileSnapshotV2]:
        nonlocal calls
        calls += 1
        if calls > 1:
            raise AssetReadDenied("L1-ASSET-REFERENCE-INACTIVE")
        reference = type("Reference", (), {"credential_ref_id": uuid4()})()
        return reference, snapshot

    reader = GoogleDrivePublishedAssetReader(
        Vault(),  # type: ignore[arg-type]
        client_factory=lambda _material: Client(body, snapshot),
        current_file_authorizer=authorize,  # type: ignore[arg-type]
    )
    handle = reader.open_file_v2(request)
    ranged = request.model_copy(update={"byte_range": {"start": 0, "end_exclusive": 4}})
    with pytest.raises(AssetReadDenied, match="REFERENCE-INACTIVE"):
        reader.read_file_chunk_v2(ranged, handle)
    assert calls == 2
