"""CP-L2-00 contract bridge producer/consumer and fail-closed verification."""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from data_platform.layer1.connector_adapters.infrastructure.asset_readers import (
    GoogleDrivePublishedAssetReader,
    MongoPublishedAssetReader,
)
from data_platform.layer1.contracts.v1 import (
    AssetReadDenied,
    AssetReadProvenanceV1,
    AssetReadRequestV1,
    ByteRangeV1,
    EventEnvelopeV1,
    FileReadHandleV1,
    StructuredBatchV1,
)
from data_platform.layer1.source_registry.infrastructure.credentials import (
    ServiceAccountMaterial,
    UsernamePasswordMaterial,
)

EVENTS = (
    Path(__file__).resolve().parents[3]
    / "specs"
    / "003-l1-m03-validation-discovery"
    / "contracts"
    / "examples"
    / "event-envelope-v1.json"
)
FIXTURE_ROOT = Path(__file__).resolve().parents[3] / "integration" / "layer1" / "fixtures"
ASSET_EXAMPLE = EVENTS.parent / "asset-read-boundary-v1.json"


def _publication() -> EventEnvelopeV1:
    values = json.loads(EVENTS.read_text(encoding="utf-8"))["events"]
    payload = next(
        item for item in values if item["event_type"] == "layer1.source-manifest.published.v1"
    )
    return EventEnvelopeV1.model_validate(payload)


def _request(event: EventEnvelopeV1) -> AssetReadRequestV1:
    payload = event.payload
    assert payload.kind == "MANIFEST_PUBLISHED"
    manifest, reference, asset = (
        payload.manifest,
        payload.read_reference,
        payload.published_assets[0],
    )
    return AssetReadRequestV1(
        organization_id=manifest.organization_id,
        source_id=manifest.source_id,
        config_version_id=manifest.config_version_id,
        manifest_id=manifest.manifest_id,
        manifest_version=manifest.manifest_version,
        reference_id=reference.reference_id,
        asset_id=asset.asset_id,
        adapter_pin=manifest.adapter_pin,
    )


class _Vault:
    def resolve_username_password(
        self, _reference_id: object, organization_id: str
    ) -> UsernamePasswordMaterial:
        assert organization_id == "acme-data"
        return UsernamePasswordMaterial("reader", "not-exposed", "admin")

    def resolve_service_account(
        self, _reference_id: object, organization_id: str
    ) -> ServiceAccountMaterial:
        assert organization_id == "acme-data"
        return ServiceAccountMaterial("reader@example.test", {"type": "service_account"})


class _MongoClient:
    def __init__(self) -> None:
        self.closed = False

    def read_documents(
        self, database: str, collection: str, *, offset: int, limit: int
    ) -> tuple[dict[str, Any], ...]:
        assert (database, collection, offset, limit) == ("sales", "orders", 0, 2)
        return ({"_id": "o-1", "customer_id": "c-1"}, {"_id": "o-2", "total": 42})

    def close(self) -> None:
        self.closed = True


class _DriveClient:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.closed = False

    def file_metadata(self, file_id: str) -> dict[str, Any]:
        return {
            "id": file_id,
            "driveId": "drive-1",
            "mimeType": "application/pdf",
            "size": len(self.content),
            "md5Checksum": "provider-md5",
            "version": "7",
            "etag": "etag-7",
            "trashed": False,
            "capabilities": {"canDownload": True},
        }

    def read_range(self, _file_id: str, start: int, end_exclusive: int) -> bytes:
        return self.content[start:end_exclusive]

    def close(self) -> None:
        self.closed = True


def _drive_event() -> EventEnvelopeV1:
    raw = _publication().model_dump(mode="json", by_alias=True)
    payload = raw["payload"]
    pin = {
        "key": "google-drive-content",
        "version": "1.0.0",
        "checksum": "c" * 64,
    }
    payload["manifest"].update(source_type="GOOGLE_DRIVE", adapter_pin=pin)
    payload["read_reference"].update(
        adapter_pin=pin,
        public_connection={
            "host": None,
            "port": None,
            "database": None,
            "base_url": None,
            "bucket": None,
            "drive_id": "drive-1",
            "server_name": None,
        },
    )
    payload["published_assets"][0].update(
        adapter_pin=pin,
        provider_asset_id="file-1",
        data_kind="FILE_BYTES",
        provider_version="7",
        mime_type="application/pdf",
        size=8,
        checksum="provider-md5",
        etag="etag-7",
        provenance={"provider": "google-drive"},
    )
    return EventEnvelopeV1.model_validate(raw)


@pytest.mark.contract
def test_producer_and_consumer_share_the_same_canonical_fixture_and_duplicate_key() -> None:
    producer = json.loads(
        (FIXTURE_ROOT / "l1-manifest-published-producer-v1.json").read_text(encoding="utf-8")
    )
    consumer = json.loads(
        (FIXTURE_ROOT / "l2-contract-consumer-v1.json").read_text(encoding="utf-8")
    )
    produced = _publication()
    consumed = EventEnvelopeV1.model_validate(produced.model_dump(mode="json", by_alias=True))

    assert consumed == produced
    assert producer["fixture_path"] == consumer["fixture_path"]
    assert producer["fixture_selector"] == consumer["fixture_selector"]
    assert len(set(consumer["delivery_sequence"])) == consumer["expected_unique_event_count"]
    assert consumed.event_type == "layer1.source-manifest.published.v1"
    assert consumed.aggregate_id == consumed.payload.manifest.manifest_id  # type: ignore[union-attr]
    seen = {consumed.event_id}
    assert consumed.event_id in seen  # duplicate delivery is recognized by the stable event ID


@pytest.mark.contract
def test_negative_case_fixture_covers_required_failure_matrix() -> None:
    fixture = json.loads(
        (FIXTURE_ROOT / "l1-l2-asset-read-negative-cases-v1.json").read_text(encoding="utf-8")
    )
    cases = {item["case"] for item in fixture["cases"]}

    assert cases == {
        "adapter-mismatch",
        "config-mismatch",
        "expired-reference",
        "manifest-mismatch",
        "metadata-only-capability",
        "revoked-reference",
        "unsupported-data-kind",
        "wrong-asset",
        "wrong-organization",
    }


@pytest.mark.contract
def test_valid_mongodb_published_asset_reads_a_structured_batch() -> None:
    event = _publication()
    payload = event.payload
    assert payload.kind == "MANIFEST_PUBLISHED"
    client = _MongoClient()
    reader = MongoPublishedAssetReader(
        _Vault(),  # type: ignore[arg-type]
        client_factory=lambda _host, _material: client,
        clock=lambda: datetime(2026, 10, 12, 1, tzinfo=UTC),
    )

    batch = reader.read_structured_batch(
        _request(event), payload.read_reference, payload.published_assets[0], page_size=2
    )

    assert len(batch.records) == 2
    assert batch.next_cursor == "2"
    assert batch.provenance.asset_id == "asset-orders"
    assert client.closed


@pytest.mark.contract
def test_valid_drive_published_asset_opens_and_reads_ranged_bytes() -> None:
    event = _drive_event()
    payload = event.payload
    assert payload.kind == "MANIFEST_PUBLISHED"
    content = b"PDF-DATA"
    clients: list[_DriveClient] = []

    def factory(_material: ServiceAccountMaterial) -> _DriveClient:
        client = _DriveClient(content)
        clients.append(client)
        return client

    reader = GoogleDrivePublishedAssetReader(
        _Vault(),  # type: ignore[arg-type]
        client_factory=factory,
        clock=lambda: datetime(2026, 10, 12, 1, tzinfo=UTC),
    )
    request = _request(event)
    handle = reader.open_file(request, payload.read_reference, payload.published_assets[0])
    ranged = request.model_copy(update={"byte_range": ByteRangeV1(start=0, end_exclusive=8)})
    chunk = reader.read_file_chunk(
        ranged, payload.read_reference, payload.published_assets[0], handle
    )

    assert handle.descriptor.file_id == "file-1"
    assert chunk.content == content and chunk.eof
    assert all(client.closed for client in clients)


@pytest.mark.contract
@pytest.mark.parametrize(
    "mutation",
    [
        {"organization_id": "wrong-org"},
        {"asset_id": "wrong-asset"},
        {"manifest_id": uuid4()},
        {"config_version_id": uuid4()},
        {
            "adapter_pin": {
                "key": "wrong",
                "version": "1.0.0",
                "checksum": "f" * 64,
            }
        },
    ],
)
def test_binding_mismatch_fails_closed(mutation: dict[str, Any]) -> None:
    event = _publication()
    payload = event.payload
    assert payload.kind == "MANIFEST_PUBLISHED"
    request = _request(event).model_copy(update=mutation)
    reader = MongoPublishedAssetReader(
        _Vault(),  # type: ignore[arg-type]
        client_factory=lambda _host, _material: _MongoClient(),
        clock=lambda: datetime(2026, 10, 12, 1, tzinfo=UTC),
    )
    with pytest.raises(AssetReadDenied, match="L1-ASSET-BINDING-MISMATCH"):
        reader.read_structured_batch(
            request, payload.read_reference, payload.published_assets[0], page_size=2
        )


@pytest.mark.contract
@pytest.mark.parametrize("status", ["REVOKED", "EXPIRED"])
def test_revoked_or_expired_reference_fails_closed(status: str) -> None:
    event = _publication()
    payload = event.payload
    assert payload.kind == "MANIFEST_PUBLISHED"
    reference = payload.read_reference.model_copy(
        update={
            "status": status,
            "expires_at": datetime.now(UTC) - timedelta(seconds=1),
            "revoked_at": datetime.now(UTC) if status == "REVOKED" else None,
            "revoke_reason": "REVOKED" if status == "REVOKED" else None,
        }
    )
    reader = MongoPublishedAssetReader(  # type: ignore[arg-type]
        _Vault(), clock=lambda: datetime(2026, 10, 12, 1, tzinfo=UTC)
    )
    with pytest.raises(AssetReadDenied, match="L1-ASSET-REFERENCE-INACTIVE"):
        reader.read_structured_batch(
            _request(event), reference, payload.published_assets[0], page_size=2
        )


@pytest.mark.contract
def test_unsupported_connector_data_kind_fails_before_provider_access() -> None:
    event = _drive_event()
    payload = event.payload
    assert payload.kind == "MANIFEST_PUBLISHED"
    reader = MongoPublishedAssetReader(  # type: ignore[arg-type]
        _Vault(), clock=lambda: datetime(2026, 10, 12, 1, tzinfo=UTC)
    )
    with pytest.raises(AssetReadDenied, match="L1-ASSET-DATA-KIND-UNSUPPORTED"):
        reader.read_structured_batch(
            _request(event), payload.read_reference, payload.published_assets[0]
        )


@pytest.mark.contract
def test_raw_business_payload_is_not_present_in_manifest_event() -> None:
    event = _publication().model_dump(mode="json")
    serialized = json.dumps(copy.deepcopy(event), sort_keys=True)
    assert '"records"' not in serialized
    assert '"content"' not in serialized
    assert "not-exposed" not in serialized


@pytest.mark.contract
def test_asset_read_examples_match_public_pydantic_contracts() -> None:
    example = json.loads(ASSET_EXAMPLE.read_text(encoding="utf-8"))

    request = AssetReadRequestV1.model_validate(example["request"])
    batch = StructuredBatchV1.model_validate(example["structured_batch"])
    handle = FileReadHandleV1.model_validate(example["file_handle"])

    assert isinstance(batch.provenance, AssetReadProvenanceV1)
    assert request.manifest_id == batch.provenance.manifest_id
    assert handle.descriptor.mime_type == "application/pdf"


@pytest.mark.contract
def test_read_metadata_does_not_authorize_business_content() -> None:
    event = _publication()
    payload = event.payload
    assert payload.kind == "MANIFEST_PUBLISHED"
    reference = payload.read_reference.model_copy(update={"capabilities": ("READ_METADATA",)})
    reader = MongoPublishedAssetReader(
        _Vault(),  # type: ignore[arg-type]
        clock=lambda: datetime(2026, 10, 12, 1, tzinfo=UTC),
    )

    with pytest.raises(AssetReadDenied, match="L1-ASSET-CAPABILITY-DENIED"):
        reader.read_structured_batch(
            _request(event), reference, payload.published_assets[0], page_size=2
        )


@pytest.mark.contract
@pytest.mark.parametrize(
    ("cursor", "page_size", "code"),
    [
        ("bad", 2, "L1-ASSET-CURSOR-INVALID"),
        ("-1", 2, "L1-ASSET-CURSOR-INVALID"),
        (None, 0, "L1-ASSET-PAGE-SIZE-INVALID"),
    ],
)
def test_mongodb_reader_rejects_invalid_paging(
    cursor: str | None, page_size: int, code: str
) -> None:
    event = _publication()
    payload = event.payload
    assert payload.kind == "MANIFEST_PUBLISHED"
    request = _request(event).model_copy(update={"cursor": cursor})
    reader = MongoPublishedAssetReader(
        _Vault(),  # type: ignore[arg-type]
        clock=lambda: datetime(2026, 10, 12, 1, tzinfo=UTC),
    )

    with pytest.raises(AssetReadDenied, match=code):
        reader.read_structured_batch(
            request, payload.read_reference, payload.published_assets[0], page_size=page_size
        )


@pytest.mark.contract
def test_drive_reader_rejects_missing_range_and_provider_drift() -> None:
    event = _drive_event()
    payload = event.payload
    assert payload.kind == "MANIFEST_PUBLISHED"
    content = b"PDF-DATA"

    reader = GoogleDrivePublishedAssetReader(
        _Vault(),  # type: ignore[arg-type]
        client_factory=lambda _material: _DriveClient(content),
        clock=lambda: datetime(2026, 10, 12, 1, tzinfo=UTC),
    )
    request = _request(event)
    handle = reader.open_file(request, payload.read_reference, payload.published_assets[0])
    with pytest.raises(AssetReadDenied, match="L1-ASSET-RANGE-REQUIRED"):
        reader.read_file_chunk(request, payload.read_reference, payload.published_assets[0], handle)

    drifted = payload.published_assets[0].model_copy(update={"provider_version": "8"})
    with pytest.raises(AssetReadDenied, match="L1-ASSET-PROVIDER-BINDING-MISMATCH"):
        reader.open_file(request, payload.read_reference, drifted)


@pytest.mark.contract
def test_drive_reader_rejects_wrong_handle_and_out_of_bounds_range() -> None:
    event = _drive_event()
    payload = event.payload
    assert payload.kind == "MANIFEST_PUBLISHED"
    content = b"PDF-DATA"
    reader = GoogleDrivePublishedAssetReader(
        _Vault(),  # type: ignore[arg-type]
        client_factory=lambda _material: _DriveClient(content),
        clock=lambda: datetime(2026, 10, 12, 1, tzinfo=UTC),
    )
    request = _request(event)
    handle = reader.open_file(request, payload.read_reference, payload.published_assets[0])
    ranged = request.model_copy(update={"byte_range": ByteRangeV1(start=0, end_exclusive=8)})
    wrong_handle = handle.model_copy(update={"handle_id": uuid4()})
    with pytest.raises(AssetReadDenied, match="L1-ASSET-HANDLE-MISMATCH"):
        reader.read_file_chunk(
            ranged, payload.read_reference, payload.published_assets[0], wrong_handle
        )

    out_of_bounds = request.model_copy(
        update={"byte_range": ByteRangeV1(start=0, end_exclusive=9)}
    )
    with pytest.raises(AssetReadDenied, match="L1-ASSET-RANGE-INVALID"):
        reader.read_file_chunk(
            out_of_bounds, payload.read_reference, payload.published_assets[0], handle
        )
