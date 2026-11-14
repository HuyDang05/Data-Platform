"""Executable, fail-closed readers for reviewed MongoDB and Google Drive assets."""

from __future__ import annotations

import binascii
import hashlib
import json
import logging
from base64 import b64encode, urlsafe_b64decode, urlsafe_b64encode
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import NAMESPACE_URL, uuid5

from bson import BSON
from bson.binary import Binary
from bson.int64 import Int64
from bson.objectid import ObjectId
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from pymongo import MongoClient
from pymongo.collation import Collation
from pymongo.errors import NetworkTimeout, OperationFailure, ServerSelectionTimeoutError
from pymongo.server_api import ServerApi

from data_platform.layer1.contracts.v1.asset_read import (
    AssetReadDenied,
    AssetReadProvenanceV1,
    AssetReadRequestV1,
    ByteRangeV1,
    FileByteChunkV1,
    FileReadHandleV1,
    ImmutableFileDescriptorV1,
    ProviderObservationV2,
    StructuredAssetReadRequestV2,
    StructuredBatchV1,
    StructuredBatchV2,
    StructuredRecordV2,
    authorize_asset_read,
)
from data_platform.layer1.contracts.v2 import (
    CurrentPublishedFileAuthorizationV2,
    FileAssetReadRequestV2,
    FileByteChunkV2,
    FileReadHandleV2,
    ImmutableFileDescriptorV2,
    PublishedFileSnapshotV2,
    immutable_file_binding_digest,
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

logger = logging.getLogger(__name__)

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


class MongoKeysetClient(Protocol):
    def read_documents_keyset(
        self,
        database: str,
        collection: str,
        *,
        after_id: object | None,
        limit: int,
    ) -> tuple[Mapping[str, Any], ...]: ...

    def observation_boundary(self) -> str: ...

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
            self._client[database][collection].find({}).sort("_id", 1).skip(offset).limit(limit)
        )
        return tuple(dict(item) for item in cursor)

    def read_documents_keyset(
        self,
        database: str,
        collection: str,
        *,
        after_id: object | None,
        limit: int,
    ) -> tuple[Mapping[str, Any], ...]:
        query: Mapping[str, Any] = {} if after_id is None else {"_id": {"$gt": after_id}}
        cursor = (
            self._client[database][collection]
            .find(query, projection=None)
            .collation(Collation(locale="simple"))
            .sort("_id", 1)
            .limit(limit)
        )
        return tuple(item for item in cursor)

    def observation_boundary(self) -> str:
        cluster_time: Any = self._client.cluster_time
        operation_time: Any = self._client.operation_time
        value: object | None = operation_time
        if value is None and cluster_time:
            value = cluster_time.get("clusterTime")
        return f"mongodb-operation-time:{value!s}" if value is not None else "mongodb-read-complete"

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
                    "id,driveId,mimeType,size,md5Checksum,version,modifiedTime,trashed,"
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
        current_authorizer: Callable[
            [StructuredAssetReadRequestV2], tuple[ConnectorReadReferenceV1, PublishedAssetV1]
        ]
        | None = None,
    ) -> None:
        self._vault = vault
        self._factory = client_factory or (
            lambda host, material: PyMongoDocumentClient(host=host, material=material)
        )
        self._clock = clock
        self._current_authorizer = current_authorizer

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

    def read_structured_batch_v2(
        self,
        request: StructuredAssetReadRequestV2,
        reference: ConnectorReadReferenceV1,
        asset: PublishedAssetV1,
    ) -> StructuredBatchV2:
        """Read one complete, bounded BSON-preserving keyset page.

        ``current_authorizer`` is the production hook into Layer 1-owned current
        publication state.  Tests and compatibility callers may pass the same
        authoritative values directly, but composition must provide the hook
        before enabling the M02 runtime capability.
        """

        current_reference, current_asset = (
            self._current_authorizer(request)
            if self._current_authorizer is not None
            else (reference, asset)
        )
        v1_request = AssetReadRequestV1(
            organization_id=request.organization_id,
            source_id=request.source_id,
            config_version_id=request.config_version_id,
            manifest_id=request.manifest_id,
            manifest_version=request.manifest_version,
            reference_id=request.reference_id,
            asset_id=request.asset_id,
            adapter_pin=request.adapter_pin,
        )
        authorize_asset_read(v1_request, current_reference, current_asset, now=self._clock())
        if current_asset.data_kind != "MONGODB_DOCUMENTS":
            raise AssetReadDenied("L1-ASSET-DATA-KIND-UNSUPPORTED")
        database = current_reference.public_connection.database
        host = current_reference.public_connection.host
        parts = current_asset.provider_asset_id.split(".", 1)
        if not database or not host or len(parts) != 2 or parts[0] != database:
            raise AssetReadDenied("L1-ASSET-PUBLISHED-SCOPE-MISMATCH")
        declared_id_type = current_asset.provenance.get("id_bson_type")
        if declared_id_type not in {"auto", "objectId", "string", "int", "long", "uuid"}:
            raise AssetReadDenied("L1-ASSET-ID-TYPE-UNSUPPORTED")
        # Before identity-only discovery existed, every MongoDB manifest was stamped with the
        # implicit ObjectId default even though the UI offered no choice and no provider value
        # had been observed. Treat only those unmarked legacy declarations as auto. New manifests
        # carry id_bson_type_source and therefore remain strict and drift-sensitive.
        effective_id_type = (
            "auto"
            if declared_id_type == "objectId"
            and not current_asset.provenance.get("id_bson_type_source")
            else declared_id_type
        )
        binding = _structured_binding_digest(request, current_asset)
        after_id, page_sequence = _decode_keyset_cursor(request.cursor, binding)
        material = self._vault.resolve_username_password(
            current_reference.credential_ref_id, request.organization_id
        )
        client = self._factory(host, material)
        try:
            keyset_client = client
            read_keyset = getattr(keyset_client, "read_documents_keyset", None)
            if not callable(read_keyset):
                raise AssetReadDenied("L1-ASSET-READER-V2-UNAVAILABLE")
            try:
                documents = read_keyset(
                    database,
                    parts[1],
                    after_id=after_id,
                    limit=request.max_records + 1,
                )
            except OperationFailure as error:
                code = (
                    "L1-ASSET-PERMISSION-DENIED"
                    if error.code in {13, 18}
                    else "L1-ASSET-SOURCE-UNAVAILABLE"
                )
                raise AssetReadDenied(code) from error
            except NetworkTimeout as error:
                raise AssetReadDenied("L1-ASSET-TIMEOUT") from error
            except ServerSelectionTimeoutError as error:
                raise AssetReadDenied("L1-ASSET-SOURCE-UNAVAILABLE") from error
            observation_fn = getattr(keyset_client, "observation_boundary", None)
            boundary = (
                str(observation_fn()) if callable(observation_fn) else "mongodb-read-complete"
            )
        finally:
            client.close()

        accepted: list[tuple[Mapping[str, Any], bytes]] = []
        total = 0
        has_more = len(documents) > request.max_records
        for document in documents[: request.max_records]:
            raw = BSON.encode(document)
            if len(raw) > request.max_raw_bytes:
                raise AssetReadDenied("L1-ASSET-RECORD-TOO-LARGE")
            if total + len(raw) > request.max_raw_bytes:
                has_more = True
                break
            if "_id" not in document or not _id_matches_declared_type(
                document["_id"], effective_id_type
            ):
                raise AssetReadDenied("L1-ASSET-ID-TYPE-MISMATCH")
            accepted.append((document, raw))
            total += len(raw)
        if documents and not accepted:
            raise AssetReadDenied("L1-ASSET-PAGE-BYTES-EXCEEDED")

        records = tuple(
            StructuredRecordV2(
                ordinal=index,
                raw_bson=b64encode(raw),
                raw_bson_size=len(raw),
                record_checksum=hashlib.sha256(raw).hexdigest(),
            )
            for index, (_document, raw) in enumerate(accepted)
        )
        next_cursor = None
        if accepted and has_more:
            next_cursor = _encode_keyset_cursor(accepted[-1][0]["_id"], binding, page_sequence + 1)
        checksum_material = b"".join(record.raw_bson for record in records)
        checksum = hashlib.sha256(checksum_material).hexdigest()
        checkpoint = next_cursor or _encode_eof_checkpoint(binding, page_sequence, checksum)
        identity = ":".join((binding, str(page_sequence), checksum, checkpoint))
        observed_at = self._clock()
        return StructuredBatchV2(
            batch_id=hashlib.sha256(identity.encode()).hexdigest(),
            records=records,
            raw_bson_bytes=total,
            next_cursor=next_cursor,
            checkpoint=checkpoint,
            observation=ProviderObservationV2(
                mode=request.observation_mode,
                observed_at=observed_at,
                boundary=boundary,
            ),
            checksum=checksum,
            provenance=_provenance(v1_request, current_asset),
        )


def _structured_binding_digest(
    request: StructuredAssetReadRequestV2, asset: PublishedAssetV1
) -> str:
    material = {
        "organization_id": request.organization_id,
        "source_id": str(request.source_id),
        "config_version_id": str(request.config_version_id),
        "manifest_id": str(request.manifest_id),
        "manifest_version": request.manifest_version,
        "reference_id": str(request.reference_id),
        "asset_id": request.asset_id,
        "adapter_pin": request.adapter_pin.model_dump(mode="json"),
        "provider_asset_id": asset.provider_asset_id,
        "provider_version": asset.provider_version,
        "read_policy_version": request.read_policy_version,
        "ordering_version": request.ordering_version,
        "observation_mode": request.observation_mode,
    }
    return hashlib.sha256(
        json.dumps(material, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _encode_keyset_cursor(value: object, binding: str, sequence: int) -> str:
    id_bson = BSON.encode({"_id": value})
    body = {
        "v": 2,
        "binding": binding,
        "sequence": sequence,
        "id_bson": urlsafe_b64encode(id_bson).decode("ascii"),
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    envelope = {"body": body, "digest": hashlib.sha256(canonical).hexdigest()}
    return urlsafe_b64encode(
        json.dumps(envelope, sort_keys=True, separators=(",", ":")).encode()
    ).decode("ascii")


def _decode_keyset_cursor(cursor: str | None, binding: str) -> tuple[object | None, int]:
    if cursor is None:
        return None, 0
    try:
        envelope = json.loads(urlsafe_b64decode(cursor.encode("ascii")))
        body = envelope["body"]
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
        if envelope["digest"] != hashlib.sha256(canonical).hexdigest():
            raise ValueError("digest")
        if body["v"] != 2 or body["binding"] != binding or int(body["sequence"]) < 1:
            raise ValueError("binding")
        decoded = BSON(urlsafe_b64decode(body["id_bson"].encode("ascii"))).decode()
        return decoded["_id"], int(body["sequence"])
    except (binascii.Error, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        raise AssetReadDenied("L1-ASSET-CURSOR-INVALID") from error


def _encode_eof_checkpoint(binding: str, sequence: int, checksum: str) -> str:
    return "EOF2:" + hashlib.sha256(f"{binding}:{sequence}:{checksum}".encode()).hexdigest()


def _id_matches_declared_type(value: object, declared: str) -> bool:
    if declared == "auto":
        return any(
            _id_matches_declared_type(value, candidate)
            for candidate in ("objectId", "string", "int", "long", "uuid")
        )
    if declared == "objectId":
        return isinstance(value, ObjectId)
    if declared == "string":
        return isinstance(value, str)
    if declared == "int":
        return isinstance(value, int) and not isinstance(value, (bool, Int64))
    if declared == "long":
        return isinstance(value, Int64)
    return declared == "uuid" and isinstance(value, Binary) and value.subtype == 4


class GoogleDrivePublishedAssetReader:
    def __init__(
        self,
        vault: EncryptedFileCredentialVault,
        *,
        client_factory: Callable[[ServiceAccountMaterial], DriveContentClient] | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        current_file_authorizer: CurrentPublishedFileAuthorizationV2 | None = None,
    ) -> None:
        self._vault = vault
        self._factory = client_factory or GoogleDriveContentClient.from_material
        self._clock = clock
        self._current_file_authorizer = current_file_authorizer

    def _v2_client_and_metadata(
        self, request: FileAssetReadRequestV2
    ) -> tuple[
        DriveContentClient, ConnectorReadReferenceV1, PublishedFileSnapshotV2, Mapping[str, Any]
    ]:
        if self._current_file_authorizer is None:
            raise AssetReadDenied("L1-ASSET-FILE-V2-AUTHORIZER-MISSING")
        reference, snapshot = self._current_file_authorizer(request)
        material = self._vault.resolve_service_account(
            reference.credential_ref_id, request.organization_id
        )
        client = self._factory(material)
        metadata = client.file_metadata(snapshot.provider_file_id)
        raw_modified_at = str(metadata.get("modifiedTime") or "")
        try:
            observed_modified_at: datetime | None = datetime.fromisoformat(
                raw_modified_at.replace("Z", "+00:00")
            )
        except ValueError:
            observed_modified_at = None
        observed = (
            str(metadata.get("id") or ""),
            str(metadata.get("version") or ""),
            observed_modified_at,
            str(metadata.get("mimeType") or ""),
            int(metadata.get("size") or 0),
            str(metadata.get("md5Checksum") or ""),
            str(metadata.get("etag")) if metadata.get("etag") is not None else None,
        )
        expected = (
            snapshot.provider_file_id,
            snapshot.provider_version,
            snapshot.provider_modified_at,
            snapshot.mime_type,
            snapshot.size,
            snapshot.provider_checksum,
            snapshot.etag,
        )
        binding_fields = (
            "provider_file_id",
            "provider_version",
            "provider_modified_at",
            "mime_type",
            "size",
            "provider_checksum",
            "etag",
        )
        if (
            observed != expected
            or metadata.get("trashed") is True
            or metadata.get("capabilities", {}).get("canDownload") is False
        ):
            mismatches = [
                name
                for name, observed_value, expected_value in zip(
                    binding_fields, observed, expected, strict=True
                )
                if observed_value != expected_value
            ]
            if metadata.get("trashed") is True:
                mismatches.append("trashed")
            if metadata.get("capabilities", {}).get("canDownload") is False:
                mismatches.append("can_download")
            logger.warning(
                "Google Drive published asset binding mismatch: fields=%s",
                ",".join(mismatches),
            )
            client.close()
            raise AssetReadDenied("L1-ASSET-PROVIDER-BINDING-MISMATCH")
        return client, reference, snapshot, metadata

    def open_file_v2(self, request: FileAssetReadRequestV2) -> FileReadHandleV2:
        client, _reference, snapshot, _metadata = self._v2_client_and_metadata(request)
        client.close()
        digest = immutable_file_binding_digest(snapshot)
        descriptor = ImmutableFileDescriptorV2(
            snapshot=snapshot,
            immutable_binding_digest=digest,
            metadata_observed_at=self._clock(),
            read_policy_version=request.read_policy_version,
        )
        return FileReadHandleV2(
            handle_id=uuid5(NAMESPACE_URL, f"l1-file-v2:{digest}"),
            descriptor=descriptor,
        )

    def read_file_chunk_v2(
        self, request: FileAssetReadRequestV2, handle: FileReadHandleV2
    ) -> FileByteChunkV2:
        if request.byte_range is None:
            raise AssetReadDenied("L1-ASSET-RANGE-REQUIRED")
        client, _reference, snapshot, _metadata = self._v2_client_and_metadata(request)
        if (
            handle.descriptor.snapshot != snapshot
            or handle.descriptor.immutable_binding_digest != immutable_file_binding_digest(snapshot)
            or request.byte_range.end_exclusive > snapshot.size
        ):
            client.close()
            raise AssetReadDenied("L1-ASSET-HANDLE-MISMATCH")
        try:
            content = client.read_range(
                snapshot.provider_file_id,
                request.byte_range.start,
                request.byte_range.end_exclusive,
            )
        finally:
            client.close()
        if len(content) != request.byte_range.end_exclusive - request.byte_range.start:
            raise AssetReadDenied("L1-ASSET-RANGE-INCOMPLETE")
        return FileByteChunkV2(
            handle_id=handle.handle_id,
            immutable_binding_digest=handle.descriptor.immutable_binding_digest,
            byte_range=request.byte_range,
            content=b64encode(content),
            checksum_sha256=hashlib.sha256(content).hexdigest(),
            eof=request.byte_range.end_exclusive == snapshot.size,
        )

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
