"""Executable, fail-closed readers for reviewed MongoDB and Google Drive assets."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import NAMESPACE_URL, uuid5

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from pymongo import MongoClient
from pymongo.server_api import ServerApi

from data_platform.layer1.contracts.v1.asset_read import (
    AssetReadDenied,
    AssetReadProvenanceV1,
    AssetReadRequestV1,
    ByteRangeV1,
    FileByteChunkV1,
    FileReadHandleV1,
    ImmutableFileDescriptorV1,
    StructuredBatchV1,
    authorize_asset_read,
)
from data_platform.layer1.source_registry.infrastructure.credentials import (
    EncryptedFileCredentialVault,
    ServiceAccountMaterial,
    UsernamePasswordMaterial,
)
from data_platform.layer1.validation_discovery.contracts.v1.events import PublishedAssetV1
from data_platform.layer1.validation_discovery.contracts.v1.references import (
    ConnectorReadReferenceV1,
)

DRIVE_CONTENT_READONLY_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
SUPPORTED_DRIVE_MIME_TYPES = frozenset(
    {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    }
)


class MongoDocumentClient(Protocol):
    def read_documents(
        self, database: str, collection: str, *, offset: int, limit: int
    ) -> tuple[dict[str, Any], ...]: ...

    def close(self) -> None: ...


class DriveContentClient(Protocol):
    def file_metadata(self, file_id: str) -> Mapping[str, Any]: ...
    def read_range(self, file_id: str, start: int, end_exclusive: int) -> bytes: ...
    def close(self) -> None: ...


class PyMongoDocumentClient:
    """Narrow content client; it exposes no collection chosen outside a published asset."""

    def __init__(
        self,
        *,
        host: str,
        material: UsernamePasswordMaterial,
        timeout_ms: int = 10_000,
    ) -> None:
        if "://" in host or "@" in host:
            raise AssetReadDenied("L1-ASSET-CONNECTION-INVALID")
        self._client: MongoClient[Mapping[str, Any]] = MongoClient(
            f"mongodb+srv://{host}",
            username=material.username,
            password=material.password,
            authSource=material.auth_source,
            tls=True,
            retryReads=True,
            serverSelectionTimeoutMS=timeout_ms,
            connectTimeoutMS=timeout_ms,
            socketTimeoutMS=timeout_ms,
            server_api=ServerApi("1"),
        )

    def read_documents(
        self, database: str, collection: str, *, offset: int, limit: int
    ) -> tuple[dict[str, Any], ...]:
        cursor = (
            self._client[database][collection]
            .find({})
            .sort("_id", 1)
            .skip(offset)
            .limit(limit)
        )
        return tuple(dict(item) for item in cursor)

    def close(self) -> None:
        self._client.close()


class GoogleDriveContentClient:
    """Narrow Drive client for immutable metadata verification and ranged media reads."""

    def __init__(self, service: Any) -> None:
        self._service = service

    @classmethod
    def from_material(cls, material: ServiceAccountMaterial) -> GoogleDriveContentClient:
        credentials = Credentials.from_service_account_info(  # type: ignore[no-untyped-call]
            material.info,
            scopes=[DRIVE_CONTENT_READONLY_SCOPE],
        )
        return cls(build("drive", "v3", credentials=credentials, cache_discovery=False))

    def file_metadata(self, file_id: str) -> Mapping[str, Any]:
        result = (
            self._service.files()
            .get(
                fileId=file_id,
                fields=(
                    "id,driveId,mimeType,size,md5Checksum,version,etag,trashed,"
                    "capabilities(canDownload)"
                ),
                supportsAllDrives=True,
            )
            .execute(num_retries=0)
        )
        if not isinstance(result, Mapping):
            raise AssetReadDenied("L1-ASSET-PROVIDER-PROTOCOL")
        return result

    def read_range(self, file_id: str, start: int, end_exclusive: int) -> bytes:
        request = self._service.files().get_media(fileId=file_id, supportsAllDrives=True)
        request.headers["Range"] = f"bytes={start}-{end_exclusive - 1}"
        result = request.execute(num_retries=0)
        if not isinstance(result, bytes):
            raise AssetReadDenied("L1-ASSET-PROVIDER-PROTOCOL")
        return result

    def close(self) -> None:
        close = getattr(self._service, "close", None)
        if callable(close):
            close()


def _provenance(request: AssetReadRequestV1, asset: PublishedAssetV1) -> AssetReadProvenanceV1:
    return AssetReadProvenanceV1(
        organization_id=request.organization_id,
        source_id=request.source_id,
        config_version_id=request.config_version_id,
        manifest_id=request.manifest_id,
        manifest_version=request.manifest_version,
        reference_id=request.reference_id,
        asset_id=request.asset_id,
        adapter_pin=request.adapter_pin,
        provider_asset_id=asset.provider_asset_id,
        provider_version=asset.provider_version,
    )


class MongoPublishedAssetReader:
    def __init__(
        self,
        vault: EncryptedFileCredentialVault,
        *,
        client_factory: Callable[[str, UsernamePasswordMaterial], MongoDocumentClient]
        | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._vault = vault
        self._factory = client_factory or (
            lambda host, material: PyMongoDocumentClient(host=host, material=material)
        )
        self._clock = clock

    def read_structured_batch(
        self,
        request: AssetReadRequestV1,
        reference: ConnectorReadReferenceV1,
        asset: PublishedAssetV1,
        *,
        page_size: int = 1000,
    ) -> StructuredBatchV1:
        authorize_asset_read(request, reference, asset, now=self._clock())
        if asset.data_kind != "MONGODB_DOCUMENTS" or request.byte_range is not None:
            raise AssetReadDenied("L1-ASSET-DATA-KIND-UNSUPPORTED")
        if not 1 <= page_size <= 1000:
            raise AssetReadDenied("L1-ASSET-PAGE-SIZE-INVALID")
        database = reference.public_connection.database
        host = reference.public_connection.host
        parts = asset.provider_asset_id.split(".", 1)
        if not database or not host or len(parts) != 2 or parts[0] != database:
            raise AssetReadDenied("L1-ASSET-PUBLISHED-SCOPE-MISMATCH")
        try:
            offset = int(request.cursor or "0")
        except ValueError as error:
            raise AssetReadDenied("L1-ASSET-CURSOR-INVALID") from error
        if offset < 0:
            raise AssetReadDenied("L1-ASSET-CURSOR-INVALID")
        material = self._vault.resolve_username_password(
            reference.credential_ref_id, request.organization_id
        )
        client = self._factory(host, material)
        try:
            records = client.read_documents(database, parts[1], offset=offset, limit=page_size)
        finally:
            client.close()
        serialized = json.dumps(
            records, sort_keys=True, separators=(",", ":"), default=str
        ).encode()
        checksum = hashlib.sha256(serialized).hexdigest()
        next_cursor = str(offset + len(records)) if len(records) == page_size else None
        checkpoint = next_cursor or f"EOF:{offset + len(records)}"
        identity = ":".join((str(request.manifest_id), request.asset_id, str(offset), checksum))
        return StructuredBatchV1(
            batch_id=hashlib.sha256(identity.encode()).hexdigest(),
            records=records,
            next_cursor=next_cursor,
            checkpoint=checkpoint,
            source_observed_at=self._clock(),
            checksum=checksum,
            provenance=_provenance(request, asset),
        )


class GoogleDrivePublishedAssetReader:
    def __init__(
        self,
        vault: EncryptedFileCredentialVault,
        *,
        client_factory: Callable[[ServiceAccountMaterial], DriveContentClient] | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._vault = vault
        self._factory = client_factory or GoogleDriveContentClient.from_material
        self._clock = clock

    def _client_and_metadata(
        self,
        request: AssetReadRequestV1,
        reference: ConnectorReadReferenceV1,
        asset: PublishedAssetV1,
    ) -> tuple[DriveContentClient, Mapping[str, Any]]:
        authorize_asset_read(request, reference, asset, now=self._clock())
        if asset.data_kind != "FILE_BYTES" or request.cursor is not None:
            raise AssetReadDenied("L1-ASSET-DATA-KIND-UNSUPPORTED")
        material = self._vault.resolve_service_account(
            reference.credential_ref_id, request.organization_id
        )
        client = self._factory(material)
        metadata = client.file_metadata(asset.provider_asset_id)
        mime = str(metadata.get("mimeType") or "")
        expected_drive_id = reference.public_connection.drive_id
        if (
            str(metadata.get("id") or "") != asset.provider_asset_id
            or (
                expected_drive_id is not None
                and str(metadata.get("driveId") or "") != expected_drive_id
            )
            or mime not in SUPPORTED_DRIVE_MIME_TYPES
            or metadata.get("trashed") is True
            or metadata.get("capabilities", {}).get("canDownload") is False
            or str(metadata.get("version") or "") != asset.provider_version
            or (asset.mime_type is not None and mime != asset.mime_type)
            or (asset.checksum is not None and metadata.get("md5Checksum") != asset.checksum)
            or (asset.etag is not None and metadata.get("etag") != asset.etag)
        ):
            client.close()
            raise AssetReadDenied("L1-ASSET-PROVIDER-BINDING-MISMATCH")
        return client, metadata

    def open_file(
        self,
        request: AssetReadRequestV1,
        reference: ConnectorReadReferenceV1,
        asset: PublishedAssetV1,
    ) -> FileReadHandleV1:
        client, metadata = self._client_and_metadata(request, reference, asset)
        client.close()
        descriptor = ImmutableFileDescriptorV1(
            file_id=asset.provider_asset_id,
            provider_version=asset.provider_version,
            mime_type=metadata["mimeType"],
            size=int(metadata.get("size") or 0),
            checksum=str(metadata["md5Checksum"]) if metadata.get("md5Checksum") else None,
            etag=str(metadata["etag"]) if metadata.get("etag") else None,
            provenance=_provenance(request, asset),
        )
        handle_id = uuid5(
            NAMESPACE_URL,
            f"{request.reference_id}:{request.asset_id}:{asset.provider_version}",
        )
        return FileReadHandleV1(handle_id=handle_id, descriptor=descriptor)

    def read_file_chunk(
        self,
        request: AssetReadRequestV1,
        reference: ConnectorReadReferenceV1,
        asset: PublishedAssetV1,
        handle: FileReadHandleV1,
    ) -> FileByteChunkV1:
        if request.byte_range is None:
            raise AssetReadDenied("L1-ASSET-RANGE-REQUIRED")
        expected_handle = uuid5(
            NAMESPACE_URL,
            f"{request.reference_id}:{request.asset_id}:{asset.provider_version}",
        )
        if handle.handle_id != expected_handle or handle.descriptor.provenance != _provenance(
            request, asset
        ):
            raise AssetReadDenied("L1-ASSET-HANDLE-MISMATCH")
        client, metadata = self._client_and_metadata(request, reference, asset)
        byte_range = request.byte_range
        size = int(metadata.get("size") or 0)
        if byte_range.end_exclusive > size:
            client.close()
            raise AssetReadDenied("L1-ASSET-RANGE-INVALID")
        try:
            content = client.read_range(
                asset.provider_asset_id, byte_range.start, byte_range.end_exclusive
            )
        finally:
            client.close()
        if len(content) != byte_range.end_exclusive - byte_range.start:
            raise AssetReadDenied("L1-ASSET-RANGE-INCOMPLETE")
        return FileByteChunkV1(
            handle_id=handle.handle_id,
            byte_range=ByteRangeV1(start=byte_range.start, end_exclusive=byte_range.end_exclusive),
            content=content,
            checksum=hashlib.sha256(content).hexdigest(),
            eof=byte_range.end_exclusive == size,
        )


__all__ = [
    "DRIVE_CONTENT_READONLY_SCOPE",
    "SUPPORTED_DRIVE_MIME_TYPES",
    "GoogleDriveContentClient",
    "GoogleDrivePublishedAssetReader",
    "MongoPublishedAssetReader",
    "PyMongoDocumentClient",
]
